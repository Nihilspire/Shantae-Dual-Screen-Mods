"""The app tours (0.62): the launcher's (menu.js) and the Link screen's (link.js), in headless Chromium.

Launcher: a mock Host in every launcher case (ROM and a CONTINUE, ROM without one, no ROM, an unknown ROM, a RetroAchievements
set loaded, no screen line), at five screen shapes (4:3, 16:9, portrait, very wide, square). For every step: the card on the
screen, clear of the gold frame, the frame on the screen and round the part the step names, the words within the card, the
cursor on the row the step is about; then the taps (NEXT, BACK, SKIP, DONE, a tap on the dimmed screen does nothing), the pad
(A and right NEXT, left BACK, B BACK or SKIP), the mark (once seen, not again after a reload), APP TOUR under SETTINGS > SYSTEM
on the launcher only.

Link screen (Dual mode, showreel.py's Native mock over driver dumps: a town street, a labyrinth, a field, the Tinkertank's
fight), at six screen shapes (the Duo's 256x223, 4:3, 16:9, portrait, very wide, square), three LINK BUTTONS sizes and
SINGLE SCREEN's panel. For every step: the tab it is about, the card on the screen and placed clear of the gold frame, the
frame round the part the step names (tab bar, items, the map's zoom tag, its buttons, the timer, PROGRESS's views, note,
FF, gear), every line inside the card and drawn, the longest title clear of n/N. Then: it starts by itself after 3 s of a
running game (a town's street too), not while paused, in a boss fight or with the dance list up; NEXT, BACK, DONE and SKIP
by taps, taps elsewhere do nothing; the player's tab, map view and map card back at the end, no tab saved; hidden while the
dance list or a boss fight is up and back at its step after; the seen mark across a reload; APP TOUR in OPTIONS beside a
working PAUSE GAME (not on the waiting screen); LARGER's buttons and a near miss.

Shantae Link (RetroArch mode, Link 0.21; tests/ramock.py: linkapp/ra.js over a fake RetroArch): the Link screen's tour with
its own words (RetroArch's state slots and menu, its fast-forward, the dance list without auto dance) at the six shapes and
three sizes as above; it starts after 3 s with RetroArch's frame counter moving, not while RetroArch is paused; APP TOUR in
OPTIONS beside RETROARCH MENU (APP TOUR takes what that label leaves where half the row is too little), each doing its job. And
the setup screen's tour (new in Link): every step in all six setup cases (no ROM, a wrong ROM, no reply, no game, another
game, a core with no memory map) at the six shapes and three sizes, as the Link screen's steps are checked; the TOUR button
clear of the screen's words; when it starts (1.5 s of the setup screen; not when a running game is read at once), taps,
the mark (sd.setupTour) across a reload, TOUR again, hidden while the game is read and back at its step when it's lost.

usage: tourtest.py [OUT]   (TOURPART=launcher|link|ra, TOURLINK=fit|flow|previews to run a part.) OUT gets screenshots. The
launcher's are in a system font (the mock gives no ROM font), so they hold no game art; OUT/previews has the Link screen's
with nothing from the ROM, and the setup tour's with no ROM picked (safe to share); the other Link shots hold the ROM's
font and the dump's map: keep those out of chat."""
import json, os, sys, time
from playwright.sync_api import sync_playwright

ROOT = os.environ.get('TOURROOT', '/home/claude/shantae-dual')
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/tourtest'
os.makedirs(OUT, exist_ok=True)
FAILS = []
NCHECK = [0]
def check(where, ok, what=''):
    NCHECK[0] += 1
    if not ok:
        print('[FAIL] %s %s' % (where, what), flush=True)
        FAILS.append('%s: %s' % (where, what))
    return ok

SHAPES = [('4x3', 640, 480), ('16x9', 960, 540), ('portrait', 540, 960), ('wide', 1200, 400), ('square', 600, 600)]

# ------------------------------------------------------------------ the launcher
def menu_init(mode='launcher', rom=None, auto=True, ra=None, how='hinge', seen=False, size=None, saved=True, cards=0):
    rom = rom if rom is not None else {'present': True, 'ok': True, 'crc': 'e994b59b'}
    screens = {'how': how} if how else {}
    if size: screens.update({'size': size, 'model': 'RETROID POCKET'})
    return """
try { %s } catch (e) {}
var S = {aspect:'square',bezels:true,integer:false,color:'lcd',touch:'auto',padOpacity:70,split:'auto',swap:false,side:false,useExternal:true,
  layout:'second',linkButtons:100,skipLauncher:false,audio:true,gbaMode:true,overclock:true,music:false};
window.__calls = [];
window.Host = { info: function () { var o = {version:'0.62', mode:%s, rom:%s, auto:%s, settings:S, screens:%s, linkShown:true, cards:%d,
    slots:[{n:1,time:%s},{n:2,time:0},{n:3,time:0},{n:4,time:0}]}; var ra = %s; if (ra) o.ra = ra; return JSON.stringify(o); },
  font: function () { return ''; }, thumb: function () { return ''; }, set: function (k, v) { S[k] = v === 'true' ? true : v === 'false' ? false : v; },
  binds: function () { return '[]'; }, rebind: function () {}, resume: function () { __calls.push('resume'); }, start: function (c) { __calls.push('start ' + c); },
  quit: function () {}, reset: function () {}, showLink: function () {}, titleMusic: function () { return false; }, dev: function () { return ''; },
  pickRom: function () { __calls.push('pickRom'); }, save: function () { return true; }, load: function () { __calls.push('load'); return true; },
  exit: function () { __calls.push('exit'); }, raList: function () { return 'null'; }, cards: function () { return '[]'; } };
(function () {   // the words drawn since the sky was last painted (a new frame): [text, x, y, scale, colour]
  window.__texts = [];
  var di = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function (im) {
    var c = this.canvas;
    if (c && c.id === 'c' && arguments.length === 3 && arguments[1] === 0 && arguments[2] === 0 && im.width === c.width && im.height === c.height) window.__texts = [];
    return di.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__texts.push([String(s), x, y, sc || 1, String(col)]); return t.apply(this, arguments); };
  } });
})();
""" % ("localStorage.setItem('sd.menuTour', '1');" if seen else   # unseen at the first load only: a reload keeps what the page did
       "if (!sessionStorage.getItem('tt.first')) { localStorage.removeItem('sd.menuTour'); sessionStorage.setItem('tt.first', '1'); }",
       json.dumps(mode), json.dumps(rom), 'true' if auto else 'false', json.dumps(screens), cards,
       'Date.now()-3600e3' if saved else '0', json.dumps(ra))

RA_SET = {'on': True, 'user': 'TESTER', 'points': 10, 'game': 'Shantae', 'unlocked': 2, 'total': 30}
# 0.65: nosaves and raset_nosaves have no slot saved, so SAVE STATES is dim and its step has the other words
CASES = [('rom_auto', {}), ('rom_noauto', {'auto': False}), ('norom', {'rom': {'present': False}, 'auto': False}),
         ('unknown', {'rom': {'present': True, 'ok': False, 'crc': '12345678'}}), ('raset', {'ra': RA_SET}),
         ('raset_noauto', {'ra': RA_SET, 'auto': False}), ('nohow', {'how': None}), ('size', {'size': '1920X1080'}),
         ('nosaves', {'saved': False}), ('raset_nosaves', {'ra': RA_SET, 'auto': False, 'saved': False}),
         # 0.67: with ending cards signed, the SETTINGS step says where they are (its longest words)
         ('cards', {'cards': 2}), ('raset_cards', {'ra': RA_SET, 'cards': 1})]
# 0.65: the standard rows (Dual Playbook 05 "Launcher and pause"); 0.62-0.64 had NEW GAME, START, LOAD STATE and SELECT ROM
ROW_STEPS = {'CONTINUE', 'START GAME', 'SAVE STATES', 'PICK ROM', 'CHANGE ROM', 'ACHIEVEMENTS', 'SETTINGS'}

def open_menu(b, vw, vh, **kw):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(menu_init(**kw))
    pg.goto('file://%s/app/assets/menu/index.html' % ROOT); pg.wait_for_timeout(350)
    return ctx, pg, errs
def mt(pg): return pg.evaluate('_menuTour()')
def tap(pg, x, y):            # x, y in the menu's pixels
    s = pg.evaluate('[innerWidth, innerHeight]'); t = mt(pg)
    pg.mouse.click((x + 0.5) * s[0] / t['W'], (y + 0.5) * s[1] / t['H']); pg.wait_for_timeout(30)
def tap_button(pg, name):
    c = mt(pg)['card']
    for bt in c['buttons']:
        if bt[0] == name: tap(pg, bt[1] + bt[3] / 2, bt[2] + bt[4] / 2); return True
    return False
def overlap(a, b):   # [x, y, w, h]
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]

def menu_fit(b, case, kw, shape, vw, vh):
    ctx, pg, errs = open_menu(b, vw, vh, **kw)
    t = mt(pg); where = 'launcher %s %s' % (case, shape)
    check(where + ' starts by itself', t['card'] is not None and t['at'] == 0, json.dumps(t['at']))
    n = len(t['steps']); W, H = t['W'], t['H']
    for i in range(n):
        pg.evaluate('_menuTourGo(%d)' % i); pg.wait_for_timeout(20)
        t = mt(pg); c = t['card']; w2 = '%s step %d %s' % (where, i + 1, c and c['title'])
        if not check(w2 + ' drawn', c is not None and c['step'] == i): continue
        x, y, w, h = c['card']
        check(w2 + ' card on the screen', x >= 0 and y >= 0 and x + w <= W and y + h <= H, json.dumps([c['card'], W, H]))
        cols = (w - 20) // 8
        check(w2 + ' words within the card', all(len(l) <= cols for l in c['lines']), json.dumps(c['lines']))
        check(w2 + ' words above the buttons', 20 + 10 * len(c['lines']) - 2 + 3 <= h - 21, '%d lines in %d' % (len(c['lines']), h))
        r = c['r']
        if r:
            check(w2 + ' frame on the screen', r[0] >= 3 and r[1] >= 3 and r[0] + r[2] <= W - 3 and r[1] + r[3] <= H - 3, json.dumps(r))
            check(w2 + ' card clear of the frame', not overlap(c['card'], [r[0] - 3, r[1] - 3, r[2] + 6, r[3] + 6]), json.dumps([c['card'], r]))
        if c['title'] in ROW_STEPS:
            check(w2 + ' frames its row', r is not None and t['box']['rows'].get(c['title']) is not None, json.dumps(r))
            dims = dict(zip(pg.evaluate('__menu.rows()'), pg.evaluate('__menu.dims()')))
            if dims.get(c['title']):   # 0.65: a dim row (START GAME before a ROM, SAVE STATES with none saved) is framed, not picked
                check(w2 + ' cursor not on its dim row', t['label'] != c['title'], t['label'])
            else:
                check(w2 + ' cursor on its row', t['label'] == c['title'], t['label'])
        if c['title'] in ('NEEDS YOUR ROM', 'UNKNOWN ROM', 'YOUR ROM'): check(w2 + ' frames the ROM line', r is not None and r[1] < 90, json.dumps(r))
        if c['title'] == 'SETTINGS':
            check(w2 + ' names SIGNED CARDS when there is one', ('SIGNED CARDS' in c['text']) == bool(kw.get('cards')), c['text'])
        if c['title'] == 'THE FOOT': check(w2 + ' frames the foot', r is not None and r[1] + r[3] >= H - 14, json.dumps(r))
        txt = [s[0] for s in pg.evaluate('__texts')]
        check(w2 + ' title, n/N and buttons drawn', c['title'] in txt and ('%d/%d' % (i + 1, n)) in txt
              and ('SKIP' if i == 0 else 'BACK') in txt and ('DONE' if i == n - 1 else 'NEXT') in txt, json.dumps(txt[-8:]))
        if shape in ('4x3', 'square'): pg.screenshot(path='%s/launcher_%s_%s_%02d.png' % (OUT, case, shape, i + 1))
    titles = [s[0] for s in t['steps']]
    check(where + ' no errors', not errs, json.dumps(errs))
    ctx.close()
    return titles

def menu_flow(b):
    # taps: NEXT through to DONE, BACK, a tap on the dimmed screen, SKIP; the pad; the mark; APP TOUR
    ctx, pg, errs = open_menu(b, 640, 480)
    n = len(mt(pg)['steps'])
    tap_button(pg, 'NEXT'); check('tap NEXT', mt(pg)['at'] == 1, str(mt(pg)['at']))
    tap_button(pg, 'NEXT'); tap_button(pg, 'BACK'); check('tap BACK', mt(pg)['at'] == 1, str(mt(pg)['at']))
    c = mt(pg)['card']; tap(pg, 2, 2); tap(pg, c['card'][0] + 20, c['card'][1] + 30)
    check('a tap on the dimmed screen or the card\'s words does nothing', mt(pg)['at'] == 1 and not pg.evaluate('__calls').count('start true'), json.dumps(pg.evaluate('__calls')))
    rows = mt(pg)['box']['rows']; cont = rows.get('CONTINUE')
    if cont: tap(pg, cont[0] + cont[2] / 2, cont[1] + cont[3] / 2)
    check('a tap on a framed row does nothing', mt(pg)['at'] == 1 and not pg.evaluate('__calls'), json.dumps(pg.evaluate('__calls')))
    for k in range(n - 2): tap_button(pg, 'NEXT')
    t = mt(pg); check('the last step says DONE', t['at'] == n - 1 and t['card']['buttons'][1][0] == 'DONE', json.dumps(t['card']['buttons']))
    tap_button(pg, 'DONE'); t = mt(pg)
    check('DONE ends it and marks it seen', t['at'] == -1 and t['card'] is None and t['seen'], json.dumps([t['at'], t['seen']]))
    check('the cursor back on the first row', t['label'] == 'CONTINUE', t['label'])
    pg.reload(); pg.wait_for_timeout(350)
    check('seen: not again after a reload', mt(pg)['card'] is None and mt(pg)['at'] == -1)
    pg.evaluate('_menuTourReset()'); pg.wait_for_timeout(30)
    check('reset: it starts again by itself', mt(pg)['at'] == 0)
    # the pad
    pg.evaluate("pad('ok')"); check('pad A: NEXT', mt(pg)['at'] == 1)
    pg.evaluate("pad('right')"); check('pad right: NEXT', mt(pg)['at'] == 2)
    pg.evaluate("pad('left')"); check('pad left: BACK', mt(pg)['at'] == 1)
    pg.evaluate("pad('back')"); check('pad B: BACK', mt(pg)['at'] == 0)
    pg.evaluate("pad('left')"); check('pad left on the first: nothing', mt(pg)['at'] == 0)
    pg.evaluate("pad('up')"); pg.evaluate("pad('down')"); check('pad up and down: nothing', mt(pg)['at'] == 0 and not pg.evaluate('__calls'))
    pg.evaluate("pad('back')"); t = mt(pg); check('pad B on the first: SKIP, seen', t['at'] == -1 and t['seen'])
    check('no row picked by the tour\'s keys', not pg.evaluate('__calls'), json.dumps(pg.evaluate('__calls')))
    # SKIP by tap
    pg.evaluate('_menuTourReset()'); pg.wait_for_timeout(30)
    tap_button(pg, 'SKIP'); t = mt(pg); check('tap SKIP: ends, seen', t['at'] == -1 and t['seen'] and t['card'] is None)
    # APP TOUR under SETTINGS > SYSTEM
    def to_row(label):
        for _ in range(30):
            r = pg.evaluate('_achState()')
            if r['rows0'][r['sel0']] == label: return True
            pg.evaluate("pad('down')")
        return False
    to_row('SETTINGS'); pg.evaluate("pad('ok')"); to_row('SYSTEM'); pg.evaluate("pad('ok')")
    rows0 = pg.evaluate('_achState()')['rows0']
    check('SYSTEM has APP TOUR on the launcher', 'APP TOUR' in rows0, json.dumps(rows0))
    if to_row('APP TOUR'):
        pg.evaluate("pad('ok')"); pg.wait_for_timeout(30); t = mt(pg)
        check('APP TOUR: the tour from its start on the launcher', t['at'] == 0 and t['card'] is not None and pg.evaluate('_achState()')['page'] == 'main', json.dumps(t['at']))
        pg.evaluate("pad('back')")
        st = pg.evaluate('_achState()'); check('B after APP TOUR: the launcher, nothing else', st['page'] == 'main' and mt(pg)['at'] == -1, st['page'])
    check('flow: no errors', not errs, json.dumps(errs))
    ctx.close()
    # the pause menu: no tour, no APP TOUR
    ctx, pg, errs = open_menu(b, 640, 480, mode='pause')
    check('pause menu: no tour', mt(pg)['card'] is None)
    for _ in range(10):
        r = pg.evaluate('_achState()')
        if r['rows0'][r['sel0']] == 'SETTINGS': break
        pg.evaluate("pad('down')")
    pg.evaluate("pad('ok')")
    for _ in range(10):
        r = pg.evaluate('_achState()')
        if r['rows0'][r['sel0']] == 'SYSTEM': break
        pg.evaluate("pad('down')")
    pg.evaluate("pad('ok')")
    check('pause menu: no APP TOUR in SYSTEM', 'APP TOUR' not in pg.evaluate('_achState()')['rows0'], json.dumps(pg.evaluate('_achState()')['rows0']))
    check('pause: no errors', not errs, json.dumps(errs))
    ctx.close()
    # a launcher whose mark is set: no tour
    ctx, pg, errs = open_menu(b, 640, 480, seen=True)
    check('seen before: no tour', mt(pg)['card'] is None and mt(pg)['at'] == -1)
    ctx.close()

def launcher_part(b):
    lists = {}
    for case, kw in CASES:
        for shape, vw, vh in SHAPES:
            lists[case] = menu_fit(b, case, kw, shape, vw, vh)
    for case in lists: print('launcher %s: %s' % (case, ' / '.join(lists[case])), flush=True)
    menu_flow(b)

# ------------------------------------------------------------------ the Link screen
# Dual's Native mock (tests/showreel.py) over driver dumps: a town street (Water Town: exits, doors, items and signposts, the
# tallest column of map buttons), a labyrinth (Golem Mine: its rooms), a field (Scarecrow Field) and the Tinkertank's fight.
# The game's frame counter ($C377) moves as if it ran, unless the test stops it.
DUMPS = {'town': '/home/claude/work/openmap_t/watertown.bin', 'maze': '/home/claude/work/openmap_t/golem.bin',
         'field': '/home/claude/work/openmap_t/scarecrow.bin', 'boss': '/home/claude/work/boss_t/tank.bin'}
LINK_SHAPES = [('duo', 512, 446), ('4x3', 640, 480), ('16x9', 960, 540), ('portrait', 540, 960), ('wide', 1200, 400), ('square', 600, 600)]
SEEN_LINE = "try { localStorage.setItem('sd.tour', '1'); } catch (e) {}"
LINK_EXTRA = r"""
if (!sessionStorage.getItem('tt.first')) {        // the first load only: a reload keeps what the page did
  sessionStorage.setItem('tt.first', '1');
  %s
  localStorage.setItem('sd.tab', JSON.stringify(%s)); localStorage.setItem('sd.worldView', JSON.stringify('map'));
}
Native.buttons = function () { return %d; };
Native.panelOn = function () { return %s; };
window.__menu = 0; Native.menu = function () { window.__menu++; };
window.__frames = %s;
setInterval(function () { if (window.__frames) mem[0xC377] = (mem[0xC377] + 1) & 255; }, 20);   // the game runs: its frame counter moves
window.__poke = function (a, v) { mem[a] = v; };
window.__css = function (x, y) { var c = document.getElementById('c'), r = c.getBoundingClientRect(); return [r.left + (x + 0.5) * r.width / c.width, r.top + (y + 0.5) * r.height / c.height]; };
(function () {        // the words drawn since the last whole-canvas fill: [text, x, y, scale, colour]
  window.__texts = [];
  var fr = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
    var c = this.canvas; if (c && c.id === 'c' && x === 0 && y === 0 && w === c.width && h === c.height) window.__texts = [];
    return fr.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__texts.push([String(s), x, y, sc || 1, String(col)]); return t.apply(this, arguments); };
  } });
})();
"""
NOROM = "\nNative.font = function () { return ''; }; Native.rom = function () { return ''; }; Native.video = function () { return ''; };"

def open_link(b, SR, dump, vw, vh, big=100, panel=False, seen=False, tab='world', frames=True, extra='', wait=900):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    d = open(dump, 'rb').read()
    pg.add_init_script(SR.mock(d).replace(SEEN_LINE, '') + LINK_EXTRA % (
        "localStorage.setItem('sd.tour', '1');" if seen else "localStorage.removeItem('sd.tour');",
        json.dumps(tab), big, 'true' if panel else 'false', 'true' if frames else 'false') + extra)
    pg.goto('file://%s/app/assets/link/index.html' % ROOT); pg.wait_for_timeout(wait)
    return ctx, pg, errs
def lt(pg): return pg.evaluate('_linkTour()')
def ltap(pg, x, y):           # x, y in the page's pixels
    cx, cy = pg.evaluate('([x, y]) => __css(x, y)', [x, y]); pg.mouse.click(cx, cy); pg.wait_for_timeout(40)
def ltap_button(pg, name):
    c = lt(pg)['card']
    for bt in (c or {}).get('buttons', []):
        if bt[0] == name: ltap(pg, bt[1] + bt[3] // 2, bt[2] + bt[4] // 2); return True
    return False
def ltexts(pg): return pg.evaluate('__texts')
def wait_map(pg, ms=8000):
    t0 = time.time()
    while time.time() - t0 < ms / 1000:
        if pg.evaluate('window.ShantaeMap ? ShantaeMap._info().full : true'): return True
        pg.wait_for_timeout(100)
    return False
def clamp(r, W, H):
    rx, ry = max(3, r[0]), max(3, r[1]); return [rx, ry, min(W - 3, r[0] + r[2]) - rx, min(H - 3, r[1] + r[3]) - ry]

def link_fit(b, SR, dname, shape, vw, vh, big, panel=False, shots=False, ra=False):
    if ra: ctx, pg, errs = open_ra(b, DUMPS[dname], vw, vh, big=big)
    else: ctx, pg, errs = open_link(b, SR, DUMPS[dname], vw, vh, big=big, panel=panel, seen=True)
    where = '%s %s %s %d%s' % ('ra' if ra else 'link', dname, shape, big, ' panel' if panel else '')
    check(where + ' map read', wait_map(pg))
    pg.evaluate('_linkTourGo(0)'); pg.wait_for_timeout(30)
    t = lt(pg); steps = t['steps']; n = len(steps); W, H = t['W'], t['H']
    bh = int(14 * t['big'] + 0.5)                      # as Math.round
    for i in range(n):
        pg.evaluate('_linkTourGo(%d)' % i); pg.wait_for_timeout(30)
        t = lt(pg); c = t['card']; s = steps[i]; w2 = '%s step %d %s' % (where, i + 1, s[1])
        if not check(w2 + ' drawn', c is not None and c['step'] == i, json.dumps(t['at'])): continue
        check(w2 + ' its tab', t['tab'] == s[3] and (s[4] is None or t['view'] == s[4]), json.dumps([t['tab'], t['view'], s[3], s[4]]))
        x, y, w, h = c['card']
        check(w2 + ' card on the screen', x >= 2 and y >= 2 and x + w <= W - 2 and y + h <= H - 2, json.dumps([c['card'], W, H]))
        check(w2 + ' card placed clear (not over the part)', c['at'] != 'over', c['at'])
        check(w2 + ' words within the card', all(len(l) <= (w - 20) // 8 for l in c['lines']), json.dumps(c['lines']))
        check(w2 + ' words above the buttons', 28 + bh + 10 * len(c['lines']) <= h and c['buttons'][0][4] == bh, '%d lines in %d, buttons %d' % (len(c['lines']), h, c['buttons'][0][4]))
        check(w2 + ' longest title and n/N apart', 10 + len(s[1]) * 8 + 8 <= w - 10 - len('%d/%d' % (i + 1, n)) * 8, '%s in %d' % (s[1], w))
        r = c['r']; part = t['box'].get(s[5])
        if check(w2 + ' frames its part', r is not None and part is not None and r == clamp(part, W, H), json.dumps([r, part])):
            check(w2 + ' frame on the screen', r[0] >= 3 and r[1] >= 3 and r[0] + r[2] <= W - 3 and r[1] + r[3] <= H - 3, json.dumps(r))
            check(w2 + ' card clear of the frame', not overlap(c['card'], [r[0] - 3, r[1] - 3, r[2] + 6, r[3] + 6]), json.dumps([c['card'], r]))
            tabY = H - int(16 * t['big'] + 0.5)
            if s[5] == 'tabs': check(w2 + ' the tab bar', r[1] == tabY and r[1] + r[3] == H - 3, json.dumps([r, tabY]))
            if s[5] == 'ff': check(w2 + ' FF at the bottom right', r[1] == tabY and r[0] + r[2] == W - 3, json.dumps(r))
            if s[5] in ('gear', 'note'):
                check(w2 + (' at the pane\'s corner' if t['big'] == 1 else ' in the tab bar'), r[1] <= 4 if t['big'] == 1 else r[1] == tabY, json.dumps(r))
            if s[5] == 'items': check(w2 + ' on the SHANTAE part', (r[0] < 172) if t['side'] else True, json.dumps(r))
        txt = [q[0] for q in ltexts(pg)]
        check(w2 + ' title, n/N, buttons and every line drawn', s[1] in txt and ('%d/%d' % (i + 1, n)) in txt and ('SKIP' if i == 0 else 'BACK') in txt
              and ('DONE' if i == n - 1 else 'NEXT') in txt and all(l in txt for l in c['lines']), json.dumps(txt[-12:]))
        if s[0] == 'progress':
            lab = 'MONSTERS' if 'MONSTERS' in txt else 'MOBS' if 'MOBS' in txt else None
            check(w2 + ' names the view as drawn', lab is not None and (' ' + lab + ' ') in (' ' + s[2] + ' '), json.dumps([lab, s[2][:60]]))
        if s[0] == 'options': check(w2 + ' APP TOUR in OPTIONS', 'APP TOUR' in txt and ('RETROARCH MENU' if ra else 'PAUSE GAME') in txt, json.dumps(txt[:20]))
        if ra and s[0] in RA_WORDS: check(w2 + ' RetroArch\'s words', RA_WORDS[s[0]] in s[2], s[2])
        if shots: pg.screenshot(path='%s/%s_%s_%s_%d_%02d.png' % (OUT, 'ra' if ra else 'link', dname, shape, big, i + 1))
    check(where + ' no errors', not errs, json.dumps(errs))
    ids = [s[0] for s in steps]
    ctx.close()
    return ids

def link_flow(b, SR):
    # Scarecrow Field (in play, state 2: the dance list pops up there); a town's street is state 5 (SHANTAE-RAM.md "Towns")
    home = open(DUMPS['field'], 'rb').read(); tank = open(DUMPS['boss'], 'rb').read()
    b64 = lambda d: __import__('base64').b64encode(d[:0x18000]).decode()
    feed = lambda pg, d: pg.evaluate('([d, v]) => __set(d, v)', [b64(d), SR.video(d)])
    # by itself after 3 s of play; the player's tab, view and map card back at the end; taps
    ctx, pg, errs = open_link(b, SR, DUMPS['field'], 640, 480, tab='world')
    pg.evaluate("ShantaeMap.card('ways')"); pg.wait_for_timeout(600)
    t = lt(pg); check('link: not before 3 s of play', t['at'] == -1 and t['card'] is None, json.dumps([t['at'], t['calm']]))
    pg.wait_for_timeout(3000); t = lt(pg)
    check('link: starts by itself after 3 s of play', t['at'] == 0 and t['card'] is not None, json.dumps([t['at'], t['calm']]))
    check('link: the map card closed for the tour', t['mapCard'] == '', t['mapCard'])
    n = len(t['steps'])
    ltap_button(pg, 'NEXT'); check('link: tap NEXT', lt(pg)['at'] == 1, str(lt(pg)['at']))
    ltap_button(pg, 'NEXT'); ltap_button(pg, 'BACK'); check('link: tap BACK', lt(pg)['at'] == 1, str(lt(pg)['at']))
    t = lt(pg); tabs = t['box'].get('tabs'); gear = t['box'].get('gear')
    ltap(pg, tabs[0] + 6, tabs[1] + 6); ltap(pg, gear[0] + 4, gear[1] + 4); c = t['card']; ltap(pg, c['card'][0] + 20, c['card'][1] + 30)
    t = lt(pg); check('link: taps on a tab, the gear and the card\'s words do nothing', t['at'] == 1 and t['tab'] == t['steps'][1][3], json.dumps([t['at'], t['tab']]))
    for k in range(2, n):
        ltap_button(pg, 'NEXT'); t = lt(pg)
        check('link: step %d (%s) shows its tab' % (k + 1, t['steps'][k][1]), t['at'] == k and t['tab'] == t['steps'][k][3], json.dumps([t['at'], t['tab']]))
    check('link: the tour saves no tab', pg.evaluate("localStorage.getItem('sd.tab')") == '"world"', pg.evaluate("localStorage.getItem('sd.tab')"))
    t = lt(pg); check('link: the last step says DONE', t['at'] == n - 1 and t['card']['buttons'][1][0] == 'DONE', json.dumps(t['card']['buttons']))
    ltap_button(pg, 'DONE'); t = lt(pg)
    check('link: DONE ends it and marks it seen', t['at'] == -1 and t['card'] is None and t['seen'] and t['stored'] == 1, json.dumps([t['at'], t['seen'], t['stored']]))
    check('link: the player\'s tab, map view and card back', t['tab'] == 'world' and t['view'] == 'map' and t['mapCard'] == 'ways', json.dumps([t['tab'], t['view'], t['mapCard']]))
    check('link: the tour pressed nothing in the game', pg.evaluate('__menu') == 0 and not pg.evaluate('window.__input || []'), json.dumps(pg.evaluate('window.__input || []')))
    pg.reload(); pg.wait_for_timeout(4500)
    check('link: seen: not again after a reload', lt(pg)['at'] == -1 and lt(pg)['card'] is None)
    pg.evaluate('_linkTourReset()'); pg.wait_for_timeout(4000)
    check('link: reset: it starts again by itself', lt(pg)['at'] == 0)
    ltap_button(pg, 'SKIP'); t = lt(pg); check('link: tap SKIP: ends, seen', t['at'] == -1 and t['seen'] and t['card'] is None, json.dumps([t['at'], t['seen']]))
    # hidden while the dance list or a boss fight is up, then back at the same step
    pg.evaluate('_linkTourGo(3)'); pg.evaluate('onSelect()'); pg.wait_for_timeout(150); t = lt(pg)
    check('link: the dance list hides it', t['at'] == 3 and t['card'] is None, json.dumps([t['at'], t['card'] is None]))
    P = pg.evaluate('[document.getElementById("c").width, document.getElementById("c").height]')
    ltap(pg, 6, 6)                                                      # the pop-up's background: closes it
    pg.wait_for_timeout(150); t = lt(pg)
    check('link: back at its step once the list is closed', t['at'] == 3 and t['card'] is not None and t['card']['step'] == 3, json.dumps([t['at'], t['card'] and t['card']['step']]))
    feed(pg, tank); pg.wait_for_timeout(500); t = lt(pg)
    check('link: a boss fight hides it', t['at'] == 3 and t['card'] is None, json.dumps([t['at'], t['card'] is None]))
    feed(pg, home); pg.wait_for_timeout(500); t = lt(pg)
    check('link: back after the fight', t['at'] == 3 and t['card'] is not None, json.dumps([t['at'], t['card'] is not None]))
    pg.evaluate('_linkTourGo(-1)')
    # APP TOUR in OPTIONS: the tour from its start, back to OPTIONS at the end; PAUSE GAME beside it still opens the menu
    gear = lt(pg)['box']['gear']; ltap(pg, gear[0] + gear[2] // 2, gear[1] + gear[3] // 2); pg.wait_for_timeout(150)
    txt = ltexts(pg); at = [q for q in txt if q[0] == 'APP TOUR']; pa = [q for q in txt if q[0] == 'PAUSE GAME']
    check('link: OPTIONS has APP TOUR beside PAUSE GAME', lt(pg)['tab'] == 'options' and len(at) == 1 and len(pa) == 1 and at[0][2] == pa[0][2] and at[0][1] > pa[0][1] + 80, json.dumps([at, pa]))
    if at:
        ltap(pg, at[0][1] + 8, at[0][2] + 3); t = lt(pg)
        check('link: APP TOUR: the tour from its start', t['at'] == 0 and t['card'] is not None, json.dumps(t['at']))
        pg.evaluate('_linkTourGo(%d)' % (n - 1)); ltap_button(pg, 'DONE'); t = lt(pg)
        check('link: after APP TOUR\'s tour, OPTIONS again', t['at'] == -1 and t['tab'] == 'options', json.dumps([t['at'], t['tab']]))
    if pa:
        ltap(pg, pa[0][1] + 8, pa[0][2] + 3); check('link: PAUSE GAME still opens the pause menu', pg.evaluate('__menu') == 1, str(pg.evaluate('__menu')))
    # the title screen (no game in play): since 0.65 the quiet screen (Dual Playbook 05; 0.62-0.64 showed OPTIONS there, with
    # PAUSE GAME the whole width): no tabs, no APP TOUR, FF the one thing to tap, and no tour drawn
    pg.evaluate('__frames = false; __poke(0xC39D, 0); __poke(0xCA82, 0);'); pg.wait_for_timeout(300)
    txt = ltexts(pg); qs = pg.evaluate('_linkQuiet()')
    check('link: waiting for the game: the quiet screen, no APP TOUR, FF alone', qs['on'] and qs['view'] == 'quiet' and 'APP TOUR' not in [q[0] for q in txt] and len(qs['taps']) == 1,
          json.dumps([[q[0] for q in txt][:12], qs['on'], qs['taps']]))
    pg.evaluate('_linkTourGo(0)'); check('link: waiting for the game: no tour drawn', lt(pg)['card'] is None)
    pg.evaluate('_linkTourGo(-1)')
    check('link flow: no errors', not errs, json.dumps(errs))
    ctx.close()
    # not while the game is paused (its frame counter still), nor in a boss fight, nor with the dance list up; in a town's street
    ctx, pg, errs = open_link(b, SR, DUMPS['field'], 640, 480, frames=False)
    pg.wait_for_timeout(3800); check('link: not while the game is paused', lt(pg)['at'] == -1)
    pg.evaluate('__frames = true'); pg.wait_for_timeout(3800); check('link: starts once it runs', lt(pg)['at'] == 0)
    ctx.close()
    ctx, pg, errs = open_link(b, SR, DUMPS['town'], 640, 480)
    pg.wait_for_timeout(4200); check('link: starts in a town\'s street (state 5)', lt(pg)['at'] == 0, json.dumps(lt(pg)['at']))
    ctx.close()
    ctx, pg, errs = open_link(b, SR, DUMPS['boss'], 640, 480)
    pg.wait_for_timeout(4200); check('link: not in a boss fight', lt(pg)['at'] == -1, json.dumps(lt(pg)['at']))
    ctx.close()
    ctx, pg, errs = open_link(b, SR, DUMPS['field'], 640, 480)
    pg.evaluate('onSelect()'); pg.wait_for_timeout(4000); check('link: not with the dance list up', lt(pg)['at'] == -1)
    ltap(pg, 6, 6); pg.wait_for_timeout(3800); check('link: starts once the list is closed', lt(pg)['at'] == 0, json.dumps(lt(pg)['at']))
    check('link: no errors (paused, boss, dance list)', not errs, json.dumps(errs))
    ctx.close()
    # LINK BUTTONS LARGER: the card's buttons take taps; a near miss of one is no tap on what's under the card
    ctx, pg, errs = open_link(b, SR, DUMPS['town'], 512, 446, big=200, seen=True)
    pg.evaluate('_linkTourGo(0)'); pg.wait_for_timeout(30)
    ltap_button(pg, 'NEXT'); check('link LARGER: tap NEXT', lt(pg)['at'] == 1)
    c = lt(pg)['card']; nb = c['buttons'][1]; ltap(pg, nb[1] + nb[3] // 2, nb[2] + nb[4] + 3)
    check('link LARGER: a near miss under NEXT does nothing', lt(pg)['at'] == 1 and lt(pg)['tab'] == lt(pg)['steps'][1][3], json.dumps([lt(pg)['at'], lt(pg)['tab']]))
    ltap_button(pg, 'BACK'); check('link LARGER: tap BACK', lt(pg)['at'] == 0)
    check('link LARGER: no errors', not errs, json.dumps(errs))
    ctx.close()

def link_previews(b, SR):
    """Every step at 4:3 and the Duo's shape with nothing from the ROM (no font, no ROM, no video): safe to share."""
    pv = os.path.join(OUT, 'previews'); os.makedirs(pv, exist_ok=True)
    for shape, vw, vh in (('4x3', 640, 480), ('duo', 512, 446)):
        ctx, pg, errs = open_link(b, SR, DUMPS['town'], vw, vh, seen=True, extra=NOROM)
        pg.evaluate('_linkTourGo(0)'); n = len(lt(pg)['steps'])
        for i in range(n):
            pg.evaluate('_linkTourGo(%d)' % i); pg.wait_for_timeout(40)
            pg.screenshot(path='%s/link_tour_%s_%02d.png' % (pv, shape, i + 1))
        check('previews %s: no errors' % shape, not errs, json.dumps(errs))
        ctx.close()

def link_part(b):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import showreel as SR
    which = os.environ.get('TOURLINK', 'all')                       # all, fit, flow or previews
    if which in ('all', 'fit'):
        lists = {}
        for shape, vw, vh in LINK_SHAPES:
            for big in ((100, 150, 200) if shape in ('duo', '4x3', '16x9') else (100,)):
                for dname in ('town', 'maze'):
                    lists['%s %s' % (dname, shape)] = link_fit(b, SR, dname, shape, vw, vh, big, shots=(big == 100 and shape in ('4x3', 'duo')))
        link_fit(b, SR, 'field', '4x3', 640, 480, 100)
        link_fit(b, SR, 'town', 'panel', 1280, 720, 100, panel=True)
        for k in ('town 4x3', 'town 16x9'): print('link %s: %s' % (k, ' / '.join(lists[k])), flush=True)
    if which in ('all', 'flow'): link_flow(b, SR)
    if which in ('all', 'previews'): link_previews(b, SR)

# ------------------------------------------------------------------ Shantae Link (RetroArch mode, Link 0.21)
import ramock as RM
RA_WORDS = {'dances': 'press Select, then each button on the beat', 'ff': "RetroArch's fast-forward",
            'options': "RetroArch's state slots 1 to 4, RETROARCH MENU"}
RA_HOOKS = r"""
if (!sessionStorage.getItem('tt.first')) { sessionStorage.setItem('tt.first', '1'); localStorage.setItem('sd.tab', JSON.stringify(%s)); localStorage.setItem('sd.worldView', JSON.stringify('map')); }
window.__css = function (x, y) { var c = document.getElementById('c'), r = c.getBoundingClientRect(); return [r.left + (x + 0.5) * r.width / c.width, r.top + (y + 0.5) * r.height / c.height]; };
(function () {        // the words drawn since the last whole-canvas fill: [text, x, y, scale, colour]
  window.__texts = [];
  var fr = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
    var c = this.canvas; if (c && c.id === 'c' && x === 0 && y === 0 && w === c.width && h === c.height) window.__texts = [];
    return fr.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__texts.push([String(s), x, y, sc || 1, String(col)]); return t.apply(this, arguments); };
  } });
})();
"""
def open_ra(b, dump, vw, vh, big=100, seen=True, setup_seen=True, state='', frames=True, tab='world', wait=1200):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(RM.mock(open(dump, 'rb').read(), state=state, seen=seen, setup_seen=setup_seen, frames=frames, big=big,
                               extra=RA_HOOKS % json.dumps(tab)))
    pg.goto('file://%s/app/assets/link/index.html' % ROOT); pg.wait_for_timeout(wait)
    return ctx, pg, errs
def stt(pg): return pg.evaluate('_setupTour()')
def stap_button(pg, name):
    c = stt(pg)['card']
    for bt in (c or {}).get('buttons', []):
        if bt[0] == name: ltap(pg, bt[1] + bt[3] // 2, bt[2] + bt[4] // 2); return True
    return False
def sent(pg): return pg.evaluate('__sent.slice()')

def setup_fit(b, state, shape, vw, vh, big, shots=False):
    """Every step of the setup screen's tour in one setup case, as link_fit checks the Link screen's."""
    ctx, pg, errs = open_ra(b, DUMPS['field'], vw, vh, big=big, state=state, wait=700)
    where = 'setup %s %s %d' % (state, shape, big)
    pg.evaluate('_setupTourGo(0)'); pg.wait_for_timeout(30)
    t = stt(pg); steps = t['steps']; n = len(steps); W, H = t['W'], t['H']
    bh = int(14 * (2 if big >= 200 else 1.5 if big >= 150 else 1) + 0.5)
    check(where + ' its steps', [s[0] for s in steps] == ['welcome', 'why', 'network', 'core', 'rom', 'again'], json.dumps([s[0] for s in steps]))
    check(where + ' the ROM step names the button as drawn', steps[4][1] == ('PICK ROM' if state == 'norom' else 'NEW ROM'), steps[4][1])
    # the TOUR button (top right) clear of every word on the setup screen
    pg.evaluate('_setupTourGo(-1)'); pg.wait_for_timeout(30)
    tb = stt(pg)['box'].get('tour'); txt = ltexts(pg)
    # GbGfx.text gets each word's left edge (G.textC works it out first), so these are the rectangles drawn
    words = [[q[0], q[1], q[2], len(q[0]) * 8 * q[3], 8 * q[3]] for q in txt if q[0] != 'TOUR']
    clash = [w for w in words if tb and overlap(tb, w[1:])]
    check(where + ' TOUR at the top right, clear of the words', tb is not None and tb[0] + tb[2] <= W - 2 and tb[1] >= 2 and not clash, json.dumps([tb, clash]))
    check(where + ' every word on the screen', all(w[1] >= 0 and w[1] + w[3] <= W and w[2] >= 0 and w[2] + w[4] <= H for w in words),
          json.dumps([w for w in words if not (w[1] >= 0 and w[1] + w[3] <= W and w[2] + w[4] <= H)][:4]))
    for i in range(n):
        pg.evaluate('_setupTourGo(%d)' % i); pg.wait_for_timeout(30)
        t = stt(pg); c = t['card']; s = steps[i]; w2 = '%s step %d %s' % (where, i + 1, s[1])
        if not check(w2 + ' drawn', c is not None and c['step'] == i and c['kind'] == 'setup', json.dumps(t['at'])): continue
        x, y, w, h = c['card']
        check(w2 + ' card on the screen', x >= 2 and y >= 2 and x + w <= W - 2 and y + h <= H - 2, json.dumps([c['card'], W, H]))
        check(w2 + ' card placed clear (not over the part)', c['at'] != 'over', c['at'])
        check(w2 + ' words within the card', all(len(l) <= (w - 20) // 8 for l in c['lines']), json.dumps(c['lines']))
        check(w2 + ' words above the buttons', 28 + bh + 10 * len(c['lines']) <= h and c['buttons'][0][4] == bh, '%d lines in %d, buttons %d' % (len(c['lines']), h, c['buttons'][0][4]))
        check(w2 + ' title and n/N apart', 10 + len(s[1]) * 8 + 8 <= w - 10 - len('%d/%d' % (i + 1, n)) * 8, '%s in %d' % (s[1], w))
        r = c['r']
        if not s[5]: check(w2 + ' no frame, the middle', r is None and c['at'] == 'middle', json.dumps([r, c['at']]))
        else:
            part = t['box'].get(s[5])
            if check(w2 + ' frames its part', r is not None and part is not None and r == clamp(part, W, H), json.dumps([r, part])):
                check(w2 + ' frame on the screen', r[0] >= 3 and r[1] >= 3 and r[0] + r[2] <= W - 3 and r[1] + r[3] <= H - 3, json.dumps(r))
                check(w2 + ' card clear of the frame', not overlap(c['card'], [r[0] - 3, r[1] - 3, r[2] + 6, r[3] + 6]), json.dumps([c['card'], r]))
                txt = ltexts(pg); inside = [q[0] for q in txt if q[1] >= r[0] - 4 and q[1] < r[0] + r[2] and q[2] >= r[1] and q[2] + 8 <= r[1] + r[3] + 2]
                want = {'why': None, 'network': '  NETWORK COMMANDS: ON', 'core': '4 LOAD SHANTAE (USA)', 'rom': s[1], 'again': 'TOUR'}[s[0]]
                if s[0] == 'network': check(w2 + ' round the first four lines', 'USE RETROARCH NIGHTLY' in inside and '2 COMMAND PORT 55355' in inside and '3 CORE: GAMBATTE OR MGBA' not in inside, json.dumps(inside))
                if s[0] == 'core': check(w2 + ' round the last two lines', '3 CORE: GAMBATTE OR MGBA' in inside and '4 LOAD SHANTAE (USA)' in inside and '2 COMMAND PORT 55355' not in inside, json.dumps(inside))
                if s[0] in ('rom', 'again'):
                    bx = [q for q in txt if q[0] == want]
                    check(w2 + ' round its button', len(bx) >= 1 and r[0] <= bx[0][1] and bx[0][1] + len(want) * 8 <= r[0] + r[2], json.dumps([bx[:1], r]))
                if s[0] == 'why':
                    first = [q for q in txt if q[2] == r[1] + 2]
                    check(w2 + ' round the status lines', len(first) >= 1 and all(r[0] <= q[1] and q[1] + len(q[0]) * 8 <= r[0] + r[2] for q in txt if r[1] <= q[2] < r[1] + r[3] - 4),
                          json.dumps([first[:1], r]))
        txt = [q[0] for q in ltexts(pg)]
        check(w2 + ' title, n/N, buttons and every line drawn', s[1] in txt and ('%d/%d' % (i + 1, n)) in txt and ('SKIP' if i == 0 else 'BACK') in txt
              and ('DONE' if i == n - 1 else 'NEXT') in txt and all(l in txt for l in c['lines']), json.dumps(txt[-12:]))
        if shots: pg.screenshot(path='%s/setup_%s_%s_%d_%02d.png' % (OUT, state, shape, big, i + 1))
    check(where + ' no errors', not errs, json.dumps(errs))
    ctx.close()

def setup_flow(b):
    field = open(DUMPS['field'], 'rb').read()
    # no ROM picked, the tour not seen: by itself after 1.5 s of the setup screen
    ctx, pg, errs = open_ra(b, DUMPS['field'], 640, 480, state='norom', setup_seen=False, wait=700)
    t = stt(pg); check('setup: not at once', t['at'] == -1 and t['card'] is None, json.dumps(t['at']))
    pg.wait_for_timeout(2000); t = stt(pg)
    check('setup: starts by itself after 1.5 s of the setup screen', t['at'] == 0 and t['card'] is not None and t['card']['kind'] == 'setup', json.dumps(t['at']))
    n = len(t['steps'])
    rom = t['box']['rom']; tour = t['box']['tour']
    ltap(pg, rom[0] + rom[2] // 2, rom[1] + 6); ltap(pg, tour[0] + 10, tour[1] + 6)
    t = stt(pg); check('setup: PICK ROM and TOUR under the card do nothing', t['at'] == 0 and 'PICKROM' not in sent(pg), json.dumps([t['at'], sent(pg)]))
    stap_button(pg, 'NEXT'); check('setup: tap NEXT', stt(pg)['at'] == 1)
    stap_button(pg, 'NEXT'); stap_button(pg, 'BACK'); check('setup: tap BACK', stt(pg)['at'] == 1)
    for k in range(2, n):
        stap_button(pg, 'NEXT'); check('setup: step %d' % (k + 1), stt(pg)['at'] == k, json.dumps(stt(pg)['at']))
    t = stt(pg); check('setup: the last step says DONE', t['card'] and t['card']['buttons'][1][0] == 'DONE', json.dumps(t['card'] and t['card']['buttons']))
    stap_button(pg, 'DONE'); t = stt(pg)
    check('setup: DONE ends it and marks it seen', t['at'] == -1 and t['card'] is None and t['seen'] and t['stored'] == 1, json.dumps([t['at'], t['seen'], t['stored']]))
    check('setup: the Link screen\'s tour mark left alone', pg.evaluate("localStorage.getItem('sd.tour')") == '1', pg.evaluate("localStorage.getItem('sd.tour')"))
    ltap(pg, rom[0] + rom[2] // 2, rom[1] + 6); check('setup: PICK ROM works again after it', sent(pg).count('PICKROM') == 1, json.dumps(sent(pg)))
    pg.reload(); pg.wait_for_timeout(3000); t = stt(pg)
    check('setup: seen: not again after a reload', t['at'] == -1 and t['card'] is None, json.dumps(t['at']))
    ltap(pg, tour[0] + 20, tour[1] + 6); t = stt(pg)
    check('setup: TOUR shows it again from its start', t['at'] == 0 and t['card'] is not None, json.dumps(t['at']))
    stap_button(pg, 'SKIP'); t = stt(pg); check('setup: SKIP ends it, seen', t['at'] == -1 and t['seen'], json.dumps([t['at'], t['seen']]))
    pg.evaluate('_setupTourReset()'); pg.wait_for_timeout(2200)
    check('setup: reset: it starts again by itself', stt(pg)['at'] == 0, json.dumps(stt(pg)['at']))
    # the game read (RetroArch plays Shantae, the ROM picked): the Link screen, the tour hidden at its step; back with the setup screen
    stap_button(pg, 'NEXT'); stap_button(pg, 'NEXT')
    RM.set_state(pg, '', field); pg.wait_for_timeout(900); t = stt(pg)
    check('setup: the game read: the Link screen, no setup card', t['card'] is None and t['at'] == 2 and pg.evaluate('_linkQuiet().view') in ('page', 'quiet'), json.dumps([t['at'], pg.evaluate('_linkQuiet().view')]))
    RM.set_state(pg, 'nogame'); pg.wait_for_timeout(600); t = stt(pg)
    check('setup: the game gone: the card back at its step', t['at'] == 2 and t['card'] is not None and t['card']['step'] == 2, json.dumps([t['at'], t['card'] and t['card']['step']]))
    check('setup flow: no errors', not errs, json.dumps(errs))
    ctx.close()
    # a running game read at once: no setup tour, however long the Link screen is up
    ctx, pg, errs = open_ra(b, DUMPS['field'], 640, 480, setup_seen=False, wait=3200)
    t = stt(pg); check('setup: a game read at once: never shown', t['at'] == -1 and t['card'] is None and not t['seen'], json.dumps([t['at'], t['seen']]))
    RM.set_state(pg, 'noreply'); pg.wait_for_timeout(2400); t = stt(pg)
    check('setup: RetroArch gone: it starts after 1.5 s of the setup screen', t['at'] == 0 and t['card'] is not None, json.dumps(t['at']))
    check('setup (game first): no errors', not errs, json.dumps(errs))
    ctx.close()
    # RetroArch paused over a game: not the setup screen, so no setup tour; the setup screen itself never dimmed
    ctx, pg, errs = open_ra(b, DUMPS['field'], 640, 480, state='nogame', wait=900)
    check('setup: not paused-dimmed', not pg.evaluate('_linkQuiet().paused'))
    check('setup (paused): no errors', not errs, json.dumps(errs))
    ctx.close()

def ra_flow(b):
    field = open(DUMPS['field'], 'rb').read()
    ctx, pg, errs = open_ra(b, DUMPS['field'], 640, 480, seen=False, wait=900)
    pg.wait_for_timeout(400); t = lt(pg); check('ra: not before 3 s of play', t['at'] == -1 and t['card'] is None, json.dumps([t['at'], t['calm']]))
    pg.wait_for_timeout(3000); t = lt(pg)
    check('ra: starts by itself after 3 s with RetroArch\'s frame counter moving', t['at'] == 0 and t['card'] is not None, json.dumps([t['at'], t['calm']]))
    n = len(t['steps'])
    ids = [s[0] for s in t['steps']]
    for k in range(1, n):
        ltap_button(pg, 'NEXT'); t = lt(pg)
        check('ra: step %d (%s) shows its tab' % (k + 1, t['steps'][k][1]), t['at'] == k and t['tab'] == t['steps'][k][3], json.dumps([t['at'], t['tab']]))
    ltap_button(pg, 'DONE'); t = lt(pg)
    check('ra: DONE ends it and marks it seen', t['at'] == -1 and t['seen'] and t['stored'] == 1, json.dumps([t['at'], t['seen'], t['stored']]))
    check('ra: the tour sent nothing to RetroArch', not [c for c in sent(pg) if not c.startswith('PACED')], json.dumps(sent(pg)))
    pg.reload(); pg.wait_for_timeout(4200); check('ra: seen: not again after a reload', lt(pg)['at'] == -1)
    check('ra flow: no errors', not errs, json.dumps(errs))
    ctx.close()
    # RetroArch paused (GET_STATUS PAUSED, the frame counter still): no tour; it starts once the game runs
    ctx, pg, errs = open_ra(b, DUMPS['field'], 640, 480, seen=False, frames=False, wait=600)
    RM.set_state(pg, 'paused'); pg.wait_for_timeout(3800)
    check('ra: not while RetroArch is paused', lt(pg)['at'] == -1 and pg.evaluate('_linkQuiet().paused'), json.dumps([lt(pg)['at'], pg.evaluate('_linkQuiet().paused')]))
    RM.set_state(pg, ''); pg.evaluate('__frames = true'); pg.wait_for_timeout(3800)
    check('ra: starts once it runs', lt(pg)['at'] == 0, json.dumps(lt(pg)['at']))
    check('ra (paused): no errors', not errs, json.dumps(errs))
    ctx.close()
    return ids

def ra_options(b):
    """APP TOUR in OPTIONS beside RETROARCH MENU, or on a row of its own where the pane is narrow: both work."""
    for shape, vw, vh in LINK_SHAPES:
        ctx, pg, errs = open_ra(b, DUMPS['field'], vw, vh, tab='options', wait=1500)
        where = 'ra options %s' % shape
        txt = ltexts(pg); at = [q for q in txt if q[0] == 'APP TOUR']; mn = [q for q in txt if q[0] == 'RETROARCH MENU']
        ok = len(at) == 1 and len(mn) == 1
        if check(where + ': APP TOUR and RETROARCH MENU', ok, json.dumps([q[0] for q in txt][:24])):
            W = pg.evaluate('_linkTour().W')
            beside = at[0][2] == mn[0][2]
            check(where + ': %s, apart' % ('beside it' if beside else 'under it'), (at[0][1] > mn[0][1] + 14 * 8 if beside else at[0][2] >= mn[0][2] + 16)
                  and at[0][1] + 64 <= W, json.dumps([at, mn]))
            n0 = len(sent(pg)); ltap(pg, mn[0][1] + 8, mn[0][2] + 3)
            check(where + ': RETROARCH MENU sends MENU_TOGGLE', sent(pg)[n0:] == ['MENU_TOGGLE'], json.dumps(sent(pg)[n0:]))
            ltap(pg, at[0][1] + 8, at[0][2] + 3); t = lt(pg)
            check(where + ': APP TOUR: the tour from its start', t['at'] == 0 and t['card'] is not None, json.dumps(t['at']))
            pg.evaluate('_linkTourGo(-1)')
        check(where + ': no errors', not errs, json.dumps(errs))
        ctx.close()

def ra_previews(b):
    """The setup tour's steps with no ROM picked (the page's own letters, nothing from the game): safe to share."""
    pv = os.path.join(OUT, 'previews'); os.makedirs(pv, exist_ok=True)
    for shape, vw, vh in (('4x3', 640, 480), ('duo', 512, 446)):
        ctx, pg, errs = open_ra(b, DUMPS['field'], vw, vh, state='norom', wait=700)
        n = len(stt(pg)['steps'])
        pg.screenshot(path='%s/setup_screen_%s.png' % (pv, shape))
        for i in range(n):
            pg.evaluate('_setupTourGo(%d)' % i); pg.wait_for_timeout(40)
            pg.screenshot(path='%s/setup_tour_%s_%02d.png' % (pv, shape, i + 1))
        check('setup previews %s: no errors' % shape, not errs, json.dumps(errs))
        ctx.close()

def ra_part(b):
    which = os.environ.get('TOURLINK', 'all')
    if which in ('all', 'fit'):
        lists = {}
        for shape, vw, vh in LINK_SHAPES:
            for big in ((100, 150, 200) if shape in ('duo', '4x3', '16x9') else (100,)):
                for dname in ('town', 'maze'):
                    lists['%s %s' % (dname, shape)] = link_fit(b, None, dname, shape, vw, vh, big, ra=True, shots=(big == 100 and shape in ('4x3', 'duo')))
                for state in RM.SETUP:
                    setup_fit(b, state, shape, vw, vh, big, shots=(big == 100 and shape in ('4x3', 'duo') and state in ('nogame', 'badrom')))
        for k in ('town 4x3', 'town 16x9'): print('ra %s: %s' % (k, ' / '.join(lists[k])), flush=True)
    if which in ('all', 'flow'):
        setup_flow(b); ra_flow(b); ra_options(b)
    if which in ('all', 'previews'): ra_previews(b)

if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch()
        part = os.environ.get('TOURPART', 'all')
        if part in ('all', 'launcher'): launcher_part(b)
        if part in ('all', 'link'): link_part(b)
        if part in ('all', 'ra'): ra_part(b)
        b.close()
    print('%d checks, %d failed' % (NCHECK[0], len(FAILS)))
    for f in FAILS[:40]: print('  ' + f)
    print('ALL PASS' if not FAILS else 'FAILED')
    sys.exit(1 if FAILS else 0)
