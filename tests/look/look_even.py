"""look_even.py - is a SCREEN LOOK's light even? One file, the same in every Dual with the look; each app's own look test runs it on the app's own drawing code.

Two faults hide in a whole picture's light, and in its spectrum too, so this looks closer, at a test card made up here (nothing from a game):
  patches   eleven flat ones, greys and colours. Each must come out as bright as it went in. A CRT line that swells where the picture is bright carries
            more light with its width: pale patches came out up to 27% too bright and near-black ones 17% too dark, and the picture's average was right.
  lines     flat grey beside them. Each dark line must take as much light as the next. A shader that asks whether the MIDDLE of a screen pixel lies in
            the line loses lines wherever the scale isn't a whole number: at 3.4 to 1 the weakest had a fifth of the strongest's, and at exactly 3 to 1
            there were none.
Koudelka Dual 0.14 found both (PSX/Kouldelka/koudelka-dual/tests/look); Dual Playbook 05, "Screen look"."""
import base64, io
import numpy as np

KINDS = ('lcd', 'crt', 'crtflat')                                  # LCD grid, CRT on curved glass, CRT flat
COLOURS = [(v, v, v) for v in (24, 48, 80, 120, 160, 192, 224, 248)] + [(160, 64, 32), (48, 80, 160), (64, 160, 80)]
PALE = (6, 7)                                                      # no pattern gives these back whole: its lit parts can't be brighter than the screen
GREY = 144
SCREENS = {'Pocket Duo, Thor': (1920, 1080), 'Pocket Duo below': (1280, 960), 'Thor below': (1240, 1080), 'Konkr': (960, 640), 'Surface Duo': (1350, 1800), 'Pocket S': (2560, 1440)}


def boxes(w, h):
    """the patches, x y w h: two columns each side of the middle, which stays grey from top to bottom, and no further out than the middle half: the curved
    glass darkens only its rim"""
    return [(w * x // 100, h * y // 100, w * 11 // 100, h * 16 // 100) for y in (25, 42, 59) for x in (25, 36, 53, 64)][:len(COLOURS)]


def card(w, h):
    a = np.full((h, w, 3), GREY, np.uint8)
    for c, (x, y, bw, bh) in zip(COLOURS, boxes(w, h)): a[y:y + bh, x:x + bw] = c
    return a


def place(size, w, h, integer=False):
    """where a w x h picture stands on a screen: x, y, width, height (the apps' own rule, by the test's own sums)"""
    W, H = size; s = min(W / w, H / h); s = int(s) if integer and s >= 1 else s; r = lambda v: int(np.floor(v + .5)); x, y = (W - w * s) / 2, (H - h * s) / 2
    return r(x), r(y), r(x + w * s) - r(x), r(y + h * s) - r(y)


def lin(a): a = np.asarray(a) / 255.; return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)      # light, by a screen's own curve


def alike(g, n, rim=0):
    """g: the light of each screen row over n equal rows of a flat picture, its rim (a share of it at each end) left out. The light its dark lines take, the
    least over the most (none at all: 0), and the darkest screen row over the brightest"""
    h = n / len(g); a, b = int(len(g) * rim), len(g) - int(len(g) * rim); top = g[a:b].max(); d = np.concatenate([[0], np.cumsum(1 - g / top)]) * h; at = np.arange(len(g) + 1) * h; r = 0
    for off in (0, h / 4, h / 2):                                  # near 3 to 1 a line lies half a screen pixel into its row
        e = np.arange(n) + .5 + off; s = np.diff(np.interp(e[(e >= a * h) & (e <= b * h)], at, d)); r = max(r, s.min() / s.max() if s.max() > .01 else 0)
    return float(r), float(g[a:b].min() / top)


def read(p, w, h, kind, shown=None):
    """What the screen shows of a w x h card. p: the picture's own part of the screen, height x width x 3 bytes; shown(card): how the app shows it with no
    look, where that isn't the card itself. {'patches': light over the plain patch's, 'rows': (alike, darkest), 'columns': the same}"""
    H, W = p.shape[:2]; l = lin(p); y = l @ [.2126, .7152, .0722]; was = lin(shown(card(w, h)) if shown else card(w, h)) @ [.2126, .7152, .0722]; r = []
    for a, b, bw, bh in boxes(w, h):                               # weighed out softly to the edges, so a cut line or stripe there doesn't count
        x0, x1, y0, y1 = (int(round(v)) for v in ((a + 2) * W / w, (a + bw - 2) * W / w, (b + 2) * H / h, (b + bh - 2) * H / h)); wx, wy = np.hanning(x1 - x0 + 2)[1:-1], np.hanning(y1 - y0 + 2)[1:-1]
        r.append(float(wy @ y[y0:y1, x0:x1] @ wx / wx.sum() / wy.sum() / was[b + 3, a + 3]))
    g = l.mean(2)                                                  # red, green and blue alike: the coloured stripes cancel out
    return {'patches': r, 'rows': alike(g[:, W // 2 - 9:W // 2 + 9].mean(1), h, .15 if kind == 'crt' else 0), 'columns': alike(g[H // 50:H // 5].mean(0), w) if kind == 'lcd' else (1., 0.)}


def same(ck, what, p, w, h, shown=None):
    """with no look the card is on the screen as it is, or the light below is measured against the wrong thing"""
    r = read(p, w, h, '', shown)['patches']; ck(max(abs(v - 1) for v in r) < .01, '%s, %dx%d: no look, the card as it is' % (what, w, h), [round(v, 3) for v in r])


def judge(ck, what, p, w, h, kind, shown=None):
    """ck(right, what, more) for each thing that must hold, and a line of numbers"""
    r = read(p, w, h, kind, shown); px = min(p.shape[1] / w, p.shape[0] / h); mid = [v for i, v in enumerate(r['patches']) if i not in PALE]; pale = [r['patches'][i] for i in PALE]; what = '%s, %dx%d, %s' % (what, w, h, kind)
    print('%-51s %5.2f to 1  patches %.2f to %.2f, pale %.2f %.2f  %s' % (what, px, min(mid), max(mid), *pale, 'rows %.2f (%.2f)' % r['rows'] + ('  columns %.2f (%.2f)' % r['columns'] if kind == 'lcd' else '')), flush=True)
    ck(min(mid) >= .94 and max(mid) <= 1.06, what + ': every patch as bright as without', [round(v, 2) for v in r['patches']]); ck(min(pale) >= .8 and max(pale) <= 1.06, what + ': the pale patches', [round(v, 2) for v in pale])
    none = px < 3 and r['rows'][1] > .98                           # a CRT's at 2 to 1: too small for lines, and no trace of any
    ck(none or r['rows'][0] >= (.9 if px >= 3 else .8), what + ': its lines alike, across', r['rows'])      # faint under 3 to 1: rounding to a colour value is a tenth of them
    ck(r['columns'][0] >= .8, what + ': its lines alike, down', r['columns'])                              # fainter still, and the stripes' own ripple is in it
    if px >= 3: ck(r['rows'][1] <= .8, what + ': its lines there', r['rows'])
    return r


PUT = """([b64, w, h]) => { const s = atob(b64), t = document.createElement('canvas'); t.width = w; t.height = h; const x = t.getContext('2d'), d = x.createImageData(w, h);
for (let i = 0, k = 0; i < s.length; i += 3) { d.data[k++] = s.charCodeAt(i); d.data[k++] = s.charCodeAt(i + 1); d.data[k++] = s.charCodeAt(i + 2); d.data[k++] = 255; } x.putImageData(d, 0, 0);
const c = document.getElementById('c'), y = c.getContext('2d'); y.imageSmoothingEnabled = false; y.drawImage(t, 0, 0, c.width, c.height); }"""


def pages(ck, browser, js, name, sizes, show='show(c)', canvas=1):
    """The pages' side: the app's own screen.js (its object: name) over a canvas as large as each page's. sizes: {what: (page's own pixels w, h, screen w, h)};
    show: how the page calls it, with c its canvas and w, h its own pixels; canvas: how many of its canvas's pixels to one of its own"""
    from PIL import Image
    for what, (w, h, W, H) in sizes.items():
        pg = browser.new_page(viewport={'width': W, 'height': H}); shot = lambda: np.array(Image.open(io.BytesIO(pg.screenshot())).convert('RGB'))
        pg.set_content('<style>body{margin:0}canvas{position:fixed;left:0;top:0}</style><canvas id="c" width="%d" height="%d" style="width:%dpx;height:%dpx;image-rendering:pixelated"></canvas>' % (w * canvas, h * canvas, W, H))
        pg.add_script_tag(path=js); pg.evaluate(PUT, [base64.b64encode(card(w, h).tobytes()).decode(), w, h]); same(ck, what, shot(), w, h)
        for k in KINDS: pg.evaluate("([k, w, h]) => { const c = document.getElementById('c'); %s.set(k); %s.%s; }" % (name, name, show), [k, w, h]); judge(ck, what, shot(), w, h, k)
        pg.close()
