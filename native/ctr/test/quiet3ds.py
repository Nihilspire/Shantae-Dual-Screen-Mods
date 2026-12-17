#!/usr/bin/env python3
"""quiet3ds.py [LINKHOST]: the 3DS Link screen's quiet screen (0.28-alpha; Android Dual 0.65's, link.js quietTick and
drawQuiet), the FF button in its tab bar, and the end card's date beside the signature field.
Quiet screen: tests/quiettest.py's moments as driver states (the title, file select, the intro, a scene, talk, an area
change: quiet; a town's street, the inventory, play: the page), the end card over it, every boss fight the page
(boss3ds.py's states: the Tinkertank's is played with $C3D5 2), two polls to go quiet and three to come back, $C3D5 1 and 2,
talk off a street; the logo from the ROM (119 x 40, 1887 px of ink) at 2x, half opacity, centred, nothing else but stars and
FF; FF the only tap there (anywhere else opens the menu). FF: the tab bar's new cells, a tap on and off, lit while R is held,
the old tab taps still landing. End card: the date and clock beside the field, its rows, a signature saved.
Needs boss3ds.py's states (run it first). Game art: the pictures in /home/claude/work/ctr/quiet3ds (the ROM's font and logo)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lhkit import *

LH = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/ctr/w28/linkhost'
OUT = '/home/claude/work/ctr/quiet3ds'
BOSS = '/home/claude/work/ctr/boss3ds'
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- tests/quiettest.py's moments, as states
NEWGAME = ['run 1500', 'run 8 T', 'run 192', 'run 8 A', 'run 142', 'run 8 A', 'run 142']
MOMENTS = {
    'title': (['run 1560'], 'quiet'),
    'files': (['run 1500', 'run 8 T', 'run 192'], 'quiet'),
    'intro': (NEWGAME + ['run 40'], 'quiet'),
    'scene': (['load ' + ST + 'd4.st', 'warp 0C', 'run 150'], 'quiet'),
    'talk': (['load ' + ST + 'd4.st', 'warp 0C', 'run 420'], 'quiet'),
    'change': (['load ' + ST + 'ow_0b_4041.st', 'run 80 L'], 'quiet'),
    'street': (['load ' + ST + 'd4.st', 'warp 04', 'run 300'], 'page'),
    'inventory': (['load ' + ST + 'd4.st', 'run 20', 'run 10 T', 'run 120'], 'page'),
    'play': (['load ' + ST + 'd4.st', 'run 30'], 'page'),
}
for nm, (script, want) in MOMENTS.items():
    st, p = '%s/%s.st' % (OUT, nm), '%s/%s.bin' % (OUT, nm)
    if not os.path.exists(st): drive(script + ['save ' + st, 'dump ' + p])
    d = open(p, 'rb').read()
    o = run(LH, st, 0, ['W:12'], OUT)
    check('%s ($C39D %d, $CB70 %d, $C3D5 %d): %s' % (nm, d[0xC39D], d[0xCB70], d[0xC3D5], want), o.info().get('view') == want, o.info())
o = run(LH, ST + 'after_end.st', 30, ['W:30'], OUT)
check('the credits: the end card, not the quiet screen', o.info().get('view') == 'card', o.info())
for b in ('eye', 'golem', 'knight', 'mask', 'risky', 'ship', 'tank', 'tank_core'):
    st = '%s/%s.st' % (BOSS, b)
    if not os.path.exists(st): check('boss state %s (run boss3ds.py first)' % b, False); continue
    o = run(LH, st, 0, ['W:30'], OUT)
    check('boss fight %s: the page, never quiet' % b, o.info().get('view') == 'page', o.info())

# ---------------------------------------------------------------- the rules, poll by poll (play: $C39D 2)
PLAY = '%s/play.st' % OUT
seq = [(['P:CB70,01', 'W:6'], 'page', 'a scene: one poll, still the page'),
       (['W:6'], 'quiet', 'two polls: quiet'),
       (['P:CB70,00', 'W:6'], 'quiet', 'the scene over: one poll, still quiet'),
       (['W:6'], 'quiet', 'two polls, still quiet'),
       (['W:6'], 'page', 'three polls: the page')]
steps = []
for add, want, what in seq:
    steps += add
    o = run(LH, PLAY, 0, steps, OUT)
    check('debounce: %s' % what, o.info().get('view') == want, o.info())
for steps, want, what in ((['P:C3D5,02', 'W:30'], 'page', '$C3D5 2 (the Tinkertank\'s fight): played, the page'),
                          (['P:C3D5,01', 'W:12'], 'quiet', '$C3D5 1 (an area change, a fade): quiet'),
                          (['P:C39D,05', 'W:12'], 'quiet', 'talk ($C39D 5) off a town\'s street: quiet'),
                          (['P:C39D,01', 'W:12'], 'quiet', 'the intro ($C39D 1): quiet')):
    o = run(LH, PLAY, 0, steps, OUT)
    check(what, o.info().get('view') == want, o.info())

# ---------------------------------------------------------------- the screen
o = run(LH, '%s/title.st' % OUT, 0, ['W:12'], OUT, keep=OUT + '/quiet_title.ppm')
inf = o.info()
check('logo: 119 x 40 from the ROM, 1887 px of ink, 2x at 41, 80 (centred: (320 - 238) / 2, (240 - 80) / 2)',
      inf.get('logo') == '119,40,1887' and inf.get('box') == '41,80,238,80' and inf.get('s') == '2', inf)
check('the quiet screen draws no words', o.strings() == [] and any(d['info'] and d['info'].get('drew') == '1' and d['info'].get('view') == 'quiet' for d in o.page_draws()), o.strings()[:5])
bg = o.px(0, 0)
inbox = [(x, y) for y in range(80, 160) for x in range(41, 279) if o.px(x, y) != bg]
xs, ys = [p[0] for p in inbox], [p[1] for p in inbox]
check('logo: %d px drawn (1887 x 4), its ink from %d,%d to %d,%d (the box)' % (len(inbox), min(xs), min(ys), max(xs), max(ys)),
      abs(len(inbox) - 7548) <= 75 and min(xs) == 41 and max(xs) == 278 and min(ys) == 80 and max(ys) == 159, len(inbox))
top = max(max(o.px(x, y)) for x, y in inbox)
check('logo at half opacity: its brightest channel %d (white would be 248)' % top, top <= 128 + max(bg) + 8, top)
out = [(x, y) for y in range(240) for x in range(320) if not (41 <= x < 279 and 80 <= y < 160) and not (x >= 284 and y >= 222) and o.px(x, y) != bg]
check('nothing else but stars (%d single pixels) and FF' % len(out), len(out) <= 24 and all(o.px(x + dx, y + dy) == bg for x, y in out for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)) if 0 <= x + dx < 320 and 0 <= y + dy < 240), out[:10])
check('FF in its corner: its glyph drawn', o.px(298, 227) != bg and o.px(298, 227) != o.px(290, 236), (o.px(298, 227), o.px(290, 236)))
unlit = o.px(290, 236)
o = run(LH, '%s/title.st' % OUT, 0, ['W:12', 't:300,230'], OUT)
check('FF on the quiet screen: on (-1, ff=1), lit', 'tap 300,230 -> -1' in o.log and o.info().get('ff') == '1' and o.info().get('view') == 'quiet' and o.px(290, 236) != unlit, (o.log[-4:], o.info(), o.px(290, 236)))
for x, y in ((160, 120), (310, 8), (40, 230)):
    o = run(LH, '%s/title.st' % OUT, 0, ['W:12', 't:%d,%d' % (x, y)], OUT)
    check('a tap at %d,%d on the quiet screen opens the menu' % (x, y), 'tap %d,%d -> %d' % (x, y, TAP_MENU) in o.log and any(l.startswith('menu open') for l in o.log), o.log[-4:])
os.makedirs(OUT + '/slots', exist_ok=True)
o = run(LH, '%s/talk.st' % OUT, 0, ['W:12', 'q:s'], OUT, env={'SLOTS': OUT + '/slots/shantae'})
check('a quick save over the quiet screen: its note shown', any(t[0] == 'QUICK SAVED' for t in o.strings()), o.strings())

# ---------------------------------------------------------------- FF in the tab bar (the page)
D4 = ST + 'd4.st'
o = run(LH, D4, 30, ['t:140,230'], OUT, keep=OUT + '/ff_off.ppm')
ts = o.strings()
check('tab bar: SHANTAE, MAP, PROGRESS centred in 80 px cells, nothing written on the note and FF',
      ('SHANTAE', 12, 227, LGREY, 1) in ts and ('MAP', 110, 227, WHITE, 1) in ts and ('PROGRESS', 172, 227, LGREY, 1) in ts
      and not any(t[2] >= 222 and t[1] + 8 * len(t[0]) > 244 for t in ts), [t for t in ts if t[2] >= 222])
offc = o.px(290, 236)
o = run(LH, D4, 30, ['t:140,230', 't:300,230'], OUT, keep=OUT + '/ff_on.ppm')
check('FF tapped: on (-1, ff=1), lit', 'tap 300,230 -> -1' in o.log and o.info().get('ff') == '1' and o.px(290, 236) != offc, (o.log[-3:], o.info().get('ff')))
onc = o.px(290, 236)
o = run(LH, D4, 30, ['t:140,230', 't:300,230', 't:300,230'], OUT)
check('FF tapped again: off, unlit', o.info().get('ff') == '0' and o.px(290, 236) == offc, (o.info().get('ff'), o.px(290, 236)))
o = run(LH, D4, 30, ['t:140,230', 'F:1', 'W:1'], OUT)
check('R held: FF lit while it is, not latched', o.info().get('ff') == '0' and o.px(290, 236) == onc, (o.info().get('ff'), o.px(290, 236)))
o = run(LH, D4, 30, ['t:140,230', 'F:1', 'W:1', 'F:0', 'W:1'], OUT)
check('R let go: unlit', o.px(290, 236) == offc, o.px(290, 236))
o = run(LH, D4, 30, ['t:140,230', 'f:2', 'W:1'], OUT)
check('link_ff(2) toggles it on (the latch main.c ORs into its fast-forward)', 'ff 1' in o.log and o.info().get('ff') == '1', o.log[-3:])
for x, pg in ((46, '0'), (140, '1'), (230, '2'), (10, '0'), (120, '1'), (200, '2'), (243, '2')):
    o = run(LH, D4, 30, ['t:140,230', 't:%d,230' % x], OUT)
    check('tab tap at x %d: page %s' % (x, pg), o.info().get('page') == pg and o.info().get('ff') == '0', o.info())
o = run(LH, D4, 30, ['t:140,230', 't:264,230'], OUT)
check('the note (246-283): the dance list, no FF', o.info().get('ff') == '0' and 'tap 264,230 -> -1' in o.log, o.info())

# ---------------------------------------------------------------- the end card: the date beside the field
o = run(LH, ST + 'after_end.st', 30, [], OUT, keep=OUT + '/card.ppm')
ts = o.strings()
date = [t for t in ts if re.match(r'^\d{4}-\d\d-\d\d$', t[0])]
clock = [t for t in ts if re.match(r'^\d?\d:\d\d$', t[0]) and t[4] == 2]
check('end card: the date in white beside the field (x 232, mid - 14)', len(date) == 1 and date[0][1:] == (232, 137, WHITE, 1), date)
check('end card: the clock at 2x in gold under it, centred on x 272', len(clock) == 1 and clock[0][1] == 272 - 8 * len(clock[0][0]) and clock[0][2:] == (149, GOLD, 2), clock)
check('end card: SIGN YOUR NAME over the field', ('SIGN YOUR NAME', 8, 85, INK, 1) in ts, [t for t in ts if 'SIGN' in t[0]])
check('end card: the rows from y 25, 11 apart (no date line over them now)', sorted(set(t[2] for t in ts if t[2] < 80)) == [6, 25, 36, 47, 58, 69], sorted(set(t[2] for t in ts if t[2] < 80)))
check('end card: nothing over the field (8, 97, 216 x 109), everything on the screen, nothing overlapping',
      not any(overlap(box_of(t), (7, 96, 218, 111)) for t in ts) and all(t[1] >= 0 and t[1] + 8 * t[4] * len(t[0]) <= 320 and t[2] + 8 * t[4] <= 240 for t in ts) and not overlaps(ts),
      (overlaps(ts), [t for t in ts if overlap(box_of(t), (7, 96, 218, 111))]))
o = run(LH, ST + 'after_end.st', 30, ['w:20,110,200,190', 'w:30,190,210,110', 't:285,220'], OUT)
saved = [l for l in o.log if l.startswith('ending card saved')]
check('end card: signed and SAVE: saved (%s)' % (saved[0] if saved else 'nothing'), saved and any(t[0] == 'SIGNED AND SAVED' for t in o.strings()), (o.log[-4:], o.strings()[:3]))
sys.exit(result())
