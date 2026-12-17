"""Filming rig for the showcase reel: Dual's own core (duo_core.py) and the Link page (headless Chromium on a stepped clock), frame by
frame, 30 a second. WSL python3. Frames go to /home/claude/work/duo/film/<clip>/: g0000.png (the top screen: 256x144 WIDE VIEW, or
1920x1080 where the app draws its borders or a menu), l0000.png (the Link's canvas, 320x240), meta.json. duo_make.py puts them together."""
import base64, datetime, io, json, math, os, random, re, shutil, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/home/claude/work')
from duo_core import Core, ROOT, WORK, ROMF, ST
from lzss import lzss
from PIL import Image, ImageDraw
FILMS = WORK + '/film'; os.makedirs(FILMS, exist_ok=True)
VERSION = '0.63'
TW, TH = 1920, 1080
rom = open(ROMF, 'rb').read()
fonttiles = lzss(rom, 0x3964A3, 0x1800)[0][0x1000:0x1800]
T0 = datetime.datetime(2026, 12, 10, 20, 0, 0)

# what the page writes on its canvas, with where (playthrough.py's hook): [text, x, y, scale] since the canvas was last cleared
HOOK = r"""(function () {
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
})();"""

# the menu's words since its sky was last drawn (savestatetest.py's hook): the sky is one picture at 0,0
MENU_HOOK = r"""(function () {
  window.__frame = [];
  var di = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function (im) {
    var c = this.canvas;
    if (c && c.id === 'c' && arguments.length === 3 && arguments[1] === 0 && arguments[2] === 0 && im.width === c.width && im.height === c.height) window.__frame = [];
    return di.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__frame.push([String(s), x, y, sc || 1]); return t.apply(this, arguments); };
  } });
})();"""

MOCK = """
try { if (%s) localStorage.setItem('sd.tour', '1'); else localStorage.removeItem('sd.tour'); } catch (e) {}     // Dual 0.62: the Link screen's tour seen, or not yet
var ROMALL = '%s', romBin = atob(ROMALL), FONT = '%s', V = '', mem = new Uint8Array(0x18000), live = false;
window.__cmds = [];
window.__push = function (d, v) { var b = atob(d); for (var i = 0; i < b.length; i++) mem[i] = b.charCodeAt(i); if (v) V = v; live = true; };
window.__thumbs = {}; window.__slots = [0, 0, 0, 0]; window.__ffOn = false; window.__panel = false; window.__buttons = 100;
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
  saveSlot: function (n) { if (window.__lastPic) { __slots[n - 1] = Date.now(); __thumbs[n] = __lastPic; } __cmds.push(['save', n]); return true; },   // the frame as it was tapped, when the rig gave it
  loadSlot: function (n) { __cmds.push(['load', n]); return true; },
  ff: function (m) { if (m === 0) window.__ffOn = false; else if (m === 1) window.__ffOn = true; else if (m === 2) window.__ffOn = !window.__ffOn; return window.__ffOn; },
  gbaMode: function () { return true; }, equip: function (i) { __cmds.push(['equip', i]); return mem[0xC39D] === 2 && mem[0xCA70 + i] > 0; },
  overlay: function () { return false; }, devUsed: function () { return false; }, input: function (s) { __cmds.push(['input', s]); },
  panelOn: function () { return %s; }, panel: function (o) { __cmds.push(['panel', o]); }, buttons: function () { return window.__buttons; },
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
    """The Link page on a stepped clock. size and dpr as the screen gives them. toured: the Link's own tour already seen (it
    starts by itself after 3 s of play otherwise)."""
    def __init__(self, browser, ls=None, size=(640, 480), dpr=2, panel=False, tab='world', start=T0, init=None, toured=True):
        self.ctx = browser.new_context(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=dpr)
        self.pg = self.ctx.new_page(); self.errors = []; self.pg.on('pageerror', lambda e: self.errors.append(str(e)))
        self.pg.clock.install(time=start)
        self.pg.add_init_script(HOOK)                        # what the page draws, and where (finding buttons by their words)
        if init: self.pg.add_init_script(init)
        self.pg.add_init_script(MOCK % ('true' if toured else 'false', base64.b64encode(rom).decode(), base64.b64encode(fonttiles).decode(), VERSION, 'true' if panel else 'false'))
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
    def words(self): return self.ev('() => window.__frame || []')
    def word(self, text, after=None, nth=0):
        """the middle of a word the page drew on its last frame (page pixels); after: only words drawn after that one"""
        ws = self.words(); i0 = 0
        if after is not None:
            i0 = next(i for i, w in enumerate(ws) if w[0] == after) + 1
        hits = [w for w in ws[i0:] if w[0] == text]
        if len(hits) <= nth: raise RuntimeError('%r is not on the Link (%s)' % (text, ' | '.join(w[0] for w in ws)[:400]))
        t, x, y, s = hits[nth]; return round(x + len(t) * 4 * s), round(y + 4 * s)
    def tour(self): return self.ev('() => window._linkTour ? _linkTour() : null')
    def close(self): self.ctx.close()


def glyphs(text, scale, rgb):
    """the game's font as RomGfx.text draws it: a glyph's colours 1 and 2 in one colour, 8x8 a letter, at a whole scale"""
    im = Image.new('RGBA', (8 * len(text), 8), (0, 0, 0, 0)); px = im.load()
    for k, ch in enumerate(text):
        if ord(ch) <= 0x20 or ord(ch) >= 0x80: continue
        o = ord(ch) * 16
        for y in range(8):
            lo, hi = fonttiles[o + y * 2], fonttiles[o + y * 2 + 1]
            for x in range(8):
                if (lo >> (7 - x) & 1) | (hi >> (7 - x) & 1) << 1 in (1, 2): px[k * 8 + x, y] = tuple(rgb) + (255,)
    return im.resize((im.width * scale, 8 * scale), Image.NEAREST)


def osd(top, text):
    """GameView.drawOsd on the 1920x1080 top screen: centred near the picture's top, the game's font in the app's gold on 75% black"""
    s = max(1, round(TH / 200)); tw = (len(text) * 8 + 8) * s; x, y = (TW - tw) // 2, 12 * s
    im = top.convert('RGBA'); box = Image.new('RGBA', (tw, 12 * s), (0, 0, 0, 0xC0)); im.alpha_composite(box, (x, y))
    t = glyphs(text, s, (0xF8, 0xD0, 0x68)); im.alpha_composite(t, (x + 4 * s, y + 2 * s)); return im.convert('RGB')


def png_url(im):
    b = io.BytesIO(); im.save(b, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()


# ---------- RetroAchievements' cards over the game (0.61: Ra's ui.card, GameView.showCard / drawCard)
CARD_FRAMES = 135                                          # GameView.CARD_MS, 4500 ms at 30 a second
PLAIN = {'‘': "'", '’': "'", '`': "'", '´': "'", '“': '"', '”': '"', '–': '-', '—': '-', '−': '-',
         '_': '-', '=': '-', '~': '-', '[': '(', '{': '(', '<': '(', ']': ')', '}': ')', '>': ')', '|': '/', '&': ' and ', '@': ' at ',
         '…': '...', '×': 'x', 'ß': 'ss', 'æ': 'ae', 'Æ': 'AE', 'ø': 'o', 'Ø': 'O', '\t': ' ', '\n': ' ', '\r': ' '}
def plain(s):
    """Ra.plain: RetroAchievements' words in the game's letters (accents off, the font's own quotes, dashes and brackets, & as "and")"""
    o = []
    for ch in unicodedata.normalize('NFD', s or ''):
        if unicodedata.category(ch) == 'Mn': continue
        if 'a' <= ch <= 'z' or 'A' <= ch <= 'Z' or '0' <= ch <= '9' or ch in ".,/':;-%!?\"()+#$ ": o.append(ch)
        else: o.append(PLAIN.get(ch, ''))
    return re.sub(' +', ' ', ''.join(o)).replace(' ,', ',').replace(' .', '.').strip()
def lines_of(s, n):
    """CardLayout.lines: words to lines of at most n letters, as many as it takes (a longer word cut into pieces)"""
    out, line = [], ''
    for w in s.strip().split(' '):
        if not w: continue
        while len(w) > n:
            if line: out.append(line); line = ''
            out.append(w[:n]); w = w[n:]
        t = line + ' ' + w if line else w
        if len(t) <= n: line = t; continue
        out.append(line); line = w
    if line: out.append(line)
    return out
def cut_lines(out, n, most):
    """CardLayout.cut: at most `most` lines, the last ending "..." (still n letters at most) if any were left out"""
    if len(out) <= most: return out
    out = out[:most]; last = out[-1]
    if len(last) + 3 > n: last = last[:max(0, n - 3)].strip()
    return out[:-1] + [last + '...']
def wrap_cols(s, n, most): return cut_lines(lines_of(s, n), n, most)       # CardLayout.wrapCols (GameView.wrapCols before 0.64)
def wrap_head(s, n):
    """CardLayout.wrapHead: one line if it fits, else broken after its colon, each part by its words"""
    one = lines_of(s, n); c = s.find(': ')
    if len(one) < 2 or c < 0: return one
    return lines_of(s[:c + 1], n) + lines_of(s[c + 2:], n)
def card_layout(head, title, desc, picture, view_w):
    """CardLayout (0.64), in game pixels: the heading never cut (up to 2 lines beside the picture; across the top, above it, where
    that won't do; the card wider for a word too long), the title 2 lines and the words 3. 0.61-0.63 gave the heading 1 line"""
    MAX_W, MARGIN, PAD, LETTER, STEP, IMG, GAP = 236, 4, 5, 8, 9, 32, 5
    cw = min(view_w - 2 * MARGIN, MAX_W); longest = max([len(s) for s in head.strip().split(' ')] + [0])
    if 2 * PAD + longest * LETTER > cw: cw = min(view_w - 2, 2 * PAD + longest * LETTER)
    def cols(room): return max(8, int(math.floor(room / LETTER + 1e-3)))
    full = cols(cw - 2 * PAD); side = cols(cw - 2 * PAD - IMG - GAP) if picture else full
    hl = wrap_head(head, side); top = bool(picture) and (len(hl) > 2 or longest > side)
    if top: hl = wrap_head(head, full)
    hl = cut_lines(hl, full if top else side, 3); tl, dl = wrap_cols(title, side, 2), wrap_cols(desc, side, 3)
    text_x = PAD + (IMG + GAP if picture else 0); below = len(tl) + len(dl); img = IMG if picture else 0
    h = (2 * PAD + len(hl) * STEP + max(below * STEP - 1, img)) if top else 2 * PAD + max((len(hl) + below) * STEP - 1, img)
    return dict(w=cw, h=h, head_x=PAD if top else text_x, text_x=text_x, img_y=PAD + (len(hl) * STEP if top else 0), hl=hl, tl=tl, dl=dl, top=top)
def jround(v): return int(math.floor(v + 0.5))           # Java's Math.round
def card(top, c):
    """GameView.drawCard as 0.64 draws it on the 1920x1080 top screen: one game pixel is 7.5 (the picture is 144 high, WIDE VIEW or
    not), so the view is 256 game pixels wide; CardLayout's card (236 wide here) at the top of the picture, the launcher's night at
    0xE0 with a gold edge, RA's picture (32 game pixels, smooth) at its left, the heading in lilac (2 lines beside the picture on
    this screen), the title in yellow, the words in white, in the game's letters.
    c: (head, title, desc, picture file or None), as showCard keeps them. Returns the picture and the lines drawn."""
    head, title, desc, image = c
    im = top.convert('RGBA'); px = TH / 144
    bm = Image.open(image).convert('RGBA') if image else None
    L0 = card_layout(head, title, desc, bm is not None, TW / px)
    w, h, step = L0['w'] * px, L0['h'] * px, 9 * px
    m = min(4 * px, (TW - w) / 2); left = max(m, min(TW / 2 - w / 2, TW - m - w)); y0 = 4 * px      # the picture's top is the panel's
    L, T, R, B = jround(left), jround(y0), jround(left + w), jround(y0 + h); k = jround(px)
    o = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(o); d.rectangle((L, T, R - 1, B - 1), fill=(0x18, 0x0A, 0x28, 0xE0))
    im = Image.alpha_composite(im, o); d = ImageDraw.Draw(im)
    for r in ((L, T, R - 1, T + k - 1), (L, B - k, R - 1, B - 1), (L, T, L + k - 1, B - 1), (R - k, T, R - 1, B - 1)): d.rectangle(r, fill=(0xF8, 0xC0, 0x48, 255))
    if bm: s = jround(32 * px); im.alpha_composite(bm.resize((s, s), Image.BILINEAR), (jround(left + 5 * px), jround(y0 + L0['img_y'] * px)))
    y = y0 + 5 * px
    for lines, rgb, x in ((L0['hl'], (0xB0, 0x70, 0xE8), left + L0['head_x'] * px), (L0['tl'], (0xF8, 0xE0, 0x70), left + L0['text_x'] * px),
                          (L0['dl'], (0xF8, 0xF0, 0xE0), left + L0['text_x'] * px)):
        for s in lines:
            for i, ch in enumerate(s):                     # RomGfx.text: each letter's own rectangle, nearest
                if ord(ch) <= 0x20 or ord(ch) >= 0x80: continue
                x0, x1, ya, yb = jround(x + i * 8 * px), jround(x + (i + 1) * 8 * px), jround(y), jround(y + 8 * px)
                g = glyphs(ch, 1, rgb).resize((x1 - x0, yb - ya), Image.NEAREST); im.alpha_composite(g, (x0, ya))
            y += step
    return im.convert('RGB'), L0['hl'] + L0['tl'] + L0['dl']


class Rig:
    def __init__(self, browser, core, clip, ls=None, tab='world', still=.5, prewarm=None, start=T0, title='', init=None, toured=True):
        self.c = core; self.clip = clip; self.dir = os.path.join(FILMS, clip); shutil.rmtree(self.dir, ignore_errors=True); os.makedirs(self.dir)
        self.n = 0; self.taps = []; self.drags = []; self.marks = {}; self.theme = Theme(); self.gf = 0; self.sel = False; self.queue = []
        self.p = LinkPage(browser, ls, tab=tab, start=start, init=init, toured=toured); self.title = title; self.held = None
        self.snap = core.snap(); self.fast = False; self.osd = None; self.slots = {}; self.log = []
        self.trace = []; self.said = []                    # each frame: the game (state, x, y, room) and the Link's words, for checking without looking
        self.cards = []; self.card = None; self.carded = []  # RetroAchievements' cards waiting, the one up (and its last frame), what each frame showed

    # ---------- RetroAchievements' cards: Ra's ui.card -> GameView.showCard (at most 8 wait), each up for 4.5 s in turn, and its
    # time runs on under the pause menu (only leaving the game drops them)
    def show_card(self, head, title, desc, image=None):
        if len(self.cards) < 8: self.cards.append((plain(head).upper(), plain(title), plain(desc), image))
        self.log.append(('card', plain(title), self.n))
    def card_now(self):
        if self.card is None or self.n >= self.card[1]: self.card = (self.cards.pop(0), self.n + CARD_FRAMES) if self.cards else None
        return self.card[0] if self.card else None

    # ---------- save slots, as MainActivity's LinkBridge keeps them (slotN.st and the whole frame as slotN.png)
    def slot(self, n, state, when, pic=None):
        """a slot filled beforehand: its state file, its picture (the frame there, or pic) and its time (page ms)"""
        self.slots[n] = state
        if pic is None:
            here = self.c.mark(); self.c.load(state); self.c.run(2); pic = self.c.pic(); self.c.back(here)
        self.p.ev('([n, t, u]) => { window.__slots[n - 1] = t; window.__thumbs[n] = u; }', [n, when, png_url(pic)])
    def save_slot(self, n):
        """LinkBridge.saveSlot: the state and the whole frame (the page had the picture at once if the rig gave it __lastPic)"""
        f = os.path.join(self.dir, 'slot%d.st' % n); self.c.save(f); self.slots[n] = f
        self.p.ev('([n, u]) => { if (!window.__lastPic) { window.__slots[n - 1] = Date.now(); window.__thumbs[n] = u; } window.__lastPic = null; }', [n, png_url(self.c.pic())])
        self.log.append(('saved', n, self.n))
    def load_slot(self, n):
        self.c.load(self.slots[n]); self.snap = self.c.snap(); self.osd = ('LOADED SLOT %d' % n, self.n + 45)       # GameView: 1.5 s
        self.log.append(('loaded', n, self.n))

    # ---------- the game and the page together
    def game(self, keys, frames=2):
        """the game's frames, with what the app does around them: Select tells the page, the page's own inputs and equips reach the game"""
        c = self.c
        for _ in range(frames):
            for q in self.p.cmds() if self.gf % 2 == 0 else ():
                if q[0] == 'equip' and c.state() == 2 and c.peek(0xCA70 + q[1]) > 0: c.poke(0xCA84, q[1])
                elif q[0] == 'input': self.queue += [[int(v) for v in s.split(':')] for s in q[1].split(',')]
                elif q[0] == 'save': self.save_slot(q[1])
                elif q[0] == 'load': self.load_slot(q[1])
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
        """the top screen's picture, as a small one where it's WIDE VIEW (the whole panel while the game shows a message)"""
        pic = self.c.pic(); cd = self.card_now(); on = self.osd and self.n < self.osd[1]
        if cd or on:                                       # GameView.onDraw: the picture, the card, then the message over it
            im = top_screen(pic, self.theme)
            if cd: im, lines = card(im, cd); self.carded.append((self.n, lines))
            return osd(im, self.osd[0]) if on else im
        return pic if pic.width == 256 else top_screen(pic, self.theme)
    def frame2(self, a, b):
        """one film frame whose two game frames have their own buttons"""
        self.game(a, 1); self.game(b, 1); self.p.push(self.c.dump(), self.snap); self.p.step(); self.shoot(self.top())
    def frame(self, keys='', steps=2):
        self.game(keys, steps * (3 if self.fast else 1))       # FF: three game frames for each one (MainActivity, sound off)
        self.p.push(self.c.dump(), self.snap); self.p.step()
        self.shoot(self.top())
    def frame_keys(self, keys):
        """one film frame from a planned run (2 game frames an entry): three entries of it while FF is on"""
        for k in keys: self.game(k, 2)
        self.p.push(self.c.dump(), self.snap); self.p.step(); self.shoot(self.top())
    def run_plan(self, keys, until=None):
        """a planned run, FF or not; until(): stop early. Returns the entries used"""
        i = 0
        while i < len(keys):
            n = 3 if self.fast else 1; self.frame_keys(keys[i:i + n]); i += n
            if until and until(): break
        return i
    def shoot(self, top, link=None):
        self.card_now()                                    # a card's time runs under the menu too
        k = '%04d' % self.n
        top.save(os.path.join(self.dir, 'g%s.png' % k), compress_level=1); (link or self.p.canvas()).save(os.path.join(self.dir, 'l%s.png' % k), compress_level=1)
        if self.held: self.drags.append((self.n, self.held[0], self.held[1]))
        c = self.c; self.trace.append((c.state(),) + c.xy() + (c.peek(0xC9FA), c.peek(0xC9F9), int(self.fast), top.width))
        self.said.append('|'.join(w[0] for w in self.p.words()))
        self.n += 1
    def film(self, keys, steps=2):
        """keys: a list, one entry a film frame, or (n, 'keys')"""
        if isinstance(keys, tuple): keys = [keys[1]] * keys[0]
        for k in keys: self.frame(k, steps)

    # ---------- a finger on the Link (page pixels 0-319, 0-239)
    def tap(self, x, y):
        self.taps.append((self.n, x * 2, y * 2)); self.p.pg.mouse.move(x * 2, y * 2); self.p.pg.mouse.down(); self.p.pg.mouse.up()
        self.fast = bool(self.p.ev('() => !!window.__ffOn'))   # the FF button asks the app through N.ff
    def tap_word(self, text, after=None, nth=0):
        x, y = self.p.word(text, after, nth); self.tap(x, y); return x, y
    def down(self, x, y): self.held = (x * 2, y * 2); self.p.pg.mouse.move(x * 2, y * 2); self.p.pg.mouse.down()
    def move(self, x, y): self.held = (x * 2, y * 2); self.p.pg.mouse.move(x * 2, y * 2, steps=2)
    def up(self):
        self.p.pg.mouse.up(); self.held = None
    def mark(self, name): self.marks[name] = self.n
    def done(self, **meta):
        if self.log and 'log' not in meta: meta['log'] = self.log
        elif self.log: meta['rig'] = self.log
        json.dump(dict(frames=self.n, taps=self.taps, drags=self.drags, marks=self.marks, errors=self.p.errors, **meta), open(os.path.join(self.dir, 'meta.json'), 'w'))
        json.dump(dict(trace=self.trace, said=self.said, cards=self.carded), open(os.path.join(self.dir, 'trace.json'), 'w'))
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
    """The pause menu on the top screen, its page on a stepped clock; the pad's presses as MainActivity passes them on. The Host
    answers as MainActivity 0.63's does (Host.info's fields and defaults; RetroAchievements there and off, as it starts)."""
    def __init__(self, browser, settings=None, mode='pause', ra=None, ra_list=None):
        """ra: Host.info's ra as MainActivity.raJson gives it with a set loaded (None: off, as the app starts); ra_list: Host.raList's
        string (Ra.achievementsJson), its pictures file:// URLs that Chromium may read back (with_browser's flag)"""
        self.mode = mode                                   # 'launcher': the app's first page, before a game (CONTINUE, NEW GAME, ...)
        self.ra = ra; ra = ra or dict(on=False, user='', points='', saved='', state='none', err='')
        sets = dict(aspect='square', bezels=True, wideView=True, viewRows='144', integer=False, touch='auto', padOpacity=70, split='auto', swap=False, gap=0, side=False,
                    useExternal=True, layout='second', linkButtons=100, skipLauncher=False, audio=True, overclock=True, music=True, musicSrc='game', stats=False,
                    gbaMode=True, color='lcd', allSprites=True, devUnlock=False, codeHearts=False, codeGems=False, view3d=False, cam3d='FLAT')
        sets.update(settings or {})
        self.ctx = browser.new_context(viewport={'width': 833, 'height': 468}, device_scale_factor=2.30625); self.pg = self.ctx.new_page(); self.errors = []
        self.pg.on('pageerror', lambda e: self.errors.append(str(e))); self.pg.clock.install(time=T0)
        self.pg.add_init_script(MENU_HOOK)
        self.pg.add_init_script("""try { localStorage.setItem('sd.menuTour', '1'); } catch (e) {}
var S = %s; window.__set = []; window.__resumed = 0; window.__slots = [0, 0, 0, 0]; window.__thumbs = {}; window.__started = '';
window.Host = { info: function () { return JSON.stringify({ version: '%s', recomp: false, mode: '%s', rom: { present: true, ok: true, crc: 'e994b59b' }, auto: true,
    extracting: false, extractPct: -1, assets: true, settings: S, devUsed: false, screens: { how: 'external' }, linkShown: true,
    slots: window.__slots.map(function (t, i) { return { n: i + 1, time: t }; }),
    ra: %s }); },
  font: function () { return '%s'; }, thumb: function (n) { return window.__thumbs[n] || ''; }, binds: function () { return '[]'; },
  set: function (k, v) { __set.push([k, v]); S[k] = v === 'true' ? true : v === 'false' ? false : v; }, resume: function () { __resumed++; },
  titleMusic: function () { return false; }, start: function (c) { window.__started = c ? 'continue' : 'new'; }, quit: function () {}, reset: function () {}, showLink: function () {}, dev: function () { return ''; },
  pickRom: function () {}, save: function () { return true; }, load: function () { return true; }, exit: function () {}, rebind: function () {}, cancelRebind: function () {},
  resetBinds: function () {}, extractAgain: function () {}, raOn: function () {}, raLogin: function () {}, raLogout: function () {}, raList: function () { return %s; } };""" % (
            json.dumps(sets), VERSION, mode, json.dumps(ra), base64.b64encode(fonttiles).decode(), json.dumps(ra_list or 'null')))
        self.pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); self.pg.clock.pause_at(T0 + datetime.timedelta(seconds=2))
    def open(self): self.pg.evaluate('m => show(m)', self.mode)
    def press(self, k): self.pg.evaluate('k => pad(k)', k)
    def sets(self): return self.pg.evaluate('() => __set.splice(0)')
    def words(self): return [w[0] for w in self.pg.evaluate('() => window.__frame || []')]
    def step(self): self.pg.clock.run_for(33)
    def pic(self):
        u = self.pg.evaluate("() => document.getElementById('c').toDataURL('image/png')"); im = Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGB').resize((TW, TH), Image.NEAREST)
        if self.ra:                                        # RA's pictures: #pics over the menu at the screen's own resolution
            p = self.pg.evaluate("() => { var c = document.getElementById('pics'); return c && c.width > 1 ? c.toDataURL('image/png') : ''; }")
            if p: im = Image.alpha_composite(im.convert('RGBA'), Image.open(io.BytesIO(base64.b64decode(p.split(',')[1]))).convert('RGBA').resize((TW, TH), Image.BILINEAR)).convert('RGB')
        return im
    def ach(self): return self.pg.evaluate('() => window._achState ? _achState() : null')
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
        b = p.chromium.launch(args=['--allow-file-access-from-files'])      # the menu's RA pictures (file://) read back off its canvas
        try: return fn(b)
        finally: b.close()
