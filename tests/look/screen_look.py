#!/usr/bin/env python3
"""SCREEN LOOK (0.70; the Dual Playbook's 05 "Screen look"; Wario Land 2 Dual 0.24's test, River King Dual's before it): the LCD grid and the CRT
over the game, the Link screen and the menus.

    python3 -u tests/look/screen_look.py top              the game's side: the app's own ScreenLook.java on the PC's GLES 2 (gles/, Mesa), with the game's pictures
    python3 -u tests/look/screen_look.py view [PART ...]  the app's own GameView, LookView and applyLook over stand-ins for Android's classes (view/): shapes, overlays, running, system, threads
    python3 -u tests/look/screen_look.py link [NAME ...]  the Link page in headless Chromium, at SHAPES' names (all of them without one)
    python3 -u tests/look/screen_look.py sign             the end card: the signing field under the glass, the small signed card, and pages with no look to draw
    python3 -u tests/look/screen_look.py menu             the launcher and the pause menu
    python3 -u tests/look/screen_look.py even             the light patch by patch and the lines one by one, at every size the app draws at (look_even.py)
    python3 -u tests/look/screen_look.py same OLDASSETS [link|menu]   Off: the pages to the bit as OLDASSETS (0.69's app/assets) draws them
    python3 -u tests/look/screen_look.py pics OUTDIR      pictures to look at. They hold game art: ..\\Renders or WSL only

Each takes about a minute or less, and they can run side by side (two with a browser at a time). What's held:
  both shaders are the same text; the light with a look on is 0.8 to 1.15 of the light without (as light, not colour values), and
  each flat patch's within 6% of it, but for the palest; the lines all alike, at any scale;
  a line for each of the game's rows, and for each of the page's; no pattern at 1.5 screen pixels to one; the curved CRT's corners dark, the flat one's not;
  the picture where GameView would put it, black round it; one picture a draw, in order; the same after a new GL context;
  the picture handed back when it goes off; taps and the pen land where a thing is seen, by the test's own sums; a lost context, or no
  WebGL, leaves the plain page; the menus' badges and a signed card's ink lie on flat glass; on the game's screen the borders, cards, messages and FPS are as
  without a look, one switched in a paused game shows its picture, and a GPU that refuses gives the plain one. What's left for a device: its GPU, the speed,
  and Android's own laying of the surface under the window."""
import base64, io, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image

H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
WORK = '/home/claude/work'; ST = WORK + '/st/'
SRC = os.path.join(ROOT, 'app/src/com/jack/shantaedual')
bad, n = [], 0
GL = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--allow-file-access-from-files']


def ck(ok, what, more=''):
    global n
    n += 1
    if not ok: bad.append(what); print('FAIL', what, more, flush=True)
    return bool(ok)


def lin(a): return (np.asarray(a).astype(float) / 255) ** 2.2
def shown(new, old): return lin(new).mean() / lin(old).mean()
def drive(lines):
    r = subprocess.run([ROOT + '/out/host/drive', WORK + '/shantae.gbc', '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True); assert r.returncode == 0, r.stderr[-400:]
    return r.stdout


# ------------------------------------------------------------------ the game's side
def libgl(d):
    jh = os.path.dirname(os.path.dirname(os.path.realpath(shutil.which('javac'))))
    subprocess.run(['gcc', '-O1', '-shared', '-fPIC', '-I', jh + '/include', '-I', jh + '/include/linux', '-o', d + '/libgl.so', H + '/gles/gl.c', '-lEGL', '-lGLESv2'], check=True)


class Look:
    """LookRun, over a pipe."""
    def __init__(self, d):
        self.d = d; libgl(d)
        subprocess.run(['javac', '-J-Xmx256m', '-nowarn', '-d', d, H + '/gles/android/opengl/GLES20.java', SRC + '/ScreenLook.java', SRC + '/FrameQueue.java', H + '/LookRun.java'], check=True)
        self.p = subprocess.Popen(['java', '-Xmx256m', '--enable-native-access=ALL-UNNAMED', '-cp', d, 'com.jack.shantaedual.LookRun', d + '/libgl.so'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def __call__(self, line):
        self.p.stdin.write(line + '\n'); r = self.p.stdout.readline().strip()
        assert r, 'LookRun stopped at: ' + line
        return r

    def put(self, a):
        f = self.d + '/in.565'; to565(a).tofile(f); self('put %s %d %d' % (f, a.shape[1], a.shape[0]))

    def draw(self, what=''):
        r = self('draw'); ck('failed null error 0' in r, what + ': GL', r); return r.startswith('more true')

    def shot(self, size):
        self('shot %s/out.rgb' % self.d); return np.fromfile(self.d + '/out.rgb', np.uint8).reshape(size[1], size[0], 3)

    def picture(self, a, size, kind, stretch=0, integer=0):
        for l in ('size %d %d' % size, 'kind ' + kind, 'stretch %d' % stretch, 'integer %d' % integer, 'clear'): assert self(l) == 'ok', l
        self.put(a); self.draw('%s %dx%d' % ((kind,) + size)); return self.shot(size)


def to565(a):
    a = a.astype(np.uint16); return ((a[..., 0] >> 3) << 11 | (a[..., 1] >> 2) << 5 | a[..., 2] >> 3).astype('<u2')
def of565(a):
    """what a phone shows of an RGB565 picture"""
    v = to565(a).astype(float); r = np.stack([(v // 2048) * 255 / 31, (v // 32 % 64) * 255 / 63, (v % 32) * 255 / 31], -1); return np.round(r).astype(np.uint8)


def box(W, H_, w, h, stretch=0, integer=0):
    """where the picture belongs, by the test's own sums"""
    if stretch: return 0, 0, W, H_
    s = min(W / w, H_ / h)
    if integer and s >= 1: s = int(s)
    r = lambda v: int(np.floor(v + .5)); x, y = (W - w * s) / 2, (H_ - h * s) / 2
    return r(x), r(y), r(x + w * s) - r(x), r(y + h * s) - r(y)


def plain(a, size, stretch=0, integer=0):
    x, y, w, h = box(size[0], size[1], a.shape[1], a.shape[0], stretch, integer); o = np.zeros((size[1], size[0], 3), np.uint8)
    ys, xs = ((np.arange(h) + .5) * a.shape[0] / h).astype(int), ((np.arange(w) + .5) * a.shape[1] / w).astype(int); o[y:y + h, x:x + w] = of565(a)[ys][:, xs]; return o


def pictures(d):
    """play as wide as 16:9 (256 x 144): the opening stage, and out at night; the Game Boy's own width; the title; and a chart that isn't the game's"""
    s = []
    for name, first in (('field', ['view 256', 'load ' + ST + 'd4.st', 'oc 1', 'warp 05', 'run 450', 'run 60 R']), ('night', ['view 256', 'load ' + ST + 'night_walk.st', 'run 30']),
                        ('small', ['view 160', 'load ' + ST + 'd4.st', 'oc 1', 'warp 05', 'run 450', 'run 60 R']), ('menu', ['view 160', 'load ' + ST + 'title.st', 'run 30'])):
        s += first + ['shot %s/%s.ppm' % (d, name)]
    drive(s); r = {k: np.array(Image.open('%s/%s.ppm' % (d, k)).convert('RGB')) for k in ('field', 'night', 'small', 'menu')}
    ck(r['field'].shape == r['night'].shape == (144, 256, 3) and r['small'].shape == r['menu'].shape == (144, 160, 3) and all(v.std() > 10 for v in r.values()), 'the pictures', [(v.shape, round(v.std(), 1)) for v in r.values()])
    c = np.zeros((144, 256, 3), np.uint8); c[:, :] = (120, 120, 120); c[:24, :40] = (248, 0, 0); c[-24:, -40:] = (0, 0, 248); c[:24, -40:] = (0, 252, 0); c[60:90, 100:160] = (248, 252, 248); r['chart'] = c
    return r


def top():
    js = open(ROOT + '/app/assets/link/screen.js', encoding='utf-8').read(); jv = open(SRC + '/ScreenLook.java', encoding='utf-8').read()
    a = ''.join(re.findall(r"'((?:[^'\\]|\\.)*)'", re.search(r'var BODY = \[\s*\n(.*?)\]\.join', js, re.S).group(1))); b = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', re.search(r'String BODY = (.*?);\r?\n\r?\n', jv, re.S).group(1)))
    ck(len(a) > 1500 and a == b, 'both screens have the same shader', (len(a), len(b)))
    d = tempfile.mkdtemp(prefix='sdlook_')
    try:
        P = pictures(d); L = Look(d); FULL = (1920, 1080)
        for name, a in P.items():
            for size in (FULL, (1240, 1080), (640, 480)) if name in ('field', 'small') else (FULL,):
                p = plain(a, size); x, y, w, h = box(*size, a.shape[1], a.shape[0]); px = h / a.shape[0]
                for k in ('lcd', 'crt', 'crtflat'):
                    q = L.picture(a, size, k); t = '%s %s %dx%d' % ((name, k) + size); s = shown(q, p); ck(.8 < s < 1.15, t + ': as bright', round(s, 3))
                    out = q.copy(); out[y:y + h, x:x + w] = 0; ck(out.max() == 0, t + ': black round the picture')
                    if size == FULL or name == 'field': print('%-28s %.2f to 1, light %.2f' % (t, px, s))
                    if name != 'chart': continue
                    m = [q[r:r + 60, c:c + 60].astype(int).mean((0, 1)) for r, c in ((110, 200), (900, 1650), (110, 1650))]; ck([int(v.argmax()) for v in m] == [0, 2, 1], t + ': the right way up, in the right colours', m)
                    g = lin(q[:, 300:900]).mean((1, 2)) if k != 'crt' else lin(q[:, 940:980]).mean((1, 2)); f = np.abs(np.fft.rfft(g - g.mean())); ck(f[144] > .03 * g.sum() and f[144] >= f[100:200].max(), t + ': a line for each of the 144', (f[144] / g.sum(), int(f[100:200].argmax()) + 100)); print('  lines %.2f of the light' % (f[144] / g.sum()))
                    c = [q[3:9, 3:9].max(), q[-9:-3, 3:9].max(), q[3:9, -9:-3].max(), q[-9:-3, -9:-3].max()]; ck((max(c) < 12) if k == 'crt' else (min(c) > 40), t + ': corners', c)
                    v = L.picture(a, FULL, k); ck((v == q).all(), t + ': the same in a new context')
        for k in ('lcd', 'crt', 'crtflat'):                                              # the shapes GameView knows
            for stretch, integer in ((1, 0), (0, 1)):
                size = (1240, 1080); q = L.picture(P['small'], size, k, stretch, integer); s = shown(q, plain(P['small'], size, stretch, integer)); ck(.8 < s < 1.15, '%s stretch %d integer %d: as bright' % (k, stretch, integer), round(s, 3))
                x, y, w, h = box(*size, 160, 144, stretch, integer); rows, cols = np.nonzero(q.max(2))[0], np.nonzero(q.max(2))[1]; ck(rows.min() >= y and rows.max() < y + h and cols.min() >= x and cols.max() < x + w and rows.max() - rows.min() > h * .9, '%s stretch %d integer %d: its place' % (k, stretch, integer))
        q = L.picture(P['small'], (224, 202), 'lcd'); m = (np.abs(q.astype(int) - plain(P['small'], (224, 202))).max(2) > 2).mean(); ck(m < .01, 'lcd: no pattern at 1.4 screen pixels to one', m)      # one row's middle falls right between two
        for size in ((480, 432), (512, 461)):                                             # about 3 to one: the LCD's dark line is still there
            c = np.full((144, 160, 3), 200, np.uint8); q = lin(L.picture(c, size, 'lcd')); r = q.mean((1, 2)); ck(r.min() < .8 * r.max(), 'lcd at %.1f: its lines' % (size[1] / 144), (r.min(), r.max()))
        # one picture a draw, oldest first; the same picture in a new context with nothing put; a change of size; and handed back
        L('size 640 480'); L('kind lcd'); L('stretch 0'); L('integer 0'); L('clear'); ck(not L.draw('empty') and L.shot((640, 480)).max() == 0, 'nothing yet: black')
        one, two = np.full((144, 160, 3), (248, 0, 0), np.uint8), np.full((144, 256, 3), (0, 0, 248), np.uint8); L.put(one); L.put(two); m = L.draw('first'); s1 = L.shot((640, 480)); m2 = L.draw('second'); s2 = L.shot((640, 480))
        ck(m and not m2 and s1[240, 320].argmax() == 0 and s2[240, 320].argmax() == 2, 'two waiting: one a draw, in order', (m, m2)); ck(s1[240, 40].max() == 0 and s1[240, 60].max() > 0, 'the narrow one in its place'); ck(s2[240, 5].max() > 0 and s2[10].max() == 0, 'a change of size: its new place')
        L('size 640 480'); L.draw('again'); ck((L.shot((640, 480)) == s2).all(), 'a new context: the picture is still there'); r = L('off %s/off.565' % d); ck(r == '256 144' and (np.fromfile(d + '/off.565', '<u2').reshape(144, 256) == to565(two)).all(), 'off: the last picture goes back', r)
        L.put(one); L.draw('on again'); ck(L.shot((640, 480))[240, 320].argmax() == 0, 'on again after that'); L.p.stdin.close(); L.p.wait(10)
    finally: shutil.rmtree(d)


def view(*parts):
    """The app's classes as they are, compiled against Android's API and run over view/android.txt's stand-ins. The font and the pictures are made up here, so the
    screens (SHOTS=folder in the environment) hold nothing from the game."""
    from PIL import ImageDraw, ImageFont
    jar = os.environ.get('ANDROID_JAR', os.path.expanduser('~/src/platforms/android-33/android.jar')); r = ROOT + '/out/apk/gen/com/jack/shantaedual/R.java'
    for f, how in ((jar, 'ANDROID_JAR'), (r, 'tools/build_apk.sh makes it')):
        if not os.path.exists(f): sys.exit('no %s (%s)' % (f, how))
    d = tempfile.mkdtemp(prefix='sdlook_'); shots = os.environ.get('SHOTS', '')
    try:
        libgl(d); os.makedirs(d + '/app'); os.makedirs(d + '/run'); java = [H + '/gles/android/opengl/GLES20.java', H + '/view/ViewRun.java']
        for name, text in re.findall(r'^//// (\S+)\n(.*?)(?=^//// |\Z)', open(H + '/view/android.txt', encoding='utf-8').read(), re.S | re.M):
            f = d + '/src/' + name; os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', encoding='utf-8').write(text); java.append(f)
        app = [os.path.join(p, f) for p, _, fs in os.walk(ROOT + '/app/src') for f in fs if f.endswith('.java')]
        subprocess.run(['javac', '-J-Xmx512m', '-nowarn', '--release', '8', '-encoding', 'UTF-8', '-cp', jar, '-d', d + '/app', r] + app, check=True, stderr=subprocess.DEVNULL)
        subprocess.run(['javac', '-J-Xmx512m', '-nowarn', '-XDignore.symbol.file', '-encoding', 'UTF-8', '-cp', d + '/app:' + jar, '-d', d + '/run'] + java, check=True)
        tiles = bytearray(0x1800); font = ImageFont.load_default(size=8)                 # a font of the PC's in the game's place, packed as the game packs its own
        for c in range(128):
            im = Image.new('L', (8, 8)); dr = ImageDraw.Draw(im)
            if c < 32: dr.ellipse((1, 1, 6, 6), 255)
            else: dr.text((1, -1), chr(c), 255, font)
            for y in range(8): tiles[0x1000 + c * 16 + y * 2] = sum((im.getpixel((x, y)) > 100) << (7 - x) for x in range(8))
        gb = open(SRC + '/Gb.java', encoding='utf-8').read(); at = int(re.search(r'ROM_FONT_LZ = (0x[0-9A-Fa-f]+)', gb).group(1), 16); rom = bytearray(0x400000); z = b''.join(b'\xff' + bytes(tiles[i:i + 8]) for i in range(0, len(tiles), 8)); rom[at:at + len(z)] = z
        open(d + '/font.rom', 'wb').write(rom)
        if shots: os.makedirs(shots, exist_ok=True)
        p = subprocess.run(['java', '-Xmx1200m', '-XX:+UnlockDiagnosticVMOptions', '-XX:-BytecodeVerificationRemote', '--enable-native-access=ALL-UNNAMED', '-cp', ':'.join((d + '/run', d + '/app', jar)), 'com.jack.shantaedual.ViewRun', d + '/libgl.so', d + '/font.rom', shots or '-'] + ([' '.join(parts)] if parts else []), capture_output=True, text=True, timeout=600)
        print(p.stdout, end=''); m = re.search(r'view (\d+) checks, (\d+) failed', p.stdout); global n
        if m: n += int(m.group(1)); bad.extend(re.findall(r'^FAIL (.*)', p.stdout, re.M))
        ck(m and p.returncode == (int(m.group(2)) > 0), 'ViewRun came to its end', p.stderr[-1500:])
        for f in os.listdir(shots) if shots else []:
            if f.endswith('.rgb'): w, h = map(int, f[:-4].rsplit('.', 1)[1].split('x')); Image.fromarray(np.fromfile(shots + '/' + f, np.uint8).reshape(h, w, 3)).save(shots + '/' + f.rsplit('.', 2)[0] + '.png'); os.remove(shots + '/' + f)
    finally: shutil.rmtree(d)


# ------------------------------------------------------------------ the pages
VIS = "(function(){var s=document.getElementById('screen');if(!s||getComputedStyle(s).display==='none')return null;var a=s.getBoundingClientRect(),b=document.getElementById('c').getBoundingClientRect();return [Math.abs(a.left-b.left)+Math.abs(a.top-b.top)+Math.abs(a.width-b.width)+Math.abs(a.height-b.height),s.width,s.height,getComputedStyle(s).pointerEvents];})()"
NOGL = "(function(){var g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t){return /webgl/.test(t)?null:g.apply(this,arguments);};})();"
RECT = "(function(){var r=document.getElementById('c').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()"
CURVED = 'SdScreen.from(.9,.9)'
HITS = "window.__hits=[];(function(){var f=SdScreen.from;SdScreen.from=function(x,y){var r=f(x,y);__hits.push(r);return r;};})()"
LOSE = "window.__l=document.getElementById('screen').getContext('webgl').getExtension('WEBGL_lose_context');__l.loseContext()"
# name: the window in CSS px, px a dp, SINGLE SCREEN's panel, LINK BUTTONS (the devices' own sizes, at densities that give whole CSS px)
SHAPES = {'duo': ((640, 480), 2, False, 100), 'thor': ((620, 540), 2, False, 100), 'pocket': ((853, 480), 3, False, 100), 'konkr': ((480, 320), 2, False, 100), 'small': ((640, 480), 1, False, 100),
          'upright': ((480, 853), 3, False, 100), 'panel': (None, 2.31, True, 100), 'larger': ((640, 480), 2, False, 200)}


def seen_at(x, y):
    """where on the curved glass (0..1) the page's own point x, y is seen, by the shader's sums and not by SdScreen.from"""
    x, y = x * 2 - 1, y * 2 - 1; u, v = x, y
    for _ in range(40): u, v = x / (1 + .028 * v * v), y / (1 + .045 * u * u)
    return u / 2 + .5, v / 2 + .5


def png(pg): return np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
def real(errs): return [e for e in errs if 'CONTEXT_LOST' not in e and 'GPU stall' not in e and 'GL Driver Message' not in e]


_dumps = {}
def dump(k):
    """play, the credits, the title: the driver's, kept in the work folder"""
    if k not in _dumps:
        f = '%s/look/%s.bin' % (WORK, k); os.makedirs(WORK + '/look', exist_ok=True)
        if not os.path.exists(f): drive({'play': ['load ' + ST + 'd4.st', 'run 30'], 'credits': ['load ' + ST + 'after_end.st', 'run 30'], 'title': ['run 1560']}[k] + ['dump ' + f + str(os.getpid())]); os.replace(f + str(os.getpid()), f)
        _dumps[k] = open(f, 'rb').read()
    return _dumps[k]


def link_page(b, size, dpr=1, look='off', init='', root=None, tab='world', buttons=100, first='play', panel=False, wait=1300):
    import showreel as SR, signcard as SC
    ctx = b.new_context(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=dpr); pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('console', lambda m: pg.errs.append(m.text) if m.type == 'error' else None)
    pg.add_init_script(SR.mock(dump(first)) + SC.native(panel=panel) + "window.__screen='%s';Native.screen=function(){return window.__screen;};Native.buttons=function(){return %d;};try{localStorage.setItem('sd.tab','\"%s\"');}catch(e){}%s" % (look, buttons, tab, init))
    pg.goto('file://' + (root or ROOT + '/app/assets') + '/link/index.html'); pg.wait_for_timeout(wait); return pg


def boxes(pg):
    """{tab or button: [x, y, w, h]} in page px: the tour's boxes, the tab bar cut into its tabs"""
    t = pg.evaluate('_linkTour()'); b = dict(t['box']); x, y, w, h = b.pop('tabs'); names = ['world', 'list'] if t['W'] >= 400 else ['status', 'world', 'list']
    for i, k in enumerate(names): b['tab ' + k] = [x + w / len(names) * i, y, w / len(names), h]
    return b


def glass(pg, x, y):
    """the window's px where the page's own point x, y (page px) is seen on the curved glass; and the page point a flat page would take there"""
    r, c = pg.evaluate(RECT), pg.evaluate('_linkCard()'); u, v = seen_at(x / c['W'], y / c['H']); return (r[0] + u * r[2], r[1] + v * r[3]), (u * c['W'], v * c['H'])


def inside(q, p): return q[0] <= p[0] < q[0] + q[2] and q[1] <= p[1] < q[1] + q[3]


def link(*names):
    from playwright.sync_api import sync_playwright
    import signcard as SC
    with sync_playwright() as p:
        b = p.chromium.launch(args=GL); told = 0
        for name in names or SHAPES:
            size, dpr, panel, buttons = SHAPES[name]
            if panel: W_, H_ = 1920, 1080; size = (round(SC.geom([(W_, H_)])[(W_, H_)][0] / dpr), round(H_ / dpr))
            page = lambda: link_page(b, size, dpr, buttons=buttons, panel=panel)
            pg = page(); s0 = pg.evaluate('_linkCard()'); r = pg.evaluate(RECT); px = r[3] * dpr / s0['H']; tour = pg.evaluate('_linkTour()'); own = [round(r[2] * dpr), round(r[3] * dpr)]
            cut = lambda a: a[round(r[1] * dpr):round((r[1] + r[3]) * dpr), round(r[0] * dpr):round((r[0] + r[2]) * dpr)]
            ck(tour['tab'] == 'world' and tour['view'] == 'map' and pg.evaluate(VIS) is None, name + ': the map, and nothing over it when off', tour['tab']); old = cut(png(pg))
            for k in ('lcd', 'crtflat', 'crt'):
                pg.evaluate("onScreen('%s')" % k); pg.wait_for_timeout(200); v, q = pg.evaluate(VIS), cut(png(pg)); t = '%s %s' % (name, k); ck(v and v[0] < .02 and v[3] == 'none', t + ': over the canvas, takes no touches', v)
                ck(v and v[1:3] == own, t + ": in the screen's own pixels", (v, own)); s, m = shown(q, old), np.abs(q.astype(int) - old).mean(); print('%-16s %.2f to 1, light %.2f, differs by %.1f' % (t, px, s, m)); ck(.8 < s < 1.15, t + ': as bright', round(s, 3)); ck(m > (2 if px > 2.5 else .8), t + ': seen', round(m, 2))
                ck((pg.evaluate(CURVED) != [.9, .9]) == (k == 'crt'), t + ': curved or not'); c = q[:3, :3].max() < 12 and q[-3:, -3:].max() < 12
                if k == 'crt': ck(c, t + ': corners')
                if k != 'crt' and px >= 3:                                                # a line for each of the page's own rows
                    pg.evaluate("for(var i=1;i<999;i++)clearInterval(i);var c=document.getElementById('c'),x=c.getContext('2d');x.save();x.setTransform(1,0,0,1,0,0);x.fillStyle='#b0b0b0';x.fillRect(0,0,c.width,c.height);x.restore();SdScreen.show(c,_linkCard().W,_linkCard().H)")
                    g = lin(cut(png(pg))).mean((1, 2)); f = np.abs(np.fft.rfft(g - g.mean())); ck(int(f.argmax()) == s0['H'], t + ': a line for each page row', (int(f.argmax()), s0['H'])); pg.context.close(); pg = page()
            pg.evaluate("onScreen('crt')"); pg.wait_for_timeout(150); pg.evaluate(HITS)
            for x, y in ((.03, .04), (.97, .04), (.03, .96), (.97, .96), (.5, .5), (.8, .1)):
                u, w = seen_at(x, y); pg.evaluate('__hits=[]'); pg.mouse.move(r[0] + u * r[2], r[1] + w * r[3]); pg.mouse.down(); h = pg.evaluate('__hits[__hits.length-1]'); pg.mouse.up()
                ck(h and abs(h[0] - x) < .002 and abs(h[1] - y) < .002, '%s: a finger at %.2f %.2f' % (name, x, y), h)
            pg.wait_for_timeout(150); pg.evaluate("if(ShantaeMap.cardOpen())ShantaeMap.card(ShantaeMap.cardOpen())")
            # real buttons, tapped just inside the corner of each as it's seen on the glass: its outer corner, and the inner one, which a flat page would miss
            B = boxes(pg); W, Hp = s0['W'], s0['H']
            for key in [k for k in B if k.startswith('tab ')] + ['gear', 'ff', 'timer']:
                if key not in B: ck(key == 'timer' or panel, '%s: %s is there' % (name, key), sorted(B)); continue
                for corner in ('outer', 'inner'):
                    q = boxes(pg).get(key)
                    if not q: continue
                    left, up = q[0] + q[2] / 2 < W / 2, q[1] + q[3] / 2 < Hp / 2; far = corner == 'outer'
                    x = q[0] + 1.5 if left == far else q[0] + q[2] - 1.5; y = q[1] + 1.5 if up == far else q[1] + q[3] - 1.5
                    if key.startswith('tab '): pg.evaluate("onScreen('off')"); other = [k for k in B if k.startswith('tab ') and k != key][0]; o = B[other]; pg.mouse.click(r[0] + (o[0] + o[2] / 2) * r[2] / W, r[1] + (o[1] + o[3] / 2) * r[3] / Hp); pg.evaluate("onScreen('crt')"); ck(pg.evaluate('_linkCard().tab') == other[4:], '%s: flat, the %s' % (name, other), pg.evaluate('_linkCard().tab'))
                    at, flat = glass(pg, x, y); was = pg.evaluate('[_linkCard().tab, !!window.__ff, ShantaeMap.cardOpen()]'); told += not inside(q, flat); pg.mouse.click(*at); pg.wait_for_timeout(30); now = pg.evaluate('[_linkCard().tab, !!window.__ff, ShantaeMap.cardOpen()]')
                    want = {'gear': lambda: now[0] == 'options', 'ff': lambda: now[1] != was[1], 'timer': lambda: now[2] == 'night'}.get(key, lambda: now[0] == key[4:])()
                    ck(want, '%s: %s at its %s corner' % (name, key, corner), (was, now, q, at, flat))
                    if key == 'gear': pg.evaluate("onScreen('off')"); o = B['tab world']; pg.mouse.click(r[0] + (o[0] + o[2] / 2) * r[2] / W, r[1] + (o[1] + o[3] / 2) * r[3] / Hp); pg.evaluate("onScreen('crt')")
                    if key == 'timer' and now[2]: pg.evaluate("ShantaeMap.card('%s')" % now[2]); pg.wait_for_timeout(150)
                    if key == 'tab list' and corner == 'inner': o = B['tab world']; pg.evaluate("onScreen('off')"); pg.mouse.click(r[0] + (o[0] + o[2] / 2) * r[2] / W, r[1] + (o[1] + o[3] / 2) * r[3] / Hp); pg.evaluate("onScreen('crt')"); pg.wait_for_timeout(150)
            pg.wait_for_timeout(200); was = png(pg)
            pg.evaluate(LOSE); pg.wait_for_timeout(300); ck(pg.evaluate(VIS) is None and pg.evaluate(CURVED) == [.9, .9], name + ': a lost context leaves the page')
            pg.evaluate('__l.restoreContext()'); pg.wait_for_timeout(500); q = png(pg); v = (pg.evaluate(VIS) is not None, round(shown(q, was), 3)); ck(v[0] and .95 < v[1] < 1.05, name + ': and it comes back', v)
            pg.evaluate("onScreen('off')"); pg.wait_for_timeout(100); ck(pg.evaluate(VIS) is None and pg.evaluate(CURVED) == [.9, .9], name + ': off again'); ck(not real(pg.errs), name + ': errors', real(pg.errs)[:3]); pg.context.close()
        print('%d taps a flat page would have missed' % told); ck(told >= 2 * len(names or SHAPES), 'the taps tell bent from flat', told); b.close()


def sign():
    """the pen writes where the finger is seen; the small signed card stays plain; pages with no look to draw"""
    from playwright.sync_api import sync_playwright
    import signcard as SC, ramock as RM
    SIZES = SC.geom([(1920, 1080)])
    with sync_playwright() as p:
        b = p.chromium.launch(args=GL)
        for look in ('crt', 'lcd'):
            for name, mode, win, dpr in (('lower screen', 'second', (1280, 960), 2.0), ('SINGLE SCREEN', 'single', (1920, 1080), 2.31)):
                t = '%s, %s: ' % (look, name); pg = link_page(b, (640, 480), dpr, look, first='credits', panel=mode == 'single'); app = SC.App(pg, mode, win, dpr, sizes=SIZES)
                if mode == 'single': app.set_panel(True)
                app.sync(); pg.wait_for_timeout(300); c = SC.card(pg); ck(c['view'] == 'card' and pg.evaluate(VIS) is not None, t + 'the end card, under the glass', c['view'])
                f = c['box']['field']; at, _ = glass(pg, f[0] + 2, f[1] + 2) if look == 'crt' else (SC.at(pg, f[0] + 2, f[1] + 2), 0); pg.mouse.click(*at); app.sync(); pg.wait_for_timeout(SC.WAIT); c = SC.card(pg)
                if not ck(c['view'] == 'pad' and pg.evaluate(VIS) is not None, t + "TAP TO SIGN at the field's corner opens the signing field", c['view']): pg.context.close(); continue
                P = c['pad']; v, rr = pg.evaluate(VIS), pg.evaluate(RECT); ck(v[0] < .02 and v[1:3] == [round(rr[2] * dpr), round(rr[3] * dpr)], t + 'the look has its size', (v, rr))
                pts = [(P['x'] + 3, P['y'] + 3), (P['x'] + P['w'] - 3, P['y'] + 4), (P['x'] + P['w'] - 4, P['y'] + P['h'] - 3), (P['x'] + 4, P['y'] + P['h'] - 4)]; off = []
                for i, q in enumerate(pts):                                                # a short stroke from each corner of the field towards its middle
                    aim = lambda x, y: glass(pg, x, y)[0] if look == 'crt' else SC.at(pg, x, y)
                    m = (P['x'] + P['w'] * (.35 if q[0] < P['x'] + P['w'] / 2 else .65), P['y'] + P['h'] * (.35 if q[1] < P['y'] + P['h'] / 2 else .65))
                    pg.mouse.move(*aim(*q)); pg.mouse.down(); pg.mouse.move(*aim(*m), steps=3); pg.mouse.up(); ink = SC.card(pg)['report']['ink']; ck(len(ink) == i + 1, t + 'stroke %d' % (i + 1), len(ink))
                    a, z = ink[-1][0], ink[-1][-1]; e = max(abs(a[0] * P['u'] + P['x'] - q[0]), abs(a[1] * P['u'] + P['y'] - q[1]), abs(z[0] * P['u'] + P['x'] - m[0]), abs(z[1] * P['u'] + P['y'] - m[1])); ck(e < .8, t + 'the ink under the finger, stroke %d' % (i + 1), round(e, 2))
                    if look == 'crt': fl = glass(pg, *q)[1]; off.append(max(abs(fl[0] - q[0]), abs(fl[1] - q[1])))
                if off: print('%-22s the pen, bent: a flat page would write up to %.1f page px off' % (name, max(off))); ck(max(off) > 2, t + 'the strokes tell bent from flat', off)
                SC.press(pg, 'SAVE'); app.sync(); pg.wait_for_timeout(SC.WAIT + 150); c = SC.card(pg)
                if mode == 'second': ck(c['view'] == 'card' and c['report']['saved'] and pg.evaluate(VIS) is not None, t + 'SAVE: the card again', c['view'])
                else:
                    ck(c['view'] == 'small' and pg.evaluate(VIS) is None and pg.evaluate(CURVED) == [.9, .9], t + 'the small signed card is plain', (c['view'], pg.evaluate(VIS)))
                    pg.evaluate("onScreen('crtflat')"); pg.wait_for_timeout(150); ck(pg.evaluate(VIS) is None, t + 'and stays so when the setting changes'); pg.evaluate("onScreen('%s')" % look)
                    pg.mouse.click(*SC.at(pg, c['W'] / 2, c['H'] / 2)); app.sync(); pg.wait_for_timeout(SC.WAIT + 150); c = SC.card(pg); ck(c['view'] == 'card' and pg.evaluate(VIS) is not None, t + 'a tap on it: the card, and the look', c['view'])
                ck(not real(pg.errs), t + 'errors', real(pg.errs)[:3]); pg.context.close()
        for first in ('play', 'credits', 'title'):
            pg = link_page(b, (640, 480), 2, 'crt', first=first); v = pg.evaluate(VIS); ck(v is not None and png(pg)[:3, :3].max() < 12, 'kept: there as the page loads (%s)' % first, v); pg.context.close()
        pg = link_page(b, (620, 540), 2, 'crt', NOGL); ck(pg.evaluate(VIS) is None and png(pg).mean() > 10 and pg.evaluate(CURVED) == [.9, .9] and not real(pg.errs), 'no WebGL: the plain page', real(pg.errs)[:3])
        q = boxes(pg)['tab list']; pg.mouse.click(*SC.at(pg, q[0] + 2, q[1] + 2)); ck(pg.evaluate('_linkCard().tab') == 'list', 'no WebGL: taps as ever'); pg.context.close()
        pg = link_page(b, (620, 540), 2, '', 'delete Native.screen;'); ck(pg.evaluate(VIS) is None and not real(pg.errs), 'no such setting: the plain page', real(pg.errs)[:3]); pg.context.close()
        # Shantae Link: the same page over RetroArch, which has no setting
        ctx = b.new_context(viewport={'width': 640, 'height': 480}, device_scale_factor=2); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.add_init_script(RM.mock(dump('play'))); pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(4000)
        ck(pg.evaluate(VIS) is None and pg.evaluate("!document.getElementById('screen')") and png(pg).mean() > 10 and not errs, 'Shantae Link: the plain page, no canvas made', errs[:3]); ctx.close(); b.close()


# ------------------------------------------------------------------ the menus
HOST = """window.__calls=[];window.__info=%s;window.S=__info.settings;
window.Host={info:function(){return JSON.stringify(__info);},binds:function(){return JSON.stringify([{name:'UP',keys:['DPAD UP']},{name:'B',keys:['A','Z']},{name:'A',keys:['B','X']},{name:'REWIND',keys:[]},{name:'COMBO KEY',keys:['L3'],head:'COMBOS'},{name:'REWIND',keys:['L3 & X']}]);},
font:function(){return '%s';},titleMusic:function(){return false;},thumb:function(){return '';},cards:function(){return %s;},raList:function(){return %s;},rebind:function(){},cancelRebind:function(){},save:function(k){__calls.push(['save',k]);return true;},load:function(k){__calls.push(['load',k]);return true;},
set:function(k,v){__calls.push([k,v]);S[k]=v==='true'?true:v==='false'?false:v;},importSave:function(){},exportSave:function(){},resume:function(){__calls.push(['resume']);},dev:function(){return '';}};
try{localStorage.setItem('sd.menuTour','1');localStorage.setItem('sd.tour','1');}catch(e){}"""
CARD = {'at': 1797679265183, 'date': '2026-12-19', 'clock': '06:21', 'dev': False, 'rows': [['PLAY TIME', '11:09:53', 0], ['COMPLETION', '100%', 1], ['HEART HOLDERS', '7/7', 1], ['TIMES DOWN', '128', 0]], 's': [[[0.2, 0.3], [0.5, 0.7], [0.8, 0.3], [1.1, 0.7]], [[0.2, 0.8], [1.4, 0.75]]]}
ACH = {'list': [{'id': i, 't': 'Title %d' % i, 'd': 'What to do for it', 'p': 5, 'b': 1 if i > 2 else 2, 'st': 0} for i in range(1, 9)]}


def menu_page(b, size, mode, errs, init='', root=None, **info):
    import showreel as SR
    i = {'version': '0.70', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': 'e994b59b'}, 'auto': True, 'assets': True, 'cards': 1, 'controller': True, 'rewindOk': True, 'gfxOk': False,
         'settings': {'aspect': 'square', 'bezels': True, 'touch': 'auto', 'padOpacity': 70, 'layout': 'second', 'devUnlock': True, 'linkButtons': 100}, 'slots': [{'n': 1, 'time': 1766500000000}, {'n': 2, 'time': 0}, {'n': 3, 'time': 1766400000000}, {'n': 4, 'time': 0}],
         'screens': {'how': 'hinge', 'source': 'display', 'model': 'Retroid Pocket Duo', 'size': '1920X1080'}, 'linkShown': True, 'ra': {'on': True, 'game': 'Shantae', 'unlocked': 2, 'total': 8, 'user': 'PLAYER', 'points': 10}}; i.update(info)
    font = base64.b64encode(SR.tiles[0x1000:0x1800]).decode()
    pg = b.new_page(viewport={'width': size[0], 'height': size[1]}); pg.on('pageerror', lambda e: errs.append(str(e))); pg.add_init_script(HOST % (json.dumps(i), font, json.dumps(json.dumps([CARD])), json.dumps(json.dumps(ACH)))); pg.add_init_script(init)
    pg.goto('file://' + (root or ROOT + '/app/assets') + '/menu/index.html'); pg.wait_for_timeout(250); pg.evaluate('window.show(__info.mode)'); return pg


def pick(pg, label, press=True):
    r = pg.evaluate('__menu.rows()'); assert label in r, 'no row %s: %s' % (label, r)
    for _ in range(len(r) + 1):
        if r[pg.evaluate('__menu.sel()')] == label: break
        pg.evaluate("pad('down')")
    else: raise AssertionError('never on ' + label)
    if press: pg.evaluate("pad('ok')")


def menu():
    from playwright.sync_api import sync_playwright
    errs = []; told = 0
    with sync_playwright() as p:
        b = p.chromium.launch(args=GL)
        for size in ((1920, 1080), (1240, 1080), (960, 640), (640, 480), (1080, 1240)):
            pg = menu_page(b, size, 'pause', errs); pick(pg, 'SETTINGS'); pick(pg, 'DISPLAY'); t = 'menu %dx%d ' % size
            pg.evaluate('for(var i=1;i<999;i++)clearInterval(i)'); pick(pg, 'SCREEN LOOK', False)
            ck(pg.evaluate(VIS) is None, t + 'off'); old = png(pg); W, H_ = pg.evaluate('__menu.W()'), pg.evaluate('__menu.H()'); px = size[1] / H_; names = {'lcd': 'LCD GRID', 'crt': 'CRT CURVED', 'crtflat': 'CRT FLAT', 'off': 'OFF'}
            val = lambda: pg.evaluate("__menu.values()[__menu.rows().indexOf('SCREEN LOOK')]"); ck(val() == 'OFF' and pg.evaluate('__menu.cut()') == [], t + 'the row says OFF, no row cut', (val(), pg.evaluate('__menu.cut()')))
            for k in ('lcd', 'crt', 'crtflat'):
                pg.evaluate("pad('ok')"); pg.wait_for_timeout(120); v, q = pg.evaluate(VIS), png(pg); s = shown(q, old); ck(pg.evaluate('__calls[__calls.length-1]') == ['screen', k] and val() == names[k], t + k + ': the row sends it and says it', (pg.evaluate('__calls'), val()))
                ck(v and v[0] < .02 and v[3] == 'none' and .8 < s < 1.15, t + k + ': seen as it is picked', (v, round(s, 3))); print('%-24s %.1f to 1, light %.2f' % (t + k, px, s)); ck((pg.evaluate(CURVED) != [.9, .9]) == (k == 'crt'), t + k + ': curved or not'); ck(pg.evaluate('__menu.cut()') == [], t + k + ': the row fits')
            pg.evaluate("pad('ok')"); pg.wait_for_timeout(60); ck(pg.evaluate('S.screen') == 'off' and val() == 'OFF' and pg.evaluate(VIS) is None and (png(pg) == old).all(), t + 'off again: the picture as before to the bit')
            pg.evaluate("pad('left')"); ck(pg.evaluate('S.screen') == 'crtflat', t + 'left goes the other way round', pg.evaluate('S.screen'))
            # under the glass: a card's button and BACK on SAVE STATES, tapped just inside a corner as it's seen
            pg.evaluate("S.screen='crt';window.show('pause')"); pick(pg, 'SAVE STATES'); s = pg.evaluate('_menuState()'); B = {q[0]: q[1:] for q in s['buttons']}; r = pg.evaluate(RECT); ck(pg.evaluate(CURVED) != [.9, .9], t + 'SAVE STATES: curved')
            for key in ('save1', 'load3', 'back'):
                q = B[key]; W, H_ = s['W'], s['H']; left, up = q[0] + q[2] / 2 < W / 2, q[1] + q[3] / 2 < H_ / 2
                for far in (True, False):
                    if pg.evaluate('__menu.page()') != 'states': pick(pg, 'SAVE STATES')
                    x = q[0] + 1 if left == far else q[0] + q[2] - 1; y = q[1] + 1 if up == far else q[1] + q[3] - 1; u, w = seen_at(x / W, y / H_); told += not inside(q, (u * W, w * H_)); pg.mouse.click(r[0] + u * r[2], r[1] + w * r[3])
                    a = pg.evaluate('_menuState().arm'); ck(pg.evaluate('__menu.page()') == 'main' if key == 'back' else a and a['what'] + str(a['n']) == key, t + '%s, tapped at its %s corner' % (key, 'outer' if far else 'inner'), (a, pg.evaluate('__menu.page()')))
                    if key != 'back': pg.evaluate("pad('back')")                           # disarms
                if key != 'back' and pg.evaluate('_menuState().arm'): pg.evaluate("pad('back')")
            # ink and badges lie on a canvas of their own over the page: flat glass while there are any, curved again after
            pg.evaluate("window.show('pause')"); pick(pg, 'SIGNED CARDS'); pg.wait_for_timeout(120); ck(pg.evaluate(VIS) is not None and pg.evaluate(CURVED) == [.9, .9] and png(pg)[:3, :3].max() >= 0, t + 'SIGNED CARDS: the look, flat'); z = pg.evaluate("(function(){var a=[].slice.call(document.body.children).map(function(e){return e.id;});return a.indexOf('screen')<a.indexOf('pics')&&a.indexOf('c')<a.indexOf('screen');})()"); ck(z, t + 'the ink lies over the look')
            q = {q[0]: q[1:] for q in pg.evaluate('_cardsState()')['buttons']}['back']; pg.mouse.click(r[0] + (q[0] + 2) * r[2] / W, r[1] + (q[1] + 3) * r[3] / H_); ck(pg.evaluate('__menu.page()') == 'main' and pg.evaluate(CURVED) != [.9, .9], t + 'BACK, flat; then curved again', (pg.evaluate('__menu.page()'), pg.evaluate(CURVED))); pg.close()
        for size in ((1920, 1080), (960, 640), (640, 480), (1080, 1240)):                      # the longest list: every row at its left end, just inside its top and its bottom as they're seen
            pg = menu_page(b, size, 'launcher', errs); t = 'ROOM WARP %dx%d ' % size
            for l in ('SETTINGS', 'GAMEPLAY', 'PLAYTEST CODES', 'ROOM WARP'): pick(pg, l)
            hits = lambda: [h[1:] for h in pg.evaluate('_achState().hits') if h[3] > 200]; R, who = hits(), []; r = pg.evaluate(RECT); W, H_ = pg.evaluate('__menu.W()'), pg.evaluate('__menu.H()')
            for q in R: pg.mouse.click(r[0] + (q[0] + q[2] / 2) * r[2] / W, r[1] + (q[1] + q[3] / 2) * r[3] / H_); who.append(pg.evaluate('__menu.sel()'))
            pg.evaluate("S.screen='crt';window.refresh()"); ck(len(R) > 6 and len(set(who)) == len(R) and hits() == R and pg.evaluate(CURVED) != [.9, .9], t + 'its rows', (len(R), who))
            for q, i in zip(R, who):
                for y in (q[1] + 1, q[1] + q[3] - 1):
                    x = q[0] + 2; u, w = seen_at(x / W, y / H_); told += not inside(q, (u * W, w * H_)); pg.mouse.click(r[0] + u * r[2], r[1] + w * r[3]); ck(pg.evaluate('__menu.sel()') == i, t + 'row %d at y %d' % (i, y), pg.evaluate('__menu.sel()'))
            pg.close()
        pg = menu_page(b, (640, 480), 'launcher', errs, NOGL + "S.screen='crt';"); ck(pg.evaluate(VIS) is None and pg.evaluate(CURVED) == [.9, .9] and pg.evaluate('__menu.rows()')[0] == 'CONTINUE', 'menu, no WebGL: the plain page'); pg.close()
        pg = menu_page(b, (640, 480), 'launcher', errs, "S.screen='lcd';"); ck(pg.evaluate(VIS) is not None, 'the launcher: there as it opens'); pg.close()
        print('%d taps a flat page would have missed' % told); ck(told >= 12, 'the taps tell bent from flat', told); ck(not real(errs), 'menu: errors', real(errs)[:3]); b.close()


def even():
    """each look's light patch by patch, and its lines one by one (look_even.py): ScreenLook's own drawing at every screen's size, and screen.js over every page's"""
    import look_even as E
    from playwright.sync_api import sync_playwright
    d = tempfile.mkdtemp(prefix='sdlook_')
    try:
        L = Look(d); wide = lambda W, H, rows: max(160, (rows * W // H) & ~1)
        cases = [(s, z, max(160, min(256, wide(*z, 144))), 144, 0) for s, z in E.SCREENS.items()] + [(s, z, 160, 144, 0) for s, z in E.SCREENS.items() if s in ('Pocket Duo, Thor', 'Konkr', 'Surface Duo')]      # WIDE VIEW, and the Game Boy's own
        cases += [('Konkr, whole pixels', (960, 640), 160, 144, 1), ('3 to 1', (480, 432), 160, 144, 0), ('3.2 to 1', (512, 461), 160, 144, 0)] + [('VIEW SIZE LARGEST', (1920, 1080), 384, 216, 0), ('VIEW SIZE LARGEST, Konkr', (960, 640), 324, 216, 0)]
        for s, z, w, h, i in cases:
            x, y, W, H_ = E.place(z, w, h, i)
            for k in E.KINDS: E.judge(ck, s, L.picture(E.card(w, h), z, k, 0, i)[y:y + H_, x:x + W], w, h, k, of565)
        L.p.stdin.close(); L.p.wait(10)
    finally: shutil.rmtree(d)
    js = ROOT + '/app/assets/link/screen.js'
    with sync_playwright() as p:
        b = p.chromium.launch(args=GL)
        E.pages(ck, b, js, 'SdScreen', {'Link, Pocket Duo': (320, 240, 1280, 960), 'Link, Thor': (256, 223, 1239, 1080), 'Link, Konkr': (360, 240, 960, 641), 'Link, Surface Duo': (256, 341, 1350, 1800), 'Link, Pocket S': (427, 240, 2559, 1440), 'Link above': (427, 240, 1920, 1080)}, 'show(c, w, h)')
        E.pages(ck, b, js, 'SdScreen', {'menu above': (427, 240, 1920, 1080), 'menu, Pocket Duo below': (320, 240, 1280, 960), 'menu, Thor below': (275, 240, 1239, 1080), 'menu, Konkr': (360, 240, 960, 641), 'menu, Surface Duo': (256, 341, 1350, 1800), 'menu, Pocket S': (427, 240, 2559, 1440)})
        b.close()


FREEZE = "(function(){var t=1766600000000,D=Date,sd=7;function F(a){return arguments.length?new D(a):new D(t);}F.now=function(){return t;};F.prototype=D.prototype;F.UTC=D.UTC;F.parse=D.parse;window.Date=F;var p=5000;performance.now=function(){return p;};window.__step=function(ms){t+=ms;p+=ms;};Math.random=function(){sd=sd*16807%2147483647;return sd/2147483647;};window.__ticks=[];window.setInterval=function(f){__ticks.push(f);return __ticks.length;};window.requestAnimationFrame=function(){return 1;};})();"
TICK = 'for(var i=0;i<%d;i++){__step(100);__ticks.forEach(function(f){f();});}'          # the clock goes on only with the page's own ticks
GRAB = "document.getElementById('c').toDataURL()+(document.getElementById('pics')?document.getElementById('pics').toDataURL():'')"
S_ = 'SETTINGS'; G_ = 'GAMEPLAY'
PAGES = {'pause': [[], ['SAVE STATES'], ['ACHIEVEMENTS'], ['SIGNED CARDS'], ['RESET'], [S_], [S_, 'SCREENS'], [S_, 'CONTROLS'], [S_, 'CONTROLS', 'CONTROLLER BUTTONS'], [S_, 'SOUND'], [S_, G_], [S_, G_, 'PLAYTEST CODES'], [S_, G_, 'PLAYTEST CODES', 'ROOM WARP'], [S_, 'RETROACHIEVEMENTS'], [S_, 'SYSTEM']],
         'launcher': [[], ['SAVE STATES'], ['ACHIEVEMENTS'], ['START GAME'], [S_], [S_, 'SCREENS'], [S_, 'CONTROLS'], [S_, 'SOUND'], [S_, G_], [S_, 'SIGNED CARDS'], [S_, 'SYSTEM']]}


def same_menu(b, old, errs):
    count = 0
    for size in ((1920, 1080), (1240, 1080), (960, 640), (640, 480)):
        for mode in ('launcher', 'pause'):
            got = []
            for root in (None, old):
                pg = menu_page(b, size, mode, errs, FREEZE, root); r = []
                for path in PAGES[mode]:
                    for l in path: pick(pg, l)
                    r.append(pg.evaluate(GRAB))
                    for _ in path: pg.evaluate("pad('back')")
                    if pg.evaluate('__menu.page()') != 'main' or pg.evaluate('__menu.confirm()'): raise AssertionError('not back on the main page after %s' % path)
                    pg.evaluate('window.show(__info.mode)')
                pick(pg, S_); pick(pg, 'DISPLAY'); r.append(pg.evaluate('__menu.rows()')); got.append(r); pg.close()
            for path, x, y in zip(PAGES[mode], *got): count += 1; ck(x == y and len(x) > 1500, 'off, menu %s %s %dx%d: as before to the bit' % ((mode, path) + size))
            ck(len(set(got[0][:-1])) == len(PAGES[mode]), 'the pages are all different (%s)' % mode, len(set(got[0][:-1]))); new = list(got[0][-1]); new.remove('SCREEN LOOK'); ck(new == got[1][-1], 'DISPLAY has one row more, SCREEN LOOK', got[0][-1])
    return count


def same_link(b, old, errs):
    import signcard as SC
    count = 0; STEPS = ['map', "ShantaeMap.card('night')", "ShantaeMap.card('ways')", 'dances', 'list', 'status', 'options', 'credits', 'pad', 'title', 'paused']
    for size, dpr, buttons in (((640, 480), 2, 100), ((620, 540), 2, 100), ((853, 480), 3, 100), ((480, 853), 3, 100), ((640, 480), 2, 200)):
        got = []
        for root in (None, old):
            import showreel as SR
            pg = link_page(b, size, dpr, 'off', FREEZE, root, buttons=buttons, wait=500); r = {}; run = lambda k: (pg.evaluate(TICK % k), None)[1]; run(40)
            def feed(k): d = dump(k); pg.evaluate('([d, v]) => window.__set(d, v)', [base64.b64encode(d[:0x18000]).decode(), SR.video(d)]); run(12)
            for st in STEPS:
                if st.startswith('ShantaeMap'): pg.evaluate(st); run(3)
                elif st == 'dances': pg.evaluate("ShantaeMap.card('ways')"); pg.evaluate('onSelect()'); run(1)
                elif st in ('list', 'status', 'options'):
                    if st == 'list': pg.mouse.click(*SC.at(pg, SC.card(pg)['W'] / 2, 40)); run(1)                # the dance list closes on a tap
                    q = boxes(pg); k = 'gear' if st == 'options' else 'tab ' + st
                    if k not in q: continue
                    if st == 'options' and buttons == 100 and size[0] < size[1] * 1.6: pg.mouse.click(*SC.at(pg, *[q['tab status'][i] + q['tab status'][i + 2] / 2 for i in (0, 1)])); run(1); q = boxes(pg)      # the gear is the first tab's there
                    if k not in q: continue
                    pg.mouse.click(*SC.at(pg, q[k][0] + q[k][2] / 2, q[k][1] + q[k][3] / 2)); run(2)
                elif st == 'credits': feed('credits'); run(5)
                elif st == 'pad': f = SC.card(pg)['box']['field']; pg.mouse.click(*SC.at(pg, f[0] + f[2] / 2, f[1] + f[3] / 2)); run(1)
                elif st == 'title': pg.evaluate('onPadShut()'); feed('title')
                elif st == 'paused': feed('play'); pg.evaluate('window.__paused=true'); run(2)
                r[st] = (pg.evaluate(GRAB), pg.evaluate('_linkCard().view'), pg.evaluate('_linkCard().tab'))
            got.append(r); errs += pg.errs; pg.context.close()
        for st in got[1]: count += 1; ck(got[0].get(st) == got[1][st] and len(got[1][st][0]) > 1500, 'off, Link %dx%d buttons %d, %s: as before to the bit' % (size + (buttons, st)), (got[0].get(st, ('',) * 3)[1:], got[1][st][1:]))
        ck(got[0]['credits'][1] == 'card' and got[0]['pad'][1] == 'pad' and got[0]['title'][1] == 'quiet' and got[0]['options'][2] == 'options' and got[0]['list'][2] == 'list', 'the steps went where they should %dx%d' % size, {k: v[1:] for k, v in got[0].items()}); g = {}; [g.setdefault(v[0], []).append(k) for k, v in got[0].items()]; ck(len(g) == len(got[0]), 'the views are all different %dx%d' % size, [k for k in g.values() if len(k) > 1])
    return count


def same(old, what=''):
    """Off: nothing in the pages has moved. Both pages are on the same stepped clock, so the backdrop and every blink are too."""
    from playwright.sync_api import sync_playwright
    errs, count = [], 0; assert os.path.exists(old + '/link/link.js') and not os.path.exists(old + '/link/screen.js'), 'OLDASSETS: an app/assets from before 0.70'
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-accelerated-2d-canvas'])      # a canvas read often moves from the GPU's drawing to the CPU's, a shade apart
        if what != 'link': count += same_menu(b, old, errs)
        if what != 'menu': count += same_link(b, old, errs)
        b.close()
    print(count, 'pages compared'); ck(not real(errs), 'errors', real(errs)[:3])


def pics(out):
    from playwright.sync_api import sync_playwright
    os.makedirs(out, exist_ok=True); d = tempfile.mkdtemp(prefix='sdlook_'); P = pictures(d); L = Look(d); errs = []; NAMES = {'off': '1 Off', 'lcd': '2 LCD grid', 'crt': '3 CRT curved', 'crtflat': '4 CRT flat'}
    with sync_playwright() as p:
        b = p.chromium.launch(args=GL)
        for k, nm in NAMES.items():
            for what, pic, size in (('Game, 1920x1080', 'field', (1920, 1080)), ('Game at night, 1920x1080', 'night', (1920, 1080)), ('Game, Konkr 960x640', 'field', (960, 640))):
                a = P[pic][:, 20:236] if size == (960, 640) else P[pic]; Image.fromarray(plain(a, size) if k == 'off' else L.picture(a, size, k)).save('%s/%s - %s.png' % (out, what, nm))
            pg = link_page(b, (640, 480), 2, k); pg.wait_for_timeout(500); pg.screenshot(path='%s/Link screen, 1280x960 - %s.png' % (out, nm)); pg.context.close()
            pg = menu_page(b, (1920, 1080), 'pause', errs, "S.screen='%s';" % k); pick(pg, 'SETTINGS'); pick(pg, 'DISPLAY'); pick(pg, 'SCREEN LOOK', False); pg.wait_for_timeout(200); pg.screenshot(path='%s/Pause menu, 1920x1080 - %s.png' % (out, nm)); pg.close()
        b.close()
    L.p.stdin.close(); L.p.wait(10); shutil.rmtree(d)


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what not in ('top', 'view', 'link', 'sign', 'menu', 'even', 'same', 'pics'): sys.exit(__doc__)
    globals()[what](*sys.argv[2:])
    print('screen_look', ' '.join([what] + [os.path.basename(a.rstrip('/')) for a in sys.argv[2:]]), n, 'checks', 'PASS' if not bad else '%d FAILED' % len(bad)); sys.exit(bool(bad))
