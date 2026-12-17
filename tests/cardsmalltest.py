"""cardsmalltest.py [OUTDIR] - the end card, QUEST COMPLETE, to the Dual Playbook (05 "End report" and "Single screen:
the end card shrinks after it's signed"), 0.65. Headless Chromium, the page on the credits from the desktop driver.
  1. PanelGeom on a desktop JVM: the small box on 16:9, 20:9, 3:2 and 4:3 screens: 4:3, 30% of the height and at most a
     third of the width, beside the arrow; how much of the game's 160 x 144 picture it covers.
  2. Every screen shape (640x480, 16:9 at two sizes, portrait, square, the Duo's lower screen, a short 4:3-ish one, and
     SINGLE SCREEN's panel on three screens): the signature field at least 200 x 80 screen px, the date and time beside
     it on its row, CLEAR and SAVE under it, all inside the card's frame and the screen, nothing to scroll.
  3. SINGLE SCREEN on three screens: sign, SAVE: the page asks for the small box; at the box's size only the time
     (large), the date and the signature, one tap target; a tap: the whole card back, signed, its drawing kept, with
     CLOSE; CLOSE shuts it for the rest of the credits; the credits over, the next ones open a new card; the tab as it
     was. The panel shut while the box is up (MainActivity's onPanelShut) shuts the card, once. The credits ending with
     the box up shut the panel.
  4. A second screen: SAVE leaves the whole card (SIGNED), no box, no CLOSE. A drawing kept through a change of shape.
  5. Shantae Link (RetroArch mode, Link 0.21; tests/ramock.py): the date and time beside the field too, at every shape as
     in 2 (it had them over the rows); SAVE keeps the whole card, no box, no CLOSE.
OUTDIR: screenshots, with the ROM's font (not for chat).
Run: wsl -d Ubuntu -e python3 /home/claude/shantae-dual/tests/cardsmalltest.py [OUTDIR]"""
import base64, json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR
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
src = """package com.jack.shantaedual;
public class BoxOut { public static void main(String[] a) { for (int i = 0; i < a.length; i += 2) { int W = Integer.parseInt(a[i]), H = Integer.parseInt(a[i + 1]);
  System.out.println(W + " " + H + " " + PanelGeom.width(W, H) + " " + PanelGeom.compactW(W, H) + " " + PanelGeom.compactH(W, H) + " " + PanelGeom.arrowW(W, H)); } } }"""
GEOM = {}
with tempfile.TemporaryDirectory() as d:
    os.makedirs(d + '/com/jack/shantaedual'); open(d + '/com/jack/shantaedual/BoxOut.java', 'w').write(src)
    subprocess.run(['javac', '-d', d, ROOT + '/app/src/com/jack/shantaedual/PanelGeom.java', d + '/com/jack/shantaedual/BoxOut.java'], check=True)
    o = subprocess.run(['java', '-cp', d, 'com.jack.shantaedual.BoxOut'] + [str(v) for s in SCREENS for v in s], capture_output=True, text=True).stdout
for l in o.split('\n'):
    if not l.strip(): continue
    W, H, pw, cw, ch, aw = map(int, l.split()); GEOM[(W, H)] = (pw, cw, ch)
    s = min(W / 160, H / 144); gw, gh = 160 * s, 144 * s; gx, gy = (W - gw) / 2, (H - gh) / 2   # the credits' picture, fitted
    bx, by = W - cw, (H - ch) // 2
    ov = max(0, min(W, gx + gw) - max(bx, gx)) * max(0, min(by + ch, gy + gh) - max(by, gy))
    cov, scr = 100 * ov / (gw * gh), 100 * cw * ch / (W * H)
    print('  %dx%d: panel %d wide, small box %dx%d at x %d..%d, y %d..%d: %.1f%% of the screen, %.1f%% of the game\'s picture' % (W, H, pw, cw, ch, bx, W, by, by + ch, scr, cov))
    check('%dx%d: the box is 4:3' % (W, H), abs(cw * 3 - ch * 4) <= 4, (cw, ch))
    check('%dx%d: 30%% of the height at most, a third of the width at most' % (W, H), ch <= round(H * 0.3) and cw <= W / 3 + 1, (cw, ch))
    check('%dx%d: much smaller than the full panel (%d)' % (W, H, pw), cw * 2 < pw, (cw, pw))
    check('%dx%d: covers at most 10%% of the game\'s picture (%.1f%%)' % (W, H, cov), cov <= 10, cov)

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

EXTRA = """
window.__calls = [];
Native.panelOn = function () { return %s; };
Native.panelCompact = function (on) { window.__calls.push('panelCompact(' + on + ')'); };
Native.panel = function (o) { window.__calls.push('panel(' + o + ')'); };
Native.devUsed = function () { return %s; };
try { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}
"""
def page(b, vw, vh, dpr=1, panel=False, dev=False):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(SR.mock(cred) + EXTRA % ('true' if panel else 'false', 'true' if dev else 'false'))
    pg.goto(PAGE); pg.wait_for_timeout(1000)
    return ctx, pg, errs
def card(pg): return pg.evaluate('_linkCard()')
def css(pg):      # page px -> CSS px: the canvas's place and scale
    r = pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [r.left,r.top,r.width,r.height,c.width,c.height,innerWidth,innerHeight,document.scrollingElement.scrollHeight,document.scrollingElement.scrollWidth]})()")
    return r
def to_css(pg, x, y):
    r = css(pg); return r[0] + x * r[2] / r[4], r[1] + y * r[3] / r[5]
def click(pg, x, y):
    cx, cy = to_css(pg, x, y); pg.mouse.click(cx, cy); pg.wait_for_timeout(150)
def button(c, label):
    for q in (c['box'] or {}).get('buttons') or []:
        if q[0] == label: return q
    return None
def press(pg, c, label):
    q = button(c, label)
    if q: click(pg, q[1] + q[3] / 2, q[2] + q[4] / 2)
    return q
def sign(pg):
    f = card(pg)['box']['field']; x, y, w, h = f
    pts = [(x + w * 0.15, y + h * 0.65), (x + w * 0.3, y + h * 0.3), (x + w * 0.45, y + h * 0.7), (x + w * 0.6, y + h * 0.35), (x + w * 0.8, y + h * 0.6)]
    cx, cy = to_css(pg, *pts[0]); pg.mouse.move(cx, cy); pg.mouse.down()
    for p in pts[1:]:
        cx, cy = to_css(pg, *p); pg.mouse.move(cx, cy, steps=6)
    pg.mouse.up(); pg.wait_for_timeout(150)
    return card(pg)['report']['ink']
def setdump(pg, k):
    d, v = DUMPJS[k]; pg.evaluate('([d, v]) => window.__set(d, v)', [d, v]); pg.wait_for_timeout(700)
def calls(pg): return pg.evaluate('window.__calls')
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
    check('%s: CLEAR and SAVE under the field, inside the card' % nm, [q[0] for q in bs] == ['CLEAR', 'SAVE'] and all(q[2] >= fy + fh and q[2] + q[4] <= inB and q[1] >= 12 and q[1] + q[3] <= inR for q in bs), (bs, inR, inB))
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
        pw, cw, ch = GEOM[(W0, H0)]; full = (round(pw / dpr), round(H0 / dpr)); small = (round(cw / dpr), round(ch / dpr)); nm = 'panel %dx%d' % (W0, H0)
        print('-- SINGLE SCREEN on %dx%d (panel %dx%d, box %dx%d CSS px at %sx)' % (W0, H0, full[0], full[1], small[0], small[1], dpr))
        ctx, pg, errs = page(b, full[0], full[1], dpr, True)
        c = card(pg); check('%s: the card is up to sign' % nm, c['view'] == 'card' and not c['report']['saved'], c['view'])
        ink = sign(pg); check('%s: signed (%d pen pixels)' % (nm, ink), ink > 40, ink)
        q = press(pg, card(pg), 'SAVE'); c = card(pg)
        check('%s: SAVE in the panel makes the card small' % nm, q and c['report']['saved'] and c['compact'] and c['view'] == 'small', (q, c['compact'], c['view']))
        check('%s: and asks the app for the small box' % nm, calls(pg) == ['panelCompact(true)'], calls(pg))
        pg.set_viewport_size({'width': small[0], 'height': small[1]}); pg.wait_for_timeout(300)   # the app shrinks the panel (DualLayout's kRect)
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
        click(pg, W / 2, H / 2); c = card(pg)
        check('%s: a tap brings the whole card back' % nm, not c['compact'] and calls(pg) == ['panelCompact(true)', 'panelCompact(false)'], (c['compact'], calls(pg)))
        pg.set_viewport_size({'width': full[0], 'height': full[1]}); pg.wait_for_timeout(300)
        c = card(pg)
        check('%s: the whole card, signed, its drawing kept (%d of %d pen pixels)' % (nm, c['report']['ink'], ink), c['view'] == 'card' and c['report']['saved'] and c['report']['ink'] == ink, c['report'])
        check('%s: with CLOSE' % nm, [q[0] for q in c['box']['buttons']] == ['CLOSE'], c['box']['buttons'])
        check('%s: the date still beside the field' % nm, c['box']['date'] is not None and c['box']['date'][0] >= sum(c['box']['field'][0::2]), c['box'])
        check('%s: the tab still kept' % nm, c['tab'] == 'status', c['tab'])
        shot(pg, 'back %s' % nm)
        press(pg, c, 'CLOSE'); c = card(pg)
        check('%s: CLOSE shuts the card' % nm, c['report']['shut'] and c['view'] != 'card' and c['view'] != 'small' and not c['compact'], c)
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
    pw, cw, ch = GEOM[(1920, 1080)]
    ctx, pg, errs = page(b, pw, 1080, 1, True)
    sign(pg); press(pg, card(pg), 'SAVE'); pg.set_viewport_size({'width': cw, 'height': ch}); pg.wait_for_timeout(300)
    check('shut: small', card(pg)['view'] == 'small')
    pg.evaluate('onPanelShut()'); c = card(pg)
    check('shut: shutting the panel shuts the card', not c['compact'] and c['report']['shut'] and c['view'] not in ('card', 'small'), c)
    check('shut: the page asked for the small box once and nothing else', calls(pg) == ['panelCompact(true)'], calls(pg))
    pg.set_viewport_size({'width': pw, 'height': 1080}); pg.wait_for_timeout(300)     # the app opens the full panel next time
    pg.evaluate('onPanelShut()'); c = card(pg)
    check('shut: a second shut changes nothing; the panel opened again shows no card', c['report']['shut'] and c['view'] not in ('card', 'small') and calls(pg) == ['panelCompact(true)'], (c, calls(pg)))
    check('shut: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- the credits ending with the box up')
    ctx, pg, errs = page(b, pw, 1080, 1, True)
    sign(pg); press(pg, card(pg), 'SAVE'); pg.set_viewport_size({'width': cw, 'height': ch}); pg.wait_for_timeout(300)
    setdump(pg, 'play'); c = card(pg)
    check('end: the box goes and the panel shuts', not c['compact'] and calls(pg) == ['panelCompact(true)', 'panelCompact(false)', 'panel(false)'], (c['compact'], calls(pg)))
    check('end: no page errors', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------ 4. a second screen
    print('-- a second screen')
    ctx, pg, errs = page(b, 640, 480, 1, False)
    ink = sign(pg); press(pg, card(pg), 'SAVE'); c = card(pg)
    check('second screen: SAVE keeps the whole card, signed', c['view'] == 'card' and c['report']['saved'] and not c['compact'] and c['report']['ink'] == ink, c)
    check('second screen: no small-box call, no CLOSE', not calls(pg) and not c['box']['buttons'], (calls(pg), c['box']['buttons']))
    hall = json.loads(pg.evaluate("localStorage.getItem('sd.hall')") or '[]')
    check('second screen: the run kept (sd.hall) with its signature', len(hall) == 1 and hall[0].get('sig', '').startswith('data:image/png'), len(hall))
    shot(pg, 'signed second screen')
    check('second screen: no page errors', not errs, errs[:2])
    ctx.close()

    ctx, pg, errs = page(b, 640, 480, 1, False)
    ink = sign(pg)
    for vw, vh in ((854, 480), (480, 640), (640, 480)):
        pg.set_viewport_size({'width': vw, 'height': vh}); pg.wait_for_timeout(300); c = card(pg)
        check('a drawing kept through a change of shape to %dx%d (%d pen pixels, %d before)' % (vw, vh, c['report']['ink'], ink), c['report']['ink'] >= ink * 0.5, c['report'])
    press(pg, card(pg), 'SAVE'); c = card(pg)
    check('and it saves after', c['report']['saved'], c['report'])
    check('shape changes: no page errors', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------ 5. Shantae Link (RetroArch mode), Link 0.21
    print('-- Shantae Link (RetroArch mode)')
    import ramock as RM
    RA_EXTRA = """
window.__calls = [];
try { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}
"""
    def rpage(b, vw, vh):
        ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(RM.mock(cred, extra=RA_EXTRA))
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
    ink = sign(pg); press(pg, card(pg), 'SAVE'); c = card(pg)
    check('RA: SAVE keeps the whole card, signed', c['view'] == 'card' and c['report']['saved'] and not c['compact'] and c['report']['ink'] == ink, c)
    check('RA: no CLOSE, the date still beside the field', not c['box']['buttons'] and c['box']['date'] is not None and c['box']['date'][0] >= sum(c['box']['field'][0::2]), c['box'])
    check('RA signed: no page errors', not errs, errs[:2])
    ctx.close()

    # ------------------------------------------------------------ previews with nothing from the ROM (safe to share)
    if OUT:
        from PIL import Image, ImageDraw
        NOROM = "\nNative.font = function () { return ''; }; Native.rom = function () { return ''; }; Native.video = function () { return ''; };"
        def bare(vw, vh, dpr, panel):
            ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page()
            pg.add_init_script(SR.mock(cred) + EXTRA % ('true' if panel else 'false', 'false') + NOROM)
            pg.goto(PAGE); pg.wait_for_timeout(1000); return ctx, pg
        for nm, vw, vh in (('640x480', 640, 480), ('854x480', 854, 480), ('portrait 480x640', 480, 640)):
            ctx, pg = bare(vw, vh, 1, False); sign(pg); pg.screenshot(path='%s/preview card %s.png' % (OUT, nm)); ctx.close()
        W0, H0 = 1920, 1080; pw, cw, ch = GEOM[(W0, H0)]
        ctx, pg = bare(pw, H0, 1, True); sign(pg); full = pg.screenshot(path='%s/preview panel.png' % OUT)
        press(pg, card(pg), 'SAVE'); pg.set_viewport_size({'width': cw, 'height': ch}); pg.wait_for_timeout(300)
        pg.screenshot(path='%s/preview small box.png' % OUT); ctx.close()
        # the whole screen: a stand-in for the credits' 160 x 144 picture (grey), fitted to the height, and the box by the arrow
        scr = Image.new('RGB', (W0, H0), (16, 16, 24)); dr = ImageDraw.Draw(scr)
        s = min(W0 / 160, H0 / 144); gw, gh = round(160 * s), round(144 * s); gx, gy = (W0 - gw) // 2, (H0 - gh) // 2
        dr.rectangle([gx, gy, gx + gw - 1, gy + gh - 1], fill=(96, 96, 104))
        for k in range(8): dr.rectangle([gx + gw // 4, gy + 80 + k * 110, gx + 3 * gw // 4, gy + 100 + k * 110], fill=(150, 150, 160))   # credit lines
        box = Image.open('%s/preview small box.png' % OUT).convert('RGB'); scr.paste(box, (W0 - cw, (H0 - ch) // 2))
        scr.resize((W0 // 2, H0 // 2)).save('%s/preview whole screen %dx%d.png' % (OUT, W0, H0))
        print('previews (nothing from the ROM) in', OUT)
    b.close()

print('\n%d checks, %d failed' % (checks[0], len(fails)))
print('RESULT', 'PASS' if not fails else 'FAIL')
sys.exit(1 if fails else 0)
