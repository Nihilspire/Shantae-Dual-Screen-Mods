"""The showcase clips: what happens in the game (the pad only; Shantae is put at the clip's start beforehand) and what's tapped on
the Link. WSL python3:   python3 duo_film.py [01 04 ...]     films into /home/claude/work/duo/film/<clip>/ (duo_rig.py); duo_make.py puts them together.
Start states and planned pad runs are kept in /home/claude/work/duo/start; delete one to plan it again."""
import os, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duo_rig as rig
from duo_rig import Core, Rig, LinkPage, Menu, plan, top_screen, single, disc, ease, with_browser, WORK, FILMS, T0, TW, PW, AW
from duo_titles import TITLES
START = WORK + '/start'; os.makedirs(START, exist_ok=True)
D4 = '/home/claude/work/st/d4.st'                          # the debug game: the base of every start state

# ---------- the Link page at 320x240: where things are
TAB = {'status': (48, 232), 'world': (145, 232), 'list': (242, 232)}
VIEW = {'items': (50, 20), 'monsters': (123, 20), 'story': (196, 20), 'stats': (269, 20)}
MAP, CARD = (235, 160), (150, 60)
def item(i): return (94 + 35 * (i % 6) + 12, 47 + 20 * (i // 6) + 9)
def prow(i): return (120, 55 + 13 * i)                     # PROGRESS > ITEMS rows
def cell(k): return (14 + (k % 7) * 41 + 20, 48 + (k // 7) * 40 + 20)      # PROGRESS > MONSTERS
def side(r, key):
    """the map's side buttons, top to bottom as map.js stacks them"""
    n = r.p.ev("() => { var P = { x: 14, y: 14, w: 292, h: 196 }, c = document.createElement('canvas').getContext('2d'); var o = ShantaeMap.draw(c, P, GbGfx, {}, function () { return null; }); return o.side.map(function (b) { return [b.key, b.x + b.w / 2, b.y + b.h / 2]; }); }")
    return [(x, y) for k, x, y in n if k == key][0]
def timer(r):
    t = r.p.ev('() => ShantaeMap.title()') or 'MAP'; mx = (312 - 64) // 8 - 12 - 3; n = len(t) if len(t) <= mx else mx
    return 4 + 12 + n * 8 + 24 + 48, 8


# ---------- start states
def progress(c, hearts=6, gems=347):
    """a save part way through (made up: the README says so)"""
    c.poke(0xCA70, 3, 2, 1, 4, 2, 3, 2, 1, 5, 6, 4, 8); c.poke(0xCA7D, gems & 255, gems >> 8, 4); c.poke(0xCA82, hearts * 4); c.poke(0xCA80, hearts * 4)
    c.poke(0xCA84, 1); c.poke(0xCA8A, 2); c.poke(0xCA8B, 7); c.poke(0xCABA, 0, 1, 1, 0)      # Cuff, Sash, Boot, Tiara
    c.poke(0xCB38, 0x70); c.poke(0xCB39, 0x70); c.poke(0xCB3A, 0x7F); c.poke(0xCB3B, 0)      # three stones, three talismans, eight dances


def start(name, build):
    """a kept start state, and the plan that goes with it"""
    f = '%s/%s.st' % (START, name)
    if not os.path.exists(f):
        c = Core(D4); build(c); c.save(f)
        json.dump(getattr(c, 'keys', []), open(f.replace('.st', '.json'), 'w'))
        # a fresh process films it: one game a process
    return f, json.load(open(f.replace('.st', '.json')))


def arrive(c, m, frames=450): c.warp(m); c.run(frames)
def put(c, x, y, settle=60): c.place(x, y); c.run(settle)
def dusk(c, t=0x7F00): c.poke(0xC3E9, t & 255, t >> 8)
def nightfall(c):
    """night as the game makes it: the clock just before, and the fade played"""
    dusk(c, 0x7FC0); c.run(260)
def go_right(c, film, sgn=1, way='R', **kw):
    room = c.room()[:2]
    def score(c): return -500 if c.state() != 2 or c.room()[:2] != room else sgn * c.w(0xD034) + 25 * c.peek(0xCA80)
    return plan(c, film, score, [way + 'B', way + 'B', way + 'BA', way, way + 'A', way + 'W'], **kw)


# ---------- the clips
def menu_visit(r, m, presses, gap=3, hold=14, low=None):
    """the pause menu over the top screen: the pad's presses, a look at what changed, and B back to the game; the Link goes on below
    (the game stands still). low: a picture for the lower screen instead, from the last press on"""
    m.open()
    def show(n, l=None):
        for _ in range(n):
            m.step(); r.p.push(r.c.dump(), r.snap); r.p.step(); r.shoot(m.pic(), l)
    show(gap)
    for i, k in enumerate(presses): m.press(k); show(gap, low if i == len(presses) - 1 else None)
    show(hold, low)
    for _ in range(2): m.press('back'); show(gap, low)       # DISPLAY or SCREENS, SETTINGS, PAUSE; the third B goes back to the game
    m.press('back')


def c01(b):
    """WIDE VIEW in the settings: on, off, on again, the same run going on"""
    def build(c):
        arrive(c, 0x05); progress(c); c.run(2); start_ = c.mark(); keys = []; parts = []
        for w, n in ((256, 75), (160, 80), (256, 80)):
            c.view(w); k = go_right(c, n, samples=60, look=5); parts.append(k)
            for q in k: c.run(2, q)
        c.view(256); c.back(start_); c.keys = parts
    f, parts = start('01', build); c = Core(f); r = Rig(b, c, '01', ls={'sd.mapZoom': 2}); m = Menu(b); r.warm(3)
    down = ['down'] * 2 + ['ok', 'ok'] + ['down'] * 4 + ['ok']          # SETTINGS (the third row since 0.60), DISPLAY, WIDE VIEW
    r.film(parts[0]); r.mark('off'); menu_visit(r, m, down); c.view(160); r.film(parts[1])
    r.mark('on'); menu_visit(r, m, down); c.view(256); r.film(parts[2])
    r.p.errors += m.errors; m.close(); r.done(still=40)


def c02(b):
    """Scarecrow Field's end into Spiderwood Forest"""
    def build(c):
        arrive(c, 0x02); progress(c); x0, w = c.w(0xC9E9), c.w(0xC9F4) + 159
        c.run(2); put(c, x0 + w - 250, 400, 120); progress(c); c.run(2); field = c.room()
        def score(c):
            if c.state() not in (0, 2, 5): return 0
            q = c.room(); return (c.w(0xD034) if q == field else 20000 + (c.w(0xD034) if q[:2] == (0x66, 0x40) else 0)) + 25 * c.peek(0xCA80)
        c.keys = plan(c, 280, score, ['RB', 'RB', 'RBA', 'R', 'RA'])
    f, keys = start('02', build); c = Core(f); r = Rig(b, c, '02')
    here = c.mark(); c.load(WORK + '/st/w06.st'); c.run(30); r.warm(3)          # the forest was drawn on an earlier visit
    c.back(here); c.run(0); r.warm(3); r.film(keys[:205]); r.tap(*MAP); r.film(keys[205:])
    w = [rig.Image.open('%s/g%04d.png' % (r.dir, i)).width for i in range(r.n)]; odd = [i for i, x in enumerate(w) if x != 256]      # the app's borders flash for 3 of these in the black
    r.done(still=.9, cut=[[odd[0] - 1, odd[-1] + 1]] if odd and len(odd) < 12 else [])


def c03(b):
    def build(c): arrive(c, 0x02); progress(c); c.poke(0xCA82, 20); c.poke(0xCA80, 14); put(c, 2597, 303, 100); c.run(2)
    f, keys = start('03', build); c = Core(f); r = Rig(b, c, '03', ls={'sd.mapZoom': 2}); r.warm(4)
    r.film((12, '')); r.tap(*side(r, 'items')); r.film((50, '')); r.tap(*CARD); r.film((8, ''))
    for _ in range(60):
        r.frame('R')
        if c.state() != 2: break
    r.mark('hooray'); r.film((14, ''))
    for _ in range(30):                                    # what she says, read with B
        r.film((2, 'B')); r.film((5, ''))
        if c.state() == 2: break
    r.mark('got'); r.film((26, '')); r.tap(*side(r, 'items')); r.film((66, '')); r.done(still=45)


def c04(b):
    """Risky Boots in her hideout: the best stretch of a planned fight, with 15 of her 25 hits already counted"""
    def build(c):
        d = json.load(open(WORK + '/st/riskylong_13.json')); c.load(WORK + '/st/risky0.st')
        for k in d['keys'][:168]: c.run(2, k)
        progress(c, hearts=7); c.poke(0xCABA, 1, 1, 1, 1)     # with the Cuff: only its charged dash hurts her
        c.poke(0xD000 + 2 * 0x7E + 0x6A, 15); c.keys = d['keys'][168:168 + 272]      # 15 of her 25 hits on the counter
    f, keys = start('04', build); c = Core(f); r = Rig(b, c, '04'); r.warm(3); r.film(keys); r.done(still=225)


def c05(b):
    """Select: the dance list; the Harpy's two steps on the beat; away"""
    def build(c):
        arrive(c, 0x0E); progress(c); c.run(60); here = c.mark(); seq = [''] * 264
        for k in range(4): seq[36 + k] = 'E'
        for k in range(3): seq[54 + k] = 'D'; seq[118 + k] = 'B'
        for k in seq: c.run(1, k)
        c.run(34)
        def score(c): return c.w(0xD034) + 25 * c.peek(0xCA80) - abs(c.w(0xD037) - 1668) * .8
        fly = plan(c, 110, score, ['R', 'RA', 'R'], n=6, look=5, samples=50); c.back(here); c.keys = [seq + [''] * 34, fly]
    f, (seq, fly) = start('05', build); c = Core(f); r = Rig(b, c, '05'); r.warm(3)
    for k in range(0, len(seq), 2): r.frame2(seq[k], seq[k + 1])
    r.film(fly); r.done(still=.33)


def c06(b):
    """SHANTAE tab: a vial equipped and drunk, then a Flash Bolt for a naga"""
    use = ['U', 'U', 'UB', 'UB', 'UB', '']
    def build(c):
        arrive(c, 0x1E); progress(c); c.poke(0xCA84, 11); c.poke(0xCA80, 5); c.run(2); here = c.mark()
        c.run(60); c.poke(0xCA84, 2); c.run(30)
        for k in use: c.run(2, k)
        c.run(90); c.poke(0xCA84, 9); m0 = c.mark(); run = go_right(c, 130, samples=60, look=5); got = None
        for n in range(20, 130, 2):                        # where in that run does one Flash Bolt take the naga out?
            c.back(m0)
            for k in run[:n]: c.run(2, k)
            c.run(16); z = c.mark(); a0 = {q[0] for q in c.nodes() if q[2] == 0x23 and 20 < q[4] - c.w(0xD034) < 150}
            for k in use: c.run(2, k)
            c.run(50); a1 = {q[0] for q in c.nodes() if q[2] == 0x23}
            if a0 - a1 and c.peek(0xCA80) == c.peek(0xCA82): got = n; break
        c.back(m0)
        for k in run[:got]: c.run(2, k)
        c.run(16)
        for k in use: c.run(2, k)
        c.run(56); g0 = c.w(0xCA7D)
        gem = plan(c, 62, lambda c: 60 * (c.w(0xCA7D) - g0) + 25 * c.peek(0xCA80) + .3 * c.w(0xD034), ['R', 'RB', 'RA', 'RBA', ''], n=6, look=6, samples=90, tail=12)
        for k in gem: c.run(2, k)
        print('06: naga after', got, 'gems', g0, c.w(0xCA7D), flush=True); c.back(here); c.keys = [run[:got], gem]
    f, (run, gem) = start('06', build); c = Core(f); r = Rig(b, c, '06', tab='status'); r.warm(3)
    r.film((14, '')); r.tap(*item(2)); r.film((16, '')); r.film((15, '')); r.film(use); r.mark('drunk'); r.film((30, '')); r.tap(*item(9)); r.film((15, ''))
    r.film(run); r.film((8, '')); r.film(use); r.mark('zap'); r.film((28, '')); r.film(gem); r.film((12, '')); r.done(still=.72)


def c07(b):
    """Water Town's Item Shop: the boot and the sash, bought"""
    def build(c):
        c.load(WORK + '/st/shop_list.st'); c.run(60); progress(c, gems=780); c.poke(0xCABA, 0, 0, 0, 0); c.poke(0xCA7F, 4)
        for k in range(5): c.run(4, 'D'); c.run(14)
        c.run(40)
    f, _ = start('07', build); c = Core(f); r = Rig(b, c, '07', tab='status'); r.warm(3)
    r.film((10, ''))
    for addr, cost in ((0xCABC, 300), (0xCABB, 400)):
        want = c.w(0xCA7D) - cost; r.film((2, 'D')); r.film((10, ''))
        for _ in range(12):
            r.film((2, 'B')); r.film((8, ''))
            if c.peek(addr): break
        r.mark('%X' % addr)
        if addr == 0xCABB: r.film((42, '')); break
        while c.w(0xCA7D) > want: r.frame('')
        r.film((6, '')); r.film((2, 'B')); r.film((10, ''))
    r.done(still=.97)


def c08(b):
    def build(c):
        arrive(c, 0x1A); progress(c); dusk(c, 0x7D40); c.run(2); c.keys = go_right(c, 282, samples=50, look=5)
    f, keys = start('08', build); c = Core(f); r = Rig(b, c, '08'); r.warm(3)
    r.film(keys[:176]); r.tap(*timer(r)); r.film(keys[176:250]); r.tap(*CARD); r.film(keys[250:]); r.done(still=172)


def c09(b):
    """Ghost Forest at night: the card says the caravan's gates are past its right edge; and they are"""
    def build(c):
        arrive(c, 0x14); progress(c); put(c, 3997, 3120, 60); progress(c); nightfall(c); put(c, 3985, 3120, 60); progress(c); c.run(2); home = c.room()
        def score(c):
            if c.state() not in (0, 2, 5): return 0
            return (c.w(0xD034) if c.room() == home else 20000) + 25 * c.peek(0xCA80)
        k = plan(c, 170, score, ['RB', 'RB', 'RBA', 'R', 'RA'], samples=50); here = c.mark(); n = 0
        for q in k:
            c.run(2, q); n += 1
            if c.room() != home or c.w(0xC9FB) > 4800: break
        c.back(here); c.keys = k[:n]
    f, keys = start('09', build); c = Core(f); r = Rig(b, c, '09', ls={'sd.mapZoom': 2})
    here = c.mark(); c.load(WORK + '/st/w1D.st'); c.run(30); r.warm(2); c.back(here); r.warm(3)
    r.film((10, '')); r.tap(*timer(r)); r.film((36, '')); r.film(keys[:44]); r.tap(*CARD); r.film(keys[44:]); r.mark('edge')
    r.film((92, '')); r.done(still=.12)


def c10(b):
    """Snail Wasteland: a giant snail and a mantis, met for the first time"""
    def build(c):
        d = json.load(open(WORK + '/st/run1FR.json')); c.load(WORK + '/st/run1FR.st'); progress(c); c.poke(0xCA82, 20); c.poke(0xCA80, 20)
        for k in d[:40]: c.run(2, k)
        c.keys = d[40:300]
    f, keys = start('10', build); met = met_store(b); c = Core(f)
    r = Rig(b, c, '10', tab='list', ls={'sd.progView': 'monsters', 'sd.mon2': met}); r.warm(2)
    r.film(keys[:96]); r.tap(*cell(10)); r.film(keys[96:176]); r.tap(*cell(9)); r.film(keys[176:232]); r.tap(*cell(11)); r.film(keys[232:]); r.done(still=.95)


def met_store(b):
    """the bestiary as met on runs through other areas (the page's own record, colours and all)"""
    f = START + '/met.json'
    if os.path.exists(f): return json.load(open(f))
    c = Core(D4); p = LinkPage(b)
    for a in ('02R', '06R', '09R', '0BR', '0FR', '14R', '15R', '19R', '36R', '05R', '0ER', '1ER', '1AR', '0AR', '07R', '24R', '3AR'):
        keys = json.load(open(WORK + '/st/run%s.json' % a)); c.load(WORK + '/st/run%s.st' % a)
        for i, k in enumerate(keys):
            c.run(2, k)
            if i % 5 == 0: p.push(c.dump(), c.snap()); p.step(100)
    met = p.ev("() => JSON.parse(localStorage.getItem('sd.mon2') || '{}')"); p.close()
    for k in ('10', '11'): met.pop(k, None)                # the two the clip meets
    json.dump(met, open(f, 'w')); print('met', sorted(int(k) for k in met), flush=True); return met


def c11(b):
    """Cackle Mound: PROGRESS, the checklist's hints"""
    def build(c):
        d = json.load(open(WORK + '/st/run0AR.json')); c.load(WORK + '/st/run0AR.st'); progress(c); c.poke(0xCA82, 28); c.poke(0xCA80, 28)
        c.poke(0xCB1B, 0x78); c.poke(0xCB1C, 0xF8, 0x3F, 0x00); c.poke(0xCB39, 0x70); c.run(2); c.keys = go_right(c, 290, samples=50, look=5)
    f, keys = start('11', build); c = Core(f); r = Rig(b, c, '11', tab='list', ls={'sd.progView': 'items', 'sd.listOpen': ''}); r.warm(3)
    r.film(keys[:22]); r.tap(*prow(0)); r.film(keys[22:80]); r.tap(150, 160); r.film(keys[80:125]); r.tap(*prow(0)); r.film(keys[125:135]); r.tap(*prow(3)); r.film(keys[135:195]); r.tap(*prow(3)); r.film(keys[195:203])
    r.tap(*prow(2)); r.film(keys[203:268]); r.done(still=62)


def c12(b):
    """Archer Forest: the settings' LAYOUT, SINGLE SCREEN, and Link's panel over the game"""
    def build(c):
        d = json.load(open(WORK + '/st/run15R.json')); c.load(WORK + '/st/run15R.st'); progress(c); c.run(2); c.keys = go_right(c, 290, samples=50, look=5)
    f, keys = start('12', build); c = Core(f); r = Rig(b, c, '12'); m = Menu(b); r.warm(3)
    panel = LinkPage(b, size=(624, 468), dpr=2.30625, panel=True); dark = rig.Image.new('RGB', (320, 240), (0, 0, 0))
    for _ in range(40): panel.push(c.dump(), r.snap); panel.step(100)
    r.film(keys[:62]); r.mark('menu'); menu_visit(r, m, ['down'] * 2 + ['ok', 'down', 'ok', 'ok'], gap=4, hold=20, low=dark)       # SETTINGS (third row since 0.60), SCREENS, LAYOUT: SINGLE SCREEN
    S = 4 / 2.30625                                        # a page pixel of the panel, in CSS pixels
    k = 62; taps = []
    plan_ = {40: 'open', 78: ('tap', 250, 260), 112: ('tap', 60, 260), 150: 'shut'}; opened = shut = None
    for i in range(190):
        a = plan_.get(i)
        if a == 'open': opened = i; taps.append((i, TW - AW // 2, 540))
        elif a == 'shut': shut = i; taps.append((i, TW - PW - AW // 2, 540))
        r.game(keys[k] if k < len(keys) else '', 2); k += 1
        panel.push(c.dump(), r.snap)
        if isinstance(a, tuple):
            taps.append((i, TW - PW + a[1] * 4, a[2] * 4)); panel.pg.mouse.click(a[1] * S, a[2] * S)
        panel.step()
        t = 0 if opened is None else ease(min(1, (i - opened) / 8)) if shut is None else 1 - ease(min(1, (i - shut) / 8))
        s = single(top_screen(c.pic(), r.theme), t, panel.canvas() if t > 0 else None)
        for ti, x, y in taps:
            if ti <= i < ti + 11: s = disc(s, x, y, i - ti)
        r.shoot(s, dark)
    r.p.errors += m.errors + panel.errors; m.close(); panel.close(); r.done(still=.8)


STROKES = {'S': [[(9, 4), (7, 1), (4, 0), (1, 2), (1, 5), (4, 8), (8, 11), (9, 15), (6, 19), (2, 19), (0, 16)]], 'h': [[(0, 0), (0, 10), (0, 20)], [(0, 13), (3, 9), (6, 9), (8, 12), (8, 20)]],
           'a': [[(8, 11), (5, 9), (2, 10), (0, 14), (1, 18), (4, 20), (7, 17), (8, 10), (8, 17), (10, 20)]], 'n': [[(0, 9), (0, 20)], [(0, 13), (3, 9), (6, 10), (7, 13), (7, 20)]],
           't': [[(4, 2), (4, 17), (6, 20), (9, 18)], [(0, 8), (9, 8)]], 'e': [[(0, 14), (8, 14), (8, 11), (5, 9), (2, 10), (0, 14), (1, 18), (4, 20), (8, 18)]]}
def c13(b):
    """The credits, and the ending card signed (with a made-up hand, not anyone's name)"""
    def build(c): c.load(D4); c.run(2)
    f, _ = start('13', build); c = Core(WORK + '/st/w3E.st')
    stats = {'t': int(5.4 * 3600 * 59.7275), 'gemsIn': 6120, 'gemsOut': 5480, 'items': 63, 'hearts': 410, 'deaths': 4, 'dances': 188, 'nights': 64, 'since': int((T0.timestamp() - 12 * 86400) * 1000)}
    r = Rig(b, c, '13', ls={'sd.stats': stats, 'sd.mon2': met_store(b)})
    for _ in range(80): r.game('', 2)                      # the borders take the hideout's tiles, as they do before an ending
    c.load(f); progress(c); c.poke(0xCA82, 40); c.poke(0xCA80, 40); c.poke(0xCA8B, 12); c.poke(0xCB1C, 0xF8, 0xFF, 0xFF, 0x07); c.poke(0xCB38, 0xF0, 0xF0, 0xFF, 0x07); c.poke(0xCABA, 1, 1, 1, 1)
    c.warp(0x3F); c.run(330); r.warm(3); r.film((46, ''))
    x = 52
    for ch in 'Shantae':
        s = 2.5 if ch == 'S' else 2.3
        for st in STROKES[ch]:
            pts = [(x + px * s, 190 - (20 - py) * s * (1.15 if ch == 'S' else 1)) for px, py in st]
            r.down(*pts[0]); r.film((1, ''))
            for p in pts[1:]: r.move(*p); r.film((1, ''))
            r.up(); r.film((1, ''))
        x += (34 if ch in 'Sh' else 31) * 1.0
    r.film((14, '')); r.tap(284, 218); r.mark('saved'); r.film((60, '')); r.done(still=.97)


def waiting(b):
    """the Link's waiting screen (no game yet), for the reel's title card"""
    p = LinkPage(b)
    for _ in range(12): p.step(100)
    p.canvas().save(FILMS + '/waiting.png'); p.close()


def one(k):
    try: with_browser(globals()['c' + k] if k != 'waiting' else waiting); return k, 'ok'
    except Exception:
        import traceback; return k, traceback.format_exc()[-1500:]


if __name__ == '__main__':
    ks = sys.argv[1:] or ['waiting', '10'] + [k for k in sorted(TITLES) if k != '10']      # 10 first: 13 uses its bestiary
    if len(ks) == 1: print('clip', *one(ks[0]), flush=True)
    else:                                                  # one process a clip: the core holds one game
        if '10' in ks and not os.path.exists(START + '/met.json'): subprocess.call([sys.executable, os.path.abspath(__file__), '10']); ks.remove('10')
        ps = {k: subprocess.Popen([sys.executable, os.path.abspath(__file__), k]) for k in ks}
        for k, p in ps.items(): p.wait()
