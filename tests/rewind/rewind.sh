#!/bin/bash
# REWIND (Dual 0.65, native/rewind.c) on the PC with the desktop driver (native/drive.c), as Dual Playbook 05 asks. River
# King Dual 0.23's tests/rewind/rewind.sh for Shantae (gambatte has no SGB packet to allow for):
#  - every step back rebuilds exactly the state taken (its hash), over a walk, a branch (walk B after going back) and back
#    through both, and a load then a save of a step gives the same bytes;
#  - going back then replaying walk A from there ends on the same memory and picture as walk A did, with WIDE VIEW off and
#    on (on: the app's default, whose sides keep notes of their own outside the core);
#  - held, each step's picture: WIDE VIEW stays wide where the picture first drawn from that state was, and its sides don't
#    go one colour (porting-log: "film a held rewind and check the side columns");
#  - REWIND on with nothing held changes nothing (the same walk with it off ends the same);
#  - the battery save is never taken back (Dual Playbook 05: "Rewind leaves the cart battery out of what goes back");
#  - a load, a reset, a new game and REWIND off clear the history;
#  - the cost: microseconds a state, bytes a frame, memory.
# NO SLOWDOWN on (oc 1), as the app runs. Needs /home/claude/work/shantae.gbc and st/d4.st. About a minute.
# Prints RESULT PASS or RESULT FAIL.
R=/home/claude/shantae-dual
(cd "$R/native" && nice -n 19 make TARGET=host GAMBATTE=$HOME/src/gambatte host 2>&1 | grep -iE "error" )
D="nice -n 19 $R/out/host/drive"
W=/home/claude/work; T=$W/rw; rm -rf "$T"; mkdir -p "$T"; cd "$T" || exit 1
ROM=$W/shantae.gbc
# the opening stage (warp 05), in play: the dev game's base state, as tests/widetest.py starts
START=$'load /home/claude/work/st/d4.st\noc 1\nwarp 05\nrun 450'
FAIL=0
fail() { echo "FAIL: $*"; FAIL=1; }

walks() {   # $1: the view line (WIDE VIEW), $2: the name
  cat > a.txt <<EOF
$1
$START
rw 1 200
walk 300 1 0
ramhash A_end
rwinfo
back 100
walk 200 2 0
rwinfo
back 200
step1
walk 101 1 199
ramhash A_replayed
back 400
rwinfo
EOF
  $D "$ROM" a.txt 2>/dev/null > a.out
  cat > b.txt <<EOF
$1
$START
walk 300 1 0
ramhash A_end_off
EOF
  $D "$ROM" b.txt 2>/dev/null > b.out
  cat a.out; grep ramhash b.out
  grep -E "rebuilt wrong [1-9]|load-save differs elsewhere [1-9]" a.out && fail "$2: a step rebuilt a state wrong, or a load then a save differed past the PPU's line fields"
  grep -q "^load-save differs at" a.out && fail "$2: a load then a save differed past the PPU's line fields"
  grep -q "^rw_step -1" a.out && fail "$2: a step found nothing kept"
  E=$(grep "ramhash A_end " a.out | cut -d' ' -f3); P=$(grep "ramhash A_replayed" a.out | cut -d' ' -f3); O=$(grep "ramhash A_end_off" b.out | cut -d' ' -f3)
  [ -n "$E" ] && [ "$E" = "$P" ] || fail "$2: walk A replayed from a step back ended elsewhere ($E / $P)"
  [ -n "$E" ] && [ "$E" = "$O" ] || fail "$2: REWIND on changed the walk ($E / $O)"
  grep -qE "^back 400: rebuilt wrong 0, load-save differs elsewhere 0 .*, at oldest [1-9]" a.out || fail "$2: back 400 didn't reach the oldest"
  if [ "$1" != "view 160" ]; then
    grep -E "^back " a.out | grep -qvE "wide [0-9]+ lost 0 sides lost 0" && fail "$2: a held rewind drew a picture without WIDE VIEW's sides"
    grep -qE "^back [0-9]+: .* wide [1-9]" a.out || fail "$2: no wide picture was checked"
  fi
}
echo "== WIDE VIEW off, the picture alone"
walks "view 160" "plain"
echo "== WIDE VIEW on, 256 wide (16:9 at 144 lines, the app's default on the Duo's top screen)"
walks "view 256" "wide"

echo "== the battery save stays as it is when going back"
cat > s.txt <<EOF
$START
rw 1 200
walk 120 4 0
srampeek 10
srampoke 10 5a
walk 60 4 120
back 150
srampeek 10
EOF
$D "$ROM" s.txt 2>/dev/null > s.out; cat s.out
[ "$(grep -c 'srampeek 10 ' s.out)" = 2 ] && [ "$(grep 'srampeek 10 ' s.out | tail -1)" = "srampeek 10 5a" ] || fail "going back took the battery save back"
grep -qE "^back 150: rebuilt wrong 0, load-save differs elsewhere 0 \(PPU line fields [0-9]+, battery kept [1-9]" s.out || fail "the battery check's steps went wrong"

echo "== WIDE VIEW while a rewind is held, against playing on from the same moment"
# Each step's picture (a step, then a frame with no buttons) beside the picture play draws from the same state with no
# buttons: the core's state is the same, so the real picture must match; the sides show what a step's reset of WIDE VIEW's
# notes (gbcore.c gb_raw_state_load -> gb_wide_reset) loses against notes kept through play.
mkdir -p shots
cat > g.txt <<EOF
view 256
$START
rw 1 200
walk 300 1 0
back 299 shots
EOF
$D "$ROM" g.txt 2>/dev/null > g.out; cat g.out
for j in 10 35 60 85 110 135 160 185 210 235 260 285; do
  printf 'view 256\n%s\nwalk %d 1 0\nrun 1\nshot shots/o_%d.ppm\n' "$START" $j $j > o.txt
  $D "$ROM" o.txt >/dev/null 2>&1
done
python3 - <<'PY' || fail "a held rewind's picture differs from play's"
import sys
def ppm(p):
    d = open(p, 'rb').read(); h = d.split(b'\n', 1); w, hh = map(int, h[0].split()[1:3]); return w, hh, h[1]
bad = 0; sides_px = 0; total_side = 0
for j in (10, 35, 60, 85, 110, 135, 160, 185, 210, 235, 260, 285):
    wb, hb, b = ppm('shots/b_%d.ppm' % j); wo, ho, o = ppm('shots/o_%d.ppm' % j)
    if (wb, hb) != (wo, ho): print('state %d: rewind %dx%d, play %dx%d' % (j, wb, hb, wo, ho)); bad = 1; continue
    l = (wb - 160) // 2; mid = side = 0
    for y in range(hb):
        for x in range(wb):
            i = (y * wb + x) * 3
            if b[i:i+3] != o[i:i+3]:
                if l <= x < l + 160: mid += 1
                else: side += 1
    sides_px += side; total_side += (wb - 160) * hb
    print('state %d: %dx%d, real picture %d px differ, sides %d of %d px differ' % (j, wb, hb, mid, side, (wb - 160) * hb))
    if mid or side: bad = 1
print('sides: %d of %d px differ in all' % (sides_px, total_side))
sys.exit(bad)
PY

echo "== the cartridge: MBC5 (gbcore.c canon() zeroes the fields only other mappers save)"
printf '%s\npeek 147\n' "$START" | $D "$ROM" - 2>/dev/null | grep "^0147: 1B" || fail "the cartridge type isn't \$1B (MBC5 + RAM + battery)"

echo "== what clears the history"
cat > e.txt <<EOF
$START
rw 1 200
walk 30 3 0
rwinfo
load /home/claude/work/st/d4.st
rwinfo
walk 30 3 0
reset
rwinfo
walk 30 3 0
reload
rwinfo
walk 30 3 0
rw 0 200
rwinfo
EOF
$D "$ROM" e.txt 2>/dev/null > e.out; cat e.out
[ "$(grep -c '^rwinfo states 0 ' e.out)" = 4 ] && grep -q '^rwinfo states 30 ' e.out || fail "a load, a reset, a new game or REWIND off left a history"

echo "== cost: 3600 frames of play"
cat > c.txt <<EOF
view 256
$START
rw 1 16
walk 3600 5 0
rwinfo
EOF
/usr/bin/time -f "on: %e s %M KB" $D "$ROM" c.txt 2>&1 >c.out | grep -E " s "; grep rwinfo c.out
cat > d.txt <<EOF
view 256
$START
walk 3600 5 0
EOF
/usr/bin/time -f "off: %e s %M KB" $D "$ROM" d.txt 2>&1 >/dev/null | grep -E " s "
echo "RESULT $([ $FAIL = 0 ] && echo PASS || echo FAIL)"
exit $FAIL
