#!/usr/bin/env python3
"""boss3ds.py LINKHOST: the boss health on the 3DS Link screen (0.23-alpha; 0.25: Link 0.19's names and counts) against
Shantae Link's bosstest.py cases. In a boss fight the MAP page shows the boss's health instead of the map; the other pages keep
the small bar. 0.25: DRAGON RIDER (was PILLAR MASK), STONES LEFT (was LAMPS LEFT), and the counts beaten below zero (the eye,
the Golem, the Horned Knight, the Dragon Rider, the Tinkertank's core) shown one more, so the last hit shows 1.

Makes a driver state per fight in /home/claude/work/ctr/boss3ds (from d4.st, as bosstest.py's dumps are; Cackle Mound's from
the patched scratch ROM /home/claude/work/boss_t/cackle.gbc, which bosstest.py writes), then for each case runs linkhost with
TEXT=1 and the same pokes bosstest.py applies to its dumps (the steps' P: pokes, S: slot swaps), and checks the strings the
last drawing had: the names and numbers, the colour of low health (red), nothing over a beaten boss (the map is back), the
small bars on the other pages, and every string inside the 320x240 screen. The map behind a beaten boss takes link_work
without game frames to be read (W:), so its 'READING THE MAP...' counts as the map too. Prints one line per check."""
import os, re, subprocess, sys
LH = sys.argv[1]
T = '/home/claude/work/ctr/boss3ds'; os.makedirs(T, exist_ok=True)
ROM = '/home/claude/work/shantae.gbc'; DRIVE = '/home/claude/shantae-dual/out/host/drive'; D4 = '/home/claude/work/st/d4.st'
CACKLE = '/home/claude/work/boss_t/cackle.gbc'
RED, LGREY = 9, 6                                   # linkscr.c's colour indexes (the enum of COL)
def drive(lines, rom=ROM):
    return subprocess.run([DRIVE, rom, '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=900).stdout
MASH = ['run 4 B', 'run 10'] * 25
def fight(name, warp, batches, extra, rom=ROM, wait=120, more=()):
    """The debug game warped to `warp`, the opening talk skipped with B, a little more time (as bosstest.py): a state and a dump."""
    st, p = '%s/%s.st' % (T, name), '%s/%s.bin' % (T, name)
    drive(['load ' + D4, 'warp %02X' % warp, 'run %d' % wait] + MASH * batches + ['run %d' % extra] + list(more) + ['save ' + st, 'dump ' + p], rom)
    return open(p, 'rb').read()
if not os.path.exists(CACKLE):                      # bosstest.py makes it; the patch: $37's far call 25:4000 -> 25:609A
    r = bytearray(open(ROM, 'rb').read()); o = 0x0A * 0x4000 + 0x4C05 - 0x4000
    assert r[o:o + 6].hex() == 'cd4005004025'
    r[o + 3] = 0x9A; r[o + 4] = 0x60; open(CACKLE, 'wb').write(r)
NODE = lambda i, o: 0x13000 + i * 0x7E + o
def u16(d, a): return d[a] | d[a + 1] << 8
def slot(d, bank, lo, hi):
    for n in range(32):
        if d[NODE(n, 0)] != 0xFF and d[NODE(n, 4)] == bank and lo <= u16(d, NODE(n, 2)) < hi: return n
    return -1
def stand(x, y, n):
    a = 0xD000 + 0x7E                                # Shantae is node 1 in the Tinkertank's scene
    return (['poke %04X %02X' % p for p in ((a + 0x34, x & 255), (a + 0x35, x >> 8), (a + 0x37, y & 255), (a + 0x38, y >> 8))] + ['run 1']) * n
print('making the states', flush=True)
D = {}
D['ship'] = fight('ship', 0x03, 5, 0)
D['golem'] = fight('golem', 0x37, 6, 240)
D['eye'] = fight('eye', 0x23, 6, 0)
D['risky'] = fight('risky', 0x3D, 6, 0)
D['knight'] = fight('knight', 0x37, 3, 0, CACKLE, 400)
D['mask'] = fight('mask', 0x3B, 6, 400)
D['tank'] = fight('tank', 0x39, 2, 60, wait=400)
D['tank_core'] = fight('tank_core', 0x39, 2, 60, wait=400, more=stand(480, 650, 60))
kn, mn = slot(D['knight'], 0x25, 0x6600, 0x7300), slot(D['mask'], 0x27, 0x6D00, 0x7780)
cores = [n for n in range(32) if D['tank_core'][NODE(n, 0)] != 0xFF and D['tank_core'][NODE(n, 0x19)] == 0x1B and u16(D['tank_core'], NODE(n, 0x1B)) in (0x71B9, 0x71E8)]
cn = cores[0] if cores else 0
gn = slot(D['golem'], 0x25, 0x5575, 0x55D4); en = slot(D['eye'], 0x1B, 0x4FE0, 0x5750); rn = slot(D['risky'], 0x17, 0x4FF0, 0x6F00)
sn = slot(D['ship'], 0x1A, 0x5300, 0x5600); tn = slot(D['tank'], 0x1B, 0x6CB0, 0x6CC6)
print('slots: ship %d golem %d eye %d risky %d knight %d mask %d tank manager %d core %s' % (sn, gn, en, rn, kn, mn, tn, cores), flush=True)
ROMS = {'knight': CACKLE}

FAILS = []
def check(where, ok, what):
    print('[%s] %s: %s' % ('ok' if ok else 'FAIL', where, what), flush=True)
    if not ok: FAILS.append('%s: %s' % (where, what))
def P(addr, val, n=1):                             # P: steps for a value at addr (n bytes, little-endian)
    return ';'.join('P:%04X,%02X' % (addr + k, val >> 8 * k & 255) for k in range(n))
def N(i, o): return 0xD000 + i * 0x7E + o          # a node byte's address
MAP, SHANTAE, PROG = 't:140,230', 't:46,230', 't:230,230'
def see(state, steps):
    """The last drawing's strings: [(text, x, y, colour, size)]."""
    rom = ROMS.get(state, ROM)
    out = subprocess.run([LH, rom, '%s/%s.st' % (T, state), T + '/x.ppm', '0', ';'.join(x for x in steps if x)], capture_output=True, text=True,
                         timeout=300, env=dict(os.environ, TEXT='1')).stdout
    blocks = [b for b in out.split('DRAW\n') if re.search(r'^T ', b, re.M)]   # what's on screen: the last drawing that drew anything
    return [(m.group(5), int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))
            for m in re.finditer(r'^T (-?\d+) (-?\d+) (-?\d+) (-?\d+) \|(.*)\|$', blocks[-1] if blocks else '', re.M)]
def case(name, state, steps, want=(), never=(), size2=(), count=None, colours=(), bounds=True):
    t = see(state, steps); names = [x[0] for x in t]
    miss = [w for w in want if w not in names]; bad = [w for w in never if w in names]
    big = [w for w in size2 if not any(x[0] == w and x[4] == 2 for x in t)]
    col = ['%s colour %s' % (w, [x[3] for x in t if x[0] == w]) for w, c in colours if not any(x[0] == w and x[3] == c for x in t)]
    cnt = '' if count is None or names.count(count[0]) == count[1] else 'COUNT %s = %d' % (count[0], names.count(count[0]))
    out = [x for x in t if bounds and (x[1] < 0 or x[2] < 0 or x[1] + len(x[0]) * 8 * x[4] > 320 or x[2] + 8 * x[4] > 240)]
    ok = not miss and not bad and not big and not col and not cnt and not out
    check(name, ok, '%s%s' % ([x for x in names if x in want or x in never][:8], '' if ok else '; MISSING %s SHOULD NOT SHOW %s NOT BIG %s %s %s OUTSIDE %s' % (miss, bad, big, col, cnt, out[:3])))
    return t
MAPBACK = ('READING THE MAP...', 'X1', 'X2', 'ALL')
def back(name, state, steps, never=()):
    t = see(state, steps + [MAP, 'W:300']); names = [x[0] for x in t]
    bad = [w for w in never if w in names]; ok = not bad and any(m in names for m in MAPBACK)
    check(name, ok, 'map: %s%s' % ([x for x in names if x in MAPBACK][:2], '' if ok else '; SHOULD NOT SHOW %s' % bad))

hp = lambda st, off, v: P(N(st, off), v)
w16 = lambda st, off, v: P(N(st, off), v, 2)
print('== the MAP page: the panel instead of the map', flush=True)
case('ship fight', 'ship', [MAP], ['TINKER SHIP', '10 / 10'], ['RISKY BOOTS'], size2=['TINKER SHIP'])
case('ship, map id 0 (how the game enters it)', 'ship', [P(0xCBFD, 0), MAP], ['TINKER SHIP', '10 / 10'], ['RISKY BOOTS'])
case('ship, its slot moved (%d -> 11)' % sn, 'ship', ['S:%d,11' % sn, MAP], ['TINKER SHIP', '10 / 10'], ['RISKY BOOTS'])
case('ship low: 2 of 10', 'ship', [hp(sn, 0x64, 2), MAP], ['TINKER SHIP', '2 / 10'], ['RISKY BOOTS'], colours=[('2 / 10', RED)])
back('ship beaten: the map is back', 'ship', [hp(sn, 0x64, 0)], ['TINKER SHIP', '10 / 10', '0 / 10'])
case('golem fight: 39 in the game, 40 shown', 'golem', [MAP], ['GOLEM', '40 / 40'], colours=[('40 / 40', LGREY)])
case('golem, 5 in the game: 6 shown', 'golem', [w16(gn, 0x64, 5), MAP], ['GOLEM', '6 / 40'], colours=[('6 / 40', RED)])
case('golem, its slot moved (%d -> 20)' % gn, 'golem', ['S:%d,20' % gn, MAP], ['GOLEM', '40 / 40'])
back('golem beaten: the map is back', 'golem', [w16(gn, 0x64, 0xFFFF)], ['GOLEM', '40 / 40', '6 / 40'])
case('eye fight', 'eye', [MAP], ['GIANT EYE', '9 / 9'])
case('eye, 4 left', 'eye', [P(0xC021, 4, 2), MAP], ['GIANT EYE', '5 / 9'])
case('eye, last hit left: 1 (0 in the game)', 'eye', [P(0xC021, 0, 2), MAP], ['GIANT EYE', '1 / 9'])
back('eye beaten: the map is back', 'eye', [P(0xC021, 0xFFFE, 2)], ['GIANT EYE', '9 / 9', '5 / 9', '1 / 9'])
case('Cackle Mound (knight)', 'knight', [MAP], ['HORNED KNIGHT', '30 / 30'], ['GOLEM'])
case('Cackle Mound, 6 left', 'knight', [w16(kn, 0x64, 6), MAP], ['HORNED KNIGHT', '7 / 30'], colours=[('7 / 30', RED)])
case('Cackle Mound, last hit left: 1 (0 in the game)', 'knight', [w16(kn, 0x64, 0), MAP], ['HORNED KNIGHT', '1 / 30'])
case('Cackle Mound, its slot moved', 'knight', ['S:%d,25' % kn, MAP], ['HORNED KNIGHT', '30 / 30'])
back('Cackle Mound beaten: the map is back', 'knight', [w16(kn, 0x64, 0xFFFF)], ['HORNED KNIGHT', '7 / 30', '1 / 30'])
case('Twinkle Palace (Dragon Rider)', 'mask', [MAP], ['DRAGON RIDER', '12 / 12'], ['PILLAR MASK'], size2=['DRAGON RIDER'])
case('Twinkle Palace, 2 left', 'mask', [w16(mn, 0x6D, 2), MAP], ['DRAGON RIDER', '3 / 12'])
case('Twinkle Palace, last hit left: 1 (0 in the game)', 'mask', [w16(mn, 0x6D, 0), MAP], ['DRAGON RIDER', '1 / 12'])
back('Twinkle Palace beaten: the map is back', 'mask', [w16(mn, 0x6D, 0xFFFF)], ['DRAGON RIDER', '3 / 12', '1 / 12'])
case('Tinkertank at the start', 'tank', [MAP], ['TINKERTANK', '40 / 40', 'COGS LEFT', '4 / 4', 'STONES LEFT'], ['RISKY BOOTS', 'LAMPS LEFT'], count=('4 / 4', 2))
flags = lambda *v: ';'.join(P(0xC015 + k, x) for k, x in enumerate(v))
case('Tinkertank, cogs and stones going', 'tank', [flags(3, 1, 0, 0x82), MAP], ['TINKERTANK', 'COGS LEFT', '1 / 4', 'STONES LEFT', '2 / 4'], ['4 / 4'])
case('Tinkertank, all broken: only the core', 'tank_core', [flags(3, 3, 3, 3), MAP], ['TINKERTANK', '40 / 40'], ['COGS LEFT', 'STONES LEFT'])
case('Tinkertank, core at 5: 6 shown', 'tank_core', [flags(3, 3, 3, 3), w16(cn, 0x63, 5), MAP], ['TINKERTANK', '6 / 40'], ['COGS LEFT'])
case('Tinkertank, core at 0: 1 shown (last hit)', 'tank_core', [flags(3, 3, 3, 3), w16(cn, 0x63, 0), MAP], ['TINKERTANK', '1 / 40'])
back('Tinkertank beaten: the map is back', 'tank_core', [flags(3, 3, 3, 3), w16(cn, 0x63, 0xFFFF)], ['TINKERTANK', 'COGS LEFT', '40 / 40'])
case('hideout Risky', 'risky', [MAP], ['RISKY BOOTS', '25 / 25'])
case('hideout Risky, her slot moved', 'risky', ['S:%d,26' % rn, MAP], ['RISKY BOOTS', '25 / 25'])
case('hideout Risky, 5 left', 'risky', [hp(rn, 0x6A, 20), MAP], ['RISKY BOOTS', '5 / 25'], colours=[('5 / 25', RED)])
back('hideout Risky beaten: the map is back', 'risky', [hp(rn, 0x6A, 25)], ['RISKY BOOTS', '25 / 25', '5 / 25'])
print('== the other pages: the small bar; the panel stays on MAP only', flush=True)
for page, nm in ((SHANTAE, 'SHANTAE'), (PROG, 'PROGRESS')):
    case('%s page: the small bar' % nm, 'golem', [page], ['GOLEM', '40/40'], ['40 / 40'])
case('MAP after the others: the panel again', 'golem', [SHANTAE, PROG, MAP], ['GOLEM', '40 / 40'])
case('SHANTAE page: small bar with low health', 'golem', [w16(gn, 0x64, 5), SHANTAE], ['GOLEM', '6/40'])
case('a tap on the panel does nothing (the panel stays)', 'golem', [MAP, 't:160,120'], ['GOLEM', '40 / 40'])
print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
