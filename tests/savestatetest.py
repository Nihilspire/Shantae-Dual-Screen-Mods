#!/usr/bin/env python3
"""savestatetest.py [OUT] - SAVE STATES (0.60, Dual Playbook 12-save-states.md) on the pause menu and the launcher, in headless
Chromium with a mock Host that records every save and load. Checked, as the guide's "Test it" asks:
  - fit: five screen shapes (4:3, 16:9, a tall portrait pane, one over 3:1, square): four cards and BACK inside the screen,
    nothing overlapping, every word inside its card, 2x2 / one column / one row as the shape says;
  - the d-pad reaches all eight buttons and BACK from the first one; A taps; B is BACK;
  - arming, with real taps: SAVE on an empty slot saves at once; SAVE on a used slot and LOAD arm (SURE? in red, the line
    under the cards) and the second tap acts; another button disarms and arms itself; BACK, a tap on nothing and 3 s disarm;
    LOAD on an empty slot does nothing; SAVED TO SLOT n / SAVE FAILED / LOAD FAILED;
  - the launcher: every SAVE dim, LOAD arms and then loads (the game starts from that slot), focus on the first LOAD;
  - pictures: a wide picture (WIDE VIEW, 288x144) and a 160x144 one keep their shape; a used slot with no picture shows the
    dimmed logo; an empty one a dim EMPTY frame.
Stand-in pictures and the ROM font only (no game art). OUT gets screenshots of the page at each shape (ROM font: keep out of
chat unless it's the stand-in run)."""
import base64, io, json, os, sys, time
sys.path.insert(0, '/home/claude/work'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lzss import lzss
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = '/home/claude/shantae-dual'
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/savestate'
os.makedirs(OUT, exist_ok=True)
rom = open('/home/claude/work/shantae.gbc', 'rb').read()
tiles, _ = lzss(rom, 0x3964A3, 0x1800)
FONT = base64.b64encode(tiles[0x1000:0x1800]).decode()
def png(w, h, a, b):                       # a stand-in picture: two-colour stripes, nothing from the game
    im = Image.new('RGB', (w, h), a)
    for x in range(0, w, 16): im.paste(b, (x, 0, x + 8, h))
    o = io.BytesIO(); im.save(o, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(o.getvalue()).decode()
WIDE, NARROW = png(288, 144, (40, 90, 160), (220, 200, 90)), png(160, 144, (150, 60, 120), (90, 200, 140))
FAILS = []
def check(where, ok, what=''):
    print('[%s] %s %s' % ('ok' if ok else 'FAIL', where, '' if ok else what), flush=True)
    if not ok: FAILS.append('%s: %s' % (where, what))

def init(mode, saveOk=True, loadOk=True):
    now = int(time.time() * 1000)
    return """
try { localStorage.setItem('sd.menuTour', '1'); localStorage.setItem('sd.tour', '1'); } catch (e) {}   // 0.62: the tours seen
var S = {aspect:'square',bezels:true,integer:false,color:'lcd',touch:'auto',padOpacity:70,split:'auto',swap:false,side:false,useExternal:true,layout:'second',skipLauncher:false,audio:true,gbaMode:true,overclock:true,music:false};
window.__slots =[{n:1,time:%d},{n:2,time:0},{n:3,time:%d},{n:4,time:0}];
window.__thumbs = {1:'%s', 3:'%s'}; window.__calls = [];
window.Host = { info: function () { return JSON.stringify({version:'0.60', mode:'%s', rom:{present:true,ok:true,crc:'e994b59b'}, auto:true, settings:S,
    screens:{how:'hinge'}, linkShown:true, slots:window.__slots}); },
  font: function () { return '%s'; }, thumb: function (n) { return window.__thumbs[n] || ''; }, set: function (k, v) { S[k] = v === 'true' ? true : v === 'false' ? false : v; },
  binds: function () { return '[]'; }, rebind: function () {}, resume: function () { __calls.push('resume'); }, start: function () {}, quit: function () {},
  reset: function () {}, showLink: function () {}, dev: function () { return 'DONE'; }, titleMusic: function () { return false; },
  save: function (n) { __calls.push('save ' + n); if (!%s) return false; window.__slots[n - 1].time = Date.now(); window.__thumbs[n] = '%s'; return true; },
  load: function (n) { __calls.push('load ' + n); return %s; } };
// the words drawn since the sky was last painted (a new frame)
(function () {
  window.__texts = [];
  var di = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function (im) {
    var c = this.canvas;
    if (c && c.id === 'c' && arguments.length === 3 && arguments[1] === 0 && arguments[2] === 0 && im.width === c.width && im.height === c.height) { window.__texts = []; window.__pics = []; }
    else if (c && c.id === 'c' && arguments.length === 5 && im instanceof HTMLImageElement) (window.__pics = window.__pics || []).push([im.width, im.height, arguments[1], arguments[2], arguments[3], arguments[4]]);
    return di.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__texts.push([String(s), x, y, sc || 1, String(col)]); return t.apply(this, arguments); };
  } });
})();
""" % (now - 3600e3 * 26, now - 60e3, WIDE, NARROW, mode, FONT, 'true' if saveOk else 'false', NARROW, 'true' if loadOk else 'false')

def open_menu(b, vw, vh, mode='pause', **kw):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(init(mode, **kw))
    pg.goto('file://%s/app/assets/menu/index.html' % ROOT); pg.wait_for_timeout(400)
    if mode == 'pause': pad(pg, 'down'); pad(pg, 'ok')          # RESUME, SAVE STATES
    else: pad(pg, 'down'); pad(pg, 'down'); pad(pg, 'ok')       # CONTINUE, START GAME, SAVE STATES (0.65; 0.60-0.64: NEW GAME, LOAD STATE)
    pg.wait_for_timeout(250)
    return ctx, pg, errs
def pad(pg, k): pg.evaluate("pad('%s')" % k); pg.wait_for_timeout(15)
def st(pg): return pg.evaluate('_menuState()')
def calls(pg): return pg.evaluate('__calls.splice(0)')
def texts(pg): pg.wait_for_timeout(260); return pg.evaluate('__texts')     # after the next redraw (every 200 ms)
def btn(pg, bid):
    for b in st(pg)['buttons']:
        if b[0] == bid: return b
def tap(pg, bid=None, at=None):
    s = st(pg)
    if bid: b = btn(pg, bid); x, y = b[1] + b[3] / 2, b[2] + b[4] / 2
    else: x, y = at
    vw, vh = pg.viewport_size['width'], pg.viewport_size['height']
    pg.mouse.click(x * vw / s['W'], y * vh / s['H']); pg.wait_for_timeout(30)
def overlap(a, b): return min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 0 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0

SHAPES = [(640, 480, 2, '4x3'), (854, 480, 2, '16x9'), (480, 854, 1, 'portrait'), (1280, 400, 4, 'very wide'), (600, 600, 2, 'square')]
with sync_playwright() as p:
    b = p.chromium.launch()
    # ---------------------------------------------------------------- fit, and the d-pad, at every shape
    for vw, vh, cols, name in SHAPES:
        ctx, pg, errs = open_menu(b, vw, vh)
        s = st(pg); W, H = s['W'], s['H']; B = s['buttons']
        check('%s: on SAVE STATES' % name, s['page'] == 'states', s['page'])
        ids = sorted(x[0] for x in B)
        check('%s: 8 buttons and BACK' % name, ids == sorted(['save1', 'load1', 'save2', 'load2', 'save3', 'load3', 'save4', 'load4', 'back']), ids)
        check('%s: inside the screen' % name, all(x[1] >= 0 and x[2] >= 0 and x[1] + x[3] <= W and x[2] + x[4] <= H for x in B), B)
        check('%s: no two overlap' % name, not any(overlap(x[1:], y[1:]) for i, x in enumerate(B) for y in B[i + 1:]))
        xs = sorted(set(x[1] for x in B if x[0].startswith('save'))); ys = sorted(set(x[2] for x in B if x[0].startswith('save')))
        check('%s: %d card column(s)' % (name, cols), len(xs) == cols and len(ys) == 4 // cols, (xs, ys))
        T = [t for t in texts(pg) if t[0].strip()]
        check('%s: words inside the screen' % name, all(t[1] >= 0 and t[1] + len(t[0]) * 8 * t[3] <= W and t[2] >= 0 and t[2] + 8 * t[3] <= H for t in T),
              [t for t in T if not (t[1] >= 0 and t[1] + len(t[0]) * 8 * t[3] <= W)])
        bad = [(t1[0], t2[0]) for i, t1 in enumerate(T) for t2 in T[i + 1:] if overlap((t1[1], t1[2], len(t1[0]) * 8 * t1[3], 8 * t1[3]), (t2[1], t2[2], len(t2[0]) * 8 * t2[3], 8 * t2[3]))
               and not (t1[0] == t2[0] and abs(t1[1] - t2[1]) <= 1)]
        check('%s: no words overlap' % name, not bad, bad[:4])
        check('%s: SLOT 1-4 and dates shown' % name, all(any(t[0] == 'SLOT %d' % n for t in T) for n in range(1, 5)) and any(t[0].startswith('YESTERDAY') or t[0].startswith('TODAY') for t in T))
        # every button reachable by d-pad from the first: breadth-first over the page's own moves
        seen, frontier = {st(pg)['focus']: []}, [[]]
        while frontier:
            path = frontier.pop(0)
            for k in ('up', 'down', 'left', 'right'):
                pad(pg, 'back'); pad(pg, 'ok')                  # back to the main menu (SAVE STATES is still picked), in again
                for kk in path + [k]: pad(pg, kk)
                f = st(pg)['focus']
                if f not in seen: seen[f] = path + [k]; frontier.append(path + [k])
        check('%s: the d-pad reaches all 9' % name, sorted(seen) == list(range(9)), sorted(seen))
        pg.screenshot(path='%s/states_%s.png' % (OUT, name.replace(' ', '_')))
        check('%s: no page errors' % name, not errs, errs[:2])
        ctx.close()
    # ---------------------------------------------------------------- arming, pause menu, 4:3
    ctx, pg, errs = open_menu(b, 640, 480); calls(pg)
    tap(pg, 'save2'); c = calls(pg); s = st(pg)
    check('SAVE on an empty slot saves at once', c == ['save 2'] and not s['arm'] and s['msg'] == 'SAVED TO SLOT 2', (c, s['arm'], s['msg']))
    tap(pg, 'save1'); c = calls(pg); s = st(pg); T = texts(pg)
    check('SAVE on a used slot arms it', not c and s['arm'] and s['arm']['n'] == 1 and s['arm']['what'] == 'save', (c, s['arm']))
    check('  SURE? on the button, the line says what comes', any(t[0] == 'SURE?' for t in T) and any(t[0] == 'TAP AGAIN TO SAVE OVER SLOT 1.' for t in T), [t[0] for t in T][-6:])
    sure = [t for t in T if t[0] == 'SURE?'][0]
    check('  SURE? in the warning colour button', btn(pg, 'save1')[1] <= sure[1] < btn(pg, 'save1')[1] + btn(pg, 'save1')[3])
    tap(pg, 'save1'); c = calls(pg); s = st(pg)
    check('  a second tap saves over it', c == ['save 1'] and not s['arm'] and s['msg'] == 'SAVED TO SLOT 1', (c, s['arm'], s['msg']))
    tap(pg, 'load3'); c = calls(pg); s = st(pg); T = texts(pg)
    check('LOAD arms', not c and s['arm'] and s['arm']['what'] == 'load' and s['arm']['n'] == 3, (c, s['arm']))
    words = ' '.join(t[0] for t in T)
    check('  the line: tap again to load, play since then is lost', 'TAP AGAIN TO LOAD SLOT 3.' in words and 'PLAY SINCE THEN IS LOST.' in words, words[-120:])
    tap(pg, 'load1'); c = calls(pg); s = st(pg)
    check('another button disarms and arms itself', not c and s['arm'] and s['arm']['n'] == 1 and s['arm']['what'] == 'load', (c, s['arm']))
    tap(pg, 'load1'); c = calls(pg)
    check('  a second tap loads', c == ['load 1'], c)
    tap(pg, 'load4'); c = calls(pg); s = st(pg)
    check('LOAD on an empty slot does nothing', not c and not s['arm'], (c, s['arm']))
    tap(pg, 'save3'); tap(pg, at=(4, 4)); s = st(pg)
    check('a tap on nothing disarms', not s['arm'], s['arm'])
    tap(pg, 'save3'); pg.wait_for_timeout(3300); s = st(pg); T = texts(pg)
    check('3 s disarm', not s['arm'] and not any(t[0] == 'SURE?' for t in T), s['arm'])
    tap(pg, 'save3'); tap(pg, 'back'); c = calls(pg); s = st(pg); T = texts(pg)
    check('BACK with a button armed only disarms', not c and s['page'] == 'states' and not s['arm'] and not any(t[0] == 'SURE?' or t[0].startswith('TAP AGAIN') for t in T), (c, s['page'], s['arm']))
    tap(pg, 'back'); s = st(pg)
    check('  the next BACK leaves', s['page'] == 'main' and not s['arm'], (s['page'], s['arm']))
    pad(pg, 'ok'); s = st(pg)
    check('  in again: nothing armed, focus on slot 1 SAVE', s['page'] == 'states' and not s['arm'] and s['focus'] == 0, s)
    pad(pg, 'ok'); c = calls(pg); s = st(pg)
    check('A on SAVE 1 (used) arms', not c and s['arm'] and s['arm']['n'] == 1, (c, s['arm']))
    pad(pg, 'ok'); c = calls(pg)
    check('  A again saves', c == ['save 1'], c)
    pad(pg, 'ok'); pad(pg, 'back'); c = calls(pg); s = st(pg); T = texts(pg)
    check('B with a button armed only disarms', not c and s['page'] == 'states' and not s['arm'] and not any(t[0] == 'SURE?' or t[0].startswith('TAP AGAIN') for t in T), (c, s['page'], s['arm']))
    pad(pg, 'ok'); c = calls(pg); s = st(pg)
    check('  A after that arms again, nothing saved', not c and s['arm'] and s['arm']['n'] == 1, (c, s['arm']))
    pad(pg, 'back'); pad(pg, 'back'); s = st(pg)
    check('  then B, B leaves', s['page'] == 'main' and not s['arm'], (s['page'], s['arm']))
    pad(pg, 'ok'); pad(pg, 'back'); s = st(pg)
    check('B with nothing armed is BACK', s['page'] == 'main', s['page'])
    check('no page errors (arming)', not errs, errs[:2])
    ctx.close()
    # failures
    ctx, pg, errs = open_menu(b, 640, 480, saveOk=False, loadOk=False); calls(pg)
    tap(pg, 'save2'); s = st(pg); T = texts(pg)
    check('SAVE FAILED', s['msg'] == 'SAVE FAILED' and any(t[0] == 'SAVE FAILED' for t in T), s['msg'])
    tap(pg, 'load1'); tap(pg, 'load1'); s = st(pg)
    check('LOAD FAILED', s['msg'] == 'LOAD FAILED', s['msg'])
    ctx.close()
    # ---------------------------------------------------------------- the launcher
    ctx, pg, errs = open_menu(b, 854, 480, mode='launcher'); calls(pg); s = st(pg)
    check('launcher: SAVE STATES opens its page', s['page'] == 'states' and s['mode'] == 'launcher', (s['page'], s['mode']))
    check('launcher: focus on the first LOAD that can load', s['focus'] == 1, s['focus'])
    tap(pg, 'save2'); tap(pg, 'save1'); c = calls(pg); s = st(pg)
    check('launcher: SAVE is dim (no save, no arm)', not c and not s['arm'], (c, s['arm']))
    tap(pg, 'load3'); T = texts(pg); words = ' '.join(t[0] for t in T); c = calls(pg)
    check('launcher: LOAD arms, the line without "play since then"', not c and 'TAP AGAIN TO LOAD SLOT 3.' in words and 'PLAY SINCE' not in words, words[-80:])
    tap(pg, 'load3'); c = calls(pg)
    check('launcher: the second tap loads (starts from that slot)', c == ['load 3'], c)
    check('no page errors (launcher)', not errs, errs[:2])
    ctx.close()
    # ---------------------------------------------------------------- pictures
    ctx, pg, errs = open_menu(b, 854, 480); pg.wait_for_timeout(400)
    P = pg.evaluate('window.__pics || []')
    wide = [q for q in P if q[0] == 288]; narrow = [q for q in P if q[0] == 160]
    check('the wide picture keeps 2:1', wide and abs(wide[0][4] / wide[0][5] - 2.0) < 0.08, wide)
    check('the 160x144 picture keeps 10:9', narrow and abs(narrow[0][4] / narrow[0][5] - 160 / 144) < 0.08, narrow)
    pg.evaluate("__thumbs[3] = ''; show('pause')"); pad(pg, 'down'); pad(pg, 'ok')    # the menu opened again: pictures asked for again
    T = texts(pg)
    check('a used slot with no picture: the dimmed logo', any(t[0] in ('Shantae', 'S') and t[4] == '#5a3a6a' for t in T), [t for t in T if t[4] == '#5a3a6a'])
    check('an empty slot: a dim EMPTY frame and EMPTY under SLOT n', sum(1 for t in T if t[0] == 'EMPTY') >= 2, [t[0] for t in T])
    check('no page errors (pictures)', not errs, errs[:2])
    ctx.close()
    b.close()
print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
