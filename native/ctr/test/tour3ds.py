#!/usr/bin/env python3
"""tour3ds.py [LINKHOST]: the 3DS Link screen's app tour (0.28-alpha; Android Dual 0.62's, the Dual Playbook's 14).
When it starts (3 s of calm play on a new install: not before, not with the game's frame counter stopped, not over a shop or a
boss fight, never in linkhost without TOUR=1), every step (its page, the part it frames, the card on the screen and clear of
the frame, its words whole, in lines that fit, its buttons), NEXT, BACK, SKIP and DONE, a tap anywhere else doing nothing,
the player's page and map card back at the end, hidden by the quiet screen, a boss fight and the dance list and back after,
the seen mark in the settings file (the file still 68 bytes, 0.27's files reading 0, STATS > RESET keeping it), and the
menu's APP TOUR (tap and D-pad) with QUIT moved down a row. The words are read from linkscr.c's TOUR table.
Needs boss3ds.py's states (run it first). Game art: the pictures in /home/claude/work/ctr/tour3ds (the ROM's font, the map)."""
import os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lhkit import *

LH = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/ctr/w28/linkhost'
LH27 = '/home/claude/work/ctr/w27/linkhost'
OUT = '/home/claude/work/ctr/tour3ds'
BOSS = '/home/claude/work/ctr/boss3ds'
SHOP = '/home/claude/work/shop_t'
os.makedirs(OUT, exist_ok=True)
D4 = ST + 'd4.st'
SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'linkscr.c')).read()
PAGES = {'P_SHANTAE': '0', 'P_MAP': '1', 'P_PROGRESS': '2'}
TOUR = [(m.group(1), m.group(2), m.group(3).replace("\\'", "'").replace('%s', 'R'), PAGES[m.group(4)], m.group(5))
        for m in re.finditer(r'\{ "(\w+)", "([^"]+)", "((?:[^"\\]|\\.)*)", (P_\w+), (TB_\w+) \}', SRC)]
check('linkscr.c: nine steps in TOUR (%s)' % ', '.join(t[0] for t in TOUR), [t[0] for t in TOUR] == ['tabs', 'shantae', 'map', 'buttons', 'time', 'progress', 'dances', 'ff', 'gear'], TOUR)
def ints(s): return [int(v) for v in s.split(',')]
def btns(inf): b = [ints(x) for x in inf['btn'].split(';')]; return b
def mid(b): return 't:%d,%d' % (b[0] + b[2] // 2, b[1] + b[3] // 2)

# ---------------------------------------------------------------- when it starts by itself
for frames, steps, env, state, want, what in (
        (150, [], {'TOUR': '1'}, D4, False, '2.5 s of play: not yet'),
        (200, [], {'TOUR': '1'}, D4, True, '3.3 s of play: the first step'),
        (400, [], {}, D4, False, 'linkhost without TOUR=1: never by itself (the older tests)'),
        (0, ['W:400'], {'TOUR': '1'}, D4, False, 'the game\'s frame counter stopped (paused): never'),
        (300, [], {'TOUR': '1'}, SHOP + '/list_water.st', False, 'a shop\'s list up: never'),
        (300, [], {'TOUR': '1'}, BOSS + '/golem.st', False, 'a boss fight: never')):
    o = run(LH, state, frames, steps, OUT, env=env)
    inf = o.info()
    check('auto start: %s' % what, (inf.get('step') == 'tabs') == want and inf.get('seen') == '0', inf)

# ---------------------------------------------------------------- every step, NEXT to the end
steps = ['t:46,230', 'o:1']                                     # on SHANTAE, then the menu's APP TOUR
WALK = 200                                                      # frames: the map read (else its steps' cards go to the middle)
for i, (sid, title, words, page, mark) in enumerate(TOUR):
    o = run(LH, D4, WALK, steps, OUT, keep='%s/step%d.ppm' % (OUT, i))
    inf, ts = o.info(), o.strings()
    probs = []
    if inf.get('step') != sid: probs.append('step %s' % inf.get('step'))
    if inf.get('page') != page: probs.append('page %s, want %s' % (inf.get('page'), page))
    fr, cd = ints(inf.get('frame', '-1,0,0,0')), ints(inf.get('card', '0,0,0,0'))
    if fr[0] < 0: probs.append('no frame (%s not drawn)' % mark)
    if inf.get('at') == 'over': probs.append('the card over the frame')
    if not (cd[0] >= 0 and cd[1] >= 0 and cd[0] + cd[2] <= 320 and cd[1] + cd[3] <= 240): probs.append('card off the screen %s' % cd)
    if fr[0] >= 0 and overlap((cd[0], cd[1], cd[2], cd[3]), (fr[0] - 3, fr[1] - 3, fr[2] + 6, fr[3] + 6)): probs.append('card %s over the frame %s' % (cd, fr))
    if fr[0] >= 0 and o.px(fr[0] - 3, fr[1] - 3) != rgb565(255, 210, 60): probs.append('ring %s' % (o.px(fr[0] - 3, fr[1] - 3),))
    cx, cy, cw, ch = cd
    lines = [t for t in ts if t[1] == cx + 10 and t[2] >= cy + 20 and t[3] == WHITE]
    if ' '.join(t[0] for t in lines) != words: probs.append('words %r' % ' '.join(t[0] for t in lines))
    if any(len(t[0]) > (cw - 20) // 8 for t in lines): probs.append('a line too long')
    if [t[2] for t in lines] != list(range(cy + 20, cy + 20 + 10 * len(lines), 10)): probs.append('rows %s' % [t[2] for t in lines])
    b = btns(inf)
    if lines and lines[-1][2] + 8 > b[0][1]: probs.append('words over the buttons')
    n = '%d/%d' % (i + 1, len(TOUR))
    if (title, cx + 10, cy + 8, GOLD, 1) not in ts: probs.append('title %r' % title)
    if (n, cx + cw - 10 - 8 * len(n), cy + 8, LGREY, 1) not in ts: probs.append('count %r' % n)
    if cx + 10 + 8 * len(title) + 8 > cx + cw - 10 - 8 * len(n): probs.append('title runs into the count')
    left, right = ('SKIP' if i == 0 else 'BACK'), ('DONE' if i == len(TOUR) - 1 else 'NEXT')
    for lab, bb, col in ((left, b[0], INK), (right, b[1], WHITE)):
        if (lab, bb[0] + bb[2] // 2 - 4 * len(lab), bb[1] + 3, col, 1) not in ts: probs.append('button %s' % lab)
        if not (cx <= bb[0] and bb[0] + bb[2] <= cx + cw and bb[1] + bb[3] <= cy + ch): probs.append('button %s off the card' % lab)
    k = ts.index((title, cx + 10, cy + 8, GOLD, 1)) if (title, cx + 10, cy + 8, GOLD, 1) in ts else len(ts)
    own = ts[k:]                                                 # the card's own strings (drawn last, over the dimmed page)
    if len(own) != 4 + len(lines): probs.append('the card\'s strings %s' % [t[0] for t in own])
    if any(not (cx + 7 <= t[1] and t[1] + 8 * len(t[0]) <= cx + cw - 7 and cy < t[2] and t[2] + 8 <= cy + ch) for t in own): probs.append('text past the card\'s edge')
    if overlaps(own): probs.append('overlap %s' % overlaps(own))
    check('step %d %s (%s on page %s, frame %s, card %s %s)' % (i + 1, sid, mark, page, fr, cd, inf.get('at')), not probs, probs)
    if i == 0: first = (o, fr)
    steps = steps + [mid(b[1])]
o = run(LH, D4, WALK, steps, OUT)
check('DONE: the tour over, seen, the player\'s page (SHANTAE) back', o.info().get('step') is None and o.info().get('seen') == '1' and o.info().get('page') == '0', o.info())
o = run(LH, D4, 30, ['t:140,230', 'o:1'], OUT)
check('the map still being read: THE LINK SCREEN\'s card framed all the same', o.info().get('step') == 'tabs' and not o.info().get('frame', '-1').startswith('-1'), o.info())
o0 = run(LH, D4, WALK, ['t:140,230'], OUT)
a, b = o0.px(100, 18), first[0].px(100, 18)
check('the rest dimmed to 40%% (%s -> %s)' % (a, b), all(abs(y - x * 0.4) <= 9 for x, y in zip(a, b)), (a, b))

# ---------------------------------------------------------------- the buttons and other taps
o = run(LH, D4, 30, ['o:1'], OUT); b = btns(o.info())
o = run(LH, D4, 30, ['o:1', mid(b[0])], OUT)
check('SKIP on the first card: the tour over, seen', o.info().get('step') is None and o.info().get('seen') == '1', o.info())
o = run(LH, D4, 30, ['o:1', mid(b[1])], OUT); b2 = btns(o.info())
o = run(LH, D4, 30, ['o:1', mid(b[1]), mid(b2[1])], OUT); b3 = btns(o.info())
o = run(LH, D4, 30, ['o:1', mid(b[1]), mid(b2[1]), mid(b3[0])], OUT)
check('BACK on the third card: the second', o.info().get('step') == 'shantae' and o.info().get('seen') == '0', o.info())
for x, y in ((160, 30), (310, 8), (46, 230), (300, 230), (b[0][0] - 2, b[0][1] + 7)):
    o = run(LH, D4, 30, ['o:1', 't:%d,%d' % (x, y)], OUT)
    check('a tap at %d,%d during the tour: nothing (no tab, gear, FF or menu)' % (x, y), 'tap %d,%d -> -1' % (x, y) in o.log and o.info().get('step') == 'tabs'
          and o.info().get('page') == '1' and o.info().get('ff') == '0' and not any(l.startswith('menu open') for l in o.log), (o.log[-3:], o.info()))

# ---------------------------------------------------------------- the map card back at the end
NIGHT = 'AT NIGHT ENEMIES HAVE'
o = run(LH, D4, 30, ['t:140,230', 't:250,8'], OUT)
had = any(NIGHT in t[0] for t in o.strings())
o = run(LH, D4, 30, ['t:140,230', 't:250,8', 'o:1'], OUT); bb = btns(o.info())
during = any(NIGHT in t[0] for t in o.strings())
o = run(LH, D4, 30, ['t:140,230', 't:250,8', 'o:1', mid(bb[0])], OUT)
after = any(NIGHT in t[0] for t in o.strings())
check('the night card: open, closed during the tour, back after it (%s, %s, %s)' % (had, during, after), had and not during and after and o.info().get('page') == '1', o.info())

# ---------------------------------------------------------------- hidden, then back
PLAY = '/home/claude/work/ctr/quiet3ds/play.st'
st = PLAY if os.path.exists(PLAY) else D4
o = run(LH, st, 0, ['o:1', 'W:1', 'P:CB70,01', 'W:12'], OUT)
check('a scene: the quiet screen, the tour hidden', o.info().get('view') == 'quiet' and o.info().get('step') is None, o.info())
o = run(LH, st, 0, ['o:1', 'W:1', 'P:CB70,01', 'W:12', 'P:CB70,00', 'W:18'], OUT)
check('the scene over: the tour back on its step', o.info().get('view') == 'page' and o.info().get('step') == 'tabs', o.info())
o = run(LH, BOSS + '/golem.st', 0, ['W:12', 'o:1', 'W:6'], OUT)
check('a boss fight: the tour waits (started, not shown)', 'tour 0' in o.log and o.info().get('view') == 'page' and o.info().get('step') is None, (o.log[-3:], o.info()))
o = run(LH, D4, 30, ['o:1'], OUT, sel=1)
check('the dance list (Select in play): the tour waits', 'tour 0' in o.log and o.info().get('step') is None, o.info())
o = run(LH, D4, 30, ['o:1', 't:264,230'], OUT, sel=1)
check('the dance list closed (the note): the tour back', o.info().get('step') == 'tabs', o.info())
o = run(LH, SHOP + '/list_water.st', 0, ['W:12', 'o:1', 'W:6'], OUT)
check('a shop: the card, the tour waits', o.info().get('view') == 'shop' and o.info().get('step') is None, o.info())

# ---------------------------------------------------------------- the seen mark in the settings file
A, B = OUT + '/prefs_a.bin', OUT + '/prefs_b.bin'
for p in (A, B):
    if os.path.exists(p): os.remove(p)
run(LH, D4, 30, [], OUT, env={'PREFS': A})
o = run(LH, D4, 30, ['o:1'], OUT); b = btns(o.info())
run(LH, D4, 30, ['o:1', mid(b[0])], OUT, env={'PREFS': B})
fa, fb = open(A, 'rb').read(), open(B, 'rb').read()
diff = [i for i in range(min(len(fa), len(fb))) if fa[i] != fb[i]]
tb = [i for i in diff if fa[i] == 0 and fb[i] == 1]
others = [i for i in diff if i not in tb]                       # the stats' start time (time(NULL) on a new file) may differ
check('settings file: still 68 bytes, the seen mark one byte (offset %s) 0 -> 1' % tb,
      len(fa) == 68 and len(fb) == 68 and len(tb) == 1 and (not others or max(others) - min(others) < 8), (len(fa), len(fb), diff))
off = tb[0] if tb else 4
shutil.copy(B, OUT + '/prefs_b2.bin')
o = run(LH, D4, 200, [], OUT, env={'TOUR': '1', 'PREFS': OUT + '/prefs_b2.bin'})
check('seen: no tour by itself after 3 s of play', o.info().get('step') is None and o.info().get('seen') == '1', o.info())
O27 = OUT + '/prefs_027.bin'
if os.path.exists(O27): os.remove(O27)
r = subprocess.run([LH27, ROMF, D4, OUT + '/x27.ppm', '30'], env=dict(os.environ, PREFS=O27), capture_output=True, text=True)
f27 = open(O27, 'rb').read() if os.path.exists(O27) else b''
if f27: shutil.copy(O27, OUT + '/prefs_027b.bin')
o = run(LH, D4, 200, [], OUT, env={'TOUR': '1', 'PREFS': OUT + '/prefs_027b.bin'})
check('0.27\'s settings file (%d bytes, byte %d = %d): read as not seen, the tour starts' % (len(f27), off, f27[off] if len(f27) > off else -1),
      len(f27) == 68 and f27[off] == 0 and o.info().get('step') == 'tabs' and o.info().get('seen') == '0', o.info())
bad = bytearray(fb); bad[off] = 7; open(OUT + '/prefs_bad.bin', 'wb').write(bad)
o = run(LH, D4, 200, [], OUT, env={'TOUR': '1', 'PREFS': OUT + '/prefs_bad.bin'})
check('a mark that isn\'t 0 or 1: read as not seen', o.info().get('seen') == '0' and o.info().get('step') == 'tabs', o.info())
shutil.copy(B, OUT + '/prefs_c.bin')
o = run(LH, D4, 30, ['t:230,230', 't:270,29', 't:280,200', 't:280,200'], OUT, env={'PREFS': OUT + '/prefs_c.bin'})
fc = open(OUT + '/prefs_c.bin', 'rb').read()
check('STATS > RESET: the counts cleared, the seen mark kept', fc[off] == 1 and fc != fb and o.info().get('seen') == '1', (fc[off], fc == fb))

# ---------------------------------------------------------------- the menu: APP TOUR before QUIT
o = run(LH, D4, 30, ['g:1'], OUT)
ms = o.menu_strings()
rows = [t for t in ms if t[0] in ('RESUME', 'SAVE STATES', 'SETTINGS', 'APP TOUR', 'QUIT')]
check('PAUSED: RESUME, SAVE STATES, SETTINGS, APP TOUR, QUIT, top to bottom, on the screen, apart',
      [t[0] for t in sorted(rows, key=lambda t: t[2])] == ['RESUME', 'SAVE STATES', 'SETTINGS', 'APP TOUR', 'QUIT'] and all(t[2] + 8 <= 240 for t in ms) and not overlaps(ms), rows)
def menu_r(steps):
    shutil.copy(B, OUT + '/prefs_m.bin')                        # seen: APP TOUR shows it all the same
    o = run(LH, D4, 30, steps, OUT, env={'PREFS': OUT + '/prefs_m.bin'})
    rs = [l for l in o.log if l.startswith('menu tap') or l.startswith('menu key')]
    return o, rs[-1].split(' -> ')[1].split()[0] if rs else None
o, r0 = menu_r(['g:1', 'm:160,45'])
o, r3 = menu_r(['g:1', 'm:160,165'])
check('APP TOUR (row 4) closes the menu as RESUME does (%s, %s) and starts the tour, though it was seen' % (r0, r3), r0 == '0' and r3 == '0' and o.info().get('step') == 'tabs' and o.info().get('seen') == '1', (r0, r3, o.info()))
o, r = menu_r(['g:1', 'K:1', 'K:1', 'K:1', 'K:4'])
check('APP TOUR by the D-pad and A', r == '0' and o.info().get('step') == 'tabs', (r, o.info()))
o, r4 = menu_r(['g:1', 'm:160,205'])
check('QUIT a row lower (y 190-219): MENU_QUIT', r4 == '1', r4)
o, r = menu_r(['g:1', 'K:1', 'K:1', 'K:1', 'K:1', 'K:1', 'K:4'])
check('the D-pad stops at QUIT', r == '1', r)
o, r = menu_r(['g:1', 'm:160,125'])
check('SETTINGS still the third row', r == '3' and any(t[0] == 'CONTROLS' or 'SETTINGS' in t[0] for t in o.menu_strings()), (r, [t[0] for t in o.menu_strings()][:6]))
sys.exit(result())
