#!/usr/bin/env python3
"""states3ds.py LINKHOST - the 3DS menu's SAVE STATES page (0.26) against the Dual Playbook's 12-save-states.md "Test it":

  fit       every string on the page inside the screen, with four used slots, WIDE VIEW's picture and the longest line
  reach     the D-pad reaches all eight SAVE and LOAD buttons
  empty     an empty slot shows EMPTY in its dim frame and on its date line (0.27)
  arming    SAVE on an empty slot saves at once; SAVE on a used slot and LOAD arm (SURE?) and a second press acts; LOAD on
            an empty slot does nothing; one armed button at a time; BACK and 3 s disarm; a press after 3 s arms again;
            A on the D-pad's button as a tap; the line under the cards; SAVED TO SLOT n; LOADED SLOT n on the Link screen
  pictures  the picture is the game's frame as the menu opened (3 x 3 averaged, pixel for pixel), 53 x 48, or 89 x 48 with
            WIDE VIEW; a state without one shows Shantae (never a blank box); 0.11-0.25's SDT1 pictures still show
  dates     TODAY, YESTERDAY, this year's and another year's dates; 0.25's slots dated by the state file's time
  hotkeys   L+X / L+Y use shantae.stq and leave slots 1-4 alone; NO QUICK SAVE YET before one is made
  upgrade   0.25's three slots show, slot 4 EMPTY

linkhost runs the menu as main.c does over slots.c's files (SLOTS=), TEXT=1 prints the strings drawn. Uses d4.st and the
ROM from /home/claude/work. Prints a line per check and RESULT PASS or FAIL. No pictures kept."""
import hashlib, os, re, shutil, struct, subprocess, sys, time

LH = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/ctr/w26/linkhost'
W = '/home/claude/work'
ROM, ST = W + '/shantae.gbc', W + '/st/d4.st'
T = W + '/ctr/states26/test'
NOW = 1764500000                     # 2025-11-30 10:53:20 (UTC: TZ=UTC, so local time is the same, as on a 3DS)
GREEN, RED, WHITE, GREY = 8, 9, 4, 5
fails = []

def check(name, ok, info=''):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else '   ' + info))
    if not ok: fails.append(name)

def fresh():
    shutil.rmtree(T, ignore_errors=True); os.makedirs(T)

def run(script, frames=30, env=None, state=ST):
    e = dict(os.environ, TZ='UTC', SLOTS=T + '/shantae', NOW=str(NOW), TEXT='1')
    if env: e.update(env)
    out = subprocess.run([LH, ROM, state, T + '/out.ppm', str(frames), script], env=e, capture_output=True, text=True).stdout
    return out

def blocks(out):
    """the drawings in order: (kind, [(x, y, colour, text)])"""
    res = []
    for line in out.splitlines():
        if line.startswith('DRAW'): res.append(('menu' if 'MENU' in line else 'page', []))
        m = re.match(r'T (-?\d+) (-?\d+) (\d+) (\d+) \|(.*)\|$', line)
        if m and res: res[-1][1].append((int(m[1]), int(m[2]), int(m[3]), m[5]))
    return res

def last(out, kind='menu'):
    b = [s for k, s in blocks(out) if k == kind and s]
    return b[-1] if b else []

def texts(strs): return [s[3] for s in strs]

def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else None

def th(i):
    """shantae.thN: (kind, time, w, h, place, pixels)"""
    b = open(T + '/shantae.th%d' % i, 'rb').read()
    if b[:4] == b'SDT2':
        t, w, h = struct.unpack('<qHH', b[4:16]); place = b[16:40].split(b'\0')[0].decode()
        return 'SDT2', t, w, h, place, struct.unpack('<%dH' % (w * h), b[40:40 + w * h * 2])
    return b[:4].decode(), 0, 0, 0, '', ()

def write_th2(i, when, place, w=53, pix=None):
    pix = pix or [0x7BEF] * (w * 48)
    open(T + '/shantae.th%d' % i, 'wb').write(b'SDT2' + struct.pack('<qHH', when, w, 48) + place.encode().ljust(24, b'\0') +
                                          struct.pack('<%dH' % len(pix), *pix))

# the page's buttons (linkscr.c CARD_X / CARD_Y / CB_*): taps in the middle of slot i's SAVE (k 0) or LOAD (k 1)
def btn(i, k): return 4 + (i & 1) * 158 + (80 if k else 6) + 34, 24 + (i >> 1) * 93 + 74 + 6
def tap(i, k): x, y = btn(i, k); return 'm:%d,%d' % (x, y)
OPEN = 'g:1;m:160,85'                # the gear, then PAUSED's SAVE STATES
BACK = 'm:30,220'

def sure_at(strs):
    """which buttons show SURE?: [(slot, k)]"""
    r = []
    for x, y, c, s in strs:
        if s == 'SURE?':
            for i in range(4):
                for k in range(2):
                    bx, by = btn(i, k)
                    if abs(x + 20 - bx) <= 2 and abs(y + 4 - by) <= 3: r.append((i, k))
    return r

def hint(strs): return [s for x, y, c, s in strs if x == 76]

# ------------------------------------------------------------------ empty slots
fresh()
s = last(run(OPEN))
want = sorted((24 + (i >> 1) * 93 + d, 4 + (i & 1) * 158) for i in range(4) for d in (26, 56))
got = sorted((y, 4 + (x - 4) // 158 * 158) for x, y, c, t in s if t == 'EMPTY')   # (line, the card it's in)
check('an empty slot: EMPTY in the dim frame and on the date line (0.27), all four', got == want, str(got))

# ------------------------------------------------------------------ arming
fresh()
o = run(OPEN + ';' + tap(0, 0))
check('SAVE on an empty slot saves at once', 'save slot 1: ok' in o and os.path.exists(T + '/shantae.st1'), o[-400:])
s = last(o)
check('  ... SAVED TO SLOT 1 under the cards, green', ('SAVED TO SLOT 1' in hint(s)) and any(c == GREEN for x, y, c, t in s if t == 'SAVED TO SLOT 1'), str(hint(s)))
check('  ... the card shows TODAY 10:53', 'TODAY 10:53' in texts(s), str(texts(s)))
st1 = md5(T + '/shantae.st1')
o = run(OPEN + ';' + tap(0, 0), frames=90)        # the game 60 frames on: a save over it differs
s = last(o)
check('SAVE on a used slot arms: SURE? on it, nothing saved', sure_at(s) == [(0, 0)] and 'save slot' not in o and md5(T + '/shantae.st1') == st1, str(sure_at(s)))
check('  ... the line: TAP AGAIN TO SAVE OVER SLOT 1.', hint(s) == ['TAP AGAIN TO SAVE OVER SLOT 1.'], str(hint(s)))
o = run(OPEN + ';' + tap(0, 0) + ';' + tap(0, 0), frames=90)
check('  ... a second press saves over it', 'save slot 1: ok' in o and md5(T + '/shantae.st1') != st1, o[-300:])
o = run(OPEN + ';' + tap(1, 1))
s = last(o)
check('LOAD on an empty slot: nothing (dim, no SURE?)', sure_at(s) == [] and 'load slot' not in o and not os.path.exists(T + '/shantae.st2'), str(sure_at(s)))
o = run(OPEN + ';' + tap(0, 1))
s = last(o)
check('LOAD on a used slot arms: SURE?', sure_at(s) == [(0, 1)] and 'load slot' not in o, str(sure_at(s)))
check('  ... the line: TAP AGAIN TO LOAD SLOT 1. / PLAY SINCE THEN IS LOST.', hint(s) == ['TAP AGAIN TO LOAD SLOT 1.', 'PLAY SINCE THEN IS LOST.'], str(hint(s)))
o = run(OPEN + ';' + tap(0, 1) + ';' + tap(0, 1) + ';r:1', frames=90)
pg = last(o, 'page')
check('  ... a second press loads, the menu closes', 'load slot 1: ok' in o and blocks(o)[-1][0] == 'page', o[-300:])
check('  ... LOADED SLOT 1 in the Link screen\'s title bar, green', any(s == 'LOADED SLOT 1' and c == GREEN and y == 6 for x, y, c, s in pg), str(texts(pg)[:3]))
o = run(OPEN + ';' + tap(1, 0) + ';' + tap(0, 0) + ';' + tap(1, 1))
s = last(o)
check('one armed button at a time: slot 2 LOAD after slot 1 SAVE', sure_at(s) == [(1, 1)], str(sure_at(s)))
o = run(OPEN + ';' + tap(0, 0) + ';' + tap(3, 1))
s = last(o)
check('  ... a dim LOAD tapped disarms too', sure_at(s) == [], str(sure_at(s)))
o = run(OPEN + ';' + tap(0, 0) + ';b:1;m:160,85')
s = last(o)
check('B disarms (and goes back to PAUSED)', sure_at(s) == [] and 'back -> 1' in o, str(sure_at(s)))
o = run(OPEN + ';' + tap(0, 0) + ';' + BACK + ';m:160,85')
s = last(o)
check('BACK disarms', sure_at(s) == [] and 'SAVE STATES' in texts(s), str(texts(s)[:3]))
o = run(OPEN + ';' + tap(0, 0) + ';C:2999')
check('still armed after 2.999 s', sure_at(last(o)) == [(0, 0)] and 'clock +2999 -> -1' in o, o[-200:])
o = run(OPEN + ';' + tap(0, 0) + ';C:2999;C:1')
check('disarmed at 3 s (the page redrawn)', sure_at(last(o)) == [] and 'clock +1 -> 3' in o, o[-200:])
st1 = md5(T + '/shantae.st1')
o = run(OPEN + ';' + tap(0, 0) + ';C:3000;' + tap(0, 0), frames=90)
check('  ... a press after 3 s arms again, saves nothing', sure_at(last(o)) == [(0, 0)] and 'save slot' not in o and md5(T + '/shantae.st1') == st1, o[-200:])

# ------------------------------------------------------------------ the D-pad
o = run(OPEN + ';K:3;K:3;K:3;K:1;K:2;K:2;K:2;K:0;K:2;K:0')
foc = [int(m) for m in re.findall(r'menu key \d -> -?\d+ focus (\d)', o)]
check('the D-pad reaches all eight buttons (and stops at the edges)', foc == [1, 2, 3, 7, 6, 5, 4, 0, 0, 0] and sorted(set(foc)) == list(range(8)), str(foc))
o = run(OPEN + ';K:3;K:4')
check('A on slot 1 LOAD arms it, as a tap', sure_at(last(o)) == [(0, 1)], str(sure_at(last(o))))
fresh()
o = run(OPEN + ';K:3;K:3;K:4')
check('A on an empty slot 2 SAVE saves it', 'save slot 2: ok' in o and os.path.exists(T + '/shantae.st2'), o[-300:])
o = run('g:1;K:1;K:4;K:4')
check('PAUSED: down, A opens SAVE STATES; A there saves slot 1', 'save slot 1: ok' in o, o[-300:])
o = run('g:1;K:4')
check('PAUSED: A on RESUME resumes', blocks(o)[-1][0] == 'page', o[-200:])

# ------------------------------------------------------------------ pictures
def frame_avg():
    b = open(T + '/frame.ppm', 'rb').read()
    m = re.match(rb'P6 (\d+) (\d+) 255\n', b); w, h = int(m[1]), int(m[2]); px = b[m.end():]
    out = []
    for y in range(48):
        for x in range(w // 3):
            r = g = bl = 0
            for j in range(3):
                for k in range(3):
                    i = ((y * 3 + j) * w + x * 3 + k) * 3; r += px[i]; g += px[i + 1]; bl += px[i + 2]
            out.append((r // 9) << 11 | (g // 9) << 5 | (bl // 9))
    return w, h, out
fresh()
o = run(OPEN + ';' + tap(2, 0), env={'FRAME': T + '/frame.ppm'})
k, t, w, h, place, pix = th(3)
fw, fh, avg = frame_avg()
check('picture: SDT2, 53 x 48, the time and place', (k, w, h, t, place) == ('SDT2', 53, 48, NOW, "SHANTAE'S LIGHTHOUSE"), str((k, w, h, t, place)))
check('  ... the game\'s frame (160 x 144) as the menu opened, 3 x 3 averaged, every pixel', (fw, fh) == (160, 144) and list(pix) == avg, '%dx%d' % (fw, fh))
fresh()
o = run('r:120;' + OPEN + ';' + tap(0, 0), env={'FRAME': T + '/frame.ppm', 'VIEW': '268'}, state=W + '/st/night_walk.st')   # outdoors: wide
k, t, w, h, place, pix = th(1)
fw, fh, avg = frame_avg()
check('WIDE VIEW: the whole wide frame (268 x 144) at 89 x 48, every pixel', (fw, fh, w, h) == (268, 144, 89, 48) and list(pix) == avg, '%dx%d -> %dx%d' % (fw, fh, w, h))
s = last(o)
check('  ... an empty slot\'s frame takes the wide shape too', 'picture 89 wide' in o, o[:200])
fresh()
shutil.copy(ST, T + '/shantae.st2')                  # a state with no picture file (0.1-0.10's slot 1)
run(OPEN, env={'MENU': T + '/menu.ppm'})
b = open(T + '/menu.ppm', 'rb').read(); m = re.match(rb'P6 (\d+) (\d+) 255\n', b); px = b[m.end():]
x0, y0 = 4 + 158 + (154 - 53) // 2, 24 + 6           # slot 2's picture box
cols = {px[((y0 + y) * 320 + x0 + x) * 3:((y0 + y) * 320 + x0 + x) * 3 + 3] for y in range(48) for x in range(53)}
check('a state without a picture: Shantae, dimmed (not a blank box)', len(cols) > 8, '%d colours' % len(cols))

# ------------------------------------------------------------------ dates, places, 0.25's files
fresh()
for i in range(1, 5): shutil.copy(ST, T + '/shantae.st%d' % i)
write_th2(1, NOW - 300, 'DRIBBLE FOUNTAIN ENT.')
write_th2(2, NOW - 86400 - 7200, 'ZOMBIE CARAVAN GATES', w=89)
write_th2(3, NOW - 40 * 86400, 'ABCDEFGHIJ KLMNOPQRSTU')
write_th2(4, NOW - 400 * 86400, 'SCUTTLE TOWN')
def ds(t): g = time.gmtime(t); return g
y = time.gmtime(NOW - 86400 - 7200); m3 = time.gmtime(NOW - 40 * 86400); o4 = time.gmtime(NOW - 400 * 86400)
MON = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
want = ['TODAY 10:48', 'YESTERDAY %d:%02d' % (y.tm_hour, y.tm_min), '%s %d %d:%02d' % (MON[m3.tm_mon - 1], m3.tm_mday, m3.tm_hour, m3.tm_min),
        '%s %d %d' % (MON[o4.tm_mon - 1], o4.tm_mday, o4.tm_year)]
o = run(OPEN)
s = texts(last(o))
check('dates: ' + ', '.join(want), all(x in s for x in want), str(s))
check('places: DRIBBLE FOUNTAIN, CARAVAN GATES, ABCDEFGHIJ KLMNOP., SCUTTLE TOWN',
      all(x in s for x in ['DRIBBLE FOUNTAIN', 'CARAVAN GATES', 'ABCDEFGHIJ KLMNOP.', 'SCUTTLE TOWN']), str(s))
o = run(OPEN + ';' + tap(1, 1))                      # the longest line, the wide picture, four used slots
s = last(o)
bad = [(x, y, t) for x, y, c, t in s if x < 0 or y < 0 or x + 8 * len(t) > 320 or y + 8 > 240]
check('fit: every string inside 320 x 240', not bad and len(s) > 20, str(bad))
fresh()                                              # 0.25's files: SDT1 pictures in slots 1-3, no slot 4
for i in range(1, 4):
    shutil.copy(ST, T + '/shantae.st%d' % i)
    open(T + '/shantae.th%d' % i, 'wb').write(b'SDT1' + b'MUD BOG'.ljust(24, b'\0') + struct.pack('<5760H', *([0x07E0 + i] * 5760)))
os.utime(T + '/shantae.st1', (NOW - 86400 + 60, NOW - 86400 + 60))
o = run(OPEN, env={'MENU': T + '/menu.ppm'})
s = texts(last(o))
yy = time.gmtime(NOW - 86400 + 60)
check('0.25\'s three slots and an EMPTY slot 4', s.count('MUD BOG') == 3 and s.count('EMPTY') == 2, str(s))
check('  ... dated by the state file: YESTERDAY %d:%02d' % (yy.tm_hour, yy.tm_min), 'YESTERDAY %d:%02d' % (yy.tm_hour, yy.tm_min) in s, str(s))
b = open(T + '/menu.ppm', 'rb').read(); m = re.match(rb'P6 (\d+) (\d+) 255\n', b); px = b[m.end():]
x0, y0 = 4 + (154 - 53) // 2, 24 + 6
c = px[((y0 + 10) * 320 + x0 + 10) * 3:((y0 + 10) * 320 + x0 + 10) * 3 + 3]
check('  ... their 80 x 72 pictures shown at 53 x 48', c == bytes([0, 252, 8]), str(tuple(c)))

# ------------------------------------------------------------------ hotkeys
fresh()
o = run(OPEN + ';' + tap(0, 0) + ';' + tap(1, 0) + ';' + tap(2, 0) + ';' + tap(3, 0) + ';b:1;b:1')
before = [md5(T + '/shantae.%s%d' % (e, i)) for e in ('st', 'th') for i in range(1, 5)]
o = run('q:l;r:1')
check('L+Y before any quick save: NO QUICK SAVE YET, slots untouched', 'quick load: -1' in o and any(s == 'NO QUICK SAVE YET' for x, y, c, s in last(o, 'page')), o[-300:])
o = run('q:s;r:1')
check('L+X writes shantae.stq', 'quick save: 1' in o and os.path.exists(T + '/shantae.stq') and any(s == 'QUICK SAVED' for x, y, c, s in last(o, 'page')), o[-300:])
o = run('q:s;r:60;q:l;r:1')
check('L+Y loads it', 'quick load: 1' in o and any(s == 'QUICK LOADED' for x, y, c, s in last(o, 'page')), o[-300:])
after = [md5(T + '/shantae.%s%d' % (e, i)) for e in ('st', 'th') for i in range(1, 5)]
check('the quick save and load leave slots 1-4 alone', before == after and None not in before, str(before != after))

print('RESULT', 'PASS' if not fails else 'FAIL (%d): %s' % (len(fails), ', '.join(fails)))
