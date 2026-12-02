"""5-second GIFs of LINK BUTTONS (0.48) in SINGLE SCREEN, put together as showreel_gifs.py does: the game on the desktop
driver, the Link page in headless Chromium at the slide-in panel's size (1440x1080 on a 1080p screen, shown at half
size), the slide and the arrow from PanelGeom / PanelArrow's numbers. Each tap is checked against the page's state.
usage: showreel_buttons.py OUTDIR [sizes tabs dances cycle]     Contains game graphics: for the Renders folder only, never for chat.
  cycle:  about 14 s: NORMAL, LARGE and LARGER in turn with the same taps at each (SHANTAE, PROGRESS, the dance list
          opened and shut, MAP), walking back and forth in Sky's area. The bar at the top left names the size.
  sizes:  the panel open over the running game at NORMAL, LARGE and LARGER in turn.
  tabs:   LARGE: the arrow, PROGRESS, SHANTAE and MAP, the gear to OPTIONS and back, the arrow again.
  dances: LARGER: the note cell opens the dance list, a drag shows MORE ABOVE, SPIDER is tapped: the panel slides
          away and she dances it."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from showreel import ROOT, mock, video, touch_marks
import showreel_gifs as SG
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

W = SG.W; SW, SH, PW, AW, AH = SG.SW, SG.SH, SG.PW, SG.AW, SG.AH
F = 150                                                      # 5 s at 30 frames a second
NAMES = {100: 'NORMAL', 150: 'LARGE', 200: 'LARGER'}
HOOK = r"""
(function () {                                               // the page's text as drawn (as tests/playthrough.py)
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
try: FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
except Exception: FONT = ImageFont.load_default()
checks = []
def check(ok, what): checks.append((ok, what)); print(('  ok   ' if ok else '  FAIL ') + what, flush=True)

class Panel:
    """The Link page in the SINGLE SCREEN panel: 1440x1080 CSS px, 4 per page pixel (360x270), shot at half size."""
    def __init__(self, ctx, dump, big, tab='world'):
        self.pg = ctx.new_page(); self.pg.set_viewport_size({'width': 1440, 'height': 1080})
        self.errs = []; self.pg.on('pageerror', lambda e: self.errs.append(str(e)))
        self.pg.add_init_script(HOOK)
        self.pg.add_init_script(mock(open(dump, 'rb').read()) + "\nwindow.__big=%d;Native.version=function(){return '0.48';};"
            "Native.panelOn=function(){return true;};Native.panel=function(o){window.__panel=o;};"
            "Native.buttons=function(){return window.__big;};Native.input=function(s){window.__input=s;};" % big)
        self.pg.add_init_script("try{localStorage.setItem('sd.tab',%s);localStorage.setItem('sd.worldView',%s);}catch(e){}" % (json.dumps(json.dumps(tab)), json.dumps(json.dumps('map'))))
        self.pg.goto('file://' + ROOT + '/app/assets/link/index.html'); self.pg.wait_for_timeout(1400)
        self.big = big
    def size(self, big): self.big = big; self.pg.evaluate('window.__big=%d; onLayout()' % big); self.pg.wait_for_timeout(120)
    def feed(self, dump, wait=70):
        d = open(dump, 'rb').read()
        self.pg.evaluate('([d, v]) => __set(d, v)', [__import__('base64').b64encode(d[:0x18000]).decode(), video(d)])
        self.pg.wait_for_timeout(wait)
    def shot(self):
        p = W + '/bpage.png'; self.pg.screenshot(path=p); return Image.open(p).convert('RGB').reduce(2)
    def page(self): return self.pg.evaluate("[document.getElementById('c').width, document.getElementById('c').height]")
    def texts(self): return self.pg.evaluate('window.__frame')
    def find(self, s, ymin=-1e9):
        for t in self.texts():
            if t[0] == s and t[2] >= ymin: return t
        return None
    def bar(self):
        """The tab bar: (height, cell width, centre y) in page pixels, as drawTabs works them out."""
        k = self.big / 100.0; h = round(16 * k); return h, round(28 * k), self.page()[1] - h / 2.0
    def press(self, lx, ly): self.pg.mouse.click(lx * 4 + 2, ly * 4 + 2); self.pg.wait_for_timeout(120)
    def ls(self, k): return self.pg.evaluate("localStorage.getItem('%s')" % k)
def centre(t): return t[1] + len(t[0]) * 4 * t[3], t[2] + 4 * t[3]
def on_screen(lx, ly): return (SW - PW + round(lx * 2), round(ly * 2))      # a page pixel in the half-size single screen

def caption(im, lines):
    d = ImageDraw.Draw(im, 'RGBA')
    w = max(d.textlength(l, font=FONT) for l in lines) + 18; h = 24 * len(lines) + 8
    d.rounded_rectangle((8, 8, 8 + w, 8 + h), 6, fill=(12, 4, 24, 210), outline=(248, 192, 72, 255), width=2)
    for i, l in enumerate(lines): d.text((17, 11 + 24 * i), l, font=FONT, fill=(248, 192, 72) if i == 0 else (248, 240, 224))
    return im

def slide(f, f_open, f_shut=None):
    if f_shut is not None and f >= f_shut: return 1 - SG.ease(min(1.0, (f - f_shut) / 8))
    return SG.ease(min(1.0, (f - f_open) / 8)) if f >= f_open else 0.0

def running():
    """Shantae running right through the forest (warp 15), hearts kept full: F frames and dumps, shared by two clips."""
    keys = SG.per_step(SG.plan_run('15', F * 2 + 24), F * 2)
    return SG.shots('brun', 'warp 15\nrun 450\n', keys, dumps=True)

def clip_sizes(out, b, g):
    print('sizes', flush=True)
    ctx = b.new_context(); p = Panel(ctx, g + '/0000.bin', 100)
    F_OPEN, switch = 6, {52: 150, 101: 200}
    taps = [(SW - AW // 2, SH // 2, F_OPEN)]
    d = W + '/bsizes'; SG.clean(d); os.makedirs(d)
    for f in range(F):
        k = '%s/%04d' % (g, f)
        if f in switch:
            p.size(switch[f]); h, cell, cy = p.bar()
            check(p.find('PROGRESS', p.page()[1] - h) is not None or p.find('PROG', p.page()[1] - h) is not None, 'sizes: %s tab bar drawn %d px tall' % (NAMES[p.big], h))
        pim = None
        if f >= F_OPEN - 2: p.feed(k + '.bin'); pim = p.shot()
        im = SG.single_screen(k + '.ppm', slide(f, F_OPEN), pim)
        im = SG.marks_on(caption(im, ['LINK BUTTONS', NAMES[p.big]]), taps, f)
        im.save('%s/%04d.png' % (d, f))
    check(not p.errs, 'sizes: no page errors %s' % p.errs[:1]); ctx.close()
    SG.gif(d + '/%04d.png', out + '/01 LINK BUTTONS sizes in single screen.gif'); SG.clean(d)

def clip_tabs(out, b, g):
    print('tabs', flush=True)
    ctx = b.new_context(); p = Panel(ctx, g + '/0000.bin', 150)
    F_OPEN, F_SHUT = 6, 134
    plan = {30: 'PROGRESS', 54: 'SHANTAE', 78: 'MAP', 100: 'gear', 120: 'gear'}
    want = {'PROGRESS': '"list"', 'SHANTAE': '"status"', 'MAP': '"world"'}
    taps = [(SW - AW // 2, SH // 2, F_OPEN), (SW - PW - AW // 2, SH // 2, F_SHUT)]
    d = W + '/btabs'; SG.clean(d); os.makedirs(d)
    for f in range(F):
        k = '%s/%04d' % (g, f)
        pim = None
        if F_OPEN - 2 <= f < F_SHUT + 10:
            p.feed(k + '.bin')
            if f in plan:
                h, cell, cy = p.bar(); pw_ = p.page()[0]
                if plan[f] == 'gear': lx, ly = pw_ - 1.5 * cell, cy
                else:
                    t = p.find(plan[f], p.page()[1] - h) or p.find({'SHANTAE': 'HERO', 'PROGRESS': 'PROG'}.get(plan[f], plan[f]), p.page()[1] - h)
                    lx, ly = (centre(t)[0], cy) if t else (0, cy)
                before = p.ls('sd.tab'); p.press(lx, ly); after = p.ls('sd.tab')
                if plan[f] == 'gear': check(after == '"options"' if before != '"options"' else after != '"options"', 'tabs: gear at frame %d: %s -> %s' % (f, before, after))
                else: check(after == want[plan[f]], 'tabs: %s -> %s' % (plan[f], after))
                taps.append(on_screen(lx, ly) + (f,))
            pim = p.shot()
        im = SG.single_screen(k + '.ppm', slide(f, F_OPEN, F_SHUT), pim)
        im = SG.marks_on(caption(im, ['LINK BUTTONS', 'LARGE']), taps, f)
        im.save('%s/%04d.png' % (d, f))
    check(not p.errs, 'tabs: no page errors %s' % p.errs[:1]); ctx.close()
    SG.gif(d + '/%04d.png', out + '/02 LARGE tabs in single screen.gif'); SG.clean(d)

def clip_dances(out, b):
    print('dances', flush=True)
    st = W + '/ba14.st'
    SG.drive('load /home/claude/work/st/d4.st\noc 1\nwarp 14\nrun 400\nsave %s\n' % st)
    F_OPEN, F_NOTE, F_D0, F_D1, F_TAP = 4, 14, 20, 30, 38   # she's the spider 83 frames after the tap: about 1 s of it
    at = {F_TAP: 'E'}                                        # what N.input plays for SPIDER (D, A): Select, then the beat
    for i, key in enumerate('DA'): at[F_TAP + 10 + 32 * i] = at[F_TAP + 11 + 32 * i] = key
    keys = [at.get(f, 'R' if f >= F_TAP + 88 else 'N') for f in range(F)]   # then she crawls off as the spider
    g = SG.shots('bdance', 'load %s\n' % st, keys, dumps=True)
    ctx = b.new_context(); p = Panel(ctx, g + '/0000.bin', 200)
    taps = [(SW - AW // 2, SH // 2, F_OPEN)]; held = None; start = None
    d = W + '/bdances'; SG.clean(d); os.makedirs(d)
    for f in range(F):
        k = '%s/%04d' % (g, f)
        pim = None; marks = []
        if F_OPEN - 2 <= f < F_TAP + 10:
            p.feed(k + '.bin')
            if f == F_NOTE:
                h, cell, cy = p.bar(); lx, ly = p.page()[0] - 2.5 * cell, cy
                p.press(lx, ly); taps.append(on_screen(lx, ly) + (f,))
                check(p.find('DANCES') is not None and p.find('MORE BELOW') is not None, 'dances: the note cell opened the list, MORE BELOW shown')
            if F_D0 <= f <= F_D1:                            # a finger drags the list up, 4 page pixels a frame
                if f == F_D0:
                    t = p.find('WARP 3'); start = centre(t) if t else (180, 180)
                    p.pg.mouse.move(start[0] * 4, start[1] * 4); p.pg.mouse.down()
                y = start[1] - 4 * (f - F_D0)
                p.pg.mouse.move(start[0] * 4, y * 4, steps=2); p.pg.wait_for_timeout(30)
                held = on_screen(start[0], y)
                if f == F_D1:
                    p.pg.mouse.up(); p.pg.wait_for_timeout(60); held = None
                    check(p.find('MORE ABOVE') is not None, 'dances: after the drag, MORE ABOVE')
            if f == F_TAP:
                t = p.find('SPIDER')
                if t: lx, ly = centre(t); p.press(lx, ly); taps.append(on_screen(lx, ly) + (f,))
                check(p.pg.evaluate('window.__input') == '4:2,0:18,32:3,0:61,256:3' and p.pg.evaluate('window.__panel') is False,
                      'dances: SPIDER sent %s, panel told %s' % (p.pg.evaluate('window.__input'), p.pg.evaluate('window.__panel')))
            pim = p.shot()
        im = SG.single_screen(k + '.ppm', slide(f, F_OPEN, F_TAP), pim)
        if held: im = touch_marks(im, [(held[0], held[1], 0, True)])
        im = SG.marks_on(caption(im, ['LINK BUTTONS', 'LARGER']), taps, f)
        im.save('%s/%04d.png' % (d, f))
    check(not p.errs, 'dances: no page errors %s' % p.errs[:1]); ctx.close()
    # she has to be the spider (cel bank 77 at node 0 +$2E, as tests/dancetest.py) for the clip's last second
    o = SG.drive(SG.BASE % SG.SIDE_W + 'load %s\n' % st + ''.join('poke CA80 12\nrun 2 %s\n' % (k or 'N') for k in keys[:F_TAP + 90]) + 'poke FF70 3\npeek D02E 1\n')
    check('D02E: 77' in o, 'dances: the spider by frame %d (%.1f s): %s' % (F_TAP + 90, (F_TAP + 90) / 30.0, o.strip().split('\n')[-1]))
    SG.gif(d + '/%04d.png', out + '/03 LARGER dance list in single screen.gif'); SG.clean(g); SG.clean(d)

def clip_cycle(out, b, seg=140):
    """All three sizes in turn (about 14 s), the same taps at each: SHANTAE, PROGRESS, the dance list open and shut, MAP.
    She walks back and forth in Sky's area meanwhile (warp 14 from d4.st: in play, so the list is the tap-to-dance one;
    a town isn't in play and shows the SELECT, THEN ON THE BEAT list)."""
    print('cycle', flush=True)
    F_OPEN, start = 4, 10; n = start + 3 * seg
    walk = [('R' if (f // 60) % 2 == 0 else 'L') for f in range(n)]
    g = SG.shots('bcycle', 'warp 14\nrun 400\n', walk, dumps=True)
    ctx = b.new_context(); p = Panel(ctx, g + '/0000.bin', 100)
    plan = {}
    for i, big in enumerate((100, 150, 200)):
        s0 = start + i * seg
        plan[s0] = ('size', big); plan[s0 + 15] = ('tab', 'SHANTAE'); plan[s0 + 40] = ('tab', 'PROGRESS')
        plan[s0 + 65] = ('note', True); plan[s0 + 100] = ('note', False); plan[s0 + 118] = ('tab', 'MAP')
    want = {'SHANTAE': '"status"', 'PROGRESS': '"list"', 'MAP': '"world"'}
    short = {'SHANTAE': 'HERO', 'PROGRESS': 'PROG', 'MAP': 'MAP'}
    taps = [(SW - AW // 2, SH // 2, F_OPEN)]
    def note_at():                                         # the note: a tab-bar cell at LARGE and up, else by the gear
        if p.big > 100: h, cell, cy = p.bar(); return p.page()[0] - 2.5 * cell, cy
        return 4 + (p.page()[0] - 8) // 8 * 8 - 40 + 8, 8
    def list_open(): return any(t[0].startswith('TAP TO AUTOMATICALLY') or t[0].startswith('SELECT, THEN') for t in p.texts())
    check(p.pg.evaluate("Native.mem('C39D:1')") == '02', 'cycle: in play ($C39D 02), so the list is the tap-to-dance one')
    d = W + '/bcycle_f'; SG.clean(d); os.makedirs(d)
    for f in range(n):
        k = '%s/%04d' % (g, f)
        pim = None
        if f >= F_OPEN - 2:
            p.feed(k + '.bin')
            if f in plan:
                what, arg = plan[f]
                if what == 'size': p.size(arg)
                else:
                    if what == 'tab':
                        h, cell, cy = p.bar(); H_ = p.page()[1]
                        t = p.find(arg, H_ - h) or p.find(short[arg], H_ - h); lx, ly = (centre(t)[0] if t else 0), cy
                        p.press(lx, ly); check(p.ls('sd.tab') == want[arg], 'cycle %s: %s -> %s' % (NAMES[p.big], arg, p.ls('sd.tab')))
                    else:
                        lx, ly = note_at(); p.press(lx, ly)
                        check(list_open() == arg, 'cycle %s: dance list %s' % (NAMES[p.big], 'opened' if arg else 'closed'))
                    taps.append(on_screen(lx, ly) + (f,))
            pim = p.shot()
        im = SG.single_screen(k + '.ppm', slide(f, F_OPEN), pim)
        im = SG.marks_on(caption(im, ['LINK BUTTONS', NAMES[p.big]]), taps, f)
        im.save('%s/%04d.png' % (d, f))
    check(not p.errs, 'cycle: no page errors %s' % p.errs[:1]); ctx.close()
    SG.gif(d + '/%04d.png', out + '/04 LINK BUTTONS all three sizes.gif'); SG.clean(g); SG.clean(d)

if __name__ == '__main__':
    out = sys.argv[1]; only = sys.argv[2:]; os.makedirs(out, exist_ok=True)
    def want(n): return not only or n in only
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        if want('sizes') or want('tabs'):
            g = running()
            if want('sizes'): clip_sizes(out, b, g)
            if want('tabs'): clip_tabs(out, b, g)
            SG.clean(g)
        if want('dances'): clip_dances(out, b)
        if want('cycle'): clip_cycle(out, b)
        b.close()
    bad = [w for ok, w in checks if not ok]
    print('RESULT', 'PASS' if not bad else 'FAIL ' + '; '.join(bad))
