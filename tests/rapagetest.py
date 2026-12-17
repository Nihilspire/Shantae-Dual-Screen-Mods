#!/usr/bin/env python3
"""rapagetest.py [OUT] [--old=APK_OR_DIR] - Shantae Link's view of the shared page after a change meant for Shantae Dual only.

The page in RetroArch mode (linkapp/ra.js over the fake RetroArch linktest.py --ra uses) against the page of an older Shantae Link
build, in headless Chromium on a stepped clock, so the two pages compare whatever else the machine is doing:
  1. every view (SHANTAE, MAP, SIGNPOSTS, PROGRESS's ITEMS, MONSTERS, STORY and STATS, OPTIONS) at 640x480 from four dumps: pixel
     for pixel and string for string, no page errors;
  2. OPTIONS at four more screen shapes from the same dumps, and at sd.buttons 150 and 200;
  3. the RetroArch state-slot rows tapped in the same order in both pages (SAVE on a slot not saved yet, SAVE then SURE? on a used
     one, LOAD then SURE?, a tap on nothing, RETROARCH MENU while armed, PICK ROM, another slot's button while armed): what goes to
     RetroArch and what the rows show.
Written for Dual 0.60 (save cards on OPTIONS, Dual mode only): Link 0.20's page against 0.60's, 230 checks, all passed. A change
meant for Shantae Link fails it on purpose.
--old: a Shantae Link APK, or a folder of the page's .js files (default: the newest "Shantae Link X.Y.apk" beside the repo).
Dumps: the night walk (caravantest.py), the device's Risky's Hideout state, the Tinkertank (bosstest.py) and lk60 (the Nov 30 smoke
test), those found. OUT (default /home/claude/work/rapagetest) gets the shots that differ and the taps' shots: game art, keep them
out of chat. About 5 minutes."""
import os, sys, re, io, json, glob, base64, shutil, zipfile, tempfile, datetime
sys.path.insert(0, '/home/claude/work'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
import mock_ra
mock_ra.use('gambatte')
ROOT = '/home/claude/shantae-dual'
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), '/home/claude/work/rapagetest'); os.makedirs(OUT, exist_ok=True)
def newest_link():
    apks = glob.glob(os.path.join(os.path.dirname(os.path.realpath(ROOT)), 'Shantae Link *.apk'))
    ver = lambda p: tuple(int(n) for n in re.findall(r'(\d+)\.(\d+)\.apk$', p)[0])
    return max(apks, key=ver) if apks else ''
OLDSRC = newest_link()
for a in sys.argv[1:]:
    if a.startswith('--old='): OLDSRC = a[6:]
rom = open('/home/claude/work/shantae.gbc', 'rb').read(); ROMB64 = base64.b64encode(rom).decode()
RAJS = open(ROOT + '/linkapp/ra.js').read()
NEW = ROOT + '/app/assets/link'
tmp = tempfile.mkdtemp(prefix='rapage_'); OLD = tmp + '/link'; shutil.copytree(NEW, OLD)   # this index.html (no ra.js tag), the old scripts
if os.path.isdir(OLDSRC):
    for f in os.listdir(OLDSRC):
        if f.endswith('.js') and f != 'ra.js': shutil.copy(os.path.join(OLDSRC, f), OLD + '/' + f)
else:
    with zipfile.ZipFile(OLDSRC) as z:
        for n in z.namelist():
            if n.startswith('assets/link/') and n.endswith('.js') and not n.endswith('/ra.js'): open(OLD + '/' + n.split('/')[-1], 'wb').write(z.read(n))
print('old page from', OLDSRC, flush=True)
FAILS = []; NCHK = [0]
def check(where, ok, what):
    NCHK[0] += 1
    if not ok: FAILS.append('%s: %s' % (where, what)); print('[FAIL] %s: %s' % (where, what), flush=True)

# ---- RetroArch as linktest.py --ra fakes it (tests/mock_ra.py answers what the Gambatte core lets RetroArch read)
RA_REGIONS = [(0x8000, 0xA000), (0xA000, 0xC000), (0xC000, 0xD000), (0xD000, 0xE000), (0xFE00, 0xFE20),
              (0xFF00, 0xFF80), (0xFF80, 0x10000), (0xFF80, 0xFFFF), (0x10000, 0x12000), (0x14000, 0x16000), (0x12000, 0x14000)]
def ra_blocks(d):
    out = {}
    for r0, r1 in RA_REGIONS:
        for pgs in range(r0 & ~0xFF, r1, 0x100):
            s = max(r0, pgs); n = min(r1, pgs + 0x100) - s
            b_, err = mock_ra.ra_read(d, s, n)
            if b_ is not None and len(b_) == n: out['%d:%d' % (s, n)] = b_.hex()
    return out
STATUS = json.dumps(json.dumps(dict(linked=True, state='PLAYING', system='game_boy', game='Shantae (USA)', crc='e994b59b',
                                    version='1.21.0', memErr='', host='127.0.0.1', port=55355, age=5)))
ROMINFO = json.dumps(json.dumps(dict(name='Shantae (USA).gbc', crc='e994b59b', ok=True)))
MOCK = """
try { localStorage.setItem('sd.tour', '1'); localStorage.setItem('sd.setupTour', '1'); } catch (e) {}   // Link 0.21: both tours seen
var ROMALL = '%s', romBin = atob(ROMALL), BLK = %s;
window.__sent = [];
window.RA = { version: function () { return '0.1'; },
  read: function (csv) { return csv.split(',').map(function (it) { var q = it.split(':'), b = BLK[parseInt(q[0], 16) + ':' + q[1]];
      return b && b.length === +q[1] * 2 ? b : ''; }).join(','); },
  status: function () { return %s; },
  send: function (c) { __sent.push(c); }, sendPaced: function (c, g) { __sent.push('PACED ' + g + 'ms ' + c); },
  write: function (ah, h) { __sent.push('WRITE ' + ah + ' ' + h); },
  rom: function (off, len) { return off < romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  setPace: function (h, f) {}, setHot: function (c) {},
  beat: function (s) {}, lastHang: function () { return ''; },
  romInfo: function () { return %s; }, pickRom: function () { __sent.push('PICKROM'); }, editHost: function () { __sent.push('EDITHOST'); } };
"""
# the page's text as drawn (playthrough.py's hook): [text, x, y, scale, colour] since the last whole-canvas fill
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
      if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__frame.push([String(s), x, y, scale || 1, String(color)]);
      return t.apply(this, arguments);
    };
    G.__hooked = true; return G;
  }
  var g;
  Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) { g = hook(v); } });
})();
"""
BLOCKS = {}
def mock(name, d):
    if name not in BLOCKS: BLOCKS[name] = json.dumps(ra_blocks(d))
    return MOCK % (ROMB64, BLOCKS[name], STATUS, ROMINFO) + RAJS

T0 = datetime.datetime(2026, 11, 30, 12)
def open_page(b, vw, vh, name, d, root, ls):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.clock.install(time=T0)
    pg.add_init_script(HOOK)
    pg.add_init_script(mock(name, d))
    for k, v in ls.items(): pg.add_init_script('try { localStorage.setItem(%s, %s); } catch (e) {}' % (json.dumps(k), json.dumps(json.dumps(v))))
    pg.goto('file://' + root + '/index.html')
    pg.clock.pause_at(T0 + datetime.timedelta(seconds=30))
    for _ in range(80): pg.clock.run_for(100); pg.wait_for_timeout(15)    # 8 s of page time (RetroArch's first start scans the ROM)
    return ctx, pg, errs
def png(pg): return Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
def texts(pg): return pg.evaluate('window.__frame')
def geom(pg): return pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [c.width,c.height,r.left,r.top,r.width,r.height]})()")
def click(pg, lx, ly):
    W, H, L, T, RW, RH = geom(pg); pg.mouse.click(L + (lx + 0.5) * RW / W, T + (ly + 0.5) * RH / H)
    pg.clock.run_for(100); pg.wait_for_timeout(30)
def centre(t): return t[1] + len(t[0]) * 4 * t[3], t[2] + 4 * t[3]

DUMPS = [('night', '/home/claude/work/caravan_t/ghost_new_night.bin'), ('hideout', '/home/claude/work/hideout/auto.bin'),
         ('tank', '/home/claude/work/boss_t/tank.bin'), ('lk60', '/home/claude/work/smoke/dumps/lk60.bin')]
DUMPS = [(n, open(p, 'rb').read()) for n, p in DUMPS if os.path.exists(p) or print('(no %s dump: %s)' % (n, p))]
VIEWS = [('shantae', {'sd.tab': 'status'}), ('map', {'sd.tab': 'world', 'sd.worldView': 'map'}),
         ('signs', {'sd.tab': 'world', 'sd.worldView': 'signs'}), ('items', {'sd.tab': 'list', 'sd.progView': 'items'}),
         ('monsters', {'sd.tab': 'list', 'sd.progView': 'monsters'}), ('story', {'sd.tab': 'list', 'sd.progView': 'story'}),
         ('stats', {'sd.tab': 'list', 'sd.progView': 'stats'}), ('options', {'sd.tab': 'options'})]
MUST = {'options': 'RETROARCH STATE SLOTS', 'items': 'ITEMS', 'story': 'STORY', 'stats': 'STATS'}   # proof the view is up, not a setup screen
SHAPES = [(640, 480), (854, 480), (480, 800), (413, 360), (620, 540)]

def compare(b, tag, vw, vh, name, d, ls, must=None):
    shots, txt, errs = [], [], []
    for root in (OLD, NEW):
        ctx, pg, e = open_page(b, vw, vh, name, d, root, ls)
        shots.append(png(pg)); txt.append(texts(pg)); errs.append(e); ctx.close()
    box = ImageChops.difference(shots[0], shots[1]).getbbox()
    where = '%s %s %dx%d' % (tag, name, vw, vh)
    check(where + ': pixels as the old page', box is None, 'differs in %s' % (box,))
    check(where + ': text as the old page', txt[0] == txt[1], 'old %d strings, new %d' % (len(txt[0]), len(txt[1])))
    check(where + ': no page errors', not errs[0] and not errs[1], (errs[0] + errs[1])[:3])
    if must: check(where + ': shows ' + must, any(t[0] == must for t in txt[1]), [t[0] for t in txt[1]][:12])
    if box is not None:
        shots[0].save('%s/%s_%s_%dx%d_old.png' % (OUT, tag, name, vw, vh)); shots[1].save('%s/%s_%s_%dx%d_new.png' % (OUT, tag, name, vw, vh))

def taps(b, vw, vh, name, d, root):
    """The state-slot rows, tapped in a fixed order: [(step, sent to RetroArch, the rows' labels and message)], page errors."""
    ctx, pg, errs = open_page(b, vw, vh, name, d, root, {'sd.tab': 'options'})
    def button_of(slot, what):        # slot 1-4 in reading order; SAVE (or SURE? in its place) and LOAD by column
        row = [t for t in texts(pg) if t[0] in ('SAVE', 'LOAD', 'SURE?')]
        ys = sorted(set(t[2] for t in row)); y = ys[(slot - 1) // 2]
        inrow = sorted([t for t in row if t[2] == y], key=lambda t: t[1])       # SAVE1 LOAD1 SAVE2 LOAD2 across
        return inrow[((slot - 1) % 2) * 2 + (0 if what == 'save' else 1)]
    log = []
    def step(label, fn):
        n0 = len(pg.evaluate('__sent')); fn()
        sent = pg.evaluate('__sent')[n0:]
        shown = [t[0] for t in texts(pg) if t[0] in ('SAVE', 'LOAD', 'SURE?') or t[0].startswith(('SAVED', 'LOADED', 'FAILED'))]
        log.append((label, sent, shown))
        png(pg).save('%s/taps_%dx%d_%s_%02d.png' % (OUT, vw, vh, 'old' if root == OLD else 'new', len(log)))
    tapb = lambda slot, what: (lambda: click(pg, *centre(button_of(slot, what))))
    step('SAVE slot 1 (not saved yet: saves)', tapb(1, 'save'))
    step('SAVE slot 1 (used: arms)', tapb(1, 'save'))
    step('SURE? slot 1 (saves)', tapb(1, 'save'))
    step('LOAD slot 2 (arms)', tapb(2, 'load'))
    step('a tap on nothing (disarms)', lambda: click(pg, *centre([t for t in texts(pg) if t[0] == '1'][0])))   # slot 1's card, off its buttons
    step('LOAD slot 2 (arms again)', tapb(2, 'load'))
    step('LOAD slot 2 again (loads)', tapb(2, 'load'))
    step('SAVE slot 1 (used: arms)', tapb(1, 'save'))
    menu = [t for t in texts(pg) if t[0] == 'RETROARCH MENU'][0]
    step('RETROARCH MENU while slot 1 is armed', lambda: click(pg, *centre(menu)))
    step('SAVE slot 1 after the menu button', tapb(1, 'save'))
    pick = [t for t in texts(pg) if t[0] == 'PICK ROM'][0]
    step('PICK ROM', lambda: click(pg, *centre(pick)))
    step('LOAD slot 4 (arms)', tapb(4, 'load'))
    step('SAVE slot 3 while slot 4 LOAD is armed', tapb(3, 'save'))
    ctx.close()
    return log, errs

with sync_playwright() as p:
    b = p.chromium.launch()
    print('== 1. every view at 640x480', flush=True)
    for name, d in DUMPS:
        for tag, ls in VIEWS: compare(b, tag, 640, 480, name, d, ls, MUST.get(tag))
    print('== 2. OPTIONS at four more shapes, and sd.buttons 150 / 200', flush=True)
    for name, d in DUMPS:
        for vw, vh in SHAPES[1:]: compare(b, 'options', vw, vh, name, d, {'sd.tab': 'options'}, MUST['options'])
    for name, d in DUMPS[:3]:
        for big in (150, 200): compare(b, 'options_big%d' % big, 640, 480, name, d, {'sd.tab': 'options', 'sd.buttons': big}, MUST['options'])
    print('== 3. the RetroArch state-slot rows, tapped', flush=True)
    for vw, vh in ((640, 480), (413, 360)):
        name, d = DUMPS[0]
        (lo, eo), (ln, en) = taps(b, vw, vh, name, d, OLD), taps(b, vw, vh, name, d, NEW)
        check('taps %dx%d: as many steps' % (vw, vh), len(lo) == len(ln) == 13, '%d / %d' % (len(lo), len(ln)))
        for a, c in zip(lo, ln):
            check('taps %dx%d: %s' % (vw, vh, a[0]), a == c, 'old %s / new %s' % (a[1:], c[1:]))
        check('taps %dx%d: no page errors' % (vw, vh), not eo and not en, (eo + en)[:3])
        print('  %dx%d, the new page:' % (vw, vh))
        for l, s, sh in ln:
            s = [re.sub(r'(STATE_SLOT_(MINUS|PLUS)\|?)+', lambda m: '%d x MINUS, %d x PLUS, ' % (m.group(0).count('MINUS'), m.group(0).count('PLUS')), c) for c in s]
            print('    %-42s sent %-58s shows %s' % (l, s, ' '.join(sh)))
    b.close()
shutil.rmtree(tmp, ignore_errors=True)
print('\n%d checks, %d failed' % (NCHK[0], len(FAILS)) if FAILS else '\n%d checks, all passed' % NCHK[0])
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
