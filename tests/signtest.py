"""signtest.py [OUTDIR] [--only=words in a layout's name] - TAP TO SIGN on the end card (0.67) to the Dual Playbook's "Tap to sign: the field fills
the screen" and "Signed cards get no tab" (05-standard-features.md). Headless Chromium, the page on the credits from the desktop
driver, signcard.App in the app's place, in every SCREENS layout of the Retroid Pocket Duo, the Konkr, the AYANEO Pocket S, the
AYN Thor and the Surface Duo at its real size and density, and in Shantae Link (RetroArch mode):
  1. the card: TAP TO SIGN on the field, SIGN under it, the date and time beside it; nothing happens until the finger lifts;
  2. the signing field: asked of the app on the lift, by a tap, by SIGN and by a stroke begun on the card's field (which leaves
     no ink); all of the screen it's on; CLEAR, BACK and SAVE 48 dp tall or a sixth of the page, CLEAR and SAVE dim with no ink;
  3. the same handwriting (200 x 45 dp) under the finger, in its own shape on the card, in the small box and in what's kept;
  4. a double tap's second half on the field, BACK, SAVE and the small box does nothing;
  5. a palm on the glass while writing: one stroke, no button pressed; a touch the system takes away; SAVE right after a stroke;
  6. BACK: the ink kept, not saved, SAVE on the card; SAVE: one card; SIGN AGAIN: that card replaced, its time kept;
  7. the controller's BACK and PAUSE MENU a step a press; the pause menu; the panel shut and opened with the ink; a card
     CLOSEd by mistake back with the panel; the signing field refused where it can't be;
  8. the ending running out: not under the signing field, nor with ink unsaved; a saved or an empty card goes;
  9. the app's cards: each ready to draw, the words as on the card; those of the app that the page lost stay; cards signed
     before 0.67 handed over with their pictures; SIGNED RUNS only in Shantae Link.
 10. no room to keep the card; the launcher's signing in place; a drawing moved to another shape of screen; LINK BUTTONS.
 11. the menus' SIGNED CARDS: the row once there's a card, the page at eight shapes in both modes, taps, the pad, BACK.
No page errors. OUTDIR: pictures, with the ROM's font (not for chat). About 4 minutes.
Run: wsl -d Ubuntu -e python3 /home/claude/shantae-dual/tests/signtest.py [OUTDIR]"""
import base64, io, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR, ramock as RM, signcard as SC
from signcard import App, Touch, at, bounds, buttons, card, click_page, css_rect, field_at, open_pad, press, shape, strokes
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
ONLY = [a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--only=')]
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
ROOT = SR.ROOT; OUT = ARGS[0] if ARGS else ''
if OUT: os.makedirs(OUT, exist_ok=True)
PAGE, MENU = 'file://' + ROOT + '/app/assets/link/index.html', 'file://' + ROOT + '/app/assets/menu/index.html'
WK = '/home/claude/work/cardsmall'
fails, checks = [], [0]


def ok(c, what, info=''):
    checks[0] += 1
    print(('ok   ' if c else 'FAIL ') + what + ('' if c else '   ' + str(info)[:500]), flush=True)
    if not c: fails.append(what)
    return c


# ---------------------------------------------------------------- dumps and layouts
os.makedirs(WK, exist_ok=True)
CRED, PLAY = WK + '/credits.bin', WK + '/play.bin'
if not (os.path.exists(CRED) and os.path.exists(PLAY)):
    subprocess.run([SR.DRIVE, SR.ROMF, '-'], input='load /home/claude/work/st/after_end.st\nrun 30\ndump %s\nload /home/claude/work/st/d4.st\nrun 30\ndump %s\n' % (CRED, PLAY),
                   capture_output=True, text=True, check=True)
DUMP = {'cred': open(CRED, 'rb').read(), 'play': open(PLAY, 'rb').read()}
JSD = {k: [base64.b64encode(d[:0x18000]).decode(), SR.video(d)] for k, d in DUMP.items()}
# name, layout (signcard.App), the window or second display in px, px a dp, HINGE GAP in dp (SPLIT) or the hinge in px
LAYOUTS = [('Duo second display', 'second', (1280, 960), 2.0, 0),
           ('Duo top SINGLE SCREEN', 'single', (1920, 1080), 2.31, 0),
           ('Duo top side panel', 'side', (1920, 1080), 2.31, 0),
           ('Duo top SPLIT left and right', 'lr', (1920, 1080), 2.31, 0),
           ('Duo top SPLIT top and bottom', 'tb', (1920, 1080), 2.31, 0),
           ('Duo top Link over the game', 'overlay', (1920, 1080), 2.31, 0),
           ('Konkr SINGLE SCREEN', 'single', (960, 640), 1.5, 0),
           ('Konkr side panel', 'side', (960, 640), 1.5, 0),
           ('Pocket S SINGLE SCREEN', 'single', (2560, 1440), 3.0, 0),
           ('Pocket S upright', 'single', (1440, 2560), 3.0, 0),
           ('Thor second display', 'second', (1240, 1080), 1.5, 0),
           ('Surface Duo spanned', 'hinge', (2784, 1800), 2.5, 84),
           ('SPLIT with a HINGE GAP', 'lr', (2784, 1800), 2.5, 34),
           ('Shantae Link on the Duo', 'link', (1280, 960), 2.0, 0)]
SIZES = SC.geom([l[2] for l in LAYOUTS if l[1] == 'single'])
START = "\ntry { if (!sessionStorage.getItem('t')) { sessionStorage.setItem('t', '1'); localStorage.setItem('sd.tab', JSON.stringify('status')); %s } } catch (e) {}\n"
# every string the page draws on its canvas since it was last painted over: [text, x, y, scale], in page px
WORDS = """
(function () {
  window.__frame = [];
  var fr = CanvasRenderingContext2D.prototype.fillRect, g;
  CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
    var c = this.canvas;
    if (c && c.id === 'c' && x === 0 && y === 0 && w === c.width && h === c.height) window.__frame = [];
    return fr.apply(this, arguments);
  };
  Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text;
    v.text = function (ctx, s, x, y, color, scale) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__frame.push([String(s), x, y, scale || 1]); return t.apply(this, arguments); };
  } });
})();
"""


def words(pg): return [w[0] for w in pg.evaluate('window.__frame')]


def feed(pg, link, k):
    """The game moves on to the credits ('cred') or is in play ('play')."""
    if link: RM.feed(pg, DUMP[k], 1300)
    else: pg.evaluate('([d, v]) => window.__set(d, v)', JSD[k]); pg.wait_for_timeout(420)


def kept(pg): return json.loads(pg.evaluate("localStorage.getItem('sd.hall')") or '[]')


def inkbox(pg, x, y, w, h):
    """Where the pen's white is inside a box of the page: [x, y, w, h] in page px, or None."""
    return pg.evaluate("""([x, y, w, h]) => { var d = document.getElementById('c').getContext('2d').getImageData(x, y, w, h).data, x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
      for (var j = 0; j < h; j++) for (var i = 0; i < w; i++) { var o = (j * w + i) * 4; if (d[o] > 150 && d[o + 1] > 145 && d[o + 2] > 130) { x0 = Math.min(x0, i); x1 = Math.max(x1, i); y0 = Math.min(y0, j); y1 = Math.max(y1, j); } }
      return x1 < 0 ? null : [x + x0, y + y0, x1 - x0 + 1, y1 - y0 + 1]; }""", [round(v) for v in (x, y, w, h)])


def handwriting(pg, dp_w=200, dp_h=45):
    """One zigzag dp_w x dp_h dp in the middle of the field, in the window's CSS px, which are dp. Gives its left and top."""
    p, r, c = card(pg)['pad'], css_rect(pg), card(pg)
    k = r[2] / c['W']; cx, cy = r[0] + (p['x'] + p['w'] / 2) * k, r[1] + (p['y'] + p['h'] * 0.45) * k
    pts = [(cx - dp_w / 2 + dp_w * i / 8, cy + (dp_h / 2 if i % 2 else -dp_h / 2)) for i in range(9)]
    pg.mouse.move(*pts[0]); pg.mouse.down()
    for q in pts[1:]: pg.mouse.move(*q, steps=4)
    pg.mouse.up(); pg.wait_for_timeout(60)
    return cx - dp_w / 2, cy - dp_h / 2


def near(a, b, share): return abs(a - b) <= share * abs(b)


def twice(pg, app, p, opened):
    """A double tap on one spot of the glass, its second half once before the window has changed size and once after (as fast
    as the test goes): neither may do anything while the page waits. opened(): what must still hold."""
    pg.mouse.click(*p); pg.mouse.click(*p)
    before = card(pg); first = opened(before)
    got = app.sync()
    pg.mouse.click(*p)
    c = card(pg); late = not c['waiting']                        # a busy PC: the third tap came after the wait, so it says nothing
    second = late or opened(c)
    if late: print('     (the second tap after the new size came too late to count: %s)' % app.mode)
    return first, second, got + app.sync()


def one(br, name, mode, win, dpr, gap):
    link, single = mode == 'link', mode == 'single'
    ctx = br.new_context(viewport={'width': 400, 'height': 300}, device_scale_factor=dpr, has_touch=True)
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append('console ' + m.text) if m.type == 'error' else None)
    if link: pg.add_init_script(WORDS + RM.mock(DUMP['play'], extra='') + START % '')
    else: pg.add_init_script(WORDS + SR.mock(DUMP['play']) + SC.native(panel=single) + START % '')
    app, t = App(pg, mode, win, dpr, gap, SIZES), Touch(pg)
    pg.goto(PAGE); pg.wait_for_timeout(1500 if link else 900)
    if single: app.set_panel(True); app.sync()
    shot = lambda what: pg.screenshot(path='%s/%s %s.png' % (OUT, name, what)) if OUT else None
    ok(card(pg)['view'] == 'page' and not card(pg)['report'], '%s: in play, no card' % name, card(pg)['view'])
    feed(pg, link, 'cred'); app.sync(); pg.wait_for_timeout(200)

    # 1. the card
    c = card(pg); r = css_rect(pg); k = r[2] / c['W'] * dpr; W, H = c['W'], c['H']
    if not ok(c['view'] == 'card' and not c['report']['saved'], '%s: the card opens as the credits start' % name, c): ctx.close(); return
    f, d = c['box']['field'], c['box']['date']
    ok('TAP TO SIGN' in words(pg) and list(buttons(c)) == ['SIGN'], '%s: TAP TO SIGN on the field, SIGN under it' % name, (words(pg), list(buttons(c))))
    narrow = r[2] * dpr < 360                                     # the Konkr's side panel, 320 px in all: what's left beside the date
    ok(f[2] * k >= (170 if narrow else 200) and f[3] * k >= 80 and d[0] >= f[0] + f[2] + 4 and d[1] >= f[1] and d[1] + d[3] <= f[1] + f[3] and d[0] + d[2] <= W - 8,
       '%s: the card\'s field %.0f x %.0f px, the date and time beside it' % (name, f[2] * k, f[3] * k), (f, d, W))
    shot('1 card')

    # 2. the signing field: on the lift, over the whole screen
    p, small = at(pg, f[0] + f[2] / 2, f[1] + f[3] / 2), app.size
    pg.mouse.move(*p); pg.mouse.down(); pg.wait_for_timeout(40)
    ok(card(pg)['view'] == 'card' and app.sync() == [], '%s: nothing until the finger lifts' % name, card(pg)['view'])
    pg.mouse.up()
    got = [] if link else pg.evaluate('__calls.slice()')
    ok(card(pg)['view'] == 'pad' and (link or got == ['full true']), '%s: the signing field, as it lifts' % name, (card(pg)['view'], got))
    app.sync(); pg.wait_for_timeout(SC.WAIT)
    press(pg, 'BACK'); app.sync(); pg.wait_for_timeout(SC.WAIT)
    first, second, _ = twice(pg, app, p, lambda c: c['view'] == 'pad' and c['report']['strokes'] == 0)
    ok(first and second, '%s: a double tap\'s second tap leaves no ink' % name, (first, second, card(pg)['report']))
    pg.wait_for_timeout(SC.WAIT)
    c = card(pg); pad, r = c['pad'], css_rect(pg); css = r[2] / c['W']
    disp = app.rect()
    if mode in ('second', 'single', 'side', 'tb', 'overlay', 'link') or mode == 'lr' and not gap: disp = win
    ok(app.size == tuple(disp) and abs(r[2] - disp[0] / dpr) <= 3 and abs(r[3] - disp[1] / dpr) <= 3 and pad['w'] / c['W'] > 0.95,
       '%s: over the whole screen: %.0f x %.0f px of %d x %d (the card\'s page had %d x %d)' % ((name, pad['w'] * css * dpr, pad['h'] * css * dpr) + tuple(disp) + tuple(small)), (app.size, r, pad))
    b = buttons(c); tall = min(v[3] for v in b.values())
    ok(list(b) == ['CLEAR', 'BACK', 'SAVE'] and (tall * css >= 47.5 or tall >= int(c['H'] * 0.16)), '%s: CLEAR, BACK and SAVE %.0f dp tall' % (name, tall * css), (b, css))
    ok(all(v[0] >= 0 and v[0] + v[2] <= c['W'] and v[1] >= pad['y'] + pad['h'] and v[1] + v[3] <= c['H'] for v in b.values()), '%s: under the field, on the screen' % name, b)
    ok([b[q][4] for q in ('CLEAR', 'BACK', 'SAVE')] == [False, True, False], '%s: CLEAR and SAVE dim with no ink' % name, b)
    ok(all(w in words(pg) for w in ('SIGN YOUR CARD', 'WRITE ANYWHERE IN THE BOX', 'X')), '%s: the words to sign' % name, words(pg))
    ok(3.4 <= pad['pen'] * css <= 4.8 or pad['pen'] in (1.5, 3), '%s: the pen %.1f dp' % (name, pad['pen'] * css), pad)
    press(pg, 'SAVE'); press(pg, 'CLEAR')
    ok(card(pg)['view'] == 'pad' and not kept(pg), '%s: SAVE and CLEAR do nothing with no ink' % name)
    shot('2 field')

    # 3. the handwriting, under the finger
    left, top = handwriting(pg)
    c = card(pg); bb = bounds(c['report']['ink']); u = pad['u'] * css
    ok(c['report']['strokes'] == 1 and abs((bb[2] - bb[0]) * u - 200) < 4 and abs((bb[3] - bb[1]) * u - 45) < 4, '%s: the ink as large as the hand wrote it (%.0f x %.0f dp for 200 x 45)' % (name, (bb[2] - bb[0]) * u, (bb[3] - bb[1]) * u), bb)
    px = inkbox(pg, pad['x'] + 1, pad['y'] + 1, pad['w'] - 2, pad['h'] - 2)
    ok(px and abs(r[0] + px[0] * css - left) < 5 and abs(r[1] + px[1] * css - top) < 5 and near(px[2] * css, 200, 0.05) and near(px[3] * css, 45, 0.15), '%s: and drawn under the finger' % name, (px, left, top, css))
    ok(not any(w.startswith(('SIGN YOUR', 'WRITE')) for w in words(pg)), '%s: the words gone once there is ink' % name, words(pg))

    # 5. a palm, a touch taken away, then SAVE's place is tested further down
    P = lambda fx, fy: field_at(pg, fx, fy)
    t.down(0, P(0.2, 0.2)); t.move(0, P(0.3, 0.25))
    bk = buttons(card(pg))['BACK']
    t.down(1, P(0.8, 0.7)); t.move(1, P(0.7, 0.75)); t.move(0, P(0.4, 0.2)); t.up(1)
    t.tap(2, at(pg, bk[0] + bk[2] / 2, bk[1] + bk[3] / 2))
    t.move(0, P(0.45, 0.22)); n = len(card(pg)['report']['ink'][-1]); t.up(0); pg.wait_for_timeout(40)
    c = card(pg)
    ok(c['report']['strokes'] == 2 and c['view'] == 'pad' and c['signing'] is None and n >= 3 and max(q[0] for q in c['report']['ink'][1]) * pad['u'] < 0.6 * pad['w'],
       '%s: a palm while writing draws nothing and presses nothing' % name, (c['report']['strokes'], c['view'], n))
    t.down(0, P(0.2, 0.5)); t.move(0, P(0.25, 0.5)); t.cancel(); pg.wait_for_timeout(40)
    t.down(1, P(0.6, 0.5)); t.move(1, P(0.65, 0.5)); t.up(1); pg.wait_for_timeout(40)
    ok(card(pg)['report']['strokes'] == 4 and card(pg)['signing'] is None, '%s: a touch the system takes away ends its stroke, the next one draws' % name, card(pg)['report']['strokes'])
    press(pg, 'CLEAR'); c = card(pg)
    ok(c['report']['strokes'] == 0 and not buttons(c)['CLEAR'][4] and not buttons(c)['SAVE'][4], '%s: CLEAR' % name, c['report'])

    # 6. BACK: the ink on the card, in the shape it was written in
    handwriting(pg); src = shape(card(pg)['report']['ink'])
    bk = buttons(card(pg))['BACK']; q = at(pg, bk[0] + bk[2] / 2, bk[1] + bk[3] / 2)
    first, second, _ = twice(pg, app, q, lambda c: c['view'] == 'card' and c['report']['strokes'] == 1 and not c['report']['saved'])
    pg.wait_for_timeout(SC.WAIT); c = card(pg)
    ok(first and second and c['view'] == 'card' and not c['full'] and not app.full and app.size == small and c['hall'] == 0 and not kept(pg), '%s: BACK, tapped twice, brings the card back, the ink not saved' % name, (first, second, c['view'], app.size))
    ok(list(buttons(c)) == ['SAVE'] and 'NOT SAVED YET' in words(pg) and 'TAP TO SIGN' not in words(pg), '%s: SAVE on the card, NOT SAVED YET' % name, (list(buttons(c)), words(pg)))
    f, sg = c['box']['field'], c['box']['sig']
    px = inkbox(pg, f[0] + 1, f[1] + 1, f[2] - 2, f[3] - 2)
    ok(sg and near(sg[2] / sg[3], src, 0.02) and sg[0] >= f[0] and sg[0] + sg[2] <= f[0] + f[2] and sg[1] >= f[1] and sg[1] + sg[3] <= f[1] + f[3] and px and abs(px[0] - sg[0]) < 3 and abs(px[2] - sg[2]) < 5,
       '%s: the same shape on the card (%.2f, written %.2f), inside its field' % (name, sg[2] / sg[3] if sg else 0, src), (sg, px, f))
    ok(abs(sg[0] + sg[2] / 2 - f[0] - f[2] / 2) < 1 and abs(sg[1] + sg[3] / 2 - f[1] - f[3] / 2) < 1, '%s: in the middle of it' % name, (sg, f))
    shot('3 card with ink')
    a, z = at(pg, f[0] + 10, f[1] + f[3] / 2), at(pg, f[0] + f[2] - 10, f[1] + f[3] / 2 + 6)
    pg.mouse.move(*a); pg.mouse.down(); pg.mouse.move(*z, steps=5); pg.mouse.up(); app.sync(); pg.wait_for_timeout(SC.WAIT)
    ok(card(pg)['view'] == 'pad' and card(pg)['report']['strokes'] == 1, '%s: a stroke begun on the card\'s field opens it and leaves no ink' % name, card(pg)['report'])

    # 7. the controller's BACK, a step a press
    if not link:
        a = app.step_back(); pg.wait_for_timeout(60); c = card(pg)
        ok(a == 'fold' and c['view'] == 'card' and c['report']['strokes'] == 1 and not c['full'], '%s: BACK folds the field, the ink kept' % name, (a, c['view']))
        a = app.step_back(); pg.wait_for_timeout(60)
        if single:
            ok(a == 'shut' and not app.open, '%s: BACK again shuts the panel' % name, a)
            a = app.step_back(); ok(a == 'menu', '%s: and again opens the pause menu' % name, a); app.close_menu()
            app.set_panel(True); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
            ok(c['view'] == 'card' and c['report']['strokes'] == 1 and not c['report']['saved'] and list(buttons(c)) == ['SAVE'], '%s: the panel opened again: the card, its ink unsaved' % name, (c['view'], c['report']))
            # the panel shut by its arrow with the field up: at once, the ink kept
            open_pad(pg, app); ok(app.full and app.size == win, '%s: the field open again' % name)
            app.set_panel(False); app.sync(); ok(not app.full and not app.open and card(pg)['view'] == 'card', '%s: shut with the field up: the field folds' % name, (app.full, card(pg)['view']))
            app.set_panel(True); app.sync(); pg.wait_for_timeout(SC.WAIT)
            ok(card(pg)['view'] == 'card' and card(pg)['report']['strokes'] == 1 and app.size == small, '%s: and the card is there when it opens' % name, card(pg)['view'])
        elif mode == 'overlay':
            ok(a == 'overlay' and not app.visible(), '%s: BACK again takes Link away' % name, a); app.overlay = True
        else:
            ok(a == 'menu' and card(pg)['view'] == 'card', '%s: BACK again opens the pause menu' % name, a)
            pg.wait_for_timeout(150)
            ok(card(pg)['taps'] == [], '%s: the card dimmed behind it, nothing to tap' % name, card(pg)['taps'])
            app.close_menu(); pg.wait_for_timeout(150)
        pg.wait_for_timeout(260)
        open_pad(pg, app); app.open_menu(); pg.wait_for_timeout(60); c = card(pg)
        ok(c['view'] == 'card' and not app.full and c['report']['strokes'] == 1, '%s: the pause menu folds the field' % name, (c['view'], app.full))
        app.close_menu(); app.menu = True; pg.wait_for_timeout(300)          # the page's tap and the menu at the same moment: the app says no
        f = card(pg)['box']['field']; click_page(pg, f[0] + f[2] / 2, f[1] + f[3] / 2); app.sync(); pg.wait_for_timeout(60)
        ok(card(pg)['view'] == 'card' and not app.full and not card(pg)['full'], '%s: the field refused behind the menu: the card stays' % name, card(pg)['view'])
        app.menu = False
        if single: app.set_panel(True); app.sync()
        pg.wait_for_timeout(SC.WAIT)

    else: press(pg, 'BACK'); pg.wait_for_timeout(SC.WAIT)

    # 8. the ending running out with ink unsaved, and under the field
    feed(pg, link, 'play'); app.sync(); c = card(pg)
    ok(c['view'] == 'card' and not c['credits'] and c['report']['over'] and list(buttons(c)) == ['SAVE', 'CLOSE'], '%s: the ending over, the unsaved card stays, with CLOSE' % name, (c['view'], c['report'], list(buttons(c))))
    stamp = c['report']['t']
    open_pad(pg, app); press(pg, 'CLEAR')
    feed(pg, link, 'cred'); ok(not card(pg)['report']['over'] and card(pg)['report']['t'] == stamp, '%s: the ending back: the same card' % name, card(pg)['report'])
    feed(pg, link, 'play'); c = card(pg)
    ok(c['view'] == 'pad' and c['report']['over'], '%s: the ending over, the field stays, empty as it is' % name, c['view'])
    feed(pg, link, 'cred')

    # 5. and 6. SAVE, right after a stroke by a real finger; then tapped twice
    sv = buttons(card(pg))['SAVE']; q = at(pg, sv[0] + sv[2] / 2, sv[1] + sv[3] / 2)
    t.down(0, P(0.3, 0.3)); t.move(0, P(0.4, 0.5)); t.move(0, P(0.5, 0.3)); t.up(0); t.tap(0, q)
    ok(card(pg)['report']['saved'] and len(kept(pg)) == 1, '%s: SAVE by a finger, right after a stroke' % name, card(pg)['report'])
    got = app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
    if single:
        ok(got == ['compact true'] and app.compact and not app.full and c['view'] == 'small', '%s: straight to the small box' % name, (got, c['view']))
        if OUT: shot('4 small box')
        click_page(pg, c['W'] / 2, c['H'] / 2); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
        ok(c['view'] == 'card' and not app.compact and c['report']['saved'] and app.size == small, '%s: a tap on it: the whole card' % name, (c['view'], app.size))
    else: ok(c['view'] == 'card' and not c['full'] and (link or got == ['full false']) and app.size == small, '%s: the card again' % name, (c['view'], got))
    ok(list(buttons(c)) == (['SIGN AGAIN', 'CLOSE'] if single else ['SIGN AGAIN']) and 'SIGNED' in words(pg), '%s: SIGN AGAIN on the saved card%s' % (name, ', and CLOSE' if single else ''), list(buttons(c)))
    h1 = kept(pg)[0]
    press(pg, 'SIGN AGAIN'); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
    ok(c['view'] == 'pad' and c['report']['strokes'] == 1 and not buttons(c)['SAVE'][4] and buttons(c)['CLEAR'][4], '%s: SIGN AGAIN opens the field with the ink, SAVE dim until it changes' % name, (c['view'], buttons(c)))
    press(pg, 'CLEAR'); handwriting(pg); strokes(pg, [[(0.1, 0.9), (0.3, 0.85)]]); src = shape(card(pg)['report']['ink'])
    sv = buttons(card(pg))['SAVE']; q = at(pg, sv[0] + sv[2] / 2, sv[1] + sv[3] / 2)
    first, second, got = twice(pg, app, q, lambda c: c['report'] and c['report']['saved'] and not c['report']['shut'] and c['view'] in (('small',) if single else ('card',)))
    pg.wait_for_timeout(SC.WAIT); c = card(pg); h2 = kept(pg)
    ok(first and second and len(h2) == 1 and h2[0]['t'] == h1['t'] == stamp and h2[0].get('u') == 1 and len(h2[0]['s']) == 2, '%s: signed again, SAVE tapped twice: that card replaced, not a second one' % name, (first, second, len(h2), c['view']))
    ok(near(shape(h2[0]['s']), src, 0.01), '%s: kept in its own shape' % name, (shape(h2[0]['s']), src))
    if single:
        sg = c['box']['sig']
        ok(c['view'] == 'small' and near(sg[2] / sg[3], src, 0.02), '%s: the same shape in the small box' % name, (c['view'], sg))
        top = c['box']['date'][1] + c['box']['date'][3] + 4
        px = inkbox(pg, 12, top, c['W'] - 24, c['H'] // 8 * 8 - 12 - top)
        ok(px and abs(px[0] - sg[0]) < 4 and near(px[2], sg[2], 0.06) and abs(px[1] - sg[1]) < 4 and near(px[3], sg[3], 0.08), '%s: and drawn there, whole' % name, (px, sg))
        shot('5 small box')
        q = (pg.viewport_size['width'] / 2, pg.viewport_size['height'] / 2)
        pg.mouse.click(*q); pg.mouse.click(*q); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
        ok(c['view'] == 'card' and not c['report']['shut'] and c['report']['strokes'] == 2, '%s: the box tapped twice: the whole card, nothing on it pressed' % name, (c['view'], c['report']))
        # CLOSE, and back by the panel while the ending runs
        press(pg, 'CLOSE'); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
        ok(c['report']['shut'] and c['view'] == 'quiet' and app.open, '%s: CLOSE shuts the card, the panel stays' % name, (c['view'], c['report']))
        app.set_panel(False); app.sync(); app.set_panel(True); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
        ok(c['view'] == 'card' and c['report']['saved'] and c['report']['strokes'] == 2, '%s: closed by mistake: back when the panel is opened again' % name, (c['view'], c['report']))
        # the panel shut on the small box shuts the card, and it's back the same way
        open_pad(pg, app); press(pg, 'CLEAR'); strokes(pg); press(pg, 'SAVE'); app.sync(); pg.wait_for_timeout(SC.WAIT)
        a = app.step_back(); pg.wait_for_timeout(60); c = card(pg)
        ok(a == 'shut' and not app.compact and not c['compact'] and c['report']['shut'], '%s: BACK on the small box shuts it and the card' % name, (a, c['report']))
        app.set_panel(True); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
        ok(c['view'] == 'card' and c['report']['saved'] and app.size == small, '%s: opened again: the whole card' % name, (c['view'], app.size))
    shot('6 saved')

    # 9. the app's cards, or Shantae Link's own list
    c = card(pg); shown = [w for w in words(pg) if w not in ('QUEST COMPLETE', 'SIGNED', 'SIGN AGAIN', 'CLOSE')]
    if not link:
        mine = json.loads(pg.evaluate('window.__cards'))
        ok(len(mine) == 1 and mine[0]['at'] == stamp and mine[0]['s'] == kept(pg)[0]['s'] and len(mine[0]['rows']) == 10, '%s: the app has the card' % name, [m.get('at') for m in mine])
        said = [v for q in mine[0]['rows'] for v in q[:2]]
        short = {'HEARTS': 'HEART HOLDERS', 'GEAR': 'FIGHTER GEAR', 'MONSTERS': 'MONSTERS MET'}
        ok([short.get(w, w) for w in shown if w not in (c['report']['date'], c['report']['clock'])] == said and mine[0]['date'] == c['report']['date'] and mine[0]['clock'] == c['report']['clock'], '%s: its words as on the card' % name, (shown, said))
    feed(pg, link, 'play'); app.sync(); c = card(pg)
    ok(c['report'] is None and c['view'] == 'page', '%s: the ending over, the saved card goes' % name, (c['view'], c['report']))
    feed(pg, link, 'cred'); c = card(pg)
    ok(c['view'] == 'card' and c['report']['strokes'] == 0 and not c['report']['saved'] and c['report']['t'] != stamp, '%s: the next ending: a new card' % name, (c['view'], c['report']))
    feed(pg, link, 'play'); app.sync()
    ok(card(pg)['report'] is None and len(kept(pg)) == 1, '%s: gone again unsigned, with nothing kept' % name, card(pg)['report'])
    pg.wait_for_timeout(SC.WAIT)
    for w in ('PROG', 'STATS'):                          # PROGRESS > STATS: SIGNED RUNS in Shantae Link alone
        q = [v for v in pg.evaluate('window.__frame') if v[0] == w or w == 'PROG' and v[0] == 'PROGRESS']
        if q: click_page(pg, q[-1][1] + len(q[-1][0]) * 4, q[-1][2] + 4, 200)
    if link:
        q = [v for v in pg.evaluate('window.__frame') if v[0] == 'SIGNED RUNS (1)']
        ok(len(q) == 1, '%s: STATS has SIGNED RUNS' % name, words(pg))
        if q:
            click_page(pg, q[0][1] + 40, q[0][2] + 4, 300); ok('SIGNED RUN 1 OF 1' in words(pg) and h2[0]['date'] + '  ' + h2[0]['clock'] in words(pg), '%s: and the run' % name, words(pg))
            b = [v for v in pg.evaluate('window.__frame') if v[0] in ('TIMES DOWN', 'BACK')]
            px = inkbox(pg, b[0][1], b[0][2] + 14, pg.evaluate('_linkCard().W') - b[0][1] - 20, b[1][2] - b[0][2] - 20)
            ok(px and near(px[2] / px[3], shape(kept(pg)[0]['s']), 0.08), '%s: its signature in its own shape' % name, (px, shape(kept(pg)[0]['s'])))
            shot('7 signed run')
    else: ok('PLAY TIME' in words(pg) and not any(w.startswith('SIGNED RUN') for w in words(pg)), '%s: no SIGNED RUNS in STATS (they are in the menus)' % name, words(pg))
    ok(not errs, '%s: no page errors' % name, errs[:3])
    ctx.close()


# ---------------------------------------------------------------- 9. and 10. the rest of the page
def old_png(w=230, h=60):
    """A signature as 0.22 to 0.66 kept it: white on clear, at the old field's size."""
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).line([(30, 45), (60, 12), (85, 50), (120, 14), (150, 46), (200, 20)], fill=(248, 240, 224, 255), width=2)
    b = io.BytesIO(); im.save(b, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()


OLD = {'sig': old_png(), 'date': '2025-12-02', 'clock': '18:26', 't': 1764700000000, 'frames': 2081000, 'percent': 100, 'monsters': 46, 'deaths': 12, 'dev': True}


def page(br, vw, vh, dpr=1, extra='', start='', k='play', **kw):
    ctx = br.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(WORDS + SR.mock(DUMP[k]) + SC.native(**kw) + extra + START % start)
    pg.goto(PAGE); pg.wait_for_timeout(1000)
    return ctx, pg, errs


def lists(br):
    theirs = {'at': 1765000000000, 'date': '2025-12-06', 'clock': '07:02', 'dev': False, 'rows': [['PLAY TIME', '1:00:00', 0]], 's': [[[0.1, 0.1], [0.4, 0.3]]]}
    ctx, pg, errs = page(br, 640, 480, start="localStorage.setItem('sd.hall', %s);" % json.dumps(json.dumps([OLD])).replace('</', '<\\/'), cards=json.dumps(json.dumps([theirs])))
    sent = json.loads(pg.evaluate('window.__cards'))
    ok([c['at'] for c in sent] == [theirs['at'], OLD['t']] and sent[0] == theirs, 'the start: the app\'s own card stays, the page\'s older one joins it, newest first', [c['at'] for c in sent])
    ok(sent[1]['png'] == OLD['sig'] and 's' not in sent[1] and sent[1]['rows'] == [['PLAY TIME', '9:40:41', 0], ['COMPLETION', '100%', 1], ['MONSTERS MET', '46', 0], ['TIMES DOWN', '12', 0]] and sent[1]['dev'] is True,
       'a card signed before 0.67 goes over with its picture and its four numbers', {k: v for k, v in sent[1].items() if k != 'png'})
    ok(pg.evaluate('window.__sent') == 1, 'handed over once', pg.evaluate('window.__sent'))
    pg.evaluate('([d, v]) => window.__set(d, v)', JSD['cred']); pg.wait_for_timeout(700)
    SC.sign(pg, save=True); sent = json.loads(pg.evaluate('window.__cards')); hall = kept(pg)
    ok(len(sent) == 3 and sent[0]['at'] == card(pg)['report']['t'] and [h['t'] for h in hall] == [OLD['t'], sent[0]['at']], 'a new one signed: three in the app, the new one first', [c['at'] for c in sent])
    pg.reload(); pg.wait_for_timeout(1000)                    # started again, the mock's app back to its one card: the page's two join it once more
    again = json.loads(pg.evaluate('window.__cards'))
    ok(again == sent, 'started again: the page hands its own over once more, nothing doubled, the words the same', [c['at'] for c in again])
    ok(not errs, 'lists: no page errors', errs[:2]); ctx.close()
    # a list that isn't one, and an app that answers nothing
    for bad in ('"null"', '"nonsense"', '"{}"', '"[null, 3]"', '""'):
        ctx, pg, errs = page(br, 640, 480, start="localStorage.setItem('sd.hall', %s);" % json.dumps(json.dumps([OLD])), cards=bad)
        sent = json.loads(pg.evaluate('window.__cards') or '[]')
        ok([c['at'] for c in sent] == [OLD['t']] and not errs, 'the app\'s list broken (%s): the page\'s cards go over' % bad, (sent and [c['at'] for c in sent], errs[:2])); ctx.close()
    # RetroArch mode hands nothing over and shows the old picture in its own list
    ctx = br.new_context(viewport={'width': 640, 'height': 480}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(WORDS + RM.mock(DUMP['play']) + START % ("localStorage.setItem('sd.tab', JSON.stringify('list')); localStorage.setItem('sd.hall', %s);" % json.dumps(json.dumps([OLD]))))
    pg.goto(PAGE); pg.wait_for_timeout(1500)
    for w in ('STATS', 'SIGNED RUNS (1)'):
        q = [v for v in pg.evaluate('window.__frame') if v[0] == w]
        if q: click_page(pg, q[0][1] + 8, q[0][2] + 4, 400)
    ok('SIGNED RUN 1 OF 1' in words(pg) and '9:40:41' in words(pg) and 'NO SIGNATURE' not in words(pg), 'Shantae Link: a run signed before shows as it did', words(pg))
    b = [v for v in pg.evaluate('window.__frame') if v[0] in ('DEV CODES USED', 'BACK')]
    px = inkbox(pg, b[0][1], b[0][2] + 14, pg.evaluate('_linkCard().W') - b[0][1] - 20, b[1][2] - b[0][2] - 20)
    ok(px and near(px[2] / px[3], 172 / 40, 0.08) and not errs, 'Shantae Link: its picture drawn', (px, errs[:2])); ctx.close()


def corners(br):
    # no room to keep it
    ctx, pg, errs = page(br, 640, 480, k='cred', extra="var __full = true, __si = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k === 'sd.hall' && window.__nospace) throw new Error('QuotaExceededError'); return __si.call(this, k, v); }; window.__nospace = true;")
    SC.sign(pg, save=True); c = card(pg)
    ok(c['view'] == 'card' and not c['report']['saved'] and c['report']['strokes'] == 3 and 'COULD NOT KEEP IT' in words(pg) and list(buttons(c)) == ['SAVE'] and c['hall'] == 0 and json.loads(pg.evaluate('window.__cards')) == [], 'no room to keep the card: it says so, the ink and SAVE stay', (c['report'], words(pg)))
    pg.evaluate('window.__nospace = false'); press(pg, 'SAVE'); c = card(pg)
    ok(c['report']['saved'] and len(kept(pg)) == 1 and 'SIGNED' in words(pg), 'and SAVE keeps it once there is', c['report'])
    ok(not errs, 'no room: no page errors', errs[:2]); ctx.close()
    # the field across a change of screen: a signature begun on one shape goes on on another, the first part fitted in the middle
    ctx, pg, errs = page(br, 640, 480, k='cred')
    open_pad(pg); handwriting(pg, 400, 90); src = shape(card(pg)['report']['ink'])
    for vw, vh in ((854, 480), (480, 640), (320, 240), (640, 480)):
        pg.set_viewport_size({'width': vw, 'height': vh}); pg.wait_for_timeout(200); c = card(pg); p = c['pad']
        px = inkbox(pg, p['x'] + 1, p['y'] + 1, p['w'] - 2, p['h'] - 2)
        ok(c['view'] == 'pad' and px and near(px[2] / px[3], src, 0.12) and abs(px[0] + px[2] / 2 - p['x'] - p['w'] / 2) < p['w'] * 0.04 + 2, 'the field at %dx%d: the ink whole, in the middle (%.2f, written %.2f)' % (vw, vh, px[2] / px[3] if px else 0, src), (px, p))
    pg.set_viewport_size({'width': 480, 'height': 640}); pg.wait_for_timeout(200)
    strokes(pg, [[(0.2, 0.9), (0.8, 0.9)]]); c = card(pg); b = bounds(c['report']['ink'])
    ok(c['report']['strokes'] == 2 and near(shape(c['report']['ink'][:1]), src, 0.02) and b[2] <= c['pad']['w'] / c['pad']['u'] + 0.01, 'written on at 480x640: the first part keeps its shape and its place there', b)
    press(pg, 'SAVE'); ok(len(kept(pg)) == 1 and not errs, 'and it saves', errs[:2]); ctx.close()
    # a size change under the finger ends the stroke
    ctx, pg, errs = page(br, 640, 480, k='cred'); open_pad(pg)
    pg.mouse.move(*field_at(pg, 0.3, 0.3)); pg.mouse.down(); pg.mouse.move(*field_at(pg, 0.4, 0.4), steps=3)
    pg.set_viewport_size({'width': 854, 'height': 480}); pg.wait_for_timeout(200); n = len(card(pg)['report']['ink'][0]); pg.mouse.move(400, 200, steps=4); pg.mouse.up()
    c = card(pg); ok(c['signing'] is None and c['report']['strokes'] == 1 and len(c['report']['ink'][0]) == n and not errs, 'the screen changed under the finger: the stroke ends there', (c['signing'], c['report'])); ctx.close()
    # the launcher: nothing running, the app doesn't count the field as open; a game started folds it
    ctx, pg, errs = page(br, 640, 480, k='cred'); SC.sign(pg)
    pg.evaluate('([d, v]) => window.__set(d, v)', JSD['play']); pg.wait_for_timeout(400)
    pg.evaluate('Native.running = function () { return false; }'); pg.wait_for_timeout(300); c = card(pg)
    ok(c['view'] == 'card' and c['report']['over'] and list(buttons(c)) == ['SAVE', 'CLOSE'], 'back at the launcher: the unsaved card is still there', (c['view'], c['report']))
    open_pad(pg); ok(card(pg)['view'] == 'pad', 'it can be signed there'); pg.evaluate('onSession()'); c = card(pg)
    ok(c['view'] == 'card' and c['report']['strokes'] == 3, 'a game started folds the field, the ink kept', c['view'])
    pg.wait_for_timeout(SC.WAIT); press(pg, 'CLOSE'); c = card(pg)
    ok(c['report'] is None and c['view'] == 'quiet' and not errs, 'CLOSE drops the unsaved card', (c['view'], c['report'], errs[:2])); ctx.close()
    # LINK BUTTONS: the card whole at both sizes, the signing field the same
    for big in (150, 200):
        for nm, vw, vh, dpr, panel in (('640x480', 640, 480, 1, False), ('854x480', 854, 480, 1, False), ('portrait 480x640', 480, 640, 1, False), ('Duo panel', 1440 / 2.31, 1080 / 2.31, 2.31, True)):
            ctx, pg, errs = page(br, round(vw), round(vh), dpr, k='cred', extra='Native.buttons = function () { return %d; };' % big, panel=panel)
            c = card(pg); W, H = c['W'], c['H']; f, b = c['box']['field'], buttons(c)['SIGN']; inR, inB = 4 + (W - 8) // 8 * 8 - 8, 4 + (H - 8) // 8 * 8 - 8
            ok(c['view'] == 'card' and f[3] >= 44 and b[1] >= f[1] + f[3] and b[1] + b[3] <= inB + 4 and b[3] >= (20 if big == 150 else 24) and c['box']['date'][0] + 80 <= inR, 'LINK BUTTONS %d at %s: the card fits, SIGN %d tall' % (big, nm, b[3]), (f, b, inB))
            open_pad(pg); b = buttons(card(pg)); ok(list(b) == ['CLEAR', 'BACK', 'SAVE'] and all(v[1] + v[3] <= H + 60 for v in b.values()) and not errs, 'LINK BUTTONS %d at %s: the signing field' % (big, nm), (b, errs[:2])); ctx.close()


# ---------------------------------------------------------------- 11. the menus
HOST = """window.__calls = []; window.__info = %s; window.__cardlist = %s;
window.Host = { info: function () { return JSON.stringify(__info); }, binds: function () { return '[]'; }, font: function () { return '%s'; },
  titleMusic: function () { return false; }, set: function () {}, thumb: function () { return ''; }, start: function () {}, pickRom: function () {}, exit: function () {},
  resume: function () { __calls.push('resume'); }, showLink: function () {}, quit: function () {}, reset: function () {}, raList: function () { return '{"list":[]}'; }%s };
try { localStorage.setItem('sd.menuTour', '1'); localStorage.setItem('sd.tour', '1'); } catch (e) {}"""
ROWS = [['PLAY TIME', '11:09:53', 0], ['COMPLETION', '100%', 1], ['HEART HOLDERS', '7/7', 1], ['FIREFLIES', '12/12', 1], ['WARP SQUIDS', '20/20', 1], ['TALISMANS', '4/4', 1],
        ['FIGHTER GEAR', '4/4', 1], ['DANCES', '11/11', 1], ['MONSTERS MET', '50/50', 1], ['TIMES DOWN', '128', 0]]
INK = [[[0.2, 0.3], [0.5, 0.7], [0.8, 0.3], [1.1, 0.7]], [[0.2, 0.8], [1.4, 0.75]]]
NEW1 = {'at': 1797679265183, 'date': '2026-12-19', 'clock': '06:21', 'dev': False, 'rows': ROWS, 's': INK}
NEW2 = {'at': 1790000000000, 'date': '2026-09-21', 'clock': '14:13', 'dev': True, 'rows': ROWS, 's': [[[0.5, 0.5]]]}
OLDC = {'at': OLD['t'], 'date': OLD['date'], 'clock': OLD['clock'], 'dev': True, 'rows': [['PLAY TIME', '9:40:41', 0], ['COMPLETION', '100%', 1], ['MONSTERS MET', '46', 0], ['TIMES DOWN', '12', 0]], 'png': OLD['sig']}


def menu(br, w, h, dpr, mode, cards, bridge=True, **info):
    i = {'version': '0.67', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': 'e994b59b'}, 'auto': True, 'assets': True, 'cards': len(cards), 'controller': False, 'rewindOk': True,
         'settings': {'touch': 'auto', 'padOpacity': 70, 'layout': 'second'}, 'slots': [{'n': n, 'time': 0} for n in (1, 2, 3, 4)], 'screens': {'how': 'hinge', 'source': 'display', 'model': 'Retroid Pocket Duo', 'size': '1920X1080'}, 'linkShown': True}
    i.update(info)
    ctx = br.new_context(viewport={'width': round(w / dpr), 'height': round(h / dpr)}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(HOST % (json.dumps(i), json.dumps(json.dumps(cards)), FONT, ', cards: function () { return __cardlist; }' if bridge else ''))
    pg.goto(MENU); pg.wait_for_timeout(200); pg.evaluate('window.show(__info.mode)'); pg.wait_for_timeout(40)
    return ctx, pg, errs


def mrows(pg): return pg.evaluate('__menu.rows()')


def walk(pg, name):
    r = mrows(pg)
    if name not in r: return False
    for _ in range(len(r) + 1):
        if r[pg.evaluate('__menu.sel()')] == name: break
        pg.evaluate("pad('down')")
    pg.evaluate("pad('ok')"); pg.wait_for_timeout(30); return True


def cs(pg): return pg.evaluate('_cardsState()')


def mclick(pg, q):
    """A real click in the middle of a box given in the menu's px."""
    s, v = cs(pg), pg.viewport_size
    pg.mouse.click((q[0] + q[2] / 2) * v['width'] / s['W'], (q[1] + q[3] / 2) * v['height'] / s['H']); pg.wait_for_timeout(40)


def apart(a, b): return a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]


def menus(br):
    parent = {'pause': ([], 'main'), 'launcher': (['SETTINGS'], 'settings')}
    for mode in ('pause', 'launcher'):
        for n, bridge in ((0, True), (1, False), (1, True)):
            ctx, pg, errs = menu(br, 640, 480, 1, mode, [NEW1][:n], bridge)
            for s in parent[mode][0]: walk(pg, s)
            ok(('SIGNED CARDS' in mrows(pg)) == (n == 1 and bridge) and not errs, '%s: %s' % (mode, 'SIGNED CARDS once there is one' if n and bridge else 'no SIGNED CARDS row %s' % ('in an app without them' if n else 'with none signed')), mrows(pg)); ctx.close()
    for nm, w, h, dpr in (('Duo top', 1920, 1080, 2.31), ('Duo lower', 1280, 960, 2.0), ('Konkr', 960, 640, 1.5), ('640x480', 640, 480, 1), ('Pocket S', 2560, 1440, 3.0), ('upright', 1440, 2560, 3.0), ('20:9', 2400, 1080, 2.5), ('square', 1080, 1080, 2.0)):
        for mode in ('pause', 'launcher'):
            what = '%s, %s' % (nm, mode)
            ctx, pg, errs = menu(br, w, h, dpr, mode, [NEW1, NEW2, OLDC])
            for s in parent[mode][0]: walk(pg, s)
            walk(pg, 'SIGNED CARDS'); pg.wait_for_timeout(120)
            for k, (cd, count) in enumerate(((NEW1, '1 OF 3 - THE NEWEST'), (NEW2, '2 OF 3'), (OLDC, '3 OF 3'))):
                s = cs(pg); D = s['drawn']; f, fr = D['field'], D['frame']; ws = [(x, y, l, 8) for _, x, y, l in D['words']]; B = {b[0]: b[1:] for b in s['buttons']}
                ok(s['page'] == 'cards' and s['at'] == k and s['card']['at'] == cd['at'] and D['count'] == count and D['clock'] == cd['clock'], '%s: card %d (%s)' % (what, k + 1, D['count']), (s['page'], s['at'], D['count']))
                flat = [v for r in cd['rows'] for v in (r[0], r[1])] + (['DEV CODES USED'] if cd['dev'] else []) + [cd['date']]
                short = {'HEARTS': 'HEART HOLDERS', 'GEAR': 'FIGHTER GEAR', 'MONSTERS': 'MONSTERS MET'}
                ok([short.get(q[0], q[0]) for q in D['words']] == flat, '%s: card %d: every row and the date' % (what, k + 1), D['words'])
                inner = (fr[0] + 8, fr[1] + 8, fr[2] - 16, fr[3] - 16); clock = (D['words'][-1][1], D['words'][-1][2] + 12, 80, 16)
                boxes = ws + [clock, tuple(f)]
                ok(all(x >= inner[0] and y >= inner[1] and x + a <= inner[0] + inner[2] and y + b <= inner[1] + inner[3] for x, y, a, b in boxes) and all(apart(boxes[i], boxes[j]) for i in range(len(boxes)) for j in range(i)),
                   '%s: card %d: all inside the frame, nothing on anything' % (what, k + 1), (inner, boxes))
                ok(fr[0] >= 0 and fr[0] + fr[2] <= s['W'] and fr[1] >= 24 and all(fr[1] + fr[3] <= b[1] + 3 for b in B.values()) and all(b[0] >= 0 and b[0] + b[2] <= s['W'] and b[1] + b[3] <= s['H'] for b in B.values()) and f[3] >= 40 and clock[0] >= f[0] + f[2] and clock[1] + 16 <= f[1] + f[3],
                   '%s: card %d: on the screen, the date and time beside the signature (%d x %d)' % (what, k + 1, f[2], f[3]), (fr, f, B, s['W'], s['H']))
                # the ink itself, on the layer over the menu's canvas (strokes) or on it (a picture)
                px = pg.evaluate("""([x, y, w, h, over]) => { var c = over ? document.getElementById('pics') : document.querySelector('canvas'), s = _cardsState(), kx = c.width / s.W, ky = c.height / s.H;
                  var X = Math.round(x * kx), Y = Math.round(y * ky), w2 = Math.round(w * kx), h2 = Math.round(h * ky), d = c.getContext('2d').getImageData(X, Y, w2, h2).data, x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
                  for (var j = 0; j < h2; j++) for (var i = 0; i < w2; i++) { var o = (j * w2 + i) * 4; if (d[o + 3] > 100 && d[o] > 180 && d[o + 1] > 170 && d[o + 2] > 150) { x0 = Math.min(x0, i); x1 = Math.max(x1, i); y0 = Math.min(y0, j); y1 = Math.max(y1, j); } }
                  return x1 < 0 ? null : [(x0 + X) / kx, (y0 + Y) / ky, (x1 - x0 + 1) / kx, (y1 - y0 + 1) / ky]; }""", [f[0] + 1, f[1] + 1, f[2] - 2, f[3] - 2, 's' in cd])
                want = shape(cd['s']) if 's' in cd else 172 / 40
                mid = px and abs(px[0] + px[2] / 2 - f[0] - f[2] / 2) < 2 and abs(px[1] + px[3] / 2 - f[1] - f[3] / 2) < 2
                ok(mid and (near(px[2] / px[3], want, 0.06) if k != 1 else px[2] < 4 and px[3] < 4) and D['sig'] == ('ink' if 's' in cd else 'picture'),
                   '%s: card %d: its signature in the middle of the field, %s' % (what, k + 1, 'a dot as a dot' if k == 1 else 'in its own shape'), (px, want, D['sig']))
                if OUT: pg.screenshot(path='%s/menu %s %d.png' % (OUT, what, k + 1))
                pg.evaluate("pad('%s')" % 'right'); pg.wait_for_timeout(120)
            ok(cs(pg)['at'] == 2, '%s: right stops at the oldest' % what, cs(pg)['at'])
            B = {b[0]: b[1:] for b in cs(pg)['buttons']}
            mclick(pg, B['older']); a = cs(pg)['at']; mclick(pg, B['newer']); b = cs(pg)['at']; mclick(pg, B['older']); c = cs(pg)['at']
            for _ in range(3): pg.evaluate("pad('left')")
            ok((a, b, c, cs(pg)['at']) == (2, 1, 2, 0), '%s: NEWER and OLDER by touch, left stops at the newest' % what, (a, b, c, cs(pg)['at']))
            pg.evaluate("pad('down')"); pg.evaluate("pad('up')"); ok(cs(pg)['at'] == 0 and cs(pg)['page'] == 'cards', '%s: up and down do nothing' % what)
            # back to the row it came from: A, B, a tap
            for how in ("pad('ok')", "pad('back')", None):
                if how: pg.evaluate(how)
                else: mclick(pg, B['back'])
                pg.wait_for_timeout(30); r = mrows(pg)
                ok(pg.evaluate('__menu.page()') == parent[mode][1] and r[pg.evaluate('__menu.sel()')] == 'SIGNED CARDS', '%s: %s goes back to its row' % (what, how or 'BACK'), (pg.evaluate('__menu.page()'), r, pg.evaluate('__menu.sel()')))
                walk(pg, 'SIGNED CARDS')
            ok(not errs, '%s: no page errors' % what, errs[:2]); ctx.close()
    # one card; a new one while the page is open; a card with nothing written; a broken list
    ctx, pg, errs = menu(br, 1280, 960, 2, 'pause', [NEW1]); walk(pg, 'SIGNED CARDS'); s = cs(pg)
    ok([b[0] for b in s['buttons']] == ['back'] and s['drawn']['count'] == '1 OF 1', 'one card: BACK alone', (s['buttons'], s['drawn']['count']))
    pg.evaluate('(t) => { window.__cardlist = t; __info.cards = 2; refresh(); }', json.dumps([dict(NEW1, at=NEW1['at'] + 5), NEW1])); s = cs(pg)
    ok(s['at'] == 1 and s['card']['at'] == NEW1['at'] and s['drawn']['count'] == '2 OF 2', 'another signed while it is open: the one on the screen stays', (s['at'], s['drawn']['count']))
    pg.evaluate('(t) => { window.__cardlist = t; __info.cards = 1; refresh(); }', json.dumps([dict(NEW1, s=[], at=5)])); pg.wait_for_timeout(80)
    ok(cs(pg)['drawn']['sig'] == 'none', 'a card with nothing written says NO SIGNATURE', cs(pg)['drawn'])
    pg.evaluate("window.__cardlist = 'nonsense'; refresh()"); s = cs(pg)
    ok(s['n'] == 0 and s['drawn']['count'] == 'NO SIGNED CARDS YET' and not errs, 'a broken list: none, and no error', (s['n'], errs[:2])); ctx.close()


if __name__ == '__main__':
    FONT = base64.b64encode(SR.tiles[0x1000:0x1800]).decode()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files'])
        for L in LAYOUTS:
            if not ONLY or any(o.lower() in L[0].lower() for o in ONLY): print('--', *L); one(b, *L)
        if not ONLY:
            print('-- the lists'); lists(b)
            print('-- corners'); corners(b)
            print('-- the menus'); menus(b)
        b.close()
    print('\n%d checks, %d failed' % (checks[0], len(fails)))
    for f in fails[:40]: print('  FAIL', f)
    print('RESULT', 'PASS' if not fails else 'FAIL')
    sys.exit(1 if fails else 0)
