"""flashtest.py - WIDE VIEW must not drop to the real 160-wide picture for a moment, or leave it for one, as areas change (0.52).
The app puts its side borders beside a 160-wide picture, so a few such frames in the black of an area change were a flash of borders (0.43-0.51:
the new room's tile map and pointers aren't in step for 2 to 7 frames, native/wide.c cannot_be_wide). Plays changes of every kind on the desktop
driver, one frame at a time, and looks at the picture's width alone: it may change, but not back within SHORT frames. A room of one screen, a menu
and the title must still end on the real picture, and a level on a wide one."""
import os, re, subprocess, sys
DRIVE = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/shantae-dual/out/host/drive'; ROMF = '/home/claude/work/shantae.gbc'; ST = '/home/claude/work/st'
SHORT = 90; WIDE, REAL = 256, 160
def step(n, keys=''): return ('run 1 %s\nwideinfo\n' % keys) * n
def warp(w, then): return 'view 256\nload %s/d4.st\noc 1\nwarp %s\nrun 450\n' % (ST, w) + then
def state(name, then): return 'view 256\nload %s/%s.st\noc 1\nrun 6\n' % (ST, name) + then
def tap(k, after): return step(4, k) + step(after)
def dance(keys):
    s, t = step(4, 'E'), 4
    for i, k in enumerate(keys): s += step(18 + 64 * i - t) + step(3, k); t = 18 + 64 * i + 3
    return s
L, R = step(330, 'L') + step(60), step(330, 'R') + step(60)
T = [  # name, script, the width at the end
    ('Spiderwood Forest to Scarecrow Field', warp('06', L), WIDE), ('Ghost Forest to Zombie Swamp', warp('14', L), WIDE), ('Archer to Ghost Forest', warp('15', L), WIDE),
    ('Mount Pointy to Archer Forest', warp('0E', L), WIDE), ('Mud Bog to Eagle Wasteland', warp('0B', L), WIDE), ('Naga Wasteland to Mens Desert', warp('1E', L), WIDE),
    ('Snail Wasteland to Rain Storm River', warp('1F', L), WIDE), ('Eagle Wasteland to Mount Pointy', warp('20', L), WIDE), ('Zombie Swamp to Snail Wasteland', warp('36', L), WIDE),
    ('Scarecrow Field to a gate', warp('02', L), REAL), ('Waterfall Lake to a gate', warp('09', L), REAL), ('Rain Storm River to a gate', warp('0D', L), REAL),
    ('a gate to Scarecrow Field', warp('17', R), WIDE), ('a gate to Rain Storm River', warp('18', R), WIDE), ('a gate to Naga Wasteland', warp('17', L), WIDE),
    ('out of Golem Mine', warp('07', L), WIDE), ('out of Cackle Mound', warp('0A', L), WIDE), ('out of Twinkle Palace', warp('3A', L), WIDE), ('out of Dribble Fountain', state('df_b', L), REAL),
    ('out of a cave', state('sw50', step(10, 'U') + step(330)), WIDE), ('out of another', state('sw54', step(10, 'U') + step(330)), WIDE), ('into a cave', state('sw15', step(10, 'D') + step(330)), WIDE),
    ('street to building', state('sw28_s1', step(10, 'U') + step(330)), WIDE), ('street to street', state('sw27_s1', step(10, 'U') + step(330)), None), ('building to street', state('sw28_u1', L), WIDE),
    ('street to gate', state('sw28', step(10, 'U') + step(330)), REAL),
    ('inventory, dance menu and back', warp('02', step(20) + tap('T', 150) + tap('B', 120) + tap('B', 120) + tap('T', 200)), None),
    ('Harpy and back', warp('0E', dance('DB') + step(400) + step(4, 'E') + step(300)), WIDE), ('warp dance', warp('14', dance('DULR') + step(700)), None),
    ('dusk', warp('1A', 'poke C3E9 80\npoke C3EA 7F\n' + step(420)), WIDE), ('dawn', warp('0E', 'poke C3E9 80\npoke C3EA FF\n' + step(420)), WIDE),
    ('a fall', warp('02', 'poke CA80 00\n' + step(900)), None), ('title', 'view 256\n' + step(1500), REAL), ('reset in play', warp('02', step(60) + 'reset\n' + step(1400)), REAL),
    ('talk to Risky', warp('3D', ''.join(step(4, 'B') + step(10) for _ in range(120)) + step(300)), WIDE),
] + [('room warp to ' + w, warp('02', 'warp %s\n' % w + step(700)), e) for w, e in (('06', WIDE), ('0E', WIDE), ('07', WIDE), ('24', WIDE), ('30', WIDE), ('1D', REAL), ('3A', WIDE), ('39', WIDE), ('33', REAL))]
fails = []; flashes = 0; frames = 0
for name, s, want in T:
    w = [int(x) for x in re.findall(r'^wide (\d+) ', subprocess.run([DRIVE, ROMF, '-'], input=s, capture_output=True, text=True).stdout, re.M)]; frames += len(w)
    if not w: fails.append('%s: nothing played' % name); continue
    runs = []
    for k in w:
        if runs and runs[-1][0] == k: runs[-1][1] += 1
        else: runs.append([k, 1])
    short = [r for r in runs[1:-1] if r[1] < SHORT]; flashes += len(short)
    if short: fails.append('%s: %s' % (name, ', '.join('%d wide for %d frames' % tuple(r) for r in short)))
    if want and w[-1] != want: fails.append('%s: ends %d wide, not %d' % (name, w[-1], want))
print('%d changes, %d frames, widths that came and went: %d' % (len(T), frames, flashes))
for f in fails: print('  ', f)
print('RESULT', 'PASS' if not fails else 'FAIL')
