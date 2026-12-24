#!/usr/bin/env python3
"""playthrough.py OUTDIR [--size 640x480] [--quick] - Shantae Link's page (RetroArch mode) follows one headless run.

The game runs in the desktop driver (out/host/drive) as one timeline, segment by segment through save states: power on,
a new game through the opening (native/ctr/test/build_test.sh's inputs), then the dev-room warp (SHANTAE-RAM.md "Dev
room warp") in story order with the run's own save block. In each area B goes through any talk, then Shantae is
teleported across the room as tools/re/monster_sweep.py does, so its monsters come on screen. Dances, stones and
treasure are poked in at the points a player would get them (the run can't fight bosses), and the stone rooms, Risky's
ship and the ending are played through THE END and back to the title.

One page, never reloaded, is fed every dump through tests/linktest.py --ra's fake RetroArch, so its bestiary, stats and
hall build up as in play. Taps and the signature are real pointer events on the canvas, aimed at text the page drew:
GbGfx.text is logged per frame, which also gives exact checks of what is on screen and of text off the canvas.

Writes to OUTDIR: renders (game art: keep them out of chat), findings.md, findings.json, frames.json, index.html.
Run it from a bash script file when OUTDIR has spaces: Windows PowerShell drops the inner quotes of `wsl -e bash -c '...'`
and the path splits at the first space (Nov 18: the first full run wrote to Desktop\\Claude\\DUAL).
About 10 minutes. Nov 18 results (0.13): Renders\\Link playthrough 0.13\\findings.md.
"""
import argparse, base64, glob, json, os, shutil, subprocess, sys, time, traceback
sys.path.insert(0, '/home/claude/work'); sys.path.insert(0, '/home/claude/shantae-dual/tests')
from playwright.sync_api import sync_playwright
import mock_ra, signcard as SC

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--size', default='640x480')
ap.add_argument('--quick', action='store_true', help='fewer areas and sweep spots (a smoke run of the harness)')
ap.add_argument('--work', default='/home/claude/work/pt')
A = ap.parse_args()
ROOT = '/home/claude/shantae-dual'; DRIVE = ROOT + '/out/host/drive'; ROMF = '/home/claude/work/shantae.gbc'
OUT = A.out; os.makedirs(OUT, exist_ok=True)
VW, VH = map(int, A.size.split('x'))
rom = open(ROMF, 'rb').read()
mock_ra.use('gambatte')

# ------------------------------------------------------------------------------------------------ findings
FIND = []
def note(area, check, ok, detail=''):
    r = 'ok' if ok is True else ('FLAG' if ok is None else 'FAIL')
    FIND.append(dict(area=area, check=check, result=r, detail=str(detail)))
    print('[%s] %s: %s %s' % (r, area, check, detail), flush=True)

# ------------------------------------------------------------------------------------------------ the game (driver)
def u16(d, a): return d[a] | d[a + 1] << 8
class Dump:
    def __init__(self, path):
        self.path = path; d = self.d = open(path, 'rb').read()
        self.state = d[0xC39D]; self.map = d[0xCBFD]; self.hearts = d[0xCA80]; self.maxh = d[0xCA82]
        self.flags = d[0xCB38:0xCB3C]; self.time = u16(d, 0xC3E9)
        r = d[0xC9E9:0xC9E9 + 16]
        self.room = (r[0] | r[1] << 8, r[3] | r[4] << 8, (r[11] | r[12] << 8) + 160, (r[13] | r[14] << 8) + 128)
        self.px = u16(d, 0x13034); self.py = u16(d, 0x13037); self.cam = (u16(d, 0xC9FB), u16(d, 0xC9FD))
        self.nodes = [(i, d[0x13000 + i * 0x7E], d[0x13000 + i * 0x7E + 4], u16(d, 0x13000 + i * 0x7E + 2)) for i in range(32) if (i + 1) * 0x7E <= 0x1000]
    def credits(self):   # as link.js readCredits: node 0 or 1 script in bank $1C at $7040 and up
        return any(b == 0x1C and pc >= 0x7040 for i, s, b, pc in self.nodes[:2])

class Game:
    """One timeline: every segment starts from the state the last one saved."""
    def __init__(self, work):
        self.work = work; shutil.rmtree(work, ignore_errors=True); os.makedirs(work); self.state = None; self.n = 0
        self.flags = {}                       # addresses we keep up by poke (stones, dances, treasure), value
    def seg(self, name, lines):
        self.n += 1; tag = '%03d_%s' % (self.n, name); d = os.path.join(self.work, tag); os.makedirs(d)
        script, dumps = ([] if self.state is None else ['load ' + self.state]), []
        for ln in lines:
            if ln == 'DUMP': p = os.path.join(d, 'd%05d.bin' % len(dumps)); dumps.append(p); script.append('dump ' + p)
            else: script.append(ln)
        st = os.path.join(self.work, tag + '.st'); script.append('save ' + st)
        r = subprocess.run([DRIVE, ROMF, '-'], input='\n'.join(script) + '\n', capture_output=True, text=True, timeout=900)
        if not os.path.exists(st): raise RuntimeError('driver failed in %s: %s %s' % (tag, r.stdout[-300:], r.stderr[-300:]))
        self.state = st
        return dumps
    def poke(self, a, v): self.flags[a] = v; return ['poke %04X %02X' % (a, v)]
    def orbit(self, a, bit): v = self.flags.get(a, 0) | bit; return self.poke(a, v)

def hold(keys, frames, every):
    out = []
    while frames > 0: n = min(every, frames); out += ['run %d %s' % (n, keys), 'DUMP']; frames -= n
    return out
def presses(key, count, on=6, gap=24, dump=True):
    out = []
    for _ in range(count): out += ['run %d %s' % (on, key), 'run %d' % gap] + (['DUMP'] if dump else [])
    return out
def teleport(x, y): return ['poke FF70 3', 'poke D034 %02X' % (x & 255), 'poke D035 %02X' % (x >> 8), 'poke D037 %02X' % (y & 255), 'poke D038 %02X' % (y >> 8)]

# ------------------------------------------------------------------------------------------------ the page
RA_REGIONS = [(0x8000, 0xA000), (0xA000, 0xC000), (0xC000, 0xD000), (0xD000, 0xE000), (0xFE00, 0xFE20),
              (0xFF00, 0xFF80), (0xFF80, 0x10000), (0xFF80, 0xFFFF), (0x10000, 0x12000), (0x14000, 0x16000), (0x12000, 0x14000)]
def ra_blocks(d):   # as tests/linktest.py: every block ra.js can ask for, as RetroArch (Gambatte) answers it
    out = {}
    for r0, r1 in RA_REGIONS:
        for pg in range(r0 & ~0xFF, r1, 0x100):
            s = max(r0, pg); n = min(r1, pg + 0x100) - s
            b, err = mock_ra.ra_read(d, s, n)
            if b is not None and len(b) == n: out['%d:%d' % (s, n)] = b.hex()
    return out
STATUS = dict(linked=True, state='PLAYING', system='game_boy', game='Shantae (USA)', crc='e994b59b', version='1.22.2', memErr='', host='127.0.0.1', port=55355, age=5)
ROMINFO = dict(name='Shantae (USA).gbc', crc='e994b59b', ok=True)
def mock_js(first_blocks):
    return """
try { localStorage.setItem('sd.tour', '1'); localStorage.setItem('sd.setupTour', '1'); } catch (e) {}   // Link 0.21: both tours seen
var ROMALL = '%s', romBin = atob(ROMALL), BLK = %s;
window.__setRA = function (b) { BLK = b; };
window.__sent = [];
window.RA = { version: function () { return '0.13'; },
  read: function (csv) { return csv.split(',').map(function (it) { var q = it.split(':'), b = BLK[parseInt(q[0], 16) + ':' + q[1]];
      return b && b.length === +q[1] * 2 ? b : ''; }).join(','); },
  status: function () { return %s; },
  send: function (c) { __sent.push(c); }, sendPaced: function (c, g) { __sent.push('PACED ' + g + 'ms ' + c); },
  write: function (ah, h) { __sent.push('WRITE ' + ah + ' ' + h); },
  rom: function (off, len) { return off < romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  setPace: function () {}, setHot: function () {}, beat: function (s) { window.__beat = s; },
  lastHang: function () { return ''; }, romInfo: function () { return %s; },
  pickRom: function () { __sent.push('PICKROM'); }, editHost: function () { __sent.push('EDITHOST'); } };
""" % (base64.b64encode(rom).decode(), json.dumps(first_blocks), json.dumps(json.dumps(STATUS)), json.dumps(json.dumps(ROMINFO))) + open(ROOT + '/linkapp/ra.js').read()
HOOKS = """
(function () {
  window.__frame = []; window.__frames = 0;
  var fr = CanvasRenderingContext2D.prototype.fillRect;
  CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) {
    var c = this.canvas;
    if (c && c.id === 'c' && x === 0 && y === 0 && w === c.width && h === c.height) { window.__frame = []; window.__frames++; }
    return fr.apply(this, arguments);
  };
  function hook(G) {
    if (!G || G.__hooked) return G;
    var t = G.text;
    G.text = function (ctx, s, x, y, color, scale) {
      if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__frame.push([String(s), x, y, scale || 1, color || '']);
      return t.apply(this, arguments);
    };
    G.__hooked = true; return G;
  }
  var g;
  Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) { g = hook(v); } });
})();
"""
class Page:
    def __init__(self, ctx, size, first_dump):
        self.vw, self.vh = size
        self.pg = ctx.new_page(); self.pg.set_viewport_size({'width': self.vw, 'height': self.vh}); self.errs = []
        self.pg.on('pageerror', lambda e: self.errs.append(str(e)))
        self.pg.on('console', lambda m: self.errs.append('console: ' + m.text) if m.type == 'error' else None)
        self.pg.add_init_script(HOOKS + mock_js(ra_blocks(open(first_dump, 'rb').read())))
        self.pg.goto('file://' + ROOT + '/app/assets/link/index.html'); self.pg.wait_for_timeout(1500)
        self.shots = []
    def WH(self): return self.pg.evaluate("[document.getElementById('c').width, document.getElementById('c').height]")
    def feed(self, path, hold_ms):
        self.pg.evaluate('(b) => __setRA(b)', ra_blocks(open(path, 'rb').read())); self.pg.wait_for_timeout(hold_ms)
    def texts(self): return self.pg.evaluate('window.__frame')
    def strings(self): return [t[0] for t in self.texts()]
    def has(self, s): return any(s in t for t in self.strings())
    def find(self, s, ymin=-1e9, ymax=1e9, exact=False):
        for t in self.texts():
            if (t[0] == s if exact else s in t[0]) and ymin <= t[2] <= ymax: return t
        return None
    def click_logical(self, lx, ly):
        W, H = self.WH(); self.pg.mouse.click((lx + 0.5) * self.vw / W, (ly + 0.5) * self.vh / H); self.pg.wait_for_timeout(120)
    def click_text(self, s, ymin=-1e9, ymax=1e9, exact=False):
        t = self.find(s, ymin, ymax, exact)
        if not t: return False
        self.click_logical(t[1] + len(t[0]) * 4 * t[3], t[2] + 4 * t[3]); return True
    def stroke(self, pts):
        W, H = self.WH(); m = self.pg.mouse
        m.move((pts[0][0] + 0.5) * self.vw / W, (pts[0][1] + 0.5) * self.vh / H); m.down()
        for x, y in pts[1:]: m.move((x + 0.5) * self.vw / W, (y + 0.5) * self.vh / H, steps=5)
        m.up(); self.pg.wait_for_timeout(120)
    def pane(self):
        W, H = self.WH()
        return (176, 4, W - 180, H - 24) if W >= 400 else (4, 4, W - 8, H - 24)
    def gear(self):
        x, y, w, h = self.pane(); self.click_logical(x + (w // 8) * 8 - 20 + 8, y - 2 + 6)
    def note_btn(self):
        x, y, w, h = self.pane(); self.click_logical(x + (w // 8) * 8 - 40 + 8, y - 2 + 6)
    def tab(self, name):   # 'SHANTAE' 'MAP' 'PROGRESS' (short names when narrow); options = the gear
        W, H = self.WH(); alt = {'SHANTAE': 'HERO', 'PROGRESS': 'PROG', 'MAP': 'MAP'}[name]
        return self.click_text(name, H - 16, H, True) or self.click_text(alt, H - 16, H, True)
    def sub(self, name):   # PROGRESS sub-views ITEMS / MONSTERS (MOBS) / STORY / STATS
        y0 = self.pane()[1] + 10
        return self.click_text(name, y0, y0 + 6, True) or (name == 'MONSTERS' and self.click_text('MOBS', y0, y0 + 6, True))
    def shot(self, name):
        p = os.path.join(OUT, '%02d_%s.png' % (len(self.shots) + 1, name)); self.pg.screenshot(path=p); self.shots.append(os.path.basename(p)); return p
    def ev(self, js): return self.pg.evaluate(js)

FRAMES = {}   # checkpoint -> texts, for the report and the layout check
def keep(page, name):
    W, H = page.WH(); tx = page.texts(); FRAMES[name] = dict(W=W, H=H, texts=tx); return tx
def offcanvas(page, where):
    """Text cut by the canvas edge (partly visible). Text wholly outside is invisible (the map draws door and cave numbers
    for the whole room) and isn't reported."""
    W, H = page.WH(); bad = []
    for s, x, y, k, c in page.texts():
        x1, y1 = x + len(s) * 8 * k, y + 8 * k
        if x1 <= 0 or y1 <= 0 or x >= W or y >= H: continue
        if x < 0 or y < 0 or x1 > W or y1 > H: bad.append((s, x, y))
    if bad: note(where, 'text cut by the canvas edge (%dx%d)' % (W, H), None, bad[:6])
    return bad

# ------------------------------------------------------------------------------------------------ the run
LIST = None
def monsters(page): return page.ev("(function(){var M=ShantaeMonsters,r=[];for(var i=0;i<M.LIST.length;i++)if(M.seen(i))r.push(i);return r})()")
def story_check(page, area, want_step):
    page.tab('PROGRESS'); page.sub('STORY')
    t = page.find('STEP '); got = t[0] if t else None
    ok = got == 'STEP %d OF 9' % (want_step + 1)
    if not page.click_text('TAP TO SHOW A HINT'): note(area, 'story hint box', False, 'no TAP TO SHOW A HINT')
    title = STORY_TITLES[want_step]
    shown = page.has(title)
    note(area, 'STORY: %s, hint "%s"' % ('STEP %d OF 9' % (want_step + 1), title), ok and shown, '' if ok and shown else 'page shows %s / %s' % (got, [s for s in page.strings() if s.isupper()][:12]))
    keep(page, '%s story' % area); offcanvas(page, area + ' story')
    return ok and shown
STORY_TITLES = ['THE STEAM ENGINE', 'DRIBBLE FOUNTAIN', 'THE GOLEM STONE', 'GOLEM MINE', 'THE ZOMBIE CARAVAN', 'CACKLE MOUND',
                'THE TWINKLE STONE', 'TWINKLE PALACE', 'RISKY BOOTS']
def hide_story(page):
    if page.has('TAP TO HIDE'): page.click_text('TAP TO HIDE')
def checklist(page, area):
    page.tab('PROGRESS'); page.sub('ITEMS')
    rows = {}
    for s, x, y, k, c in page.texts():
        if s.startswith(('+', '-')) and s[1:] in ('HEART HOLDERS', 'FIREFLIES', 'WARP SQUIDS', 'TALISMANS', 'FIGHTER GEAR', 'DANCES'): rows[s[1:]] = y
    vals = {}
    for s, x, y, k, c in page.texts():
        for r, yy in rows.items():
            if y == yy and '/' in s and s[0].isdigit(): vals[r] = s
    comp = page.find('COMPLETION ')
    return (comp[0] if comp else None), vals

def area_sweep(G, page, wid, name, night=False, spots=36, hold_ms=330):
    """Warp, get through any talk, then teleport across the room; feed every dump. Returns the monsters newly met."""
    before = set(monsters(page))
    pre = G.poke(0xC3EA, 0x80 if night else 0x00) + G.poke(0xC3E9, 0x00)
    dumps = G.seg('warp_%02x' % wid, pre + ['warp %02X' % wid] + hold('', 90, 45) + presses('B', 16) + hold('', 60, 30))
    for p in dumps: page.feed(p, 110)
    last = Dump(dumps[-1])
    for tries in range(3):
        if last.state == 2: break
        dumps = G.seg('talk_%02x' % wid, presses('B', 30) + hold('', 60, 30))
        for p in dumps: page.feed(p, 110)
        last = Dump(dumps[-1])
    if last.state != 2:
        note(name, 'reach play after the warp', None, 'state $%02X after the talk; swept anyway' % last.state)
    x0, y0, w, h = last.room
    xs = list(range(x0 + 40, x0 + w - 40, 140)) or [last.px]
    ys = [last.py] if h <= 300 else sorted(set([last.py] + list(range(y0 + 64, y0 + h - 32, 192))))
    pts = [(x, y) for y in ys for x in xs]
    if len(pts) > spots: pts = [pts[int(i * len(pts) / spots)] for i in range(spots)]
    maxh = last.maxh or 12
    # every spot starts again from the area's base state (as tools/re/monster_sweep.py): a teleport that crashes the game
    # (FF70 is switched to reach node 0) can't spread, and the run goes on from the clean base afterwards
    base = G.state; lines = []
    for x, y in pts: lines += ['load ' + base, 'poke CA80 %02X' % maxh] + teleport(x, y) + ['run 36', 'DUMP']
    dumps = G.seg('sweep_%02x' % wid, lines)
    G.state = base
    play = crashed = 0; best = (0, None)
    for p in dumps:
        dd = Dump(p)
        if dd.state not in (2, 5) or dd.maxh != last.maxh or dd.flags != last.flags: crashed += 1; continue
        page.feed(p, hold_ms); play += dd.state == 2
        n = enemies_on_screen(dd)
        if n > best[0]: best = (n, p)
    page.feed(last.path, 200)
    if crashed: note(name, 'sweep spots that broke the game (skipped, not fed to the page)', None, '%d of %d' % (crashed, len(dumps)))
    page.tab('MAP'); page.pg.wait_for_timeout(500)
    keep(page, name + ' map'); offcanvas(page, name + ' map')
    new = sorted(set(monsters(page)) - before)
    return new, last, play, len(dumps), best

TYPES = {}
def enemies_on_screen(dd):   # as monsters.js: live nodes whose type is a LIST entry, inside the camera view
    if not TYPES:
        for k in range(256):
            o = 0x0A * 0x4000 + 4 * k
            if rom[o] != 0x40: break
            TYPES.setdefault(rom[o + 3], []).append((rom[o + 1] | rom[o + 2] << 8, k))
        for b in TYPES: TYPES[b].sort()
    listed = {t for e in LIST for t in e[0]}; n = 0; d = dd.d
    for i in range(1, 32):
        o = 0x13000 + i * 0x7E
        if o + 0x7E > 0x14000: break
        if d[o] != 0 or not u16(d, o + 2): continue
        t = -1
        for a, k in TYPES.get(d[o + 4], []):
            if a <= u16(d, o + 2): t = k
        sx = u16(d, o + 0x34) - dd.cam[0]; sy = u16(d, o + 0x37) - dd.cam[1]
        if t in listed and -16 <= sx < 160 and -16 <= sy < 136: n += 1
    return n

def expected_in(name):
    key = name.upper()
    out = []
    for i, e in enumerate(LIST):
        where = e[2]
        if key in where or (key.split()[0] in where and len(key.split()[0]) > 4): out.append(i)
    return out

def main():
    global LIST
    t0 = time.time()
    G = Game(A.work)
    quick = A.quick
    with sync_playwright() as pw:
        br = pw.chromium.launch(); ctx = br.new_context()
        # ------------------------------------------------------------ 1. power on: the title
        dumps = G.seg('boot', hold('', 1500, 100))
        page = Page(ctx, (VW, VH), dumps[0])
        LIST = page.ev('ShantaeMonsters.LIST')
        for p in dumps: page.feed(p, 110)
        d = Dump(dumps[-1])
        title_txt = keep(page, 'title screen')
        page.shot('title_screen')
        shown = [t[0] for t in title_txt]
        note('Title', 'what Link shows on the title screen (state $%02X)' % d.state, None if any(s in ''.join(shown) for s in ('HEART', '000', 'COMPLETION', 'MAP')) else True,
             ' | '.join(shown[:14]))
        # ------------------------------------------------------------ 2. new game through the opening
        lines = ['run 8 T'] + hold('', 192, 64) + ['run 8 A'] + hold('', 142, 71) + ['run 8 A'] + hold('', 142, 71) + ['run 8 A'] + hold('', 142, 71)
        dumps = G.seg('newgame_menus', lines)
        fs = None; fq = None
        for p in dumps:
            page.feed(p, 110); dd = Dump(p)
            if fs is None and dd.state == 0 and not dd.maxh:          # $C39D 0 = title / file select; no game loaded yet
                fs = page.strings(); fq = page.ev('_linkQuiet()'); keep(page, 'file select'); page.shot('file_select')
        # Link 0.21: the quiet screen there (Dual 0.65's: the logo, FF the only tap); Link 0.14-0.20 showed WAITING FOR THE GAME
        note('File select', 'the quiet screen before a game is loaded ($C39D 0, no hearts): FF the only tap, no tabs',
             bool(fq) and fq['on'] and len(fq['taps']) == 1 and not any(s in ''.join(fs) for s in ('WAITING', 'HEART', 'COMPLETION', 'PROGRESS')),
             'quiet %s, taps %s, strings %s' % (fq and fq['on'], fq and fq['taps'], ' | '.join((fs or [])[:8])))
        dumps = G.seg('opening', presses('B', 72))
        first_play = None
        for p in dumps:
            page.feed(p, 110)
            if first_play is None and Dump(p).state == 2: first_play = p
        dumps = G.seg('walk_out', hold('', 114, 57) + hold('R', 600, 15))
        for p in dumps: page.feed(p, 130)
        d = Dump(dumps[-1])
        G.flags[0xCA82] = d.maxh
        note('New game', 'opening played, in play', d.state == 2, 'state $%02X map $%02X hearts %d/%d' % (d.state, d.map, d.hearts, d.maxh))
        page.tab('SHANTAE'); page.pg.wait_for_timeout(300); keep(page, 'new game shantae'); page.shot('new_game_shantae_tab'); offcanvas(page, 'new game SHANTAE')
        page.tab('MAP'); page.pg.wait_for_timeout(600); keep(page, 'new game map'); page.shot('new_game_map')
        story_check(page, 'New game', 0); page.shot('new_game_story_hint'); hide_story(page)
        comp, vals = checklist(page, 'New game'); page.shot('new_game_checklist')
        note('New game', 'PROGRESS checklist at the start', comp == 'COMPLETION 0%', '%s %s' % (comp, vals))
        page.sub('MONSTERS'); page.pg.wait_for_timeout(200); keep(page, 'new game monsters'); page.shot('new_game_monsters')
        met0 = monsters(page)
        note('New game', 'bestiary after the opening', None if met0 else True, 'met: %s' % [LIST[i][1] for i in met0])
        # ------------------------------------------------------------ 3. the story, area by area
        def give(lines, label, hold_frames=30):
            dumps = G.seg(label, lines + hold('', hold_frames, hold_frames))
            for p in dumps: page.feed(p, 350)
            return Dump(dumps[-1])
        def heart_holder(): return G.poke(0xCA82, G.flags[0xCA82] + 4) + G.poke(0xCA80, G.flags[0xCA82])
        fire = [0]
        def firefly(): fire[0] += 1; return G.poke(0xCA8B, fire[0])
        def squids(first):   # pick up squids first..first+4: flag bits and the count carried
            out = []
            for n in range(first, first + 5):
                b = n + 10; out += G.orbit(0xCB1B + (b >> 3), 1 << (b & 7))
            G.flags[0xCA8A] = G.flags.get(0xCA8A, 0) + 5; out += G.poke(0xCA8A, G.flags[0xCA8A]); return out
        def warp_dance(bit_addr, bit):   # 4 squids to a town's mother
            G.flags[0xCA8A] = max(0, G.flags.get(0xCA8A, 0) - 4)
            return G.poke(0xCA8A, G.flags[0xCA8A]) + G.orbit(bit_addr, bit)
        swept = {}
        def sweep(wid, name, night=False):
            if quick and name not in QUICK: return
            e0 = len(page.errs)
            try:
                new, last, play, n, best = area_sweep(G, page, wid, name, night, spots=12 if quick else 36)
                swept[name] = (new, best)
                exp = expected_in(name)
                lit_here = [LIST[i][1] for i in new]
                miss = [LIST[i][1] for i in exp if i not in set(monsters(page))]
                note(name, 'swept (%d/%d spots in play); met here' % (play, n), True if not miss else None,
                     '%s%s' % (lit_here or 'nothing new', ('; still unmet from this area: %s' % miss) if miss else ''))
            except Exception as e:
                note(name, 'sweep', False, traceback.format_exc()[-400:])
            if len(page.errs) > e0: note(name, 'page errors in this area', False, page.errs[e0:e0 + 3])
        QUICK = {'Scarecrow Field', 'Dribble Fountain', 'Golem Mine', 'Mount Pointy', "Risky's Island"}

        # Chapter 1: the steam engine -> Dribble Fountain
        sweep(0x04, 'Scuttle Town')
        sweep(0x02, 'Scarecrow Field')
        # a real death: one heart left, standing where the sweep saw the most enemies on screen
        best = swept.get('Scarecrow Field', ([], (0, None)))[1]
        if best[1]:
            bd = Dump(best[1]); base = G.state
            page.tab('PROGRESS'); page.sub('STATS')
            down0 = page.find('TIMES DOWN'); down0 = [s for s, x, y, k, c in page.texts() if down0 and y == down0[2] and s != 'TIMES DOWN']
            dumps = G.seg('death', ['poke CA80 01'] + teleport(bd.px, bd.py) + hold('', 900, 30))
            died = None
            for p in dumps:
                page.feed(p, 160); dp = Dump(p)
                if died is None and dp.hearts == 0: died = p
            down1 = page.find('TIMES DOWN'); down1 = [s for s, x, y, k, c in page.texts() if down1 and y == down1[2] and s != 'TIMES DOWN']
            end = Dump(dumps[-1])
            note('Scarecrow Field', 'a real death (1 heart, among %d enemies): TIMES DOWN' % best[0], (down1 != down0) if died else None,
                 'hearts reached 0: %s; game after 30 s: state $%02X map $%02X hearts %d/%d lives %d; TIMES DOWN %s -> %s' % (
                     bool(died), end.state, end.map, end.hearts, end.maxh, end.d[0xCA7F], down0, down1))
            if end.state not in (2, 5) or end.map != bd.map: G.state = base      # game over or elsewhere: back to the area
        give(G.poke(0xCA80, G.flags[0xCA82]), 'heal')
        sweep(0x06, 'Spiderwood Forest')
        sweep(0x30, 'Water Town')
        give(G.poke(0xCA70, 2) + G.poke(0xCA7A, 1) + G.poke(0xCA7D, 0x2C) + G.poke(0xCA7E, 0x01), 'shopping')   # 2 small vials, a pike ball, 300 gems
        sweep(0x16, 'Dribble Fountain Ent')
        give(G.orbit(0xCB3A, 0x01), 'monkey_dance')                        # the Guardian Genie's Monkey dance
        story_check(page, 'Dribble Fountain (Monkey dance)', 1); page.shot('story_step2_dribble'); hide_story(page)
        sweep(0x01, 'Dribble Fountain')
        note('Dribble Fountain', 'the labyrinth itself', None, "its warp (and its door) lands in the one-screen entrance room with Risky's talk; "
             'walking, jumping, Up and Down there, and going out and back in, never reached the 8192 x 8192 labyrinth, so its 4 enemies '
             'were not met live here (monstertest.py checks their detection with made-up objects)')
        give(squids(1) + G.orbit(0xCB38, 0x10), 'dribble_stone')
        story_check(page, 'Dribble Stone', 2); hide_story(page)
        # the stone room: does Risky take the stone in RAM?
        dumps = G.seg('dribble_stone_room', ['warp 23'] + hold('', 90, 45) + presses('B', 40) + hold('', 120, 60))
        for p in dumps: page.feed(p, 110)
        dd = Dump(dumps[-1])
        note('Dribble stone room', "Risky's scene leaves the stone flags ($CB38) alone", dd.flags[0] == G.flags.get(0xCB38, 0), '$CB38 = %02X, before %02X' % (dd.flags[0], G.flags.get(0xCB38, 0)))
        if dd.flags[0] != G.flags.get(0xCB38, 0):
            G.flags[0xCB38] = dd.flags[0]
            story_check(page, 'After the Dribble stone room', 2 if dd.flags[0] & 0x10 else 0); hide_story(page)
        give(heart_holder() + warp_dance(0xCB3A, 0x20), 'scarecrow_heart_warp1')   # Scarecrow's slab (Monkey); 4 squids: Warp 1
        # Chapter 2: the Golem stone
        sweep(0x19, 'Mens Desert'); sweep(0x1A, 'Ladies Desert')
        give(heart_holder(), 'desert_heart')
        sweep(0x34, 'Oasis Town')
        give(G.orbit(0xCB3A, 0x02), 'elephant_dance')
        story_check(page, 'Golem Mine (Elephant dance)', 3); hide_story(page)
        sweep(0x07, 'Golem Mine')
        give(squids(6) + G.orbit(0xCB38, 0x20) + warp_dance(0xCB3A, 0x40), 'golem_stone_warp2')
        story_check(page, 'Golem Stone', 4); page.shot('story_step5_zombie_caravan'); hide_story(page)
        dumps = G.seg('golem_stone_room', ['warp 37'] + hold('', 90, 45) + presses('B', 40) + hold('', 120, 60))
        for p in dumps: page.feed(p, 110)
        dd = Dump(dumps[-1]); note('Golem stone room', "Risky's scene leaves the stone flags ($CB38) alone", dd.flags[0] == G.flags.get(0xCB38, 0), '$CB38 = %02X, before %02X' % (dd.flags[0], G.flags.get(0xCB38, 0)))
        if dd.flags[0] != G.flags.get(0xCB38, 0): G.flags[0xCB38] = dd.flags[0]
        sweep(0x0B, 'Mud Bog')
        give(heart_holder() + G.orbit(0xCB39, 0x40), 'mudbog_heart_talisman3')
        sweep(0x15, 'Archer Forest')
        give(heart_holder() + G.poke(0xCABC, 1) + G.poke(0xCABB, 1), 'archer_heart_gear')
        # Chapter 3: Cackle Mound, by night
        sweep(0x1D, 'Zombie Caravan Gates', night=True)
        sweep(0x31, 'Zombie Caravan', night=True)
        sweep(0x36, 'Zombie Swamp', night=True)
        give(G.orbit(0xCB3A, 0x04) + firefly(), 'spider_dance_firefly')
        story_check(page, 'Cackle Mound (Spider dance)', 5); hide_story(page)
        sweep(0x0A, 'Cackle Mound')
        give(squids(11) + G.orbit(0xCB38, 0x40) + warp_dance(0xCB3A, 0x80), 'simmer_stone_warp4')
        story_check(page, 'Simmer Stone', 6); hide_story(page)
        for wid, nm in ((0x0F, 'Goblin Forest'), (0x14, 'Ghost Forest'), (0x10, 'Forest Side Area'), (0x09, 'Waterfall Lake'),
                        (0x1B, 'Hidden Waterfall'), (0x0D, 'Rain Storm River')):
            sweep(wid, nm, night=nm in ('Ghost Forest',))
            if nm == 'Ghost Forest' and not quick:     # by night: the map's timer reads DAWN IN, and a tap on it opens the night card
                page.tab('MAP'); page.pg.wait_for_timeout(400)
                dawn = page.find('DAWN IN')
                if dawn: page.click_text('DAWN IN'); page.pg.wait_for_timeout(300)
                keep(page, 'night card'); page.shot('night_card_ghost_forest'); offcanvas(page, 'night card')
                note('Ghost Forest (night)', 'timer and night card', bool(dawn), [s for s in page.strings() if s.isupper()][:20])
        give(firefly() + firefly() + firefly() + firefly() + firefly(), 'fireflies_2_6')
        for wid, nm in ((0x24, 'Cave 1'), (0x26, 'Cave 3'), (0x28, 'Cave 5'), (0x2A, 'Cave 7'), (0x2C, 'Cave 9')):
            sweep(wid, nm)
        give(heart_holder() + heart_holder() + G.orbit(0xCB39, 0x10) + G.orbit(0xCB39, 0x20) + G.poke(0xCABA, 1), 'caves_hearts_talismans_cuff')
        # Chapter 4: the Twinkle stone
        sweep(0x35, 'Bandit Town')
        sweep(0x0E, 'Mount Pointy')
        give(heart_holder() + firefly(), 'mount_pointy_heart_firefly')
        for wid, nm in ((0x1E, 'Naga Wasteland'), (0x1F, 'Snail Wasteland'), (0x20, 'Eagle Wasteland')):
            sweep(wid, nm)
        give(firefly() + firefly() + firefly() + G.orbit(0xCB3A, 0x08), 'wasteland_fireflies_harpy')
        story_check(page, 'Twinkle Palace (Harpy dance)', 7); hide_story(page)
        sweep(0x3A, 'Twinkle Palace')
        give(squids(16) + G.orbit(0xCB38, 0x80) + G.orbit(0xCB39, 0x80) + G.poke(0xCABD, 1) + firefly() + firefly()
             + G.orbit(0xCB3A, 0x10) + warp_dance(0xCB3B, 0x01) + warp_dance(0xCB3B, 0x02), 'twinkle_stone_everything')
        story_check(page, 'Twinkle Stone (all four)', 8); page.shot('story_step9_risky'); hide_story(page)
        dumps = G.seg('twinkle_stone_room', ['warp 3B'] + hold('', 90, 45) + presses('B', 40) + hold('', 120, 60))
        for p in dumps: page.feed(p, 110)
        dd = Dump(dumps[-1]); note('Twinkle stone room', "Risky's scene leaves the stone flags ($CB38) alone", dd.flags[0] == G.flags.get(0xCB38, 0), '$CB38 = %02X, before %02X' % (dd.flags[0], G.flags.get(0xCB38, 0)))
        # the 100% checklist with everything a GBC game can get
        comp, vals = checklist(page, 'Everything'); keep(page, 'checklist everything'); page.shot('checklist_everything')
        gba = page.ev('Native.gbaMode()')
        note('Checklist', 'everything a %s game can collect' % ('GBA-mode' if gba else 'GBC'), True if comp == 'COMPLETION 100%' else None,
             '%s %s%s' % (comp, vals, '' if comp == 'COMPLETION 100%' else ' (DANCES counts Tinkerbat, which needs GBA mode)'))
        hx = page.pane()[0] + 16
        for row in ('HEART HOLDERS', 'FIREFLIES', 'WARP SQUIDS', 'TALISMANS', 'FIGHTER GEAR', 'DANCES'):
            if not page.find('-' + row, exact=True): page.click_text('+' + row, exact=True)
            pages_seen = []
            for k in range(6):
                pages_seen.append([t[0] for t in page.texts() if t[1] == hx][:14])
                if not page.click_text(' >'): break
            keep(page, 'hints %s' % row); offcanvas(page, 'hints ' + row)
            note('Hints', row, True, ' / '.join('; '.join(p) for p in pages_seen)[:900])
            page.click_text('-' + row)
        # Chapter 5: Risky
        sweep(0x05, 'Scuttle Docks')
        sweep(0x3C, "Risky's Island"); sweep(0x3E, "Risky's Hideout"); sweep(0x39, 'Ship Interior')
        dumps = G.seg('riskys_ship', G.poke(0xC3EA, 0) + G.poke(0xC3E9, 0) + ['warp 03'] + hold('', 120, 40) + presses('B', 40) + hold('', 1200, 40))
        bars = set()
        for p in dumps:
            page.feed(p, 110)
            for b in ('TINKER SHIP', 'RISKY BOOTS'):
                if page.has(b): bars.add(b)
        page.tab('MAP'); keep(page, "risky's ship"); page.shot('riskys_ship')
        note("Risky's ship ($03)", 'boss bars seen', True if bars else None, sorted(bars) or 'none (the fight needs play past the scene)')
        sweep(0x08, 'Gecko Match')
        # bestiary at the end of play
        page.tab('PROGRESS'); page.sub('MONSTERS'); page.pg.wait_for_timeout(300)
        met = monsters(page); keep(page, 'bestiary page 1'); page.shot('bestiary_page1'); offcanvas(page, 'bestiary')
        pages = page.find(' >')
        if pages: page.click_text(' >'); page.pg.wait_for_timeout(200); keep(page, 'bestiary page 2'); page.shot('bestiary_page2')
        unmet = [LIST[i][1] + ' (' + LIST[i][2] + ')' for i in range(len(LIST)) if i not in met]
        note('Bestiary', 'met %d of %d by the end of play' % (len(met), len(LIST)), True if len(met) == len(LIST) else None, 'unmet: %s' % unmet)
        pics = page.ev("(function(){var M=ShantaeMonsters,r=[];for(var i=0;i<M.LIST.length;i++)if(M.seen(i)&&!M.image(i,Native))r.push(M.LIST[i][1]);return r})()")
        note('Bestiary', 'every met entry has its picture', not pics, pics or '')
        # tap an entry: its name and area
        y0 = page.pane()[1] + 10 + 18 + 16
        page.click_logical(page.pane()[0] + 18, y0 + 4); page.pg.wait_for_timeout(150)
        info = [s for s in page.strings() if s and (s in [e[1] for e in LIST] or s == '???' or s in [e[2] for e in LIST])]
        note('Bestiary', 'tap an entry: name and area shown', bool(info), info)
        # the dance list on Select (RetroArch: $FF8B)
        # (Scarecrow Field: the town warps land in an arrival talk that B doesn't end, and Select only counts in play)
        dumps = G.seg('select', ['warp 02'] + hold('', 120, 60) + presses('B', 4) + ['run 2 E', 'DUMP', 'run 2 E', 'DUMP'] + hold('', 60, 30))
        for p in dumps: page.feed(p, 160)
        pop = page.has('DANCES') and (page.has('SELECT, THEN ON THE BEAT') or page.has('ON THE BEAT'))
        keep(page, 'dance pop-up'); page.shot('dance_popup'); offcanvas(page, 'dance pop-up')
        note('Dances', 'Select opens the dance list (Link wording, no auto dance)', pop, [s for s in page.strings() if s.isupper()][:16])
        page.click_logical(*[v + 20 for v in page.pane()[:2]])
        # FF button, OPTIONS: RetroArch commands
        page.ev('window.__sent = []')
        W, H = page.WH(); page.click_logical(W - 14, H - 8); page.click_logical(W - 14, H - 8)
        page.gear(); keep(page, 'options'); page.shot('options'); offcanvas(page, 'options')
        page.click_text('SAVE', exact=True); page.pg.wait_for_timeout(200); page.click_text('LOAD', exact=True); page.click_text('SURE?', exact=True)
        page.click_text('RETROARCH MENU', exact=True); page.pg.wait_for_timeout(1700)
        sent = page.ev('window.__sent')
        note('Options and FF', 'commands sent to RetroArch', all(any(k in s for s in sent) for k in ('FAST_FORWARD', 'SAVE_STATE', 'LOAD_STATE_SLOT', 'MENU_TOGGLE')), sent)
        page.gear()
        # ------------------------------------------------------------ 4. the ending, through THE END
        page.tab('PROGRESS'); page.sub('STATS'); stats_before = keep(page, 'stats before the ending'); page.shot('stats_before_ending')
        lines = G.poke(0xC3EA, 0) + G.poke(0xC3E9, 0) + ['warp 38'] + hold('', 120, 60)
        for k in range(600): lines += ['run 6 B', 'run 44'] + (['DUMP'] if k % 5 == 4 else [])    # the credits start ~300 presses in
        lines += hold('', 6000, 300)
        dumps = G.seg('ending', lines)
        card_at = None; sig_done = False; ds = [Dump(p) for p in dumps]
        cred = [i for i, d in enumerate(ds) if d.credits()]
        note('Ending', 'credits code seen in the run (bank $1C at $7040+)', bool(cred), 'dumps %s..%s of %d' % (cred[:1], cred[-1:], len(ds)))
        for i, p in enumerate(dumps):
            page.feed(p, 110)
            if card_at is None and page.has('QUEST COMPLETE'):
                card_at = i; page.pg.wait_for_timeout(200)
                card = keep(page, 'ending card'); page.shot('ending_card'); offcanvas(page, 'ending card')
                strs = page.strings()
                met_now = len(monsters(page))
                def row(lbl):
                    t = page.find(lbl, exact=True)
                    if not t: return None
                    vals = [s for s, x, y, k, c in page.texts() if y == t[2] and s != lbl and x > t[1]]
                    return vals[0] if vals else None
                monrow = row('MONSTERS MET') or row('MONSTERS')
                note('Ending card', 'shown when the credits start (dump %d, state $%02X)' % (i, ds[i].state), True, ' | '.join(strs[:30]))
                note('Ending card', 'MONSTERS MET matches the bestiary', monrow == '%d/%d' % (met_now, len(LIST)), '%s vs %d' % (monrow, met_now))
                note('Ending card', 'COMPLETION (everything a GBC game can get)', True if row('COMPLETION') == '100%' else None, row('COMPLETION'))
                note('Ending card', 'TIMES DOWN (one real death in the run)', row('TIMES DOWN') == '1', row('TIMES DOWN'))
                note('Ending card', 'no DEV CODES USED line in Link', not page.has('DEV CODES USED'), '')
                # sign (TAP TO SIGN, Dual 0.67's page): the field that fills the screen, SAVE with nothing written, a stroke, CLEAR,
                # three strokes, BACK, then SAVE on the card
                pg = page.pg; held = lambda: page.ev("JSON.parse(localStorage.getItem('sd.hall') || '[]')")
                note('Signature', 'TAP TO SIGN on the card, SIGN under it', page.has('TAP TO SIGN') and list(SC.buttons(SC.card(pg))) == ['SIGN'], list(SC.buttons(SC.card(pg))))
                up = SC.open_pad(pg); pad = SC.card(pg)['pad']
                note('Signature', 'a tap opens the signing field over the whole page', up and pad['w'] >= 0.95 * page.WH()[0], pad and 'field %dx%d of %s' % (pad['w'], pad['h'], page.WH()))
                keep(page, 'signing field'); page.shot('signing_field'); offcanvas(page, 'signing field')
                SC.press(pg, 'SAVE')
                note('Signature', 'SAVE with nothing written does nothing', page.has('WRITE ANYWHERE IN THE BOX') and SC.card(pg)['view'] == 'pad' and not held(), '')
                SC.strokes(pg, [[(0.1, 0.5), (0.4, 0.3), (0.6, 0.6)]]); n1 = SC.card(pg)['report']['strokes']
                SC.press(pg, 'CLEAR'); n2 = SC.card(pg)['report']['strokes']
                note('Signature', 'a stroke draws, CLEAR wipes it', n1 == 1 and n2 == 0 and page.has('SIGN YOUR CARD'), '%d after the stroke, %d after CLEAR' % (n1, n2))
                SC.strokes(pg); page.shot('signing_field_written')
                SC.press(pg, 'BACK', SC.WAIT)
                note('Signature', 'BACK: the card again, its ink not saved', page.has('NOT SAVED YET') and list(SC.buttons(SC.card(pg))) == ['SAVE'] and not held(), page.strings()[-6:])
                page.shot('ending_card_signed_before_save')
                SC.press(pg, 'SAVE'); hall = held()
                ok = page.has('SIGNED') and not page.has('NOT SAVED YET') and len(hall) == 1 and hall[0].get('u') == 1 and len(hall[0].get('s', [])) == len(SC.STROKES)
                note('Signature', 'SAVE keeps the run (sd.hall) and the card says SIGNED', ok,
                     'hall: %d entries, %s' % (len(hall), {k: v for k, v in (hall[0].items() if hall else []) if k not in ('s', 'rows')}))
                f = SC.card(pg)['box']['field']
                page.stroke([(f[0] + 30, f[1] + 16), (f[0] + 60, f[1] + 28)]); pg.wait_for_timeout(SC.WAIT); n3 = SC.card(pg)['report']['strokes']
                SC.press(pg, 'BACK', SC.WAIT)
                note('Signature', 'a stroke on the saved card draws nothing: it opens the field', n3 == len(SC.STROKES) and held() == hall and page.has('SIGNED'), n3)
                keep(page, 'ending card signed'); page.shot('ending_card_signed'); sig_done = True
        still = page.has('QUEST COMPLETE')
        note('Ending card', 'still up on THE END (last dump, state $%02X)' % ds[-1].state, still, '')
        if card_at is None: note('Ending card', 'shown during the credits', False, 'never appeared')
        page.shot('the_end')
        # Start: back to the title; the card must go
        dumps = G.seg('after_the_end', ['run 8 T'] + hold('', 400, 50))
        for p in dumps: page.feed(p, 130)
        note('After THE END', 'Start: the card goes away (state $%02X)' % Dump(dumps[-1]).state, not page.has('QUEST COMPLETE'), ' | '.join(page.strings()[:10]))
        page.shot('after_the_end')
        # the run just signed, in PROGRESS > STATS > SIGNED RUNS (0.47 / Link 0.14). The title shows the quiet screen (Link
        # 0.21; the waiting screen before), so first back into a game (a later session: the run's last full save block, in play)
        later = sorted(glob.glob(os.path.join(A.work, '*_twinkle_stone_everything', 'd*.bin')))
        if later: page.feed(later[-1], 1500)
        page.tab('PROGRESS'); page.sub('STATS'); page.pg.wait_for_timeout(200)
        if page.click_text('SIGNED RUNS ('):
            page.pg.wait_for_timeout(600); t = page.strings()
            note('Signed runs', 'STATS > SIGNED RUNS shows the run just signed', 'SIGNED RUN 1 OF 1' in t and any(s.endswith('%') for s in t), [s for s in t if s][:14])
            keep(page, 'signed runs'); page.shot('signed_runs'); page.click_text('BACK', exact=True)
        else: note('Signed runs', 'STATS > SIGNED RUNS button', False, page.strings()[:10])
        note('Page', 'page errors in the whole run', not page.errs, page.errs[:5])
        # ------------------------------------------------------------ 5. the same screens at other screen shapes
        play = sorted(glob.glob(os.path.join(A.work, '*_sweep_*', 'd*.bin')))
        ce = sorted(glob.glob(os.path.join(A.work, '*_ending', 'd*.bin')))
        for size in ((854, 480), (480, 800), (600, 480)):
            p2 = Page(ctx, size, play[-1])            # same browser context: the run's bestiary, stats and hall
            p2.feed(play[-1], 1500)
            p2.tab('PROGRESS'); p2.sub('STORY'); p2.click_text('TAP TO SHOW A HINT'); offcanvas(p2, 'story %dx%d' % size); keep(p2, 'story %dx%d' % size); p2.shot('story_%dx%d' % size)
            p2.sub('ITEMS'); p2.click_text('+HEART HOLDERS'); offcanvas(p2, 'hints %dx%d' % size); keep(p2, 'hints %dx%d' % size); p2.shot('hints_%dx%d' % size)
            p2.sub('MONSTERS'); offcanvas(p2, 'monsters %dx%d' % size); p2.shot('monsters_%dx%d' % size)
            if cred: p2.feed(ce[min(len(ce) - 1, cred[0] + 3)], 800)
            keep(p2, 'ending %dx%d' % size); offcanvas(p2, 'ending %dx%d' % size); p2.shot('ending_card_%dx%d' % size)
            note('Layouts', 'ending card at %dx%d' % size, p2.has('QUEST COMPLETE') and (p2.has('TAP TO SIGN') or p2.has('SIGNED')), [s for s in p2.strings()][:8])
            if p2.errs: note('Layouts', 'page errors at %dx%d' % size, False, p2.errs[:3])
        br.close()
    # ------------------------------------------------------------ report
    json.dump(FIND, open(os.path.join(OUT, 'findings.json'), 'w'), indent=1)
    json.dump(FRAMES, open(os.path.join(OUT, 'frames.json'), 'w'))
    with open(os.path.join(OUT, 'findings.md'), 'w') as f:
        f.write('# Shantae Link 0.13: headless playthrough\n\nRun %s, %d s. %d checks: %d ok, %d to look at, %d failed.\n\n' % (
            time.strftime('%Y-%m-%d %H:%M'), time.time() - t0, len(FIND), sum(x['result'] == 'ok' for x in FIND),
            sum(x['result'] == 'FLAG' for x in FIND), sum(x['result'] == 'FAIL' for x in FIND)))
        f.write('| Result | Where | Check | Detail |\n|---|---|---|---|\n')
        for x in FIND: f.write('| %s | %s | %s | %s |\n' % (x['result'], x['area'], x['check'], x['detail'].replace('|', '/').replace('\n', ' ')[:600]))
    # a local gallery beside the renders (game art: for this PC only)
    import html
    shots = sorted(f for f in os.listdir(OUT) if f.endswith('.png'))
    with open(os.path.join(OUT, 'index.html'), 'w') as f:
        f.write('<!doctype html><meta charset="utf-8"><title>Link playthrough</title><style>body{font:14px system-ui;background:#141018;color:#eee;margin:16px}'
                'figure{display:inline-block;margin:6px;vertical-align:top}img{image-rendering:pixelated;width:320px;border:1px solid #444}'
                'figcaption{width:320px;font-size:12px;color:#bbb}td{border-top:1px solid #333;padding:3px 6px;vertical-align:top;font-size:12px}'
                '.FLAG{color:#f0c040}.FAIL{color:#ff6060}.ok{color:#70d070}</style><h1>Shantae Link 0.13: headless playthrough</h1>')
        f.write('<p>Game art: for this PC only. Findings: <a href="findings.md">findings.md</a></p>')
        for s in shots: f.write('<figure><img src="%s"><figcaption>%s</figcaption></figure>' % (html.escape(s), html.escape(s[:-4].replace('_', ' '))))
        f.write('<h2>Checks</h2><table>')
        for x in FIND: f.write('<tr><td class="%s">%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (x['result'], x['result'], html.escape(x['area']), html.escape(x['check']), html.escape(x['detail'][:700])))
        f.write('</table>')
    print('done in %d s' % (time.time() - t0))

if __name__ == '__main__':
    main()
