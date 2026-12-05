"""Filming rig for the showcase reel: Dual's own core (duo_core.py) and the Link page (headless Chromium on a stepped clock), frame by
frame, 30 a second. WSL python3. Frames go to /home/claude/work/duo/film/<clip>/: g0000.png (the top screen: 256x144 WIDE VIEW, or
1920x1080 where the app draws its borders or a menu), l0000.png (the Link's canvas, 320x240), meta.json. duo_make.py puts them together."""
import base64, datetime, io, json, os, random, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/home/claude/work')
from duo_core import Core, ROOT, WORK, ROMF, ST
from lzss import lzss
from PIL import Image, ImageDraw
FILMS = WORK + '/film'; os.makedirs(FILMS, exist_ok=True)
VERSION = '0.51'
TW, TH = 1920, 1080
rom = open(ROMF, 'rb').read()
fonttiles = lzss(rom, 0x3964A3, 0x1800)[0][0x1000:0x1800]
T0 = datetime.datetime(2026, 11, 23, 20, 0, 0)

MOCK = """
try { localStorage.setItem('sd.tour', '1'); } catch (e) {}     // Dual 0.62: the Link screen's tour seen
var ROMALL = '%s', romBin = atob(ROMALL), FONT = '%s', V = '', mem = new Uint8Array(0x18000), live = false;
window.__cmds = [];
window.__push = function (d, v) { var b = atob(d); for (var i = 0; i < b.length; i++) mem[i] = b.charCodeAt(i); if (v) V = v; live = true; };
window.__thumbs = {}; window.__slots = [0, 0, 0, 0]; window.__ffOn = false; window.__panel = false;
window.Native = { dual: function () { return true; }, running: function () { return live; }, version: function () { return '%s'; },
  mem: function (spec) { var out = ''; spec.split(',').forEach(function (p) { var q = p.split(':'), wb = -1;
      if (/^w[0-7]$/.test(q[0])) { wb = +q[0][1]; q = q.slice(1); }
      var ad = parseInt(q[0], 16), n = q[1] ? +q[1] : 1;
      for (var k = 0; k < n; k++) { var a = (ad + k) & 0xFFFF, v = wb >= 0 ? mem[0x10000 + wb * 0x1000 + (a & 0xFFF)] : mem[a];
        out += ('0' + (v | 0).toString(16)).slice(-2); } }); return out; },
  video: function () { return V; }, font: function () { return FONT; },
  rom: function (off, len) { return off + len <= romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  slots: function () { return JSON.stringify(window.__slots.map(function (t, i) { return { n: i + 1, time: t }; })); },
  thumb: function (n) { return window.__thumbs[n] || ''; },
  saveSlot: function (n) { __cmds.push(['save', n]); return true; }, loadSlot: function (n) { __cmds.push(['load', n]); return true; },
  ff: function (m) { if (m === 0) window.__ffOn = false; else if (m === 1) window.__ffOn = true; else if (m === 2) window.__ffOn = !window.__ffOn; return window.__ffOn; },
  gbaMode: function () { return true; }, equip: function (i) { __cmds.push(['equip', i]); return mem[0xC39D] === 2 && mem[0xCA70 + i] > 0; },
  overlay: function () { return false; }, devUsed: function () { return false; }, input: function (s) { __cmds.push(['input', s]); },
  panelOn: function () { return %s; }, panel: function (o) { __cmds.push(['panel', o]); }, buttons: function () { return 100; },
  menu: function () { __cmds.push(['menu']); }, close: function () {} };
"""


# ---------- the app's borders (BezelTheme.java and GameView.drawBezels, for pictures that aren't WIDE VIEW)
class Theme:
    def __init__(self): self.area = None; self.tally = {}; self.cand = {}; self.n = 0; self.cur = None; self.locked = {}
    def sample(self, c, snap):
        if c.state() != 2: return
        key = (c.peek(0xCBFD), c.peek(0xC3EA) >> 7)                  # MainActivity.areaKey: the map id and day or night
        if key in self.locked: self.cur = self.locked[key]; return
        if key != self.area: self.area = key; self.tally = {}; self.cand = {}; self.n = 0
        t = build_theme(snap)
        if not t: return
        self.tally[t[0]] = self.tally.get(t[0], 0) + 1; self.cand.setdefault(t[0], t)
        if self.cur is None or self.n == 0: self.cur = t
        self.n += 1
        if self.n >= 12: self.locked[key] = self.cur = self.cand[max(self.tally, key=self.tally.get)]


def build_theme(v):
    lcdc, scy, scx, wy = v[0x4120], v[0x4121], v[0x4122], v[0x4123]
    if not lcdc & 0x80: return None
    mp = 0x1C00 if lcdc & 8 else 0x1800
    rows = min(18, wy // 8 if lcdc & 0x20 and wy < 144 else 18)
    def off(t, at): return (0x2000 if at & 8 else 0) + (t if lcdc & 0x10 else (256 + t if t < 128 else t)) * 16
    def cover(o):
        n = [0] * 4
        for y in range(8):
            for x in range(8): n[(v[o + y * 2] >> x & 1) | (v[o + y * 2 + 1] >> x & 1) << 1] += 1
        return 64 - max(n) + 16 if sum(1 for k in n if k) >= 2 else 0
    cnt, best, bn, pos, cov = {}, None, 0, None, {}
    for r in range(rows):
        for col in range(20):
            mx, my = ((scx >> 3) + col) & 31, ((scy >> 3) + r) & 31
            t, at = v[mp + my * 32 + mx], v[0x2000 + mp + my * 32 + mx]; o = off(t, at)
            if o not in cov: cov[o] = cover(o)
            if cov[o] < 24: continue
            k = (at & 15) << 8 | t; cnt[k] = cnt.get(k, 0) + 1
            if cnt[k] > bn: bn, best, pos = cnt[k], k, (mx & ~1, my & ~1)
    if best is None or bn < 4: return None
    def pal(p): return [tuple(v[0x4125 + (p * 4 + i) * 3 + j] for j in range(3)) for i in range(4)]
    im = Image.new('RGB', (16, 16)); pal0 = None
    for dy in range(2):
        for dx in range(2):
            mx, my = (pos[0] + dx) & 31, (pos[1] + dy) & 31; t, at = v[mp + my * 32 + mx], v[0x2000 + mp + my * 32 + mx]; cols = pal(at & 7); pal0 = pal0 or cols; o = off(t, at)
            for y in range(8):
                ry = 7 - y if at & 0x40 else y
                for x in range(8):
                    rx = 7 - x if at & 0x20 else x
                    im.putpixel((dx * 8 + x, dy * 8 + y), cols[(v[o + ry * 2] >> (7 - rx) & 1) | (v[o + ry * 2 + 1] >> (7 - rx) & 1) << 1])
    lum = lambda c: c[0] * 3 + c[1] * 6 + c[2]
    return best, im, max(pal0, key=lum), min(pal0, key=lum)


def top_screen(pic, theme=None):
    """The picture on the 1920x1080 panel as GameView draws it (nearest, square pixels), with the app's borders when it isn't 16:9."""
    w = pic.width; s = min(TW / w, TH / 144); gw, gh = round(w * s), round(144 * s)
    g = pic.resize((gw, gh), Image.NEAREST)
    if gw >= TW - 4: return g if g.size == (TW, TH) else g.resize((TW, TH), Image.NEAREST)
    im = Image.new('RGB', (TW, TH), (0, 0, 0)); x0 = (TW - gw) // 2
    th = theme.cur if theme else None
    if th:
        n = round(16 * s); b = th[1].resize((n, n), Image.NEAREST)
        for y in range(0, TH, n):
            for x in range(x0 % n - n, TW, n): im.paste(b, (x, y))
        im = im.point(lambda p: p * 95 // 255)                  # the app's 0xA0 black over it
    acc, shade = (th[2], th[3]) if th else ((232, 160, 248), (74, 36, 112))
    d = ImageDraw.Draw(im)
    for k, col in ((4, shade), (3, acc), (1, (0, 0, 0))): d.rectangle((round(x0 - k * s), 0, round(x0 + gw + k * s) - 1, TH), fill=col)
    im.paste(g, (x0, (TH - gh) // 2))
    return im


class LinkPage:
    """The Link page on a stepped clock. size and dpr as the screen gives them."""
    def __init__(self, browser, ls=None, size=(640, 480), dpr=2, panel=False, tab='world', start=T0, init=None):
        self.ctx = browser.new_context(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=dpr)
        self.pg = self.ctx.new_page(); self.errors = []; self.pg.on('pageerror', lambda e: self.errors.append(str(e)))
        self.pg.clock.install(time=start)
        if init: self.pg.add_init_script(init)               # e.g. a hook on what the page draws (duo_auto.py)
        self.pg.add_init_script(MOCK % (base64.b64encode(rom).decode(), base64.b64encode(fonttiles).decode(), VERSION, 'true' if panel else 'false'))
        kv = {'sd.tab': tab, 'sd.worldView': 'map', 'sd.mapZoom': 1}; kv.update(ls or {})
        self.pg.add_init_script('var __kv = %s; try { for (var k in __kv) if (localStorage.getItem(k) === null) localStorage.setItem(k, typeof __kv[k] === "string" && k === "raw" ? __kv[k] : JSON.stringify(__kv[k])); } catch (e) {}' % json.dumps(kv))
        self.pg.goto('file://' + ROOT + '/app/assets/link/index.html')
        self.pg.clock.pause_at(start + datetime.timedelta(seconds=2)); self.odd = 0
    def push(self, dump, snap=None): self.pg.evaluate('([d, v]) => __push(d, v)', [base64.b64encode(dump).decode(), base64.b64encode(snap).decode() if snap else ''])
    def step(self, ms=None):
        self.odd += 1; self.pg.clock.run_for(ms or (33 if self.odd % 3 else 34))
    def canvas(self):
        u = self.pg.evaluate("() => document.getElementById('c').toDataURL('image/png')"); return Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGB')
    def cmds(self): return self.pg.evaluate('() => { var c = __cmds; __cmds = []; return c; }')
    def ev(self, js, *a): return self.pg.evaluate(js, *a)
    def close(self): self.ctx.close()


class Rig:
    def __init__(self, browser, core, clip, ls=None, tab='world', still=.5, prewarm=None, start=T0, title='', init=None):
        self.c = core; self.clip = clip; self.dir = os.path.join(FILMS, clip); shutil.rmtree(self.dir, ignore_errors=True); os.makedirs(self.dir)
        self.n = 0; self.taps = []; self.drags = []; self.marks = {}; self.theme = Theme(); self.gf = 0; self.sel = False; self.queue = []
        self.p = LinkPage(browser, ls, tab=tab, start=start, init=init); self.title = title; self.held = None
        self.snap = core.snap()

    # ---------- the game and the page together
    def game(self, keys, frames=2):
        """the game's frames, with what the app does around them: Select tells the page, the page's own inputs and equips reach the game"""
        c = self.c
        for _ in range(frames):
            for q in self.p.cmds() if self.gf % 2 == 0 else ():
                if q[0] == 'equip' and c.state() == 2 and c.peek(0xCA70 + q[1]) > 0: c.poke(0xCA84, q[1])
                elif q[0] == 'input': self.queue += [[int(v) for v in s.split(':')] for s in q[1].split(',')]
            k = keys or ''
            s = 'E' in k and 'T' not in k
            if s and not self.sel and c.state() == 2: self.p.ev('() => { window.onSelect && onSelect() }')
            self.sel = s
            if self.queue:
                b, _n = self.queue[0]; k += ''.join(ch for ch, i in {'B': 0, 'E': 2, 'T': 3, 'U': 4, 'D': 5, 'L': 6, 'R': 7, 'A': 8}.items() if b >> i & 1)
                self.queue[0][1] -= 1
                if self.queue[0][1] <= 0: self.queue.pop(0)
            c.run(1, k); self.gf += 1
            if self.gf % 10 == 0: self.snap = c.snap(); self.theme.sample(c, self.snap)      # 6 times a second, as the app
    def warm(self, seconds=3, keys='', ms=100):
        """before filming: the page reads the room (the game stands still unless keys are given)"""
        self.snap = self.c.snap()
        for _ in range(int(seconds * 1000 / ms)):
            if keys: self.game(keys, 2)
            self.p.push(self.c.dump(), self.snap); self.p.step(ms); self.p.pg.wait_for_timeout(15)
    def top(self):
        """the top screen's picture, as a small one where it's WIDE VIEW"""
        pic = self.c.pic()
        return pic if pic.width == 256 else top_screen(pic, self.theme)
    def frame2(self, a, b):
        """one film frame whose two game frames have their own buttons"""
        self.game(a, 1); self.game(b, 1); self.p.push(self.c.dump(), self.snap); self.p.step(); self.shoot(self.top())
    def frame(self, keys='', steps=2):
        self.game(keys, steps)
        self.p.push(self.c.dump(), self.snap); self.p.step()
        self.shoot(self.top())
    def shoot(self, top, link=None):
        k = '%04d' % self.n
        top.save(os.path.join(self.dir, 'g%s.png' % k), compress_level=1); (link or self.p.canvas()).save(os.path.join(self.dir, 'l%s.png' % k), compress_level=1)
        if self.held: self.drags.append((self.n, self.held[0], self.held[1]))
        self.n += 1
    def film(self, keys, steps=2):
        """keys: a list, one entry a film frame, or (n, 'keys')"""
        if isinstance(keys, tuple): keys = [keys[1]] * keys[0]
        for k in keys: self.frame(k, steps)

    # ---------- a finger on the Link (page pixels 0-319, 0-239)
    def tap(self, x, y):
        self.taps.append((self.n, x * 2, y * 2)); self.p.pg.mouse.move(x * 2, y * 2); self.p.pg.mouse.down(); self.p.pg.mouse.up()
    def down(self, x, y): self.held = (x * 2, y * 2); self.p.pg.mouse.move(x * 2, y * 2); self.p.pg.mouse.down()
    def move(self, x, y): self.held = (x * 2, y * 2); self.p.pg.mouse.move(x * 2, y * 2, steps=2)
    def up(self):
        self.p.pg.mouse.up(); self.held = None
    def mark(self, name): self.marks[name] = self.n
    def done(self, **meta):
        json.dump(dict(frames=self.n, taps=self.taps, drags=self.drags, marks=self.marks, errors=self.p.errors, **meta), open(os.path.join(self.dir, 'meta.json'), 'w'))
        print(self.clip, self.n, 'frames', round(self.n / 30, 1), 's', 'errors', self.p.errors[:2], flush=True); self.p.close()


# ---------- finding a way with the pad: try buttons from here, take them back, keep the best (a run the pad could have played)
def plan(c, film, score, options, n=7, look=4, samples=40, seed=3, change=2.0, tail=10):
    """Random tries over the real game: a list of button strings, one a film frame (2 game frames). Leaves the game where it was.
    options: U D L R A B held; A alone or with a direction = a jump (pressed anew); W = a whip (B pressed anew)."""
    rnd = random.Random(seed); out = []; start = c.mark(); prev = None; last = ''
    while len(out) < film:
        here = c.mark(); cands = [prev[1:] + [rnd.choice(options)]] if prev else []
        cands += [[o] * look for o in options]
        while len(cands) < samples: cands.append([rnd.choice(options) for _ in range(look)])
        best = None
        for cb in cands:
            c.back(here); s0 = 0
            for k in cb:
                for q in chunk(k, n): c.run(2, q)
                s0 += score(c) * 0.2
            if tail: c.run(tail)
            s = score(c) + s0 - change * sum(1 for a, b in zip([last] + cb, cb) if a[:1] != b[:1])
            if best is None or s > best[0]: best = (s, cb)
        c.back(here); prev = best[1]; last = best[1][0]
        for q in chunk(last, n): c.run(2, q); out.append(q)
    c.back(start)
    return out[:film]


def chunk(k, n):
    """n film frames of one choice; a jump is let go first, so it's a new press"""
    d = k.replace('W', '').replace('A', '')
    if 'W' in k: return [d, d + 'B', d + 'B'] + [d] * (n - 3)
    if 'A' in k: return [d] + [d + 'A'] * (n - 1)
    return [d] * n


# ---------- the app's pause menu (assets/menu) and SINGLE SCREEN's panel, for the two clips that show them
class Menu:
    """The pause menu on the top screen, its page on a stepped clock; the pad's presses as MainActivity passes them on"""
    def __init__(self, browser):
        sets = dict(aspect='square', bezels=True, wideView=True, viewRows='144', integer=False, color='lcd', touch='auto', padOpacity=70, split='auto', swap=False, gap=0, side=False,
                    useExternal=True, layout='second', linkButtons=100, skipLauncher=False, audio=True, gbaMode=True, overclock=True, allSprites=True, stats=False, music=True, musicSrc='game', devUnlock=False)
        self.ctx = browser.new_context(viewport={'width': 833, 'height': 468}, device_scale_factor=2.30625); self.pg = self.ctx.new_page(); self.errors = []
        self.pg.on('pageerror', lambda e: self.errors.append(str(e))); self.pg.clock.install(time=T0)
        self.pg.add_init_script("""var S = %s; window.__set = []; window.__resumed = 0;
window.Host = { info: function () { return JSON.stringify({ version: '%s', mode: 'pause', recomp: false, rom: { present: true, ok: true, crc: 'e994b59b' }, auto: true, assets: true, settings: S, screens: { how: 'external' }, linkShown: true,
    slots: [1, 2, 3, 4].map(function (n) { return { n: n, time: 0 }; }) }); }, font: function () { return '%s'; }, thumb: function () { return ''; }, binds: function () { return '[]'; },
  set: function (k, v) { __set.push([k, v]); S[k] = v === 'true' ? true : v === 'false' ? false : v; }, resume: function () { __resumed++; }, titleMusic: function () { return false; } };""" % (json.dumps(sets), VERSION, base64.b64encode(fonttiles).decode()))
        self.pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); self.pg.clock.pause_at(T0 + datetime.timedelta(seconds=2))
    def open(self): self.pg.evaluate("() => show('pause')")
    def press(self, k): self.pg.evaluate('k => pad(k)', k)
    def step(self): self.pg.clock.run_for(33)
    def pic(self):
        u = self.pg.evaluate("() => document.getElementById('c').toDataURL('image/png')"); return Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGB').resize((TW, TH), Image.NEAREST)
    def close(self): self.ctx.close()


PW, AW, AH = 1440, round(1080 * 26 / 320), round(1080 * 44 / 320)                  # PanelGeom, at 1920x1080
def ease(x): return 1 - (1 - x) ** 2                                             # Android's DecelerateInterpolator
def arrow(t):
    """PanelArrow.onDraw"""
    a = Image.new('RGBA', (AW, AH), (0, 0, 0, 0)); d = ImageDraw.Draw(a); u = max(1, round(AW / 13)); al = int(255 * (0.55 + 0.30 * t)); ink, gold = (0, 0, 0, al), (248, 208, 104, al)
    d.rectangle((u, 0, AW, AH), fill=ink); d.rectangle((0, u, u, AH - u), fill=ink); cx, cy = AW / 2, AH / 2
    for i in range(-4, 5):
        n = 5 - abs(i); y = round(cy + (i - 0.5) * u); x0 = round(cx - 2.5 * u if t > 0.5 else cx + 2.5 * u - n * u); d.rectangle((x0, y, x0 + n * u - 1, y + u - 1), fill=gold)
    return a
def single(top, t, panel):
    """SINGLE SCREEN: the game, the panel t of the way in (panel: the page's canvas), the arrow on its edge"""
    s = top.convert('RGBA'); px = TW - round(PW * t)
    if t > 0 and panel is not None:
        p = Image.new('RGB', (PW, TH), (0, 0, 0)); p.paste(panel.resize((panel.width * 4, panel.height * 4), Image.NEAREST), (0, 0)); s.paste(p, (px, 0))
    s.alpha_composite(arrow(t), (px - AW, (TH - AH) // 2)); return s.convert('RGB')
def disc(im, x, y, age, held=False):
    """a finger, as duo_make.py draws it on the Link"""
    t = 0 if held else age / 11
    if t >= 1: return im
    o = Image.new('RGBA', im.size, (0, 0, 0, 0)); r = 26 + 30 * t; a = int(210 * (1 - t))
    ImageDraw.Draw(o).ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a // 2), outline=(255, 255, 255, a), width=5)
    return Image.alpha_composite(im.convert('RGBA'), o).convert('RGB')

def with_browser(fn):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        try: return fn(b)
        finally: b.close()
