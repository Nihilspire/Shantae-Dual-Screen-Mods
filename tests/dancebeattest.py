"""dancebeattest.py - 0.54: auto dance after the player's own Select (DanceBeat.java, as the 3DS app's linkscr.c since 0.14-alpha).
Select in play starts the game's dance beat; a second Select does nothing, so the page's dance, which starts with its own Select,
missed the beat when the player had pressed Select first (as when the list pops up on Select). On the desktop driver, from
dancetest.py's state in Sky's area (every dance learned), with DanceBeat itself on a desktop JVM (tests/DanceBeatTest.java):
  1. The player's Select held 6 frames, then the page's dance queued 8 to 600 frames later, with her cel bank read off the driver
     at that frame as the app reads it: every transform must take (cel bank, node 0 +$2E), Healing must heal, Warp 1 must warp.
     The page's string as it was (0.33-0.53) is played too, to show the fault.
  2. Shantae doesn't move while the beat runs (map, x, y the same at every check), which DanceBeat's check relies on.
  3. Without the player's Select, or after she moved, DanceBeat leaves the page's string as it is.
  4. As the Monkey, a Select turns her back: that's no beat, so a dance tapped afterwards keeps its own Select, and once she's
     herself again (110 frames or so) it must take; before that it's pressed during the change back, as in 0.53.
  5. As the Monkey, a Select back, then her own Select once she's herself: the dance joins the second one's beat and must take.
  python3 tests/dancebeattest.py"""
import os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR

W = '/home/claude/work/dancetest'; ST = W + '/a14.st'
if not os.path.exists(ST): subprocess.run([sys.executable, ROOT + '/tests/dancetest.py'], check=True, capture_output=True)
KEYS = {1: 'B', 4: 'E', 16: 'U', 32: 'D', 64: 'L', 128: 'R', 256: 'A'}
BITS = {'U': 16, 'D': 32, 'L': 64, 'R': 128, 'A': 256, 'B': 1}
DANCES = [('MONKEY', 'DR', '60'), ('ELEPHANT', 'DL', '6F'), ('SPIDER', 'DA', '77'), ('HARPY', 'DB', '70'), ('HEALING', 'DUA', None), ('WARP 1', 'DULR', None)]
def page_seq(keys):                                  # link.js danceFor, unchanged since 0.33
    seq = ['4:2']
    for k, c in enumerate(keys): seq += ['0:' + ('61' if k else '18'), '%d:3' % BITS[c]]
    return ','.join(seq)

JD = tempfile.mkdtemp()
subprocess.run(['javac', '-d', JD, ROOT + '/app/src/com/jack/shantaedual/DanceBeat.java', ROOT + '/tests/DanceBeatTest.java'], check=True)
def joined(lines):
    r = subprocess.run(['java', '-cp', JD, 'com.jack.shantaedual.DanceBeatTest'], input='\n'.join(lines) + '\n', capture_output=True, text=True, check=True)
    return r.stdout.split()

def steps_script(seq):
    s = ''
    for part in seq.split(','):
        bits, n = map(int, part.split(':'))
        s += 'run %d %s\n' % (n, ''.join(KEYS[k] for k in KEYS if bits & k))
    return s
def drive(script):
    out = subprocess.run([SR.DRIVE, SR.ROMF, '-'], input=script, capture_output=True, text=True).stdout
    v = {}
    for l in out.split('\n'):
        w = l.replace(':', ' ').split()
        if len(w) >= 2 and w[0] in ('D02E', 'CA80', 'CBFD', 'CB43'): v[w[0]] = ' '.join(w[1:])
    return v
END = 'run 400\npoke FF70 3\npeek D02E 1\npeek CA80 1\npeek CBFD 1\npeek CB43 4\n'
def cel_at(pre):                                     # her cel bank where the dance would be queued (the app reads w3:D02E)
    return drive('load %s\n' % ST + pre + 'poke FF70 3\npeek D02E 1\n')['D02E']
def lead(press, frames, extra=''):
    s = 'load %s\n' % ST + extra
    if press: s += 'run %d E\n' % press
    if frames > press: s += 'run %d\n' % (frames - press)
    return s

fails = []
base = drive('load %s\nrun 1\n' % ST + 'poke FF70 3\npeek D02E 1\npeek CA80 1\npeek CBFD 1\npeek CB43 4\n')
print('standing: cel %s hearts %s map %s x,y %s' % (base['D02E'], base['CA80'], base['CBFD'], base['CB43']))
HURT = 'poke CA80 8\n'                               # Healing: two hearts down first
def took(name, want, v):
    if want: return v['D02E'] == want
    if name == 'HEALING': return int(v['CA80'], 16) > 8
    # a warp: somewhere else, far ($CBFD stays the same across the towns; an off-beat L or R only walks her a few pixels)
    xy = lambda s: (int(s.split()[0], 16) | int(s.split()[1], 16) << 8, int(s.split()[2], 16) | int(s.split()[3], 16) << 8)
    (x0, y0), (x1, y1) = xy(base['CB43']), xy(v['CB43'])
    return v['CBFD'] != base['CBFD'] or abs(x1 - x0) > 64 or abs(y1 - y0) > 64

# 1. after the player's Select
WAITS = [8, 14, 19, 26, 33, 47, 64, 71, 90, 121, 150, 222, 300, 433, 600]
press0 = cel_at('')                                  # her cel bank as her Select goes in
cels = {n: cel_at(lead(6, n)) for n in WAITS}
print('1. her cel bank n frames after her Select: %s' % ' '.join('%d:%s' % (n, cels[n]) for n in WAITS))
lines = ['%d %s %s S0:6:%s' % (n, page_seq(k), cels[n], press0) for _, k, _ in DANCES for n in WAITS]
new = joined(lines)
print('   the dance queued then (new: DanceBeat; old: the page\'s string as it was)')
i = 0
for name, keys, want in DANCES:
    row_new, row_old = [], []
    for n in WAITS:
        seq = new[i]; i += 1
        if seq.startswith('4:'): fails.append('%s at %d: Select not dropped (%s)' % (name, n, seq))
        extra = HURT if name == 'HEALING' else ''
        ok_new = took(name, want, drive(lead(6, n, extra) + steps_script(seq) + END))
        ok_old = took(name, want, drive(lead(6, n, extra) + steps_script(page_seq(keys)) + END))
        row_new.append('+' if ok_new else '-'); row_old.append('+' if ok_old else '-')
        if not ok_new: fails.append('%s at %d frames: didn\'t take (%s)' % (name, n, seq))
    print('  %-9s new %s   old %s' % (name, ''.join(row_new), ''.join(row_old)))
print('  (+ took, - didn\'t; waits %s)' % ' '.join(map(str, WAITS)))

# 2. she stays put while the beat runs
s = 'load %s\nrun 6 E\n' % ST
for k in range(8): s += 'run 75\npeek CBFD 1\npeek CB43 4\npeek C39D 1\n'
out = subprocess.run([SR.DRIVE, SR.ROMF, '-'], input=s, capture_output=True, text=True).stdout.split('\n')
seen = set(l.replace(':', ' ').split(None, 1)[1] for l in out if l.startswith(('CBFD', 'CB43')))
states = set(l.split()[-1] for l in out if l.startswith('C39D'))
print('2. while the beat runs (8 checks over 600 frames): %d distinct map/x/y readings, game state %s' % (len(seen), sorted(states)))
if len(seen) != 2 or states != {'02'}: fails.append('she moved or left play during the beat: %s %s' % (seen, states))

# 3. no Select, or she moved: the string as the page sent it
same = joined(['50 %s 42' % page_seq('DR'), '200 %s 42 S0:6:46 M100' % page_seq('DR'), '50 %s 45 S0:6:46' % page_seq('DR'), '50 %s 42 S0:6:46' % page_seq('DR')])
print('3. unchanged with no Select: %s; after she moved: %s; not in her dance pose (cel 45): %s; (beat and pose: %s)' % (
    same[0] == page_seq('DR'), same[1] == page_seq('DR'), same[2] == page_seq('DR'), same[3]))
if same[0] != page_seq('DR') or same[1] != page_seq('DR') or same[2] != page_seq('DR'): fails.append('the string changed without a running beat: %s' % same[:3])

# 4. the Monkey, Select to turn back, then a dance tapped
monkey = steps_script(page_seq('DR')) + 'run 240\n'
row = []
for n in (12, 40, 80, 110, 130, 200, 300):
    pre = 'load %s\n' % ST + monkey + 'run 6 E\n' + ('run %d\n' % (n - 6))
    cel = drive(pre + 'poke FF70 3\npeek D02E 1\n')['D02E']
    seq = joined(['%d %s %s S0:6:60' % (n, page_seq('DL'), cel)])[0]
    v = drive(pre + steps_script(seq) + END)
    ok = v['D02E'] == '6F'; kept = seq == page_seq('DL')
    row.append('%d:%s%s%s' % (n, cel, '+' if ok else '-', '' if kept else ' JOINED'))
    if not kept: fails.append('after turning back (%d frames, cel %s) the dance was joined: %s' % (n, cel, seq))
    if n >= 130 and not ok: fails.append('Elephant %d frames after turning back from the Monkey: didn\'t take' % n)
print('4. Monkey, her Select (back), Elephant tapped n frames later (n:cel then, + took): %s' % '  '.join(row))

# 5. the Monkey, a Select back, then her own Select once she's herself (frame 150): the dance joins that one
row = []
pre0 = 'load %s\n' % ST + monkey + 'run 6 E\nrun 144\n'
press2 = drive(pre0 + 'poke FF70 3\npeek D02E 1\n')['D02E']
for n in (158, 170, 190, 214, 240, 300, 400):
    pre = pre0 + 'run 6 E\n' + ('run %d\n' % (n - 156))
    cel = drive(pre + 'poke FF70 3\npeek D02E 1\n')['D02E']
    seq = joined(['%d %s %s S0:6:60 S150:6:%s' % (n, page_seq('DL'), cel, press2)])[0]
    v = drive(pre + steps_script(seq) + END)
    ok = v['D02E'] == '6F'
    row.append('%d:%s%s%s' % (n, cel, '+' if ok else '-', ' own Select' if seq.startswith('4:') else ''))
    if not ok: fails.append('Elephant %d frames after the Select back (%s): didn\'t take' % (n, seq))
print('5. Monkey, Select back, her Select at 150 (cel %s), Elephant tapped at n (n:cel then, + took): %s' % (press2, '  '.join(row)))

for f in fails: print('FAIL', f)
print('RESULT', 'PASS' if not fails else 'FAIL %d' % len(fails))
