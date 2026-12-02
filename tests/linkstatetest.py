#!/usr/bin/env python3
"""linkstatetest.py [OUT] - the Link page's SAVE STATES in Shantae Dual (0.60, Dual Playbook 12-save-states.md), headless Chromium,
Dual's Native mock (tests/showreel.py) over a driver dump, with save calls recorded. Checked:
  - at the Duo's 4:3 (NORMAL and LARGER), 16:9, a near-square 256x223 page, a portrait phone and SINGLE SCREEN's panel, and in the
    Tinkertank fight (three boss rows under the pane) at LARGER, 16:9 and near-square: four cards
    (SLOT n, the date or EMPTY, SAVE and LOAD) inside the pane, nothing overlapping;
  - arming with real taps: SAVE on an empty slot saves at once; SAVE on a used slot and LOAD arm (SURE? on the button, the line
    under the cards) and the second tap acts; another card button arms itself; any other button (PAUSE GAME), a tap on nothing
    and 3 s disarm; LOAD on an empty slot
    does nothing; SAVED TO SLOT n, LOADED SLOT n, SAVE FAILED, LOAD FAILED;
  - a load closes SINGLE SCREEN's panel (N.panel(false)) and the overlay (N.close());
  - pictures: a wide one keeps 2:1, a 160x144 one 10:9, a used slot with none shows the dimmed logo.
Stand-in pictures; the ROM font and the dump's map are drawn too, so OUT's screenshots stay out of chat."""
import base64, io, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR
from PIL import Image
from playwright.sync_api import sync_playwright
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/linkstate'
PAGE = os.environ.get('LINKPAGE', '/home/claude/shantae-dual/app/assets/link')      # LINKPAGE: test a copy of the page
os.makedirs(OUT, exist_ok=True)
DUMP = open('/home/claude/work/smoke/dumps/lk60.bin', 'rb').read()
TANK = open('/home/claude/work/boss_t/tank.bin', 'rb').read()      # the Tinkertank: three boss rows take the pane's bottom (bosstest.py's dump)
def png(w, h, a, b):
    im = Image.new('RGB', (w, h), a)
    for x in range(0, w, 16): im.paste(b, (x, 0, x + 8, h))
    o = io.BytesIO(); im.save(o, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(o.getvalue()).decode()
WIDE, NARROW = png(288, 144, (40, 90, 160), (220, 200, 90)), png(160, 144, (150, 60, 120), (90, 200, 140))
FAILS = []
def check(where, ok, what=''):
    print('[%s] %s %s' % ('ok' if ok else 'FAIL', where, '' if ok else what), flush=True)
    if not ok: FAILS.append('%s: %s' % (where, what))

EXTRA = r"""
window.__slots = [{n:1,time:Date.now()-26*36e5},{n:2,time:0},{n:3,time:Date.now()-6e4},{n:4,time:0}];
window.__thumbs = {1:'@WIDE@', 3:'@NARROW@'}; window.__calls = [];
Native.slots = function () { return JSON.stringify(window.__slots); };
Native.thumb = function (n) { return window.__thumbs[n] || ''; };
Native.saveSlot = function (n) { __calls.push('save ' + n); if (window.__saveFail) return false; __slots[n - 1].time = Date.now(); __thumbs[n] = '@NARROW@'; return true; };
Native.loadSlot = function (n) { __calls.push('load ' + n); return !window.__loadFail; };
Native.running = function () { return window.__running !== false; };
Native.panelOn = function () { return !!window.__panelOn; };
Native.panel = function (o) { __calls.push('panel ' + o); window.__panelOn = !!o; };
Native.overlay = function () { return !!window.__overlay; };
Native.close = function () { __calls.push('close'); window.__overlay = false; };
Native.buttons = function () { return window.__big || 100; };
Native.menu = function () { __calls.push('menu'); };
window.__css = function (x, y) { var c = document.getElementById('c'), r = c.getBoundingClientRect(); return [r.left + (x + 0.5) * r.width / c.width, r.top + (y + 0.5) * r.height / c.height]; };
(function () {        // the words drawn in the last frame (since the last whole-canvas fill), and the pictures
  window.__texts = []; window.__pics = [];
  var fr = CanvasRenderingContext2D.prototype.fillRect, di = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
    var c = this.canvas; if (c && c.id === 'c' && x === 0 && y === 0 && w === c.width && h === c.height) { window.__texts = []; window.__pics = []; }
    return fr.apply(this, arguments);
  };
  CanvasRenderingContext2D.prototype.drawImage = function (im) {
    var c = this.canvas; if (c && c.id === 'c' && arguments.length === 5 && im instanceof HTMLImageElement) window.__pics.push([im.width, im.height, arguments[3], arguments[4]]);
    return di.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__texts.push([String(s), x, y, sc || 1, String(col)]); return t.apply(this, arguments); };
  } });
})();
""".replace('@WIDE@', WIDE).replace('@NARROW@', NARROW)

def open_page(b, vw, vh, dpr=1, pre='', dump=None):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(SR.mock(dump or DUMP)); pg.add_init_script(EXTRA + pre)
    pg.add_init_script("try { localStorage.setItem('sd.tab', JSON.stringify('options')); } catch (e) {}")
    pg.goto('file://%s/index.html' % PAGE); pg.wait_for_timeout(900)
    return ctx, pg, errs
def frame(pg): pg.wait_for_timeout(130); return pg.evaluate('[__texts, __pics, (function(){var c=document.getElementById("c");return [c.width,c.height];})()]')
def calls(pg): return pg.evaluate('__calls.splice(0)')
def labels(T):        # the card buttons' labels in draw order: card n's SAVE then LOAD
    return [t for t in T if t[0] in ('SAVE', 'LOAD', 'SURE?') and t[3] == 1][:8]
def click_at(pg, x, y):
    cx, cy = pg.evaluate('([x, y]) => __css(x, y)', [x, y]); pg.mouse.click(cx, cy); pg.wait_for_timeout(40)
def tapbtn(pg, n, what):
    T, P, WH = frame(pg); L = labels(T); t = L[2 * (n - 1) + (1 if what == 'load' else 0)]
    click_at(pg, int(t[1] + len(t[0]) * 4), int(t[2] + 4))
def words(pg): T, P, WH = frame(pg); return [t[0] for t in T]
def overlap(a, b): return min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 0 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0

SHAPES = [(640, 480, 1, '', 'Duo 4x3'), (640, 480, 1, 'window.__big = 200;', 'Tinkertank fight, Duo LARGER', TANK), (854, 480, 1, '', 'Tinkertank fight, 16x9', TANK),
          (413, 360, 1, '', 'Tinkertank fight, near-square', TANK), (640, 480, 1, 'window.__big = 200;', 'Duo LARGER'), (854, 480, 1, '', '16x9'),
          (413, 360, 1, '', 'near-square'), (412, 915, 1, '', 'phone'), (960, 540, 2, 'window.__panelOn = true;', 'SINGLE SCREEN panel')]
with sync_playwright() as p:
    b = p.chromium.launch()
    for sh in SHAPES:
        vw, vh, dpr, pre, name = sh[:5]
        ctx, pg, errs = open_page(b, vw, vh, dpr, pre, sh[5] if len(sh) > 5 else None)
        T, P, WH = frame(pg); W, H = WH
        L = labels(T)
        check('%s: 4 cards, SAVE and LOAD on each' % name, [t[0] for t in L] == ['SAVE', 'LOAD'] * 4, [t[0] for t in L])
        check('%s: SLOT 1-4, dates and EMPTY' % name, all(any(t[0] == 'SLOT %d' % n for t in T) for n in range(1, 5)) and
              any(t[0].startswith('YESTERDAY') for t in T) and any(t[0].startswith('TODAY') or t[0] == 'TODAY' for t in T) and sum(t[0] == 'EMPTY' for t in T) >= 2,
              [t[0] for t in T][:30])
        check('%s: words inside the page' % name, all(t[1] >= 0 and t[1] + len(t[0]) * 8 * t[3] <= W and t[2] >= 0 and t[2] + 8 * t[3] <= H for t in T))
        box = lambda t: (t[1], t[2], len(t[0].rstrip()) * 8 * t[3], 8 * t[3])
        bad = [(a[0], c[0]) for i, a in enumerate(T) for c in T[i + 1:] if a[0].strip() and c[0].strip() and overlap(box(a), box(c)) and not (a[0] == c[0] and abs(a[1] - c[1]) <= 1)]
        check('%s: no words overlap' % name, not bad, bad[:4])
        pg.screenshot(path='%s/link_%s.png' % (OUT, name.replace(' ', '_')))
        check('%s: no page errors' % name, not errs, errs[:2])
        ctx.close()
    # ---------------------------------------------------------------- arming at the Duo's 4:3
    ctx, pg, errs = open_page(b, 640, 480); calls(pg)
    # pictures, before any save replaces them
    T, P, WH = frame(pg)
    wide = [q for q in P if q[0] == 288]; narrow = [q for q in P if q[0] == 160]
    check('the wide picture keeps 2:1', wide and abs(wide[0][2] / wide[0][3] - 2.0) < 0.1, wide)
    check('the 160x144 picture keeps 10:9', narrow and abs(narrow[0][2] / narrow[0][3] - 160 / 144) < 0.1, narrow)
    tapbtn(pg, 2, 'save'); c = calls(pg); w = words(pg)
    check('SAVE on an empty slot saves at once', c == ['save 2'] and 'SAVED TO SLOT 2' in w, (c, w[-6:]))
    tapbtn(pg, 1, 'save'); c = calls(pg); w = words(pg)
    check('SAVE on a used slot arms it (SURE?, the line)', not c and 'SURE?' in w and 'TAP AGAIN TO SAVE OVER SLOT 1.' in w, (c, w[-8:]))
    T, P, WH = frame(pg); sure = [t for t in T if t[0] == 'SURE?'][0]
    check('  SURE? in the warning colour', sure[4] == '#0c0418', sure)
    tapbtn(pg, 1, 'save'); c = calls(pg); w = words(pg)
    check('  a second tap saves over it', c == ['save 1'] and 'SAVED TO SLOT 1' in w, (c, w[-6:]))
    tapbtn(pg, 3, 'load'); c = calls(pg); w = words(pg)
    check('LOAD arms (the line: play since then is lost)', not c and 'TAP AGAIN TO LOAD SLOT 3.' in w and 'PLAY SINCE THEN IS LOST.' in w, (c, w[-8:]))
    tapbtn(pg, 1, 'load'); c = calls(pg); w = words(pg)
    check('another button arms itself', not c and 'TAP AGAIN TO LOAD SLOT 1.' in w, (c, w[-8:]))
    tapbtn(pg, 1, 'load'); c = calls(pg); w = words(pg)
    check('  a second tap loads', c == ['load 1'] and 'LOADED SLOT 1' in w, (c, w[-6:]))
    tapbtn(pg, 4, 'load'); c = calls(pg); w = words(pg)
    check('LOAD on an empty slot does nothing', not c and 'SURE?' not in w, (c, w[-6:]))
    tapbtn(pg, 3, 'save'); click_at(pg, 300, 200); w = words(pg)
    check('a tap on nothing disarms', 'SURE?' not in w, w[-6:])
    tapbtn(pg, 3, 'save'); T, P, WH = frame(pg); pz = [t for t in T if t[0] == 'PAUSE GAME']; calls(pg)
    if pz: click_at(pg, int(pz[0][1] + len(pz[0][0]) * 4), int(pz[0][2] + 4))
    c = calls(pg); w = words(pg)
    check('another button (PAUSE GAME) disarms and acts', pz and c == ['menu'] and 'SURE?' not in w and not any(x.startswith('TAP AGAIN') for x in w), (pz[:1], c, w[-6:]))
    tapbtn(pg, 3, 'save'); c = calls(pg); w = words(pg)
    check('  then SAVE 3 arms again, nothing saved', not c and 'SURE?' in w, (c, w[-6:]))
    click_at(pg, 300, 200)
    tapbtn(pg, 3, 'save'); pg.wait_for_timeout(3300); w = words(pg)
    check('3 s disarm', 'SURE?' not in w, w[-6:])
    pg.evaluate('window.__saveFail = true; window.__loadFail = true'); calls(pg)
    tapbtn(pg, 4, 'save'); w = words(pg)
    check('SAVE FAILED', 'SAVE FAILED' in w, w[-6:])
    tapbtn(pg, 3, 'load'); tapbtn(pg, 3, 'load'); w = words(pg)
    check('LOAD FAILED', 'LOAD FAILED' in w, w[-6:])
    pg.evaluate('window.__loadFail = false; window.__overlay = true'); calls(pg)
    tapbtn(pg, 3, 'load'); tapbtn(pg, 3, 'load'); c = calls(pg)
    check('a load closes the overlay', c == ['load 3', 'close'], c)

    check('no page errors (arming)', not errs, errs[:2])
    ctx.close()
    # a used slot with no picture; SINGLE SCREEN: a load closes the panel
    ctx, pg, errs = open_page(b, 960, 540, 2, "window.__panelOn = true; window.__thumbs[3] = '';"); calls(pg)
    T, P, WH = frame(pg)
    check('a used slot with no picture: the dimmed logo', any(t[0] in ('Shantae', 'S') and t[4] == '#5a3a6a' for t in T), [t for t in T if t[4] == '#5a3a6a'])
    tapbtn(pg, 1, 'load'); tapbtn(pg, 1, 'load'); c = calls(pg)
    check('SINGLE SCREEN: a load closes the panel', c == ['load 1', 'panel false'], c)
    check('no page errors (panel)', not errs, errs[:2])
    ctx.close()
    b.close()
print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
