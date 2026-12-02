#!/usr/bin/env python3
"""caravan3ds.py LINKHOST: the Zombie Caravan on the 3DS Link screen (0.22-alpha) against Shantae Link 0.15's expected
rows (tests/caravantest.py CASES), on that test's driver states, with linkhost TEXT=1: each case's night card and WAYS
card, rows rebuilt from the strings drawn inside the card. Run tests/caravantest.py first: it makes the states in
/home/claude/work/caravan_t. walk_after and dusk_after are made again here as states, by the same driver steps
caravantest.py takes for its dumps. Prints one line per case and RESULT PASS or FAIL. No pictures kept."""
import os, re, subprocess, sys
sys.path.insert(0, '/home/claude/work'); sys.path.insert(0, '/home/claude/shantae-dual/tests'); sys.path.insert(0, '/home/claude/shantae-dual/tools/re')
os.environ.setdefault('SHANTAE_ROM', '/home/claude/work/shantae.gbc')
from bfs import HK
from allobj import room_objects
from objlist import TYPES
LH = sys.argv[1]
CT = '/home/claude/work/caravan_t'; T = '/home/claude/work/ctr/caravan3ds'; os.makedirs(T, exist_ok=True)
ROM = '/home/claude/work/shantae.gbc'; DRIVE = '/home/claude/shantae-dual/out/host/drive'
def drive(lines): return subprocess.run([DRIVE, ROM, '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=600).stdout
def u16(d, a): return d[a] | d[a + 1] << 8
def room_key(d):
    c = d[0xC9E9:0xC9E9 + 22]
    return '%02X:%02X00|%d|%d|%d|%d' % (c[17], c[16], u16(c, 0), u16(c, 3), u16(c, 11) + 160, u16(c, 13) + 128)
# caravantest.py's expectations
PAIR = {1: ('MENS DESERT', 'NAGA WASTELAND'), 2: ('EAGLE WASTELAND', 'MUD BOG'), 3: ('RAIN STORM RIVER', 'SNAIL WASTELAND'),
        4: ('GHOST FOREST', 'ARCHER FOREST')}
SHORT = {1: ' MENS DESERT / NAGA', 2: ' EAGLE / MUD BOG', 3: ' RAIN STORM / SNAIL', 4: ' GHOST / ARCHER'}
def known(spot, night=True):
    return ['ZOMBIE CARAVAN TONIGHT' if night else 'ZOMBIE CARAVAN AT NIGHT', 'BETWEEN ' + PAIR[spot][0], 'AND ' + PAIR[spot][1]]
def moving(was, night=True):
    return ['ZOMBIE CARAVAN TONIGHT' if night else 'ZOMBIE CARAVAN AT NIGHT', 'IT MOVES: ONE OF THESE'] + [SHORT[s] for s in (1, 2, 3, 4) if s != was]
OLD = ['THE ZOMBIE CARAVAN ONLY', 'APPEARS AT NIGHT']
CASES = [
    ('ghost_new_night', ['IT IS NIGHT'] + known(4), ['< ZOMBIE SWAMP', '> ARCHER FOREST', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE'] + OLD),
    ('archer_new_day', ['IT IS DAY'] + known(4, False), ['< GHOST FOREST', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE'] + OLD),
    ('mens_1', known(1), ['> NAGA WASTELAND', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('naga_1', known(1), ['< MENS DESERT', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('eagle_2', known(2), ['> MUD BOG', 'SIDE BANDIT TOWN GATES', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('mudbog_2', known(2), ['< EAGLE WASTELAND', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('rain_3', known(3), ['> SNAIL WASTELAND', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('snail_3', known(3), ['< RAIN STORM RIVER', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('ghost_elsewhere', known(2), ['> ARCHER FOREST'], ['NIGHT>', 'NIGHT<', 'IT MOVES']),
    ('mens_due', moving(1), ['> NAGA WASTELAND'], ['BETWEEN', 'NIGHT>', SHORT[1].strip()]),
    ('mudbog_due', moving(1), ['< EAGLE WASTELAND', 'NIGHT< MAYBE CARAVAN'], ['BETWEEN', 'CARAVAN GATES']),
    ('ghost_moved_day', ['IT IS DAY'] + moving(4, False), ['> ARCHER FOREST'], ['BETWEEN', 'NIGHT>', SHORT[4].strip()]),
    ('gates_2', known(2), ['< EAGLE WASTELAND', '> MUD BOG', 'DOOR ZOMBIE CARAVAN'], ['GHOST', 'ARCHER', 'IT MOVES']),
    ('gates_new', known(4), ['< GHOST FOREST', '> ARCHER FOREST', 'DOOR ZOMBIE CARAVAN'], ['IT MOVES', 'MAYBE']),
    ('walk_before', moving(4), ['> ARCHER FOREST'], ['BETWEEN', 'NIGHT>']),
    ('dusk_before', ['IT IS DAY'] + moving(4, False), [], ['BETWEEN']),
]
STATES = {n: '%s/%s.st' % (CT, n) for n, _, _, _ in CASES}
# the two played moments, as states: Ghost Forest's right edge walked while a move is due; nightfall setting $C3FD
db = open(CT + '/walk_before.bin', 'rb').read(); H = HK.get(room_key(db)); py = u16(db, 0xCB45)
edges = [e for e in room_objects(H) if e['script'][0] == 0x0A and TYPES.get(e['script'][1], (0,))[0] == 106 and e['par'][0] == 2] if H else []
if edges:
    e = edges[0]; x = e['x2'] - 28; y = py if e['y2'] <= py <= e['y1'] else e['y1'] - 24
    drive(['load %s/walk_before.st' % CT, 'run 2', 'poke FF70 3', 'poke D034 %02X' % (x & 255), 'poke D035 %02X' % (x >> 8),
           'poke D037 %02X' % (y & 255), 'poke D038 %02X' % (y >> 8), 'run 20', 'run 220 R', 'run 200', 'save %s/walk_after.st' % T])
    new = int(drive(['load %s/walk_after.st' % T, 'peek CAB9']).split(':')[1].split()[0], 16)
    print('walk_after: the game picked spot %d' % new)
    if new in PAIR: CASES.append(('walk_after', known(new), ['< GHOST FOREST'], ['NIGHT<', 'IT MOVES', 'MAYBE'])); STATES['walk_after'] = T + '/walk_after.st'
drive(['load %s/dusk_before.st' % CT, 'run 2', 'poke C3EA 7F', 'poke C3E9 F0', 'run 150', 'save %s/dusk_after.st' % T])
CASES.append(('dusk_after', ['IT IS NIGHT'] + moving(4), [], ['BETWEEN'])); STATES['dusk_after'] = T + '/dusk_after.st'

def last_drawing(out):
    """linkhost TEXT=1 (0.23): the strings of the last drawing that drew any, as x y colour size |text|"""
    blocks = [b for b in out.split('DRAW\n') if re.search(r'^T ', b, re.M)]
    return blocks[-1] if blocks else ''
def card_rows(state, script):
    out = last_drawing(subprocess.run([LH, ROM, state, T + '/x.ppm', '30', script], capture_output=True, text=True, timeout=120,
                                      env=dict(os.environ, TEXT='1')).stdout)
    by = {}
    for m in re.finditer(r'^T (-?\d+) (-?\d+) (?:-?\d+ ){2}\|(.*)\|$', out, re.M):
        x, y, s = int(m.group(1)), int(m.group(2)), m.group(3)
        if 38 <= x < 316 and 23 <= y < 220: by.setdefault(y, []).append((x, s))
    return [''.join(s for _, s in sorted(v)) for _, v in sorted(by.items())]
fails = 0
for name, nr, wr, never in CASES:
    night = card_rows(STATES[name], 't:250,8;r:5')
    ways = card_rows(STATES[name], 't:140,230;r:5;t:18,38;r:5') if wr else []
    miss = [r for r in nr if r not in night] + [r for r in wr if r not in ways]
    bad = [n for n in never for r in night + ways if n in r]
    ok = not miss and not bad
    fails += not ok
    print('[%s] %-16s night %s | ways %s%s' % ('ok' if ok else 'FAIL', name, ' / '.join(night[1:]) if night else '-',
          ' / '.join(ways[1:]) if ways else '-', '' if ok else '   MISSING %s  FORBIDDEN %s' % (miss, sorted(set(bad)))))
os.remove(T + '/x.ppm') if os.path.exists(T + '/x.ppm') else None
print('RESULT', 'PASS' if not fails else 'FAIL %d of %d' % (fails, len(CASES)))
