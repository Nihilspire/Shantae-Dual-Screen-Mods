"""The showcase clips: what happens in the game (the pad only; Shantae is put at the clip's start beforehand) and what's tapped on
the Link. WSL python3:   python3 duo_film.py [01 04 ...]     films into /home/claude/work/duo/film/<clip>/ (duo_rig.py); duo_make.py puts them together.
The clips, their order and their words are in duo_titles.py (REEL). Start states and planned pad runs are kept in
/home/claude/work/duo/start under their own names (01-14 from the Nov 2026 reel, words for the Dec 2026 ones); delete one to plan it again.
Several clips: DUO_JOBS (3) at a time, each `nice -n 19 taskset -c 0-3` (filming all at once lagged the PC)."""
import os, sys, json, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duo_rig as rig
from duo_rig import Core, Rig, LinkPage, Menu, plan, top_screen, single, disc, ease, png_url, with_browser, WORK, FILMS, T0, TW, PW, AW
from duo_titles import REEL, FUNCS
START = WORK + '/start'; os.makedirs(START, exist_ok=True)
D4 = '/home/claude/work/st/d4.st'                          # the debug game: the base of every start state

# ---------- the Link page at 320x240: where things are (LINK BUTTONS NORMAL)
TAB = {'status': (48, 232), 'world': (145, 232), 'list': (242, 232)}
VIEW = {'items': (50, 20), 'monsters': (123, 20), 'story': (196, 20), 'stats': (269, 20)}
MAP, CARD = (235, 160), (150, 60)
GEAR, FF = (304, 8), (306, 232)                            # the corner gear, the tab bar's FF cell
def item(i): return (94 + 35 * (i % 6) + 12, 47 + 20 * (i // 6) + 9)
def prow(i): return (120, 55 + 13 * i)                     # PROGRESS > ITEMS rows
def cell(k): return (14 + (k % 7) * 41 + 20, 48 + (k // 7) * 40 + 20)      # PROGRESS > MONSTERS
def side(r, key):
    """the map's side buttons, top to bottom as map.js stacks them"""
    n = r.p.ev("() => { var P = { x: 14, y: 14, w: 292, h: 196 }, c = document.createElement('canvas').getContext('2d'); var o = ShantaeMap.draw(c, P, GbGfx, {}, function () { return null; }); return o.side.map(function (b) { return [b.key, b.x + b.w / 2, b.y + b.h / 2]; }); }")
    hit = [(x, y) for k, x, y in n if k == key]
    if not hit: raise RuntimeError('no %s button beside the map (%s)' % (key, ' '.join(k for k, x, y in n)))
    return hit[0]
def timer(r):
    t = r.p.ev('() => ShantaeMap.title()') or 'MAP'; mx = (312 - 64) // 8 - 12 - 3; n = len(t) if len(t) <= mx else mx
    return 4 + 12 + n * 8 + 24 + 48, 8
def tabs_at(r):
    """the middles of the three tabs, at any LINK BUTTONS size (the page marks the bar for its tour)"""
    x, y, w, h = r.p.tour()['box']['tabs']; return [(round(x + w * (j + .5) / 3), round(y + h / 2)) for j in range(3)]
def ms(t): return int(t.timestamp() * 1000)               # a time on the page's clock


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


# start states other clips load too (the save states clip's slots)
def b05(c):
    """Mount Pointy: Select, the Harpy's two steps on the beat, and a flight planned after it"""
    arrive(c, 0x0E); progress(c); c.run(60); here = c.mark(); seq = [''] * 264
    for k in range(4): seq[36 + k] = 'E'
    for k in range(3): seq[54 + k] = 'D'; seq[118 + k] = 'B'
    for k in seq: c.run(1, k)
    c.run(34)
    def score(c): return c.w(0xD034) + 25 * c.peek(0xCA80) - abs(c.w(0xD037) - 1668) * .8
    fly = plan(c, 110, score, ['R', 'RA', 'R'], n=6, look=5, samples=50); c.back(here); c.keys = [seq + [''] * 34, fly]


def b09(c):
    """Ghost Forest at night, by its right edge, and a run out of it"""
    arrive(c, 0x14); progress(c); put(c, 3997, 3120, 60); progress(c); nightfall(c); put(c, 3985, 3120, 60); progress(c); c.run(2); home = c.room()
    def score(c):
        if c.state() not in (0, 2, 5): return 0
        return (c.w(0xD034) if c.room() == home else 20000) + 25 * c.peek(0xCA80)
    k = plan(c, 170, score, ['RB', 'RB', 'RBA', 'R', 'RA'], samples=50); here = c.mark(); n = 0
    for q in k:
        c.run(2, q); n += 1
        if c.room() != home or c.w(0xC9FB) > 4800: break
    c.back(here); c.keys = k[:n]


def b12(c):
    """Archer Forest, a run right"""
    c.load(WORK + '/st/run15R.st'); progress(c); c.run(2); c.keys = go_right(c, 290, samples=50, look=5)


# ---------- the pause menu over the top screen
def link_sets(r, m):
    """what MainActivity does when a setting the Link page reads changes: LINK BUTTONS lays the page out again (onLayout)"""
    for key, v in m.sets():
        if key == 'linkButtons':
            r.p.ev('v => { window.__buttons = v; window.onLayout && onLayout(); }', int(v)); r.log.append(('linkButtons', int(v), r.n))


def menu_visit(r, m, presses, gap=3, hold=14, low=None):
    """the pause menu over the top screen: the pad's presses (a press, or (press, frames after it)), a look at what changed, and
    B back to the game; the Link goes on below (the game stands still). low: a picture for the lower screen instead, from the last press on"""
    m.open()
    def show(n, l=None):
        for _ in range(n):
            m.step(); r.p.push(r.c.dump(), r.snap); r.p.step(); r.shoot(m.pic(), l)
    show(gap)
    for i, k in enumerate(presses):
        k, g = k if isinstance(k, tuple) else (k, gap)
        m.press(k); link_sets(r, m); show(g, low if i == len(presses) - 1 else None)
    show(hold, low)
    for _ in range(2): m.press('back'); show(gap, low)       # DISPLAY or SCREENS, SETTINGS, PAUSE; the third B goes back to the game
    m.press('back')


def preroll(r, keys):
    """the game and the page going on before the clip's first frame (not filmed)"""
    for k in keys: r.game(k, 2); r.p.push(r.c.dump(), r.snap); r.p.step()


# ---------- the clips (each films clip number k; start states keep their own names)
def clip_wide(b, k):
    """WIDE VIEW in the settings: on, off, on again, the same run going on"""
    def build(c):
        arrive(c, 0x05); progress(c); c.run(2); start_ = c.mark(); keys = []; parts = []
        for w, n in ((256, 75), (160, 80), (256, 80)):
            c.view(w); q = go_right(c, n, samples=60, look=5); parts.append(q)
            for s in q: c.run(2, s)
        c.view(256); c.back(start_); c.keys = parts
    f, parts = start('01', build); c = Core(f); r = Rig(b, c, k, ls={'sd.mapZoom': 2}); m = Menu(b); r.warm(3)
    down = ['down'] * 2 + ['ok', 'ok'] + ['down'] * 4 + ['ok']          # SETTINGS (the third row since 0.60), DISPLAY, WIDE VIEW
    r.film(parts[0]); r.mark('off'); menu_visit(r, m, down); c.view(160); r.film(parts[1])
    r.mark('on'); menu_visit(r, m, down); c.view(256); r.film(parts[2])
    r.p.errors += m.errors; m.close(); r.done(still=40)


def clip_follow(b, k):
    """Scarecrow Field's end into Spiderwood Forest"""
    def build(c):
        arrive(c, 0x02); progress(c); x0, w = c.w(0xC9E9), c.w(0xC9F4) + 159
        c.run(2); put(c, x0 + w - 250, 400, 120); progress(c); c.run(2); field = c.room()
        def score(c):
            if c.state() not in (0, 2, 5): return 0
            q = c.room(); return (c.w(0xD034) if q == field else 20000 + (c.w(0xD034) if q[:2] == (0x66, 0x40) else 0)) + 25 * c.peek(0xCA80)
        c.keys = plan(c, 280, score, ['RB', 'RB', 'RBA', 'R', 'RA'])
    f, keys = start('02', build); c = Core(f); r = Rig(b, c, k)
    here = c.mark(); c.load(WORK + '/st/w06.st'); c.run(30); r.warm(3)          # the forest was drawn on an earlier visit
    c.back(here); c.run(0); r.warm(3); r.film(keys[:205]); r.tap(*MAP); r.film(keys[205:])
    w = [rig.Image.open('%s/g%04d.png' % (r.dir, i)).width for i in range(r.n)]; odd = [i for i, x in enumerate(w) if x != 256]      # the app's borders flash for 3 of these in the black
    r.done(still=.9, cut=[[odd[0] - 1, odd[-1] + 1]] if odd and len(odd) < 12 else [])


def clip_states(b, k):
    """Scarecrow Field, three slots saved on earlier days (made-up times, real states and pictures): SAVE on the empty fourth
    saves at once; LOAD on the second asks SURE?, and the second tap takes the game to that night in Ghost Forest, LOADED SLOT 2
    on the game screen; the gear back to the map, now Ghost Forest's"""
    def build(c): arrive(c, 0x02); progress(c); c.run(2); c.keys = go_right(c, 130, samples=50, look=5)
    f, keys = start('states', build)
    S = {1: (start('12', b12)[0], T0 - datetime.timedelta(days=4, hours=1, minutes=38)), 2: (start('09', b09)[0], T0 - datetime.timedelta(hours=22, minutes=20)),
         3: (start('05', b05)[0], T0 - datetime.timedelta(minutes=55))}
    night = json.load(open(S[2][0].replace('.st', '.json')))
    c = Core(f); r = Rig(b, c, k)
    here = c.mark(); c.load(S[2][0]); c.run(30); r.warm(2); c.back(here); r.warm(3)      # Ghost Forest's map read on an earlier visit
    for n, (st, t) in S.items(): r.slot(n, st, ms(t))
    r.film(keys[:20]); r.tap(*GEAR); r.mark('options'); r.film(keys[20:50])
    r.p.ev('u => { window.__lastPic = u; }', png_url(c.pic())); r.tap_word('SAVE', nth=3); r.mark('saved'); r.film(keys[50:95])
    r.tap_word('LOAD', nth=1); r.mark('armed'); r.film(keys[95:125])
    r.tap_word('SURE?'); r.mark('load'); r.film(night[:40]); r.tap(*GEAR); r.mark('map'); r.film(night[40:110])
    r.done(still=r.marks['armed'] + 12)


def clip_launch(b, k):
    """The app's first page, no game yet (the Link screen below on its waiting picture since the app started): CONTINUE, and the game
    goes on from the place the app saved when it was last left (MainActivity.startGame(true): auto.st, the menu closed, the Link's
    onSession), Waterfall Lake; the Link wakes to its map"""
    def build(c): arrive(c, 0x09); progress(c); c.run(2); c.keys = go_right(c, 250, samples=50, look=5)
    f, keys = start('launch', build); c = Core(f); xs = xs_of(c, keys[:220]); r = Rig(b, c, k); m = Menu(b, mode='launcher')
    for _ in range(12): r.p.step(100)
    m.open(); m.step(); rows = m.words()
    for _ in range(44): m.step(); r.p.step(); r.shoot(m.pic())
    r.mark('continue'); m.press('ok'); m.step(); went = m.pg.evaluate('() => window.__started')
    if went != 'continue': raise RuntimeError('the launcher\'s first row started %r (%s)' % (went, ' | '.join(rows)))
    r.p.ev('() => { window.onSession && onSession(); }')
    r.film(keys[:220]); r.p.errors += m.errors; m.close()
    r.done(still=36, log=[('launcher', rows), ('started', went), ('x every 15', xs[::15]), ('longest standing', standing(xs))])


def clip_tour(b, k):
    """Spiderwood Forest, the tour not seen yet: after 3 s of play it starts by itself; NEXT through every step (the game going on
    under it), then DONE and the map as it was"""
    def build(c): arrive(c, 0x06); progress(c); c.run(2); c.keys = go_right(c, 420, samples=50, look=5)
    f, keys = start('tour', build); c = Core(f); r = Rig(b, c, k, toured=False); r.warm(3)
    pre = 62; preroll(r, keys[:pre]); at = [pre]
    def go(n): r.film(keys[at[0]:at[0] + n]); at[0] += n
    for _ in range(90):
        go(1)
        if (r.p.tour() or {}).get('card'): break
    r.mark('tour'); seen = []
    for s in range(14):
        card = r.p.tour()['card']; seen.append(card['id']); go(42 if s == 0 else 26)
        card = r.p.tour()['card']; _, x, y, w, h = card['buttons'][1]; r.tap(x + w / 2, y + h / 2)
        if r.p.tour()['at'] < 0: break
    r.mark('done'); go(18); r.done(still=r.marks['tour'] + 70, log=seen)


def xs_of(c, keys):
    """where she is (x) after each entry of a planned run; the game left as it was"""
    here = c.mark(); xs = []
    for q in keys: c.run(2, q); xs.append(c.w(0xD034))
    c.back(here); return xs


def stall(c, keys):
    """the most entries of a planned run in which she gets no more than 24 px further right (a wall she can't get past)"""
    xs = xs_of(c, keys); worst = 0
    for i, x in enumerate(xs):
        j = next((j for j in range(i, len(xs)) if xs[j] > x + 24), len(xs)); worst = max(worst, j - i)
    return worst, xs[-1] - xs[0]


def standing(xs, px=4):
    """the most entries in a row she stays within px of where they began (standing, or stuck)"""
    best = 0
    for i in range(len(xs)):
        j = i
        while j < len(xs) and abs(xs[j] - xs[i]) <= px: j += 1
        best = max(best, j - i)
    return best


def till_stuck(c, keys, px=24, n=24):
    """the run up to where she stops getting further right; from there she stands (rather than jump at a wall)"""
    xs = xs_of(c, keys)
    for i, x in enumerate(xs):
        if i + n <= len(xs) and max(xs[i:i + n]) <= x + px: return keys[:i] + [''] * (len(keys) - i), i
    return keys, len(keys)


def clip_fast(b, k):
    """FF on the tab bar, three game frames to each one (the app's fast-forward, sound off), then back to normal: the first
    place where a planned run goes right all the way (Mens Desert has a wall at x 767 she doesn't get past)"""
    def build(c):
        for m in (0x0F, 0x08, 0x02):                     # Goblin Forest, Gecko Match, Scarecrow Field
            arrive(c, m); progress(c); c.run(2); keys = go_right(c, 470, samples=50, look=5); s, far = stall(c, keys)
            print('fast: warp %02X stall %d entries, %d px' % (m, s, far), flush=True)
            if s <= 40: c.keys = keys; return
            c.load(D4)
        raise RuntimeError('no clear run for the FF clip')
    f, keys = start('fast', build); c = Core(f); r = Rig(b, c, k); r.warm(3)
    i = r.run_plan(keys[:45]); x0 = c.w(0xD034); r.tap(*FF); r.mark('ff')
    i += r.run_plan(keys[i:i + 360]); x1 = c.w(0xD034); r.tap(*FF); r.mark('normal')
    i += r.run_plan(keys[i:i + 45])
    r.done(still=r.marks['ff'] + 40, log=[('x at FF', x0), ('x at normal', x1), ('entries', i)])


def clip_sizes(b, k):
    """Rain Storm River: SETTINGS > SCREENS > LINK BUTTONS, NORMAL to LARGE to LARGER, the Link's bar growing under the menu; then
    its big tabs tapped"""
    def build(c): arrive(c, 0x0D); progress(c); c.run(2); c.keys = go_right(c, 200, samples=50, look=5)
    f, keys = start('sizes', build); c = Core(f); r = Rig(b, c, k); m = Menu(b); r.warm(3)
    r.film(keys[:24]); r.mark('menu')
    menu_visit(r, m, ['down', 'down', 'ok', 'down', 'ok', 'down', ('ok', 26), ('ok', 32)], gap=4, hold=4)     # SETTINGS, SCREENS, LINK BUTTONS twice
    r.mark('back'); r.film(keys[24:36]); t = tabs_at(r)
    r.tap(*t[0]); r.mark('shantae'); r.film(keys[36:78]); r.tap(*tabs_at(r)[2]); r.mark('progress'); r.film(keys[78:118])
    r.tap(*tabs_at(r)[1]); r.mark('map'); r.film(keys[118:150])
    r.p.errors += m.errors; m.close(); r.done(still=r.marks['shantae'] + 20)


def clip_doors(b, k):
    """Scuttle Town: DOORS names the street's doors, the one she's at in gold and the way out in teal; WAYS, where the town leads"""
    def build(c): arrive(c, 0x04); progress(c); c.run(60)
    f, _ = start('doors', build); c = Core(f); r = Rig(b, c, k); r.warm(3)
    r.film((12, 'R')); r.tap(*side(r, 'doors')); r.mark('doors'); at = []
    last = c.peek(0xCBD6)
    for i in range(150):                                   # along the street; a short stop at each door she comes to
        r.frame('R'); d = c.peek(0xCBD6)
        if d and d != last: at.append((r.n, d)); r.film((14, ''))
        last = d
        if r.n >= 160: break
    r.tap(*CARD); r.film((8, 'R')); r.tap(*side(r, 'ways')); r.mark('ways'); r.film((70, 'R'))
    r.done(still=r.marks['doors'] + 40, log=at)


def clip_items(b, k):
    """Scarecrow Field: ITEMS, the heart holder still to collect, then got"""
    def build(c): arrive(c, 0x02); progress(c); c.poke(0xCA82, 20); c.poke(0xCA80, 14); put(c, 2597, 303, 100); c.run(2)
    f, keys = start('03', build); c = Core(f); r = Rig(b, c, k, ls={'sd.mapZoom': 2}); r.warm(4)
    r.film((12, '')); r.tap(*side(r, 'items')); r.film((50, '')); r.tap(*CARD); r.film((8, ''))
    for _ in range(60):
        r.frame('R')
        if c.state() != 2: break
    r.mark('hooray'); r.film((14, ''))
    for _ in range(30):                                    # what she says, read with B
        r.film((2, 'B')); r.film((5, ''))
        if c.state() == 2: break
    r.mark('got'); on = go_right(c, 92, samples=40, look=5)       # and on her way, the card saying so
    r.film(on[:26]); r.tap(*side(r, 'items')); r.film(on[26:]); r.done(still=45)


def clip_boss(b, k):
    """Risky Boots in her hideout: the best stretch of a planned fight, with 15 of her 25 hits already counted"""
    def build(c):
        d = json.load(open(WORK + '/st/riskylong_13.json')); c.load(WORK + '/st/risky0.st')
        for q in d['keys'][:168]: c.run(2, q)
        progress(c, hearts=7); c.poke(0xCABA, 1, 1, 1, 1)     # with the Cuff: only its charged dash hurts her
        c.poke(0xD000 + 2 * 0x7E + 0x6A, 15); c.keys = d['keys'][168:168 + 272]      # 15 of her 25 hits on the counter
    f, keys = start('04', build); c = Core(f); r = Rig(b, c, k); r.warm(3); r.film(keys); r.done(still=225)


def clip_dances(b, k):
    """Select: the dance list; the Harpy's two steps on the beat; away"""
    f, (seq, fly) = start('05', b05); c = Core(f); r = Rig(b, c, k); r.warm(3)
    for i in range(0, len(seq), 2): r.frame2(seq[i], seq[i + 1])
    r.film(fly); r.done(still=.33)


def clip_equip(b, k):
    """SHANTAE tab: a vial equipped and drunk, then a Flash Bolt for a naga"""
    use = ['U', 'U', 'UB', 'UB', 'UB', '']
    def build(c):
        arrive(c, 0x1E); progress(c); c.poke(0xCA84, 11); c.poke(0xCA80, 5); c.run(2); here = c.mark()
        c.run(60); c.poke(0xCA84, 2); c.run(30)
        for q in use: c.run(2, q)
        c.run(90); c.poke(0xCA84, 9); m0 = c.mark(); run = go_right(c, 130, samples=60, look=5); got = None
        for n in range(20, 130, 2):                        # where in that run does one Flash Bolt take the naga out?
            c.back(m0)
            for q in run[:n]: c.run(2, q)
            c.run(16); z = c.mark(); a0 = {q[0] for q in c.nodes() if q[2] == 0x23 and 20 < q[4] - c.w(0xD034) < 150}
            for q in use: c.run(2, q)
            c.run(50); a1 = {q[0] for q in c.nodes() if q[2] == 0x23}
            if a0 - a1 and c.peek(0xCA80) == c.peek(0xCA82): got = n; break
        c.back(m0)
        for q in run[:got]: c.run(2, q)
        c.run(16)
        for q in use: c.run(2, q)
        c.run(56); g0 = c.w(0xCA7D)
        gem = plan(c, 62, lambda c: 60 * (c.w(0xCA7D) - g0) + 25 * c.peek(0xCA80) + .3 * c.w(0xD034), ['R', 'RB', 'RA', 'RBA', ''], n=6, look=6, samples=90, tail=12)
        for q in gem: c.run(2, q)
        print('06: naga after', got, 'gems', g0, c.w(0xCA7D), flush=True); c.back(here); c.keys = [run[:got], gem]
    f, (run, gem) = start('06', build); c = Core(f); r = Rig(b, c, k, tab='status'); r.warm(3)
    r.film((14, '')); r.tap(*item(2)); r.film((16, '')); r.film((15, '')); r.film(use); r.mark('drunk'); r.film((30, '')); r.tap(*item(9)); r.film((15, ''))
    r.film(run); r.film((8, '')); r.film(use); r.mark('zap'); r.film((28, '')); r.film(gem); r.film((12, '')); r.done(still=.72)


def clip_gear(b, k):
    """Water Town's Item Shop: the boot and the sash, bought"""
    def build(c):
        c.load(WORK + '/st/shop_list.st'); c.run(60); progress(c, gems=780); c.poke(0xCABA, 0, 0, 0, 0); c.poke(0xCA7F, 4)
        for i in range(5): c.run(4, 'D'); c.run(14)
        c.run(40)
    f, _ = start('07', build); c = Core(f); r = Rig(b, c, k, tab='status'); r.warm(3)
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


def clip_dusk(b, k):
    """Ladies Desert near dusk: the map's timer, the night card, and night falling on both screens"""
    def build(c):
        arrive(c, 0x1A); progress(c); dusk(c, 0x7D40); c.run(2); c.keys = go_right(c, 282, samples=50, look=5)
    f, keys = start('08', build); c = Core(f); r = Rig(b, c, k); r.warm(3)
    r.film(keys[:176]); r.tap(*timer(r)); r.film(keys[176:250]); r.tap(*CARD); r.film(keys[250:]); r.done(still=172)


def clip_caravan(b, k):
    """Ghost Forest at night: the card says the caravan's gates are past its right edge; and they are"""
    f, keys = start('09', b09); c = Core(f); r = Rig(b, c, k, ls={'sd.mapZoom': 2})
    here = c.mark(); c.load(WORK + '/st/w1D.st'); c.run(30); r.warm(2); c.back(here); r.warm(3)
    r.film((10, '')); r.tap(*timer(r)); r.film((36, '')); r.film(keys[:44]); r.tap(*CARD); r.film(keys[44:]); r.mark('edge')
    r.film((92, '')); r.done(still=.12)


def clip_meet(b, k):
    """Snail Wasteland: a giant snail and a mantis, met for the first time"""
    def build(c):
        d = json.load(open(WORK + '/st/run1FR.json')); c.load(WORK + '/st/run1FR.st'); progress(c); c.poke(0xCA82, 20); c.poke(0xCA80, 20)
        for q in d[:40]: c.run(2, q)
        c.keys = d[40:300]
    f, keys = start('10', build); met = met_store(b); c = Core(f)
    r = Rig(b, c, k, tab='list', ls={'sd.progView': 'monsters', 'sd.mon2': met}); r.warm(2)
    r.film(keys[:96]); r.tap(*cell(10)); r.film(keys[96:176]); r.tap(*cell(9)); r.film(keys[176:232]); r.tap(*cell(11)); r.film(keys[232:]); r.done(still=.95)


def met_store(b):
    """the bestiary as met on runs through other areas (the page's own record, colours and all)"""
    f = START + '/met.json'
    if os.path.exists(f): return json.load(open(f))
    c = Core(D4); p = LinkPage(b)
    for a in ('02R', '06R', '09R', '0BR', '0FR', '14R', '15R', '19R', '36R', '05R', '0ER', '1ER', '1AR', '0AR', '07R', '24R', '3AR'):
        keys = json.load(open(WORK + '/st/run%s.json' % a)); c.load(WORK + '/st/run%s.st' % a)
        for i, q in enumerate(keys):
            c.run(2, q)
            if i % 5 == 0: p.push(c.dump(), c.snap()); p.step(100)
    met = p.ev("() => JSON.parse(localStorage.getItem('sd.mon2') || '{}')"); p.close()
    for q in ('10', '11'): met.pop(q, None)                # the two the clip meets
    json.dump(met, open(f, 'w')); print('met', sorted(int(q) for q in met), flush=True); return met


def clip_hints(b, k):
    """Cackle Mound: PROGRESS, the checklist's hints"""
    def build(c):
        d = json.load(open(WORK + '/st/run0AR.json')); c.load(WORK + '/st/run0AR.st'); progress(c); c.poke(0xCA82, 28); c.poke(0xCA80, 28)
        c.poke(0xCB1B, 0x78); c.poke(0xCB1C, 0xF8, 0x3F, 0x00); c.poke(0xCB39, 0x70); c.run(2); c.keys = go_right(c, 290, samples=50, look=5)
    f, keys = start('11', build); c = Core(f); r = Rig(b, c, k, tab='list', ls={'sd.progView': 'items', 'sd.listOpen': ''}); r.warm(3)
    r.film(keys[:22]); r.tap(*prow(0)); r.film(keys[22:80]); r.tap(150, 160); r.film(keys[80:125]); r.tap(*prow(0)); r.film(keys[125:135]); r.tap(*prow(3)); r.film(keys[135:195]); r.tap(*prow(3)); r.film(keys[195:203])
    r.tap(*prow(2)); r.film(keys[203:268]); r.done(still=62)


def clip_story(b, k):
    """Mount Pointy with three stones and no Harpy dance yet: PROGRESS > STORY, step 7 of 9, and its hint shown with a tap. She goes
    right to a ledge she can't get up yet (the Harpy flies there), and back"""
    def build(c):
        arrive(c, 0x0E); progress(c); c.poke(0xCB3A, 0x77); c.run(2); here = c.mark()
        keys, stop = till_stuck(c, go_right(c, 240, samples=50, look=5))
        for q in keys[:stop]: c.run(2, q)
        back = go_right(c, 225 - stop, sgn=-1, way='L', samples=50, look=5); c.back(here); c.keys = keys[:stop] + back
        print('story: turns at entry %d, x %s' % (stop, xs_of(c, c.keys)[::15]), flush=True)
    f, keys = start('story', build); c = Core(f); xs = xs_of(c, keys[:215])
    r = Rig(b, c, k, tab='list', ls={'sd.progView': 'items', 'sd.listOpen': ''}); r.warm(3)
    r.film(keys[:30]); r.tap_word('STORY'); r.mark('story'); r.film(keys[30:80]); r.tap_word('TAP TO SHOW A HINT'); r.mark('hint'); r.film(keys[80:215])
    r.done(still=r.marks['hint'] + 60, log=[('x every 15', xs[::15]), ('longest standing', standing(xs))])


def clip_onescreen(b, k):
    """Archer Forest: the settings' LAYOUT, SINGLE SCREEN, and Link's panel over the game"""
    f, keys = start('12', b12); c = Core(f); r = Rig(b, c, k); m = Menu(b); r.warm(3)
    panel = LinkPage(b, size=(624, 468), dpr=2.30625, panel=True); dark = rig.Image.new('RGB', (320, 240), (0, 0, 0))
    for _ in range(40): panel.push(c.dump(), r.snap); panel.step(100)
    r.film(keys[:62]); r.mark('menu'); menu_visit(r, m, ['down'] * 2 + ['ok', 'down', 'ok', 'ok'], gap=4, hold=20, low=dark)       # SETTINGS (third row since 0.60), SCREENS, LAYOUT: SINGLE SCREEN
    S = 4 / 2.30625                                        # a page pixel of the panel, in CSS pixels
    i0 = 62; taps = []
    when = {40: 'open', 78: ('tap', 250, 260), 112: ('tap', 60, 260), 150: 'shut'}; opened = shut = None
    for i in range(190):
        a = when.get(i)
        if a == 'open': opened = i; taps.append((i, TW - AW // 2, 540))
        elif a == 'shut': shut = i; taps.append((i, TW - PW - AW // 2, 540))
        r.game(keys[i0] if i0 < len(keys) else '', 2); i0 += 1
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
def clip_ending(b, k):
    """The credits, and the ending card signed (with a made-up hand, not anyone's name)"""
    def build(c): c.load(D4); c.run(2)
    f, _ = start('13', build); c = Core(WORK + '/st/w3E.st')
    stats = {'t': int(5.4 * 3600 * 59.7275), 'gemsIn': 6120, 'gemsOut': 5480, 'items': 63, 'hearts': 410, 'deaths': 4, 'dances': 188, 'nights': 64, 'since': int((T0.timestamp() - 12 * 86400) * 1000)}
    r = Rig(b, c, k, ls={'sd.stats': stats, 'sd.mon2': met_store(b)})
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
    r.film((14, '')); r.tap(284, 218); r.mark('saved'); r.film((85, '')); r.done(still=.97)


def settle(m, most=4.0):
    """RetroAchievements' pictures are files the menu loads in its own time: wait (between film frames) until every one it has
    queued is in, as on the device a moment after the page opens. False if one never came"""
    for _ in range(int(most / .05)):
        st = m.ach()
        if not st or st.get('page') != 'ach' or all(p['shown'] for p in st['pics']): return True
        m.pg.wait_for_timeout(50)
    return False


def clip_ra(b, k):
    """RetroAchievements (0.61): Eagle Wasteland, on the way back from Bandit Town, in GBA MODE (the app's default). The set's card
    as the game starts; the Tinkerbat dance (the Advance Dance, which only GBA MODE teaches) danced on the beat, and its unlock card
    as she turns; a hop or two as a Tinkerbat; then the pause menu's ACHIEVEMENTS: the new one under RECENTLY UNLOCKED, the locked
    ones' grey badges, the unlocked ones' gold. The set is RetroAchievements' own (duo_ra.py); which were unlocked before, and
    when, is made up from what the save holds (duo_ra.BEFORE)"""
    import duo_ra as RA
    s = RA.load(); won = RA.made_up(); tink = [a for a in s['achievements'] if a['id'] == RA.TINKERBAT][0]
    def build(c): arrive(c, 0x20); progress(c); c.poke(0xCB3B, 4); c.run(60)        # and the Tinkerbat dance learned
    f, _ = start('ra', build); c = Core(f); r = Rig(b, c, k); r.warm(3); hearts = c.peek(0xCA80)
    dance = [''] * 330                                     # Select, then a step every 64 frames from frame 18 (dancetest.py's beat)
    for q in range(4): dance[q] = 'E'
    for j, ch in enumerate('DUU'):
        for q in range(3): dance[18 + 64 * j + q] = ch
    r.film((12, '')); r.show_card(*RA.set_card(s, won)); r.mark('set'); r.film((8, '')); r.mark('dance'); got = None
    for i in range(0, len(dance), 2):                      # two game frames a film frame, each with its own buttons
        r.game(dance[i], 1); r.game(dance[i + 1], 1)
        if got is None and c.wram(3, 0xD02E) in (0xE4, 0xE5):           # a Tinkerbat now: RetroAchievements' trigger, its card
            got = r.n; r.show_card(*RA.unlock_card(tink)); r.mark('tinkerbat')
        r.p.push(c.dump(), r.snap); r.p.step(); r.shoot(r.top())
    if got is None: raise RuntimeError('she never turned into a Tinkerbat')
    xs = [c.xy()[0]]; walk = ['R'] * 22 + ['RA'] * 12 + ['R'] * 16 + ['RA'] * 12 + ['R'] * 8
    for q in walk: r.frame(q); xs.append(c.xy()[0])
    t1 = int(T0.timestamp() + got / 30); after = dict(won); after[RA.TINKERBAT] = t1
    m = Menu(b, ra=RA.menu_info(s, after), ra_list=RA.menu_list(s, after, t1 + 8)); late = []
    def show(n):
        for _ in range(n):
            m.step()
            if not settle(m): late.append(r.n)
            r.p.push(c.dump(), r.snap); r.p.step(); r.shoot(m.pic())
    m.open(); show(8); pause = m.words()
    m.press('down'); show(6); m.press('down'); show(8); m.press('ok'); r.mark('ach'); show(2); a0 = m.ach(); show(44)
    for _ in range(3): m.press('down'); show(9)
    m.press('right'); r.mark('unlocked'); show(2); a1 = m.ach(); show(40)
    m.press('back'); show(6); pause2 = m.words(); m.press('back'); r.mark('back')
    resumed = m.pg.evaluate('() => window.__resumed'); r.p.errors += m.errors; m.close()
    for _ in range(20): r.frame('R'); xs.append(c.xy()[0])
    def row(st, i): return [(q['title'], q['st']) for q in st['rows'] if q['kind'] == 'ach' and q['i'] == i]
    al = a0['ach']['list']; sq = lambda v: ''.join(v).replace(' ', '')        # a row the menu cut: fewer letters than RA's own text
    cuts = [q['i'] for q in a0['rows'] if q['kind'] == 'ach' and (sq(q['title']) != sq([al[q['i']]['title']]) or sq(q['desc']) != sq([al[q['i']]['desc']])
                                                                   or any(l.endswith('...') for l in q['st']))]
    shut = next((i for i in range(got, r.n) if 'DANCES' not in r.said[i]), got + 24)      # the Link's dance list gone, the map back
    r.done(still=min(shut + 4, r.marks['ach'] - 30), log=[
        ('pause rows', pause), ('page', a0['page'], 'summary', a0['summary'], 'heads', [q['text'] for q in a0['rows'] if q['kind'] == 'head']),
        ('rows cut with ...', cuts), ('dance list gone at', shut),
        ('first row', row(a0, 0)), ('pictures', sum(p['shown'] for p in a0['pics']), len(a0['pics'])), ('after right: sel', a1['sel'], row(a1, a1['sel']),
        sum(p['shown'] for p in a1['pics']), len(a1['pics'])), ('back on', pause2[:3]), ('resumed', resumed), ('late pictures', late),
        ('hearts', hearts, c.peek(0xCA80)), ('x', xs[::6]), ('form at the end', hex(c.wram(3, 0xD02E))), ('unlocked', RA.counts(s, after))])


def waiting(b):
    """the Link's waiting screen (no game yet), for the reel's title card"""
    p = LinkPage(b)
    for _ in range(12): p.step(100)
    p.canvas().save(FILMS + '/waiting.png'); p.close()


def one(k):
    try:
        if k == 'waiting': with_browser(waiting)
        elif FUNCS[k] == 'auto':
            import duo_auto; with_browser(lambda b: duo_auto.clip_auto(b, k))
        else: with_browser(lambda b: globals()['clip_' + FUNCS[k]](b, k))
        return k, 'ok'
    except Exception:
        import traceback; return k, traceback.format_exc()[-1500:]


def film_all(ks, jobs):
    """one process a clip (the core holds one game), jobs at a time, gently"""
    me = os.path.abspath(__file__); run = {}; todo = list(ks); out = {}
    def launch(k):
        log = open(os.path.join(FILMS, 'log_%s.txt' % k), 'w')
        run[k] = (subprocess.Popen(['nice', '-n', '19', 'taskset', '-c', '0-3', sys.executable, me, k], stdout=log, stderr=subprocess.STDOUT), log)
    while todo or run:
        while todo and len(run) < jobs: launch(todo.pop(0))
        for k, (p, log) in list(run.items()):
            if p.poll() is not None:
                log.close(); del run[k]; out[k] = open(os.path.join(FILMS, 'log_%s.txt' % k)).read().strip().splitlines()[-1:]
                print(k, out[k], flush=True)
        if run: import time; time.sleep(2)
    return out


if __name__ == '__main__':
    ks = sys.argv[1:] or ['waiting'] + [k for k, f, t in REEL]
    if len(ks) == 1: print('clip', *one(ks[0]), flush=True)
    else:
        meet = [k for k, f, t in REEL if f == 'meet'][0]   # its bestiary goes into the ending's
        if meet in ks and not os.path.exists(START + '/met.json'): film_all([meet], 1); ks.remove(meet)
        film_all(ks, int(os.environ.get('DUO_JOBS', '3')))
