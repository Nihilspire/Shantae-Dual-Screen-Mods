#!/usr/bin/env python3
"""shop3ds.py [LINKHOST]: the 3DS Link screen's shop card (0.28-alpha; Android Dual 0.66's) against tests/shoptest.py's
rules. The five shops' tables from the ROM; at each town's list (shoptest.py's list_<town>.st, its cursor poked to every
entry): the title and gems, the entry's name at 2x, price ("5 FOR 20"), HAVE line and warnings, the whole description from
the ROM, the entries strip (the cursor's framed in gold, those not worth buying flagged and faint); shoptest's CASES on
Water Town's list and its two per-town cases; everything inside the card's frame with nothing drawn over anything else;
FF the only tap (anywhere else opens the menu); Thanks! keeping the card (the node on the game's text code) but not on Exit;
the quiet screen once the list goes; the page at the counter while she walks, quiet when she talks there.
Needs shoptest.py's states in /home/claude/work/shop_t (run tests/shoptest.py first). Game art: none written."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lhkit import *

LH = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/ctr/w28/linkhost'
SHOP = '/home/claude/work/shop_t'
OUT = '/home/claude/work/ctr/shop3ds'
os.makedirs(OUT, exist_ok=True)
ROM = open(ROMF, 'rb').read()

# ---------------------------------------------------------------- shoptest.py's tables and rules (it runs its whole test
# on import, so they're copied here)
TABLES = [0x47FF, 0x488C, 0x4969, 0x4A32, 0x4AFB]
TOWNS = [('scuttle', 'SCUTTLE TOWN', 9), ('water', 'WATER TOWN', 7), ('oasis', 'OASIS TOWN', 7), ('caravan', 'ZOMBIE CARAVAN', 7),
         ('bandit', 'BANDIT TOWN', 7)]                                    # name, world.js name, the list's node slot
ITEMS = ['SMALL VIAL', 'MEDIUM VIAL', 'LARGE VIAL', 'FLOAT MUFFIN', 'VANISH CREAM', 'EXIT CANDY', 'TWIN MINTS', 'GREEDY JAR',
         'STORM PUFF', 'FLASH BOLT', 'PIKE BALL', 'FIREBALL']
GEAR = {0xCABC: (0, 'BOOT'), 0xCABB: (1, 'SASH'), 0xCABA: (2, 'CUFF'), 0xCABD: (3, 'TIARA')}
def off(bank, a): return bank * 0x4000 + a - 0x4000
def table(ptr):
    a = off(0x1F, ptr); n = ROM[a - 1]; out = []
    for i in range(n):
        e = ROM[a + 20 * i: a + 20 * i + 20]
        qty, price, dest = struct.unpack('<HHH', e[11:17])
        blk = struct.unpack('<H', e[17:19])[0]; bank = e[19]
        ta = struct.unpack('<H', ROM[off(bank, blk): off(bank, blk) + 2])[0]
        t0 = off(bank, ta); text = ROM[t0: ROM.index(0xFF, t0)].decode('ascii')
        out.append(dict(qty=qty, price=price, dest=dest, text=' '.join(text.split()),
                        name='EXIT' if not dest else ITEMS[dest - 0xCA70] if 0xCA70 <= dest < 0xCA7C else GEAR[dest][1]))
    return out
TAB = [table(p) for p in TABLES]
check('ROM: five shop tables (7, 11, 10, 10, 10 entries), each ending with Exit', [len(t) for t in TAB] == [7, 11, 10, 10, 10] and all(t[-1]['dest'] == 0 for t in TAB), [len(t) for t in TAB])

def expect(e, ram):
    """(name, have, warn, bad, haveBad) for entry e with RAM bytes ram (shoptest.py's expect, and which line is red)."""
    gems = ram[0xCA7D] | ram[0xCA7E] << 8
    need = 'NEED %d MORE GEM%s' % (e['price'] - gems, 'S' if e['price'] - gems > 1 else '') if gems < e['price'] else ''
    if not e['dest']: return ('EXIT', '', '', False, False)
    if 0xCA70 <= e['dest'] < 0xCA7C:
        n = ram[e['dest']]
        fitm = 'NO MORE WILL FIT' if n >= 99 else 'ONLY %d MORE WILL FIT' % (99 - n) if n + e['qty'] > 99 else ''
        warn = need or fitm
        return (e['name'], 'YOU HAVE %d' % n, warn, bool(warn), False)
    owned = ram[e['dest']] != 0
    return (e['name'], 'YOU HAVE IT ALREADY' if owned else "YOU DON'T HAVE IT", need, bool(need) or owned, owned)

def wrap(s, n):
    """link.js tourWrap: whole words, a word longer than a line cut."""
    lines, cur = [], ''
    for w in s.split(' '):
        if not w: continue
        while len(w) > n:
            if cur: lines.append(cur); cur = ''
            lines.append(w[:n]); w = w[n:]
        if not cur: cur = w
        elif len(cur) + 1 + len(w) <= n: cur += ' ' + w
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

# ---------------------------------------------------------------- the states' RAM (the driver's dump of each state)
def drive_dump(st, p):
    if not os.path.exists(p): drive(['load ' + st, 'dump ' + p])
    return p
RAM = {nm: bytearray(open(drive_dump('%s/list_%s.st' % (SHOP, nm), '%s/list_%s.bin' % (OUT, nm)), 'rb').read()) for nm, _, _ in TOWNS}

# the card's places (linkscr.c drawShop: the frame 4, 8, 312 x 210; inside 12, 16, 296 x 194; the icon box 52; text at 72)
FX, FY, FW, FH = 4, 8, 312, 210
PX, PY, PW, PH = 12, 16, 296, 194
TX = 72

def card(name, ti, pokes, cur, extra=()):
    """The card at town ti with RAM pokes and the cursor on cur, against expect()."""
    nm, town, slot = TOWNS[ti]
    ram = bytearray(RAM[nm])
    for a, v in pokes.items(): ram[a] = v
    ram[0xCC96] = cur
    steps = ['P:%04X,%02X' % (a, v) for a, v in pokes.items()] + ['P:CC96,%02X' % cur, 'W:12'] + list(extra)
    o = run(LH, '%s/list_%s.st' % (SHOP, nm), 0, steps, OUT)
    inf, ts = o.info(), o.strings()
    t = TAB[ti]; e = t[cur]
    want_name, have, warn, bad, haveBad = expect(e, ram)
    gems = min(999, ram[0xCA7D] | ram[0xCA7E] << 8)
    probs = []
    if inf.get('view') != 'shop': probs.append('view %s' % inf.get('view'))
    if inf.get('shop') != '%d,%d,%d' % (ti, cur, len(t)): probs.append('shop %s' % inf.get('shop'))
    if inf.get('slot') != str(slot): probs.append('slot %s' % inf.get('slot'))
    title = '%s SHOP' % town
    def has(s, x=None, y=None, c=None, z=None):
        return any(u[0] == s and (x is None or u[1] == x) and (y is None or u[2] == y) and (c is None or u[3] == c) and (z is None or u[4] == z) for u in ts)
    if not has(title, 16, 4, GOLD, 1): probs.append('title %r' % title)
    if not has(str(gems), 16 + len(title) * 8 + 24, 4, WHITE, 1): probs.append('gems %d' % gems)
    if not has(want_name, TX, 18, GOLD, 2): probs.append('name %r' % want_name)
    y = 40
    if e['dest']:
        pre = '%d FOR ' % e['qty'] if e['qty'] > 1 else ''
        if pre and not has(pre, TX, y, WHITE): probs.append('price %r' % pre)
        if not has(str(e['price']), TX + len(pre) * 8 + 10, y, WHITE): probs.append('price %d' % e['price'])
        y += 11
        if not has(have, TX, y, RED if haveBad else LGREY): probs.append('have %r %s' % (have, 'red' if haveBad else 'grey'))
        y += 11
        if warn:
            if not has(warn, TX, y, RED): probs.append('warn %r' % warn)
            y += 11
    else:
        if any(u[2] == 40 and u[1] >= TX for u in ts): probs.append('a price line on Exit')
    # the words: every line of the game's description, whole, under the name and price (37 letters a line)
    top = max(PY + 52, y - 3) + 8
    words = [u for u in ts if u[1] == PX and u[2] >= top and u[3] == WHITE and u[4] == 1]
    lines = wrap(e['text'], PW // 8)
    if [u[0] for u in words] != lines: probs.append('description %r, want %r' % ([u[0] for u in words], lines))
    if [u[2] for u in words] != list(range(top, top + 10 * len(lines), 10)): probs.append('description rows %s' % [u[2] for u in words])
    if inf.get('lines') != '%d/%d' % (len(lines), len(lines)): probs.append('lines %s' % inf.get('lines'))
    # warnings nowhere else, and nothing that isn't one of these
    known = {title, str(gems), want_name, have, warn, str(e['price']), '%d FOR ' % e['qty']} | set(lines)
    extra_s = [u[0] for u in ts if u[0] not in known]
    if extra_s: probs.append('other strings %s' % extra_s)
    # the strip: every entry, the cursor's on, those not worth buying flagged
    sl = [tuple(int(v) for v in s.split(':')) for s in inf.get('slots', '').split(';') if s]
    want = [(k == cur, expect(t[k], ram)[3]) for k in range(len(t))]
    if inf.get('strip') != '1' or [(bool(s[2]), bool(s[3])) for s in sl] != want: probs.append('strip %s, want %s' % (inf.get('slots'), want))
    # fit: inside the frame (the title on its edge), the strip below the words, nothing over anything
    for u in ts:
        x, yy, w, h = box_of(u)
        if u[2] == 4: ok = x >= FX + 8 and x + w <= FX + FW - 8
        else: ok = x >= PX and x + w <= PX + PW and yy >= PY and yy + h <= PY + PH
        if not ok: probs.append('outside %r at %d,%d' % (u[0], u[1], u[2]))
    if sl and words and words[-1][2] + 8 > sl[0][1] - 6: probs.append('words over the strip')
    if any(u[2] > 4 and overlap(box_of(u), (PX, PY, 52, 52)) for u in ts): probs.append('a string over the icon')
    ov = overlaps(ts)
    if ov: probs.append('overlap %s' % ov)
    check('%s: %s' % (name, want_name), not probs, probs)
    return o, inf, sl

# ---------------------------------------------------------------- every entry of every shop
for ti, (nm, town, slot) in enumerate(TOWNS):
    for c in range(len(TAB[ti])): card('%s entry %d' % (nm, c), ti, {}, c)

# ---------------------------------------------------------------- shoptest.py's CASES (Water Town's list)
CASES = [('too few gems (10)', {0xCA7D: 10, 0xCA7E: 0}, [0, 3, 6, 10]),
         ('one gem short (49)', {0xCA7D: 49, 0xCA7E: 0}, [0]),
         ('none', {0xCA7D: 0, 0xCA7E: 0}, [1, 9]),
         ('counts at 99', {0xCA70 + i: 99 for i in range(12)}, [0, 3, 5]),
         ('partly fits', {0xCA70: 98, 0xCA73: 97, 0xCA75: 99, 0xCA79: 90}, [0, 3, 4, 5]),
         ('gear she has', {0xCABC: 1, 0xCABD: 1}, [6, 7, 9]),
         ('all of it at once', {0xCA7D: 30, 0xCA7E: 0, 0xCA73: 97, 0xCABC: 1}, [3, 6, 2]),
         ('gems 999 on 99s', {0xCA7D: 0xE7, 0xCA7E: 3, 0xCA70 + 9: 99}, [5])]
for nm, pk, curs in CASES:
    for c in curs: card('water, %s, cursor %d' % (nm, c), 1, pk, c)
for ti, (nm, town, slot) in enumerate(TOWNS):
    card('%s: muffin, all the warnings' % nm, ti, {0xCA7D: 5, 0xCA7E: 0, 0xCA73: 97}, 3)
    card('%s: boot she has, too few gems' % nm, ti, {0xCABC: 1, 0xCA7D: 5, 0xCA7E: 0}, 6)

# ---------------------------------------------------------------- the strip's pictures: the cursor framed in gold, faint
o, inf, sl = card('water: cursor 1, for the strip', 1, {}, 1)
o2, inf2, sl2 = card('water: cursor 1, small vials at 99 (entry 0 not worth buying)', 1, {0xCA70: 99}, 1)
def edge(o, s): return o.px(s[0] + 9, s[1])
gold = o.px(FX + 100, FY + FH - 1)               # the frame's own gold edge
check('strip: the cursor\'s slot framed in gold, the others not', edge(o, sl[1]) == gold and edge(o, sl[0]) != gold and edge(o, sl[0]) == edge(o, sl[2]),
      (edge(o, sl[1]), edge(o, sl[0]), edge(o, sl[2]), gold))
def ink(o, s):                                   # how far the slot's inside is from the empty fill (the icon box's, at 13, 17)
    base = o.px(PX + 1, PY + 1)
    return sum(abs(a - b) for y in range(s[1] + 1, s[1] + 17) for x in range(s[0] + 1, s[0] + 17) for a, b in zip(o.px(x, y), base))
a, b = ink(o, sl[0]), ink(o2, sl2[0])
check('strip: an entry not worth buying is faint (its icon about a third as strong: %d -> %d)' % (a, b), a > 0 and b < a * 0.5, (a, b))

# ---------------------------------------------------------------- taps: FF, and anywhere else the menu
o = run(LH, '%s/list_water.st' % SHOP, 0, ['W:12', 't:300,230'], OUT)
check('FF on the shop card: tapped, on (-1, ff=1), the card still up', 'tap 300,230 -> -1' in o.log and o.info().get('ff') == '1' and o.info().get('view') == 'shop', (o.log[-6:], o.info()))
o = run(LH, '%s/list_water.st' % SHOP, 0, ['W:12', 't:100,100'], OUT)
check('a tap anywhere else on the shop card opens the menu', 'tap 100,100 -> %d' % TAP_MENU in o.log and any(l.startswith('menu open') for l in o.log), o.log[-6:])
o = run(LH, '%s/list_water.st' % SHOP, 0, ['W:12', 't:310,8'], OUT)
check('the gear\'s corner on the shop card opens the menu too', 'tap 310,8 -> %d' % TAP_MENU in o.log and any(l.startswith('menu open') for l in o.log), o.log[-6:])

# ---------------------------------------------------------------- Thanks!, Exit's Come again!, the list gone
N7 = 0xD000 + 7 * 0x7E
o = run(LH, '%s/list_water.st' % SHOP, 0, ['P:CC96,02', 'W:12', 'P:%04X,01' % (N7 + 4), 'W:6'], OUT)
check('Thanks! (the node on the game\'s text code, bank $01): the card stays on the entry', o.info().get('view') == 'shop' and o.info().get('shop') == '1,2,11', o.info())
o = run(LH, '%s/list_water.st' % SHOP, 0, ['P:CC96,0A', 'W:12', 'P:%04X,01' % (N7 + 4), 'W:6'], OUT)
check('Exit\'s Come again!: no card, the quiet screen at once (the talk)', o.info().get('view') == 'quiet', o.info())
o = run(LH, '%s/list_water.st' % SHOP, 0, ['W:12', 'P:%04X,FF' % N7, 'W:6'], OUT)
check('the list gone in the talk: the quiet screen at once', o.info().get('view') == 'quiet', o.info())
o = run(LH, '%s/list_water.st' % SHOP, 0, ['W:12', 'P:CC91,1E', 'W:6'], OUT)
check('the table not in bank $1F: no card', o.info().get('view') != 'shop', o.info())
o = run(LH, '%s/list_water.st' % SHOP, 0, ['W:12', 'P:CC92,05', 'W:6'], OUT)
check('a count that isn\'t the table\'s: no card', o.info().get('view') != 'shop', o.info())
for nm, _, _ in TOWNS:
    o = run(LH, '%s/counter_%s.st' % (SHOP, nm), 0, ['W:12'], OUT)
    o2 = run(LH, '%s/counter_%s.st' % (SHOP, nm), 0, ['P:C39D,05', 'W:12'], OUT)
    st = bytearray(open(drive_dump('%s/counter_%s.st' % (SHOP, nm), '%s/counter_%s.bin' % (OUT, nm)), 'rb').read())
    check('%s counter ($C39D %d): the page while she walks, the quiet screen when she talks there' % (nm, st[0xC39D]),
          o.info().get('view') == 'page' and o2.info().get('view') == 'quiet', (o.info().get('view'), o2.info().get('view')))
sys.exit(result())
