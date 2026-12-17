"""buttonstest.py [OUTDIR] [--old=ZIP_OR_DIR] - SCREENS > LINK BUTTONS (0.48), Dual mode, headless Chromium, a mock Native.
  1. NORMAL draws as the old page did: every tab and the dance pop-up, pixel for pixel, at four screen shapes (the old
     page comes from 0.64's source zip beside the repo, or --old; 0.48-0.64 compared with 0.47's, which is gone); the
     title and Risky's talk at Dribble Fountain show the quiet screen (0.65) with FF alone, and that talk's RAM in play
     draws its tabs as the old page did. The pages compared run on a stepped clock, so what they show doesn't depend on
     how busy the machine is (on the real one this part failed under load).
  2. LARGE and LARGER at the same four shapes: each tab cell, the gear, the note and FF answer a tap; a tapped dance row
     sends that dance's presses (LARGER: also the last dance, after dragging the list); PROGRESS's views answer; a tap
     3 px under a small button reaches it (and doesn't at NORMAL); the title's quiet screen has FF alone, a cell of that size,
     and it answers (0.47-0.64 had a waiting screen with a gear to OPTIONS there). No page errors.
  3. The menu's LINK BUTTONS row steps NORMAL, LARGE, LARGER.
OUTDIR: previews with nothing from the ROM (no font, no ROM, no video: safe to share) at NORMAL, LARGE and LARGER."""
import os, sys, io, zipfile, tempfile, subprocess, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR
import menutest_host as MH
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = SR.ROOT
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), '')
OLD = os.path.join(os.path.dirname(os.path.realpath(ROOT)), 'Shantae Dual 0.64 source.zip')
for a in sys.argv[1:]:
    if a.startswith('--old='): OLD = a[6:]
WK = '/home/claude/work/buttonstest'; os.makedirs(WK, exist_ok=True)
fails = []
def fail(m): fails.append(m); print('  FAIL', m)

def dump(name, script):
    p = WK + '/' + name + '.bin'
    if not os.path.exists(p):
        subprocess.run([SR.DRIVE, SR.ROMF, '-'], input=script + 'dump %s\n' % p, capture_output=True, text=True, cwd=WK)
    return open(p, 'rb').read()
DANCE = dump('a14', 'load /home/claude/work/st/d4.st\nwarp 14\nrun 400\n')     # the debug game, in play: every dance learned
TITLE = dump('title', 'run 1500\n')                                         # the title screen: no game in memory yet
GAME = open('/home/claude/work/ws/df.bin', 'rb').read() if os.path.exists('/home/claude/work/ws/df.bin') else DANCE   # Dribble Fountain
# df.bin is Risky's talk at Dribble Fountain's entrance ($C39D 5, the text box up). Since 0.65 talk shows the quiet screen
# (tests/quiettest.py), so NORMAL's tabs are compared on the same RAM in play ($C39D 2), and the dump as it is must give
# the quiet screen.
TALK = GAME if GAME is not DANCE and GAME[0xC39D] == 5 else None
if TALK: GAME = GAME[:0xC39D] + b'\x02' + GAME[0xC39D + 1:]

# the old page, for NORMAL
oldroot = OLD
if OLD.endswith('.zip'):
    oldroot = tempfile.mkdtemp(prefix='page047_')
    with zipfile.ZipFile(OLD) as z:
        for n in z.namelist():
            if n.startswith('shantae-dual/app/assets/link/') and not n.endswith('/'): z.extract(n, oldroot)
    oldroot = os.path.join(oldroot, 'shantae-dual')
print('old page from', OLD)

# the page's text as it draws it (playthrough.py's hook): [text, x, y, scale] since the last whole-canvas fill
HOOK = r"""
(function () {
  window.__frame = [];
  var fr = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
    var c = this.canvas;
    if (c && c.id === 'c' && x === 0 && y === 0 && w === c.width && h === c.height) window.__frame = [];
    return fr.apply(this, arguments);
  };
  function hook(G) {
    if (!G || G.__hooked) return G;
    var t = G.text;
    G.text = function (ctx, s, x, y, color, scale) {
      if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__frame.push([String(s), x, y, scale || 1]);
      return t.apply(this, arguments);
    };
    G.__hooked = true; return G;
  }
  var g;
  Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) { g = hook(v); } });
})();
"""
EXTRA = "\nNative.buttons = function () { return %d; }; Native.menu = function () { window.__menu = (window.__menu || 0) + 1; };"
NOROM = "\nNative.font = function () { return ''; }; Native.rom = function () { return ''; }; Native.video = function () { return ''; };"
BITS = {'U': 16, 'D': 32, 'L': 64, 'R': 128, 'A': 256, 'B': 1}
def seq(keys): return ','.join(['4:2'] + sum([['0:' + ('61' if k else '18'), '%d:3' % BITS[c]] for k, c in enumerate(keys)], []))
SIZES = [(640, 480), (854, 480), (480, 800), (413, 360)]

T0 = datetime.datetime(2026, 11, 24, 12)
def open_page(b, vw, vh, d, root, big, tab, extra='', still=False):
    """still: on a stepped clock, 1.5 s of page time in, so two pages can be compared whatever else the machine is doing"""
    ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    if still: pg.clock.install(time=T0)
    pg.add_init_script(HOOK)
    pg.add_init_script(SR.mock(d) + EXTRA % big + extra)
    pg.add_init_script("try { localStorage.setItem('sd.tab', JSON.stringify('%s')); } catch (e) {}" % tab)
    pg.goto('file://' + root + '/app/assets/link/index.html')
    if still:
        pg.clock.pause_at(T0 + datetime.timedelta(seconds=30))
        for _ in range(15): pg.clock.run_for(100); pg.wait_for_timeout(20)      # the pictures it stores arrive on the real clock
    else: pg.wait_for_timeout(1500)
    return ctx, pg, errs
def geom(pg): return pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [c.width,c.height,r.left,r.top,r.width,r.height]})()")
def click(pg, lx, ly, wait=200):
    W, H, L, T, RW, RH = geom(pg); pg.mouse.click(L + (lx + 0.5) * RW / W, T + (ly + 0.5) * RH / H); pg.wait_for_timeout(wait)
def drag(pg, lx, ly, dy):
    W, H, L, T, RW, RH = geom(pg); f = lambda x, y: (L + (x + 0.5) * RW / W, T + (y + 0.5) * RH / H)
    pg.mouse.move(*f(lx, ly)); pg.mouse.down(); pg.mouse.move(*f(lx, ly + dy), steps=10); pg.mouse.up(); pg.wait_for_timeout(200)
def texts(pg): return pg.evaluate('window.__frame')
def find(pg, s, ymin=-1e9, ymax=1e9):
    for t in texts(pg):
        if t[0] == s and ymin <= t[2] <= ymax: return t
    return None
def centre(t): return t[1] + len(t[0]) * 4 * t[3], t[2] + 4 * t[3]
def ls(pg, k): return pg.evaluate("localStorage.getItem('%s')" % k)
def png(pg): return Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
def same(a, b): return a.size == b.size and ImageChops.difference(a, b).getbbox() is None

with sync_playwright() as p:
    b = p.chromium.launch()
    # ---------------------------------------------------------------- 1. NORMAL = the old page
    print('1. NORMAL against the old page')
    for vw, vh in SIZES:
        for dn, d in (('game', GAME), ('dances', DANCE)):
            for t in ['status', 'world', 'list', 'options']:
                shots, words = [], []
                for root in (oldroot, ROOT, oldroot):            # the old page twice: is this tab still between loads?
                    ctx, pg, errs = open_page(b, vw, vh, d, root, 100, t, still=True); shots.append(png(pg)); words.append(sorted(tuple(x) for x in texts(pg)))
                    if errs: fail('NORMAL %dx%d %s %s errors %s' % (vw, vh, dn, t, errs[:2]))
                    ctx.close()
                if not same(shots[0], shots[2]):                 # it moves by itself: compare what it writes instead
                    print('  %dx%d %s %s: the old page differs between its own loads (it animates); text compared' % (vw, vh, dn, t))
                    if words[0] != words[1]: fail('NORMAL %dx%d %s %s text differs from the old page' % (vw, vh, dn, t))
                    continue
                if not same(shots[0], shots[1]): fail('NORMAL %dx%d %s %s differs from the old page' % (vw, vh, dn, t))
        # the dance pop-up (Select in play) and the title's waiting screen
        pops = []
        for root in (oldroot, ROOT):
            ctx, pg, errs = open_page(b, vw, vh, DANCE, root, 100, 'world', still=True); pg.evaluate('onSelect()'); pg.clock.run_for(300)
            pops.append(png(pg)); ctx.close()
        if not same(pops[0], pops[1]): fail('NORMAL %dx%d dance pop-up differs from the old page' % (vw, vh))
        # the title: since 0.65 the quiet screen (tests/quiettest.py), not 0.47's waiting screen: no text but the logo, FF alone
        ctx, pg, errs = open_page(b, vw, vh, TITLE, ROOT, 100, 'status', still=True); qs = pg.evaluate('_linkQuiet()'); ctx.close()
        if not qs['on'] or qs['view'] != 'quiet' or len(qs['taps']) != 1 or qs['taps'][0] != qs['box']['ff']: fail('NORMAL %dx%d title: not the quiet screen with FF alone: %s' % (vw, vh, qs['taps']))
        if TALK:                                             # Risky's talk: the quiet screen too (0.47-0.64 drew the tabs)
            ctx, pg, errs = open_page(b, vw, vh, TALK, ROOT, 100, 'status', still=True); qs = pg.evaluate('_linkQuiet()'); ctx.close()
            if not qs['on'] or qs['view'] != 'quiet' or len(qs['taps']) != 1 or errs: fail('NORMAL %dx%d talk: not the quiet screen with FF alone: %s %s' % (vw, vh, qs['taps'], errs[:2]))
        print('  %dx%d checked' % (vw, vh))
    # a tap 3 px under PAUSE GAME does nothing at NORMAL
    ctx, pg, errs = open_page(b, 640, 480, DANCE, ROOT, 100, 'options')
    t = find(pg, 'PAUSE GAME')
    if t: click(pg, centre(t)[0], t[2] - 2 + 12 + 3)
    if not t or pg.evaluate('window.__menu || 0'): fail('NORMAL reach: %s %s' % (t, pg.evaluate('window.__menu || 0')))
    ctx.close()

    # ---------------------------------------------------------------- 2. LARGE and LARGER
    print('2. LARGE and LARGER')
    names = None
    for vw, vh in SIZES:
        for big in (150, 200):
            k = big / 100.0; tabH = int(round(16 * k)); cell = int(round(28 * k)); got = []
            ctx, pg, errs = open_page(b, vw, vh, DANCE, ROOT, big, 'world')
            if names is None: names = pg.evaluate('Shantae.DANCES')
            W, H = geom(pg)[:2]; by = H - tabH / 2.0
            # the tabs
            want = {'SHANTAE': 'status', 'HERO': 'status', 'MAP': 'world', 'PROGRESS': 'list', 'PROG': 'list'}
            bar = [x for x in texts(pg) if x[2] >= H - tabH and x[0] in want]
            for lab in bar:
                click(pg, centre(lab)[0], by)
                if ls(pg, 'sd.tab') != '"%s"' % want[lab[0]]: fail('%d%% %dx%d tab %s -> %s' % (big, vw, vh, lab[0], ls(pg, 'sd.tab')))
            got.append('tabs %s' % '/'.join(x[0] for x in bar))
            if len(bar) < 2: fail('%d%% %dx%d tab labels %s' % (big, vw, vh, bar))
            # PROGRESS's views (taller at this size)
            pl = find(pg, 'PROGRESS', H - tabH) or find(pg, 'PROG', H - tabH)
            if pl:
                click(pg, centre(pl)[0], by); s = find(pg, 'STATS')
                if s: click(pg, *centre(s))
                if not s or ls(pg, 'sd.progView') != '"stats"': fail('%d%% %dx%d STATS view: %s %s' % (big, vw, vh, s, ls(pg, 'sd.progView')))
            # the gear, the note and FF: cells at the bar's right end
            before = ls(pg, 'sd.tab'); click(pg, W - 1.5 * cell, by)
            if ls(pg, 'sd.tab') != '"options"' or not find(pg, 'PAUSE GAME'): fail('%d%% %dx%d gear: %s' % (big, vw, vh, ls(pg, 'sd.tab')))
            # small buttons take a tap just outside them
            t = find(pg, 'PAUSE GAME')
            if t:
                click(pg, centre(t)[0], t[2] - 2 + 12 + 3)
                if pg.evaluate('window.__menu || 0') != 1: fail('%d%% %dx%d reach: PAUSE GAME not reached' % (big, vw, vh))
            click(pg, W - 1.5 * cell, by)
            if ls(pg, 'sd.tab') != before: fail('%d%% %dx%d gear again: %s, was %s' % (big, vw, vh, ls(pg, 'sd.tab'), before))
            click(pg, W - 0.5 * cell, by)
            if not pg.evaluate('!!window.__ff'): fail('%d%% %dx%d FF' % (big, vw, vh))
            m = find(pg, 'MAP', H - tabH)                        # back to the map (STATS has a DANCES row of its own)
            if m: click(pg, centre(m)[0], by)
            click(pg, W - 2.5 * cell, by)
            if not find(pg, 'DANCES') or not any(x[0].endswith('LEARNED') for x in texts(pg)): fail('%d%% %dx%d note: no dance list' % (big, vw, vh))
            # a dance row: the first one shown
            rows = [x for x in texts(pg) if any(x[0] == n[0] for n in names)]
            if rows:
                i = [n[0] for n in names].index(rows[0][0]); click(pg, *centre(rows[0]))
                inp = pg.evaluate('window.__input || []')
                if inp != [seq(names[i][1])]: fail('%d%% %dx%d dance %s sent %s' % (big, vw, vh, rows[0][0], inp))
                if any(x[0].endswith('LEARNED') for x in texts(pg)): fail('%d%% %dx%d the dance list stayed open' % (big, vw, vh))
            else: fail('%d%% %dx%d no dance rows' % (big, vw, vh))
            got.append('%d of %d dances shown' % (len(rows), len(names)))
            if errs: fail('%d%% %dx%d page errors %s' % (big, vw, vh, errs[:2]))
            ctx.close()
            # the last dance, after dragging the list if it doesn't all fit
            ctx, pg, errs = open_page(b, vw, vh, DANCE, ROOT, big, 'world'); pg.evaluate('onSelect()'); pg.wait_for_timeout(300)
            lastShown = lambda: [x for x in texts(pg) if any(x[0] == n[0] for n in names)]
            rows = lastShown()
            if find(pg, 'MORE BELOW'):
                drag(pg, *centre(rows[-1]), dy=-H); rows = lastShown(); got.append('dragged')
                if not find(pg, 'MORE ABOVE'): fail('%d%% %dx%d after the drag: no MORE ABOVE' % (big, vw, vh))
            if rows:
                lt = rows[-1]; i = [n[0] for n in names].index(lt[0]); click(pg, *centre(lt))
                inp = pg.evaluate('window.__input || []')
                if inp != [seq(names[i][1])]: fail('%d%% %dx%d last dance %s sent %s' % (big, vw, vh, lt[0], inp))
                got.append('last row %s' % lt[0])
            if errs: fail('%d%% %dx%d page errors %s' % (big, vw, vh, errs[:2]))
            ctx.close()
            # the title: the quiet screen (0.65), its FF a cell of this size in the bar's corner, and nothing else to tap
            ctx, pg, errs = open_page(b, vw, vh, TITLE, ROOT, big, 'status'); qs = pg.evaluate('_linkQuiet()')
            if not qs['on'] or qs['taps'] != [[W - cell, H - tabH, cell, tabH]]: fail('%d%% %dx%d title: FF alone, %d px: %s' % (big, vw, vh, cell, qs['taps']))
            click(pg, W - 0.5 * cell, by)
            if not pg.evaluate('!!window.__ff'): fail('%d%% %dx%d title: FF' % (big, vw, vh))
            if errs: fail('%d%% %dx%d page errors %s' % (big, vw, vh, errs[:2]))
            ctx.close()
            print('  %d%% %dx%d (page %dx%d): %s' % (big, vw, vh, W, H, ', '.join(got)))

    # ---------------------------------------------------------------- 3. the menu row
    pg = b.new_page(viewport={'width': 900, 'height': 600}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(MH.init('pause'))
    pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(600)
    for k in ['down'] * 2 + ['ok', 'down', 'ok', 'down']: pg.evaluate("pad('%s')" % k)      # 0.60: SETTINGS is the third row
    vals = []
    for k in ['right', 'right', 'right', 'left']: pg.evaluate("pad('%s')" % k); vals.append(pg.evaluate('String(S.linkButtons)'))
    print('3. menu LINK BUTTONS steps:', vals, 'page errors', errs or 'none')
    if vals != ['150', '200', '100', '200'] or errs: fail('menu %s %s' % (vals, errs))

    # ---------------------------------------------------------------- previews: nothing from the ROM
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        for big, nm in ((100, 'NORMAL'), (150, 'LARGE'), (200, 'LARGER')):
            ctx, pg, errs = open_page(b, 640, 480, DANCE, ROOT, big, 'status', NOROM)
            pg.screenshot(path='%s/LINK BUTTONS %s.png' % (OUT, nm))
            pg.evaluate('onSelect()'); pg.wait_for_timeout(300); pg.screenshot(path='%s/LINK BUTTONS %s, dances.png' % (OUT, nm))
            if errs: print('  preview %s page errors %s' % (nm, errs[:2]))
            ctx.close()
        print('previews in', OUT)
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL ' + '; '.join(fails[:12]))
