"""quiettest.py [OUTDIR] [RENDERDIR] - the quiet screen to the Dual Playbook (05 "Quiet screen"), Shantae Dual 0.65.
Headless Chromium, the Link page fed driver dumps of each kind of moment:
  quiet:     the title, the file select, the opening's intro ($C39D 1), a scene ($CB70), talk ($C39D 5 off a street),
             a room change ($C3D5 in play, the screen faded), no game running, the credits after the card is closed;
  the page:  play, a town street (walked in $C39D 5), the inventory ($C39D 0 with hearts, $C3D5 set), the end card, and every
             boss fight with its boss found (the Tinkertank's is played with $C3D5 2: only 1 is a room change).
On the quiet screen: the logo comes from the ROM (119 x 40, 1887 pixels of ink), drawn at half opacity, its ink (measured
on the canvas) centred both ways within a pixel, clear of the FF tab; the only thing to tap is FF in its corner of the tab
bar (and BACK TO GAME on the overlay, the overlay's way out); taps elsewhere do nothing; FF switches on and off. In play the
tabs are back. Paused (the pause menu over the game, Native.paused): the last view at 40%, nothing to tap. Several screen
shapes, SINGLE SCREEN's panel, and LINK BUTTONS LARGER.
Shantae Link (RetroArch mode, Link 0.21; tests/ramock.py): the same moments quiet or not at four shapes and LARGER, the logo
from the player's ROM, FF the only tap (it toggles RetroArch's fast-forward), every boss fight played; with no game in
RetroArch its setup screen, not the quiet screen; RetroArch paused (GET_STATUS PAUSED): the last view at 40%, nothing to tap.
OUTDIR: previews with nothing from the ROM (safe to share). RENDERDIR: the quiet screen with the real logo (game art).
Run: wsl -d Ubuntu -e python3 /home/claude/shantae-dual/tests/quiettest.py [OUTDIR] [RENDERDIR]"""
import base64, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR
from playwright.sync_api import sync_playwright
ROOT = SR.ROOT; OUT = sys.argv[1] if len(sys.argv) > 1 else ''; REN = sys.argv[2] if len(sys.argv) > 2 else ''
for d in (OUT, REN):
    if d: os.makedirs(d, exist_ok=True)
PAGE = 'file://' + ROOT + '/app/assets/link/index.html'
WK = '/home/claude/work/quiet'; ST = '/home/claude/work/st/'
fails = []; checks = [0]
def check(name, ok, info=''):
    checks[0] += 1
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(info)[:400]), flush=True)
    if not ok: fails.append(name)

# ---------------------------------------------------------------- the moments, from the driver
os.makedirs(WK, exist_ok=True)
NEWGAME = ['run 1500', 'run 8 T', 'run 192', 'run 8 A', 'run 142', 'run 8 A', 'run 142']   # the title, Start, file 1, a new game
MOMENTS = {          # name: (driver script, expected state, $CB70, $C3D5 or None for any)
    'title':     (['run 1560'], 0, None, None),
    'files':     (['run 1500', 'run 8 T', 'run 192'], 0, None, None),
    'intro':     (NEWGAME + ['run 40'], 1, None, None),
    'scene':     (['load ' + ST + 'd4.st', 'warp 0C', 'run 150'], 2, 1, None),
    'talk':      (['load ' + ST + 'd4.st', 'warp 0C', 'run 420'], 5, 0, 0),
    'change':    (['load ' + ST + 'ow_0b_4041.st', 'run 80 L'], 2, 0, 1),
    'street':    (['load ' + ST + 'd4.st', 'warp 04', 'run 300'], 5, 0, 0),
    'inventory': (['load ' + ST + 'd4.st', 'run 20', 'run 10 T', 'run 120'], 0, 0, 1),
    'play':      (['load ' + ST + 'd4.st', 'run 30'], 2, 0, 0),
    'credits':   (['load ' + ST + 'after_end.st', 'run 30'], None, None, None),
}
DUMPS = {}
for nm, (script, s0, cut, scr) in MOMENTS.items():
    p = '%s/%s.bin' % (WK, nm)
    if not os.path.exists(p):
        subprocess.run([SR.DRIVE, SR.ROMF, '-'], input='\n'.join(script + ['dump ' + p]) + '\n', capture_output=True, text=True, check=True)
    d = open(p, 'rb').read(); DUMPS[nm] = d
    got = (d[0xC39D], d[0xCB70], d[0xC3D5])
    check('dump %s: $C39D %d, $CB70 %d, $C3D5 %d, BG palettes black: %s' % (nm, got[0], got[1], got[2], all(b == 0 for b in d[0x1C000:0x1C040])),
          (s0 is None or got[0] == s0) and (cut is None or got[1] == cut) and (scr is None or got[2] == scr), got)
# every boss fight (tests/bosstest.py's dumps): the page, with its boss panel. The Tinkertank's fight is played with $C3D5 2
# (the day's clock stopped all through it), which the first 0.65 build took for a room change.
BOSSES = ('eye', 'golem', 'knight', 'mask', 'risky', 'ship', 'tank', 'tank_core')
for nm in BOSSES:
    p = '/home/claude/work/boss_t/%s.bin' % nm
    if os.path.exists(p): DUMPS['boss ' + nm] = open(p, 'rb').read()
check('boss dumps: all %d there (run tests/bosstest.py first)' % len(BOSSES), all('boss ' + nm in DUMPS for nm in BOSSES), sorted(DUMPS))
check('boss dumps: the Tinkertank\'s fight in play with $C3D5 2', all(DUMPS[k][0xC39D] == 2 and DUMPS[k][0xC3D5] == 2 for k in ('boss tank', 'boss tank_core') if k in DUMPS))
DUMPJS ={k: (base64.b64encode(v[:0x18000]).decode(), SR.video(v)) for k, v in DUMPS.items()}

EXTRA = """
window.__calls = [];
['ff', 'input', 'equip', 'close', 'menu', 'saveSlot', 'loadSlot'].forEach(function (k) { var f = Native[k];
  Native[k] = function () { if (!(k === 'ff' && arguments[0] === -1)) window.__calls.push(k + '(' + Array.prototype.join.call(arguments, ',') + ')'); return f.apply(this, arguments); }; });
Native.running = function () { return window.__running !== false; };
Native.paused = function () { return !!window.__paused; };
Native.overlay = function () { return !!window.__overlay; };
Native.panelOn = function () { return %s; };
Native.panel = function (o) { window.__calls.push('panel(' + o + ')'); };
Native.panelCompact = function (on) { window.__calls.push('panelCompact(' + on + ')'); };
Native.panelFull = function (on) { window.__calls.push('panelFull(' + on + ')'); };
Native.buttons = function () { return %d; };
try { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}
"""
NOROM = "\nNative.font = function () { return ''; }; Native.rom = function () { return ''; }; Native.video = function () { return ''; };"
def page(b, vw, vh, dpr=1, panel=False, big=100, first='title', norom=False):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(SR.mock(DUMPS[first]) + EXTRA % ('true' if panel else 'false', big) + (NOROM if norom else ''))
    pg.goto(PAGE); pg.wait_for_timeout(1000)
    return ctx, pg, errs
def q(pg): return pg.evaluate('_linkQuiet()')
def setdump(pg, k, wait=800):
    d, v = DUMPJS[k]; pg.evaluate('([d, v]) => window.__set(d, v)', [d, v]); pg.wait_for_timeout(wait)
def css(pg):
    return pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [r.left,r.top,r.width,r.height,c.width,c.height]})()")
def click(pg, x, y):
    r = css(pg); pg.mouse.click(r[0] + x * r[2] / r[4], r[1] + y * r[3] / r[5]); pg.wait_for_timeout(150)
def calls(pg): return pg.evaluate('window.__calls.slice()')
def ink_box(pg, box):       # the canvas's pixels that aren't the backdrop, in the logo's box and 2 px round it
    x0, y0 = max(0, box['x'] - 2), max(0, box['y'] - 2)
    return pg.evaluate("""([x0, y0, w, h]) => { var c = document.getElementById('c'), g = c.getContext('2d');
        w = Math.min(w, c.width - x0); h = Math.min(h, c.height - y0); var d = g.getImageData(x0, y0, w, h).data, bx = [1e9, 1e9, -1, -1], n = 0;
        for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) { var o = (y * w + x) * 4;
          if (d[o] !== 12 || d[o + 1] !== 4 || d[o + 2] !== 24) { n++; bx[0] = Math.min(bx[0], x0 + x); bx[1] = Math.min(bx[1], y0 + y); bx[2] = Math.max(bx[2], x0 + x); bx[3] = Math.max(bx[3], y0 + y); } }
        return [bx, n]; }""", [x0, y0, box['w'] + 4, box['h'] + 4])

def quiet(pg, nm, rom=True, overlay=False):
    s = q(pg); W, H, box = s['W'], s['H'], s['box']
    check('%s: the quiet screen is up' % nm, s['on'] and s['view'] == 'quiet' and box is not None, (s['on'], s['view']))
    if not box: return
    if rom:
        check('%s: the logo from the ROM, 119 x 40, 1887 pixels of ink' % nm, box['rom'] and s['logo'] == {'w': 119, 'h': 40, 'ink': 1887}, s['logo'])
    else:
        check('%s: no ROM: the name instead' % nm, not box['rom'], box)
    check('%s: at half opacity' % nm, abs(box['alpha'] - 0.5) < 0.01, box['alpha'])
    bx, n = ink_box(pg, box)
    if rom:
        check('%s: the drawn ink is the logo\'s box (%s, %d pixels)' % (nm, bx, n), bx == [box['x'], box['y'], box['x'] + box['w'] - 1, box['y'] + box['h'] - 1], (bx, box))
    cx, cy = (bx[0] + bx[2] + 1) / 2, (bx[1] + bx[3] + 1) / 2
    if rom:
        check('%s: its ink centred within a pixel (%.1f, %.1f on %dx%d)' % (nm, cx, cy, W, H), abs(cx - W / 2) <= 1 and abs(cy - H / 2) <= 1, (bx, W, H))
    ff = box['ff']
    check('%s: the FF tab in the tab bar\'s corner' % nm, ff is not None and ff[0] + ff[2] == W and ff[1] + ff[3] == H, ff)
    check('%s: the logo clear of the FF tab' % nm, ff is not None and (box['y'] + box['h'] <= ff[1] or box['x'] + box['w'] <= ff[0]), (box, ff))
    want = [ff] + ([[W / 2 - 50, H - 30, 100, 12]] if overlay else [])
    check('%s: only %s to tap' % (nm, 'FF and BACK TO GAME' if overlay else 'FF'), s['taps'] == want, s['taps'])
    tab = s['tab']; n0 = len(calls(pg))
    for fx, fy in ((0.5, 0.5), (0.1, 0.1), (0.1, 0.95), (0.5, 0.97), (0.9, 0.1)):
        click(pg, W * fx, H * fy)
    after = [c for c in calls(pg)[n0:] if not (overlay and c == 'close()')]
    s2 = q(pg)
    check('%s: taps away from FF change nothing' % nm, s2['tab'] == tab and not after and s2['on'], (after, s2['tab'], s2['on']))
    click(pg, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2); on = pg.evaluate('!!window.__ff')
    click(pg, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2); off = not pg.evaluate('!!window.__ff')
    check('%s: FF switches on from the quiet screen, and off' % nm, on and off, (on, off))

def not_quiet(pg, nm):
    s = q(pg)
    check('%s: the page, not the quiet screen' % nm, not s['on'] and s['view'] == 'page' and len(s['taps']) > 3, (s['on'], s['view'], len(s['taps'])))

with sync_playwright() as p:
    b = p.chromium.launch()
    shapes = [('640x480', 640, 480, 1, False, 100), ('Duo lower 1240x1080', 1240, 1080, 1, False, 100), ('portrait 480x640', 480, 640, 1, False, 100),
              ('16:9 854x480', 854, 480, 1, False, 100), ('SINGLE SCREEN panel 1920x1080', 693, 1080, 1, True, 100),
              ('panel 2400x1600 at 2.5x', 344, 640, 2.5, True, 100), ('640x480 LINK BUTTONS LARGER', 640, 480, 1, False, 200)]
    for nm, vw, vh, dpr, panel, big in shapes:
        print('-- %s' % nm)
        ctx, pg, errs = page(b, vw, vh, dpr, panel, big)
        quiet(pg, nm + ': the title')
        for k in ('files', 'intro', 'scene', 'talk', 'change'):
            setdump(pg, k); quiet(pg, '%s: %s' % (nm, k)) if nm.startswith('640x480') or k in ('scene', 'talk') else check('%s: %s quiet' % (nm, k), q(pg)['on'])
        for k in ('play', 'street', 'inventory'):
            setdump(pg, k); not_quiet(pg, '%s: %s' % (nm, k))
        pg.evaluate('window.__running = false'); pg.wait_for_timeout(400); quiet(pg, nm + ': no game running')
        pg.evaluate('window.__running = true'); pg.wait_for_timeout(600); not_quiet(pg, nm + ': the game back')
        check('%s: no page errors' % nm, not errs, errs[:2])
        ctx.close()

    print('-- every boss fight: the page and its boss')
    ctx, pg, errs = page(b, 640, 480, first='play')
    for k in sorted(x for x in DUMPS if x.startswith('boss ')):
        setdump(pg, k); not_quiet(pg, k)
        check('%s: the boss found' % k, q(pg)['boss'] > 0, q(pg)['boss'])
    check('boss fights: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- the street and talk, as the page decides them')
    ctx, pg, errs = page(b, 640, 480, first='street')
    check('street: ShantaeMap.onStreet on the street', pg.evaluate('ShantaeMap.onStreet(Native)'))
    setdump(pg, 'talk'); check('talk: not on a street (the Mayor\'s room)', not pg.evaluate('ShantaeMap.onStreet(Native)'))
    ctx.close()

    print('-- a held moment goes and comes back with the game')
    ctx, pg, errs = page(b, 640, 480, first='play')
    not_quiet(pg, 'play first')
    setdump(pg, 'scene', 0); pg.wait_for_timeout(120); early = q(pg)['on']
    pg.wait_for_timeout(500); late = q(pg)['on']
    check('play -> scene: not at the first poll, quiet after two', not early and late, (early, late))
    setdump(pg, 'play', 0); pg.wait_for_timeout(150); held = q(pg)['on']
    pg.wait_for_timeout(500); back = not q(pg)['on']
    check('scene -> play: held a moment (no flash between holds), then the page', held and back, (held, back))
    check('held moments: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- the ending')
    ctx, pg, errs = page(b, 640, 480, first='credits')
    c = pg.evaluate('_linkCard()')
    check('credits: the end card, not the quiet screen', c['view'] == 'card' and not q(pg)['on'], (c['view'], q(pg)['on']))
    setdump(pg, 'talk'); setdump(pg, 'credits', 300)
    check('credits after a quiet talk: the card at once', pg.evaluate('_linkCard().view') == 'card', pg.evaluate('_linkCard().view'))
    check('credits: no page errors', not errs, errs[:2])
    ctx.close()
    ctx, pg, errs = page(b, 693, 1080, 1, True, first='credits')
    pg.evaluate("window.__calls = []")
    # sign and SAVE in the panel, the small box shut with it, the card brought back by the panel (0.67) and CLOSEd: the quiet
    # screen for the rest of the credits
    import signcard as SC
    signed = SC.sign(pg, save=True); c = SC.card(pg)
    check('credits: signed in the panel, the small box', signed and c['report']['saved'] and c['view'] == 'small' and calls(pg) == ['panelFull(true)', 'panelCompact(true)'], (c['view'], c['report'], calls(pg)))
    pg.evaluate('onPanelShut(); onPanel(true)'); pg.wait_for_timeout(400)
    check('credits: the panel opened again, the whole card', SC.card(pg)['view'] == 'card', SC.card(pg)['view'])
    SC.press(pg, 'CLOSE'); pg.wait_for_timeout(400)
    quiet(pg, 'credits, the card closed')
    setdump(pg, 'play'); not_quiet(pg, 'the credits over')
    check('ending: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- paused (the pause menu over the game)')
    for k in ('play', 'scene'):
        ctx, pg, errs = page(b, 640, 480, first=k); pg.wait_for_timeout(600)
        pg.evaluate("(function(){var c=document.getElementById('c');window.__img0=c.getContext('2d').getImageData(0,0,c.width,c.height).data;})()")
        view0 = q(pg)['view']
        pg.evaluate('window.__paused = true'); pg.wait_for_timeout(400); s = q(pg)
        # every pixel at 40% of what it was, give or take 8-bit rounding (a few twinkling stars aside)
        near = pg.evaluate("""(function(){var c=document.getElementById('c'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,a=window.__img0,n=0,ok=0;
            for(var i=0;i<d.length;i+=4){n++;if(Math.abs(d[i]-a[i]*0.4)<=1.5&&Math.abs(d[i+1]-a[i+1]*0.4)<=1.5&&Math.abs(d[i+2]-a[i+2]*0.4)<=1.5)ok++;}return ok/n;})()""")
        check('paused in %s: the last view kept (%s), at 40%% (%.2f%% of its pixels)' % (k, s['view'], 100 * near), s['view'] == view0 and near >= 0.995, (s['view'], view0, near))
        check('paused in %s: nothing to tap' % k, s['taps'] == [], s['taps'])
        n0 = len(calls(pg)); click(pg, 620, 470); click(pg, 320, 240)
        check('paused in %s: taps do nothing' % k, calls(pg)[n0:] == [], calls(pg)[n0:])
        pg.evaluate('window.__paused = false'); pg.wait_for_timeout(400)
        check('paused in %s: unpaused, the view as before' % k, q(pg)['view'] == view0 and len(q(pg)['taps']) >= 1, q(pg))
        check('paused in %s: no page errors' % k, not errs, errs[:2])
        ctx.close()

    print('-- over the game (the overlay)')
    ctx, pg, errs = page(b, 640, 480); pg.evaluate('window.__overlay = true'); pg.wait_for_timeout(400)
    quiet(pg, 'overlay: the title', overlay=True)
    bk = q(pg)['taps'][1]; n0 = len(calls(pg)); click(pg, bk[0] + 50, bk[1] + 6)
    check('overlay: BACK TO GAME closes it', calls(pg)[n0:] == ['close()'], calls(pg)[n0:])
    check('overlay: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- no ROM: the name in its place')
    ctx, pg, errs = page(b, 640, 480, norom=True)
    quiet(pg, 'no ROM: the title', rom=False)
    check('no ROM: no page errors', not errs, errs[:2])
    if OUT:
        for nm, vw, vh, dpr, panel, big in (('640x480', 640, 480, 1, False, 100), ('portrait 480x640', 480, 640, 1, False, 100), ('panel 1920x1080', 693, 1080, 1, True, 100)):
            c2, p2, e2 = page(b, vw, vh, dpr, panel, big, norom=True); p2.screenshot(path='%s/preview quiet %s.png' % (OUT, nm)); c2.close()
        print('previews (nothing from the ROM) in', OUT)
    ctx.close()
    if REN:
        for nm, vw, vh, dpr, panel, big in (('640x480', 640, 480, 1, False, 100), ('Duo lower 1240x1080', 1240, 1080, 1, False, 100),
                                            ('portrait 480x640', 480, 640, 1, False, 100), ('panel 1920x1080', 693, 1080, 1, True, 100)):
            c2, p2, e2 = page(b, vw, vh, dpr, panel, big); p2.screenshot(path='%s/quiet %s.png' % (REN, nm)); c2.close()
        print('renders with the real logo (game art) in', REN)

    # ---------------------------------------------------------------- Shantae Link (RetroArch mode), Link 0.21
    import ramock as RM
    RA_EXTRA = """
window.__calls = [];
['ff', 'input', 'equip', 'close', 'menu', 'saveSlot', 'loadSlot'].forEach(function (k) { var f = Native[k]; if (!f) return;
  Native[k] = function () { if (!(k === 'ff' && arguments[0] === -1)) window.__calls.push(k + '(' + Array.prototype.join.call(arguments, ',') + ')');
    var r = f.apply(this, arguments); if (k === 'ff') window.__ff = r; return r; }; });
try { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}
"""
    def rpage(b, vw, vh, first='title', big=100):
        ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(RM.mock(DUMPS[first], big=big, extra=RA_EXTRA))
        pg.goto(PAGE); pg.wait_for_timeout(1500)
        return ctx, pg, errs
    def rset(pg, k, wait=800): RM.feed(pg, DUMPS[k], wait)
    def setup_up(pg): return 'why' in pg.evaluate('_setupTour().box')
    for nm, vw, vh, big in (('RA 640x480', 640, 480, 100), ('RA Duo lower 1240x1080', 1240, 1080, 100), ('RA portrait 480x640', 480, 640, 100),
                            ('RA 16:9 854x480', 854, 480, 100), ('RA 640x480 LINK BUTTONS LARGER', 640, 480, 200)):
        print('-- %s' % nm)
        ctx, pg, errs = rpage(b, vw, vh, big=big)
        quiet(pg, nm + ': the title')
        n0 = len(pg.evaluate('__sent'))
        ff = q(pg)['box']['ff']; click(pg, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2); click(pg, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2)
        check('%s: FF on the quiet screen toggles RetroArch\'s fast-forward' % nm, [c for c in pg.evaluate('__sent')[n0:] if c == 'FAST_FORWARD'] == ['FAST_FORWARD', 'FAST_FORWARD'], pg.evaluate('__sent')[n0:])
        for k in ('files', 'intro', 'scene', 'talk', 'change'):
            rset(pg, k); quiet(pg, '%s: %s' % (nm, k)) if nm == 'RA 640x480' or k in ('scene', 'talk') else check('%s: %s quiet' % (nm, k), q(pg)['on'] and q(pg)['view'] == 'quiet')
        for k in ('play', 'street', 'inventory'):
            rset(pg, k); not_quiet(pg, '%s: %s' % (nm, k))
        RM.set_state(pg, 'nogame'); pg.wait_for_timeout(500)
        check('%s: no game in RetroArch: its setup screen, not the quiet screen' % nm, setup_up(pg), pg.evaluate('_setupTour().box'))
        RM.set_state(pg, ''); pg.wait_for_timeout(700); not_quiet(pg, nm + ': the game back')
        check('%s: no page errors' % nm, not errs, errs[:2])
        ctx.close()

    print('-- RA: every boss fight: the page and its boss')
    ctx, pg, errs = rpage(b, 640, 480, first='play')
    for k in sorted(x for x in DUMPS if x.startswith('boss ')):
        rset(pg, k); not_quiet(pg, 'RA ' + k)
        check('RA %s: the boss found' % k, q(pg)['boss'] > 0, q(pg)['boss'])
    check('RA boss fights: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- RA: a held moment goes and comes back with the game')
    ctx, pg, errs = rpage(b, 640, 480, first='play')
    not_quiet(pg, 'RA play first')
    rset(pg, 'scene', 0); pg.wait_for_timeout(120); early = q(pg)['on']
    pg.wait_for_timeout(500); late = q(pg)['on']
    check('RA play -> scene: not at the first poll, quiet after two', not early and late, (early, late))
    rset(pg, 'play', 0); pg.wait_for_timeout(150); held = q(pg)['on']
    pg.wait_for_timeout(500); back = not q(pg)['on']
    check('RA scene -> play: held a moment, then the page', held and back, (held, back))
    check('RA held moments: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- RA: RetroArch paused (GET_STATUS PAUSED)')
    for k in ('play', 'scene'):
        ctx, pg, errs = rpage(b, 640, 480, first=k); pg.wait_for_timeout(600)
        pg.evaluate("(function(){var c=document.getElementById('c');window.__img0=c.getContext('2d').getImageData(0,0,c.width,c.height).data;})()")
        view0 = q(pg)['view']
        RM.set_state(pg, 'paused'); pg.wait_for_timeout(500); s = q(pg)
        near = pg.evaluate("""(function(){var c=document.getElementById('c'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,a=window.__img0,n=0,ok=0;
            for(var i=0;i<d.length;i+=4){n++;if(Math.abs(d[i]-a[i]*0.4)<=1.5&&Math.abs(d[i+1]-a[i+1]*0.4)<=1.5&&Math.abs(d[i+2]-a[i+2]*0.4)<=1.5)ok++;}return ok/n;})()""")
        check('RA paused in %s: the last view kept (%s), at 40%% (%.2f%% of its pixels)' % (k, s['view'], 100 * near), s['paused'] and s['view'] == view0 and near >= 0.995, (s['paused'], s['view'], view0, near))
        check('RA paused in %s: nothing to tap' % k, s['taps'] == [], s['taps'])
        n0 = len(calls(pg)); click(pg, 620, 470); click(pg, 320, 240)
        check('RA paused in %s: taps do nothing' % k, calls(pg)[n0:] == [], calls(pg)[n0:])
        RM.set_state(pg, ''); pg.wait_for_timeout(500)
        check('RA paused in %s: playing again, the view as before' % k, not q(pg)['paused'] and q(pg)['view'] == view0 and len(q(pg)['taps']) >= 1, q(pg))
        check('RA paused in %s: no page errors' % k, not errs, errs[:2])
        ctx.close()
    ctx, pg, errs = rpage(b, 640, 480, first='play'); RM.set_state(pg, 'norom'); pg.wait_for_timeout(600)
    check('RA: the setup screen (no ROM) is never dimmed', setup_up(pg) and not q(pg)['paused'], (setup_up(pg), q(pg)['paused']))
    ctx.close()
    b.close()

print('\n%d checks, %d failed' % (checks[0], len(fails)))
print('RESULT', 'PASS' if not fails else 'FAIL')
sys.exit(1 if fails else 0)
