"""cardsmalltest.py [OUTDIR] - the end card, QUEST COMPLETE, to the Dual Playbook (05 "End report" and "Single screen:
the end card shrinks after it's signed"), 0.65; since 0.67 it's signed on the field that fills the screen (TAP TO SIGN:
tests/signtest.py has that field, signcard.py the taps and the app's side). Headless Chromium, the page on the credits from
the desktop driver.
  1. PanelGeom on a desktop JVM: the small box on 16:9, 20:9, 3:2 and 4:3 screens: 4:3, 30% of the height and at most a
     third of the width, beside the arrow; how much of the game's 160 x 144 picture it covers.
  2. Every screen shape (640x480, 16:9 at two sizes, portrait, square, the Duo's lower screen, a short 4:3-ish one, and
     SINGLE SCREEN's panel on three screens): the signature field at least 200 x 80 screen px with TAP TO SIGN in it, the
     date and time beside it on its row, SIGN under it, all inside the card's frame and the screen, nothing to scroll.
  3. SINGLE SCREEN on three screens: sign, SAVE: from the whole screen straight to the small box; at the box's size only the
     time (large), the date and the signature, one tap target; a tap: the whole card back, signed, its drawing kept, with
     SIGN AGAIN and CLOSE; CLOSE shuts it for the rest of the credits; the credits over, the next ones open a new card; the tab
     as it was. The panel shut while the box is up (MainActivity's onPanelShut) shuts the card, once, and opening it again
     while the credits run brings it back (0.67). The credits ending with the box up shut the panel.
  4. A second screen: SAVE leaves the whole card (SIGNED), no box, no CLOSE. A drawing kept through a change of shape.
  5. Shantae Link (RetroArch mode, Link 0.21; tests/ramock.py): the date and time beside the field too, at every shape as
     in 2 (it had them over the rows); SAVE keeps the whole card, no box, no CLOSE.
OUTDIR: screenshots, with the ROM's font (not for chat), and previews with nothing from the ROM.
Run: wsl -d Ubuntu -e python3 /home/claude/shantae-dual/tests/cardsmalltest.py [OUTDIR]"""
import base64, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR, ramock as RM, signcard as SC
from signcard import App, buttons, card, click_page, press, shape
from playwright.sync_api import sync_playwright
ROOT = SR.ROOT; OUT = sys.argv[1] if len(sys.argv) > 1 else ''
if OUT: os.makedirs(OUT, exist_ok=True)
PAGE = 'file://' + ROOT + '/app/assets/link/index.html'
WK = '/home/claude/work/cardsmall'
fails = []; checks = [0]
def check(name, ok, info=''):
    checks[0] += 1
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(info)[:400]), flush=True)
    if not ok: fails.append(name)

# ---------------------------------------------------------------- 1. the box's size (PanelGeom on the JVM)
SCREENS = [(1920, 1080), (2400, 1080), (2400, 1600), (960, 640), (1600, 1200), (640, 480)]
GEOM = SC.geom(SCREENS)
for (W, H), (pw, cw, ch) in GEOM.items():
    s = min(W / 160, H / 144); gw, gh = 160 * s, 144 * s; gx, gy = (W - gw) / 2, (H - gh) / 2   # the credits' picture, fitted
    bx, by = W - cw, (H - ch) // 2
    ov = max(0, min(W, gx + gw) - max(bx, gx)) * max(0, min(by + ch, gy + gh) - max(by, gy))
    cov, scr = 100 * ov / (gw * gh), 100 * cw * ch / (W * H)
    print('  %dx%d: panel %d wide, small box %dx%d at x %d..%d, y %d..%d: %.1f%% of the screen, %.1f%% of the game\'s picture' % (W, H, pw, cw, ch, bx, W, by, by + ch, scr, cov))
    check('%dx%d: the box is 4:3' % (W, H), abs(cw * 3 - ch * 4) <= 4, (cw, ch))
    check('%dx%d: 30%% of the height at most, a third of the width at most' % (W, H), ch <= round(H * 0.3) and cw <= W / 3 + 1, (cw, ch))
    check('%dx%d: much smaller than the full panel (%d)' % (W, H, pw), cw * 2 < pw, (cw, pw))
    check('%dx%d: covers at most 10%% of the game\'s picture (%.1f%%)' % (W, H, cov), cov <= 10, cov)
check('PanelGeom: all %d screens' % len(SCREENS), list(GEOM) == SCREENS, list(GEOM))

# ---------------------------------------------------------------- the credits and a game in play, from the driver
os.makedirs(WK, exist_ok=True)
CRED, PLAY = WK + '/credits.bin', WK + '/play.bin'
if not (os.path.exists(CRED) and os.path.exists(PLAY)):
    subprocess.run([SR.DRIVE, SR.ROMF, '-'], input='load /home/claude/work/st/after_end.st\nrun 30\ndump %s\nload /home/claude/work/st/d4.st\nrun 30\ndump %s\n' % (CRED, PLAY),
                   capture_output=True, text=True, check=True)
cred, play = open(CRED, 'rb').read(), open(PLAY, 'rb').read()
def credits_code(d):        # link.js readCredits: node 0 or 1 running bank $1C at $7040 and up
    for at in (0x13002, 0x13080):
        if d[at + 2] == 0x1C and (d[at] | d[at + 1] << 8) >= 0x7040: return True
    return False
check('the credits dump runs the credits code, the play dump not', credits_code(cred) and not credits_code(play))
DUMPJS = {'cred': (base64.b64encode(cred[:0x18000]).decode(), SR.video(cred)), 'play': (base64.b64encode(play[:0x18000]).decode(), SR.video(play))}

START = "\ntry { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}\n"
def page(b, vw, vh, dpr=1, panel=False, dev=False, extra=''):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(SR.mock(cred) + SC.native(panel=panel, dev=dev) + START + extra)
    pg.goto(PAGE); pg.wait_for_timeout(1000)
    return ctx, pg, errs
def single(b, screen, dpr, extra=''):
    """SINGLE SCREEN with its panel open on the credits: the page and the app round it (signcard.App)."""
    pw = GEOM[screen][0]
    ctx, pg, errs = page(b, round(pw / dpr), round(screen[1] / dpr), dpr, True, extra=extra)
    app = App(pg, 'single', screen, dpr, 0, GEOM); app.set_panel(True); app.sync(); pg.wait_for_timeout(SC.WAIT)
    return ctx, pg, errs, app
def css(pg):      # page px -> CSS px: the canvas's place and scale, the window, what could scroll
    return pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [r.left,r.top,r.width,r.height,c.width,c.height,innerWidth,innerHeight,document.scrollingElement.scrollHeight,document.scrollingElement.scrollWidth]})()")
def names(pg): return list(buttons(card(pg)))
def same_ink(a, b):     # what's kept has four places after the point
    return len(a) == len(b) and all(len(s) == len(t) and all(abs(p[0] - q[0]) < 1e-4 and abs(p[1] - q[1]) < 1e-4 for p, q in zip(s, t)) for s, t in zip(a, b))
def setdump(pg, k):
    d, v = DUMPJS[k]; pg.evaluate('([d, v]) => window.__set(d, v)', [d, v]); pg.wait_for_timeout(700)
def shot(pg, name):
    if OUT: pg.screenshot(path='%s/%s.png' % (OUT, name))

def layout(pg, nm):
    c = card(pg); r = css(pg); W, H = c['W'], c['H']; k = r[2] / r[4]
    check('%s: the card is up' % nm, c['view'] == 'card' and c['report'] is not None, c['view'])
    if c['view'] != 'card': return
    fx, fy, fw, fh = c['box']['field']; dt = c['box']['date']
    inR, inB = 4 + (W - 8) // 8 * 8 - 8, 4 + (H - 8) // 8 * 8 - 8      # the frame's inner right and bottom (panel())
    check('%s: the signature field %dx%d screen px (at least 200 x 80)' % (nm, fw * k, fh * k), fw * k >= 200 and fh * k >= 80, (fw, fh, k))
    check('%s: the date and time beside the field, on its row' % nm, dt is not None and dt[0] >= fx + fw + 4 and dt[1] >= fy and dt[1] + dt[3] <= fy + fh, (dt, c['box']['field']))
    check('%s: the date and time inside the card' % nm, dt is not None and dt[0] + dt[2] <= inR, (dt, inR))
    bs = c['box']['buttons']
    check('%s: SIGN under the field, inside the card' % nm, [q[0] for q in bs] == ['SIGN'] and all(q[2] >= fy + fh and q[2] + q[4] <= inB and q[1] >= 12 and q[1] + q[3] <= inR for q in bs), (bs, inR, inB))
    check('%s: the page inside the screen, nothing to scroll' % nm, r[0] >= -0.5 and r[1] >= -0.5 and r[0] + r[2] <= r[6] + 0.5 and r[1] + r[3] <= r[7] + 0.5 and r[8] <= r[7] and r[9] <= r[6], r)

with sync_playwright() as p:
    b = p.chromium.launch()
    # ------------------------------------------------------------ 2. every shape
    print('-- the card on every screen shape')
    shapes = [('640x480', 640, 480, 1, False), ('854x480', 854, 480, 1, False), ('1280x720', 1280, 720, 1, False), ('portrait 480x640', 480, 640, 1, False),
              ('square 600x600', 600, 600, 1, False), ('Duo lower 1240x1080', 1240, 1080, 1, False), ('short 645x500', 645, 500, 1, False)]
    for (W0, H0), dpr in (((1920, 1080), 1), ((2400, 1600), 2.5), ((1600, 1200), 2)):
        pw = GEOM[(W0, H0)][0]; shapes.append(('panel on %dx%d' % (W0, H0), round(pw / dpr), round(H0 / dpr), dpr, True))
    for nm, vw, vh, dpr, panel in shapes:
        for dev in (False, True):
            ctx, pg, errs = page(b, vw, vh, dpr, panel, dev)
            layout(pg, nm + (' with DEV CODES USED' if dev else ''))
            if not dev: shot(pg, 'card %s' % nm)
            check('%s%s: no page errors' % (nm, ' (dev)' if dev else ''), not errs, errs[:2])
            ctx.close()

    # ------------------------------------------------------------ 3. SINGLE SCREEN
    for (W0, H0), dpr in (((1920, 1080), 1), ((2400, 1600), 2.5), ((1600, 1200), 2)):
        pw, cw, ch = GEOM[(W0, H0)]; nm = 'panel %dx%d' % (W0, H0)
        print('-- SINGLE SCREEN on %dx%d (panel %dx%d, box %dx%d px at %sx)' % (W0, H0, pw, H0, cw, ch, dpr))
        ctx, pg, errs, app = single(b, (W0, H0), dpr)
        c = card(pg); check('%s: the card is up to sign' % nm, c['view'] == 'card' and not c['report']['saved'] and app.size == (pw, H0), (c['view'], app.size))
        SC.sign(pg, app); ink = card(pg)['report']['ink']
        check('%s: written on (%d strokes)' % (nm, len(ink)), len(ink) == len(SC.STROKES) and app.log == ['full true', 'full false'], (len(ink), app.log))
        SC.open_pad(pg, app); check('%s: the field over the whole screen' % nm, card(pg)['view'] == 'pad' and app.size == (W0, H0), (card(pg)['view'], app.size))
        app.log = []; press(pg, 'SAVE'); c = card(pg)
        check('%s: SAVE in the panel makes the card small' % nm, c['report']['saved'] and c['compact'] and c['view'] == 'small', (c['compact'], c['view']))
        app.sync(); pg.wait_for_timeout(SC.WAIT)                        # the app shrinks the panel (DualLayout's kRect)
        check('%s: and asks the app for the small box, once' % nm, app.log == ['compact true'] and app.size == (cw, ch), (app.log, app.size))
        c = card(pg); W, H, bx = c['W'], c['H'], c['box']
        check('%s: the small card drawn at %dx%d' % (nm, W, H), c['view'] == 'small' and bx.get('compact'), c['view'])
        if bx.get('compact'):
            ts, ds = bx['ts'], bx['ds']
            check('%s: the time large (%dx), the date %dx' % (nm, ts, ds), ts >= 3 and ts >= ds >= 2, (ts, ds))
            check('%s: time and date across the box' % nm, bx['clock'][0] >= 12 and bx['clock'][0] + bx['clock'][2] <= W - 12 and bx['date'][0] >= 12 and bx['date'][0] + bx['date'][2] <= W - 12, bx)
            sg = bx['sig']
            check('%s: the signature under them, inside the box' % nm, sg is not None and sg[1] >= bx['date'][1] + bx['date'][3] and sg[1] + sg[3] <= H - 4 and sg[0] >= 4 and sg[0] + sg[2] <= W - 4, (sg, W, H))
        check('%s: one tap target, the whole box' % nm, c['taps'] == [[0, 0, W, H]], c['taps'])
        check('%s: the tab kept (%s)' % (nm, c['tab']), c['tab'] == 'status', c['tab'])
        shot(pg, 'small %s' % nm)
        app.log = []; click_page(pg, W / 2, H / 2); c = card(pg); app.sync(); pg.wait_for_timeout(SC.WAIT)
        check('%s: a tap brings the whole card back' % nm, not c['compact'] and app.log == ['compact false'] and app.size == (pw, H0), (c['compact'], app.log, app.size))
        c = card(pg)
        check('%s: the whole card, signed, its drawing kept (%d strokes)' % (nm, c['report']['strokes']), c['view'] == 'card' and c['report']['saved'] and c['report']['ink'] == ink, c['report'])
        check('%s: with SIGN AGAIN and CLOSE' % nm, names(pg) == ['SIGN AGAIN', 'CLOSE'], c['box']['buttons'])
        check('%s: the date still beside the field' % nm, c['box']['date'] is not None and c['box']['date'][0] >= sum(c['box']['field'][0::2]), c['box'])
        check('%s: the tab still kept' % nm, c['tab'] == 'status', c['tab'])
        shot(pg, 'back %s' % nm)
        app.log = []; press(pg, 'CLOSE'); c = card(pg); app.sync()
        check('%s: CLOSE shuts the card, nothing asked of the app' % nm, c['report']['shut'] and c['view'] not in ('card', 'small') and not c['compact'] and not app.log, (c['view'], app.log))
        pg.wait_for_timeout(700); c = card(pg)
        check('%s: still shut on the next polls' % nm, c['credits'] and c['report']['shut'] and c['view'] not in ('card', 'small'), c)
        shot(pg, 'closed %s' % nm)
        setdump(pg, 'play'); c = card(pg)
        check('%s: the credits over: no card, the latch gone' % nm, not c['credits'] and c['report'] is None, c)
        setdump(pg, 'cred'); c = card(pg)
        check('%s: the next credits open a new card' % nm, c['view'] == 'card' and not c['report']['saved'] and not c['report']['shut'], c)
        check('%s: no page errors' % nm, not errs, errs[:2])
        ctx.close()

    print('-- the panel shut while the box is up')
    ctx, pg, errs, app = single(b, (1920, 1080), 1)
    SC.sign(pg, app, save=True)
    check('shut: small', card(pg)['view'] == 'small' and app.compact)
    app.log = []; app.set_panel(False); app.sync(); c = card(pg)
    check('shut: shutting the panel shuts the card', not c['compact'] and c['report']['shut'] and c['view'] not in ('card', 'small'), c)
    check('shut: the page asked for nothing more', app.log == [], app.log)
    pg.evaluate('onPanelShut()'); c = card(pg)
    check('shut: a second shut changes nothing', c['report']['shut'] and c['view'] not in ('card', 'small') and app.sync() == [], c)
    app.set_panel(True); app.sync(); pg.wait_for_timeout(SC.WAIT); c = card(pg)
    check('shut: the panel opened again while the credits run brings the whole card back', c['view'] == 'card' and c['report']['saved'] and not c['report']['shut'] and app.size == (GEOM[(1920, 1080)][0], 1080) and app.log == [], (c['view'], app.size, app.log))
    check('shut: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- the credits ending with the box up')
    ctx, pg, errs, app = single(b, (1920, 1080), 1)
    SC.sign(pg, app, save=True); app.log = []
    setdump(pg, 'play'); c = card(pg); app.sync()
    check('end: the box goes and the panel shuts', not c['compact'] and c['report'] is None and app.log == ['panel false'] and not app.open and not app.compact, (c['compact'], app.log, app.open))
    check('end: no page errors', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------ 4. a second screen
    print('-- a second screen')
    ctx, pg, errs = page(b, 640, 480, 1, False); app = App(pg, 'second', (640, 480), 1)
    SC.sign(pg, app, save=True); c = card(pg)
    check('second screen: SAVE keeps the whole card, signed', c['view'] == 'card' and c['report']['saved'] and not c['compact'] and c['report']['strokes'] == len(SC.STROKES), c)
    check('second screen: the field asked for and given back, no small box, no CLOSE', app.log == ['full true', 'full false'] and names(pg) == ['SIGN AGAIN'], (app.log, names(pg)))
    hall = json.loads(pg.evaluate("localStorage.getItem('sd.hall')") or '[]')
    check('second screen: the run kept (sd.hall) with its signature, as strokes', len(hall) == 1 and hall[0].get('u') == 1 and same_ink(hall[0].get('s') or [], c['report']['ink']) and 'sig' not in hall[0], hall and {k: v for k, v in hall[0].items() if k != 's'})
    shot(pg, 'signed second screen')
    check('second screen: no page errors', not errs, errs[:2])
    ctx.close()

    ctx, pg, errs = page(b, 640, 480, 1, False)
    SC.sign(pg); ink = card(pg)['report']['ink']
    for vw, vh in ((854, 480), (480, 640), (640, 480)):
        pg.set_viewport_size({'width': vw, 'height': vh}); pg.wait_for_timeout(300); c = card(pg); sg, f = c['box']['sig'], c['box']['field']
        check('a drawing kept through a change of shape to %dx%d, whole and in its own proportions' % (vw, vh), c['report']['ink'] == ink and abs(sg[2] / sg[3] - shape(ink)) < 0.02 * shape(ink) and sg[0] >= f[0] and sg[0] + sg[2] <= f[0] + f[2], (sg, f, shape(ink)))
    press(pg, 'SAVE'); c = card(pg)
    check('and it saves after', c['report']['saved'], c['report'])
    check('shape changes: no page errors', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------ 5. Shantae Link (RetroArch mode), Link 0.21
    print('-- Shantae Link (RetroArch mode)')
    def rpage(b, vw, vh):
        ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(RM.mock(cred, extra=START))
        pg.goto(PAGE); pg.wait_for_timeout(1500)
        return ctx, pg, errs
    for nm, vw, vh, dpr, panel in shapes:
        if panel: continue
        ctx, pg, errs = rpage(b, vw, vh)
        layout(pg, 'RA ' + nm)
        if nm == '640x480': shot(pg, 'RA card %s' % nm)
        check('RA %s: no page errors' % nm, not errs, errs[:2])
        ctx.close()
    ctx, pg, errs = rpage(b, 640, 480)
    SC.sign(pg, save=True); c = card(pg)
    check('RA: SAVE keeps the whole card, signed', c['view'] == 'card' and c['report']['saved'] and not c['compact'] and c['report']['strokes'] == len(SC.STROKES), c)
    check('RA: no CLOSE, the date still beside the field', names(pg) == ['SIGN AGAIN'] and c['box']['date'] is not None and c['box']['date'][0] >= sum(c['box']['field'][0::2]), c['box'])
    check('RA signed: no page errors', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------ previews with nothing from the ROM (safe to share)
    if OUT:
        from PIL import Image, ImageDraw
        NOROM = "\nNative.font = function () { return ''; }; Native.rom = function () { return ''; }; Native.video = function () { return ''; };\n"
        def bare(vw, vh): return page(b, vw, vh, extra=NOROM)[:2]
        for nm, vw, vh in (('640x480', 640, 480), ('854x480', 854, 480), ('portrait 480x640', 480, 640)):
            ctx, pg = bare(vw, vh); pg.screenshot(path='%s/preview card %s.png' % (OUT, nm))
            SC.open_pad(pg); pg.screenshot(path='%s/preview field %s.png' % (OUT, nm)); SC.strokes(pg); pg.screenshot(path='%s/preview field signed %s.png' % (OUT, nm))
            press(pg, 'BACK'); pg.screenshot(path='%s/preview card signed %s.png' % (OUT, nm)); ctx.close()
        W0, H0 = 1920, 1080; pw, cw, ch = GEOM[(W0, H0)]
        # the whole screen: a stand-in for the credits' 160 x 144 picture (grey), fitted to the height, and what Link has of it
        def whole(name, link):
            scr = Image.new('RGB', (W0, H0), (16, 16, 24)); dr = ImageDraw.Draw(scr)
            s = min(W0 / 160, H0 / 144); gw, gh = round(160 * s), round(144 * s); gx, gy = (W0 - gw) // 2, (H0 - gh) // 2
            dr.rectangle([gx, gy, gx + gw - 1, gy + gh - 1], fill=(96, 96, 104))
            for k in range(8): dr.rectangle([gx + gw // 4, gy + 80 + k * 110, gx + 3 * gw // 4, gy + 100 + k * 110], fill=(150, 150, 160))   # credit lines
            box = Image.open(link).convert('RGB'); scr.paste(box, (W0 - box.width, (H0 - box.height) // 2))
            scr.resize((W0 // 2, H0 // 2)).save('%s/preview SINGLE SCREEN %s.png' % (OUT, name))
        ctx, pg, errs, app = single(b, (W0, H0), 1, NOROM); tmp = OUT + '/preview.tmp.png'
        pg.screenshot(path=tmp); whole('1 card', tmp)
        SC.open_pad(pg, app); SC.strokes(pg); pg.screenshot(path=tmp); whole('2 field', tmp)
        press(pg, 'SAVE'); app.sync(); pg.wait_for_timeout(SC.WAIT); pg.screenshot(path=tmp); whole('3 small box', tmp)
        os.remove(tmp); ctx.close()
        print('previews (nothing from the ROM) in', OUT)
    b.close()

print('\n%d checks, %d failed' % (checks[0], len(fails)))
print('RESULT', 'PASS' if not fails else 'FAIL')
sys.exit(1 if fails else 0)
