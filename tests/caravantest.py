#!/usr/bin/env python3
"""caravantest.py [OUT] - the Zombie Caravan on the Link page (Shantae Link 0.15; SHANTAE-RAM.md "Zombie Caravan").

The night card and the map's ways card follow $CAB9 (the caravan's spot, 1-4), $CA9D (Rottytops' step: it only moves at
6) and $C3FD (a move due since nightfall). Dumps come from the desktop driver: the debug game warped to each caravan area
with those bytes poked, plus two played moments: Ghost Forest's right edge walked while a move is due (the game picks a
new spot, and the page must show it), and nightfall setting $C3FD. Every dump goes through one page per mode (Shantae
Dual's Native mock as in linktest.py, and Shantae Link's ra.js over a fake RetroArch), the night and ways cards are
opened and their rows read from GbGfx.text (playthrough.py's hook). Then the longest night card at four screen shapes
and the three LINK BUTTONS sizes: every row drawn, and inside the card.
OUT (default /home/claude/work/caravan_t/shots) gets screenshots with the level's own tiles: game art, keep out of chat.
About 4 minutes."""
import base64, json, os, subprocess, sys
sys.path.insert(0, '/home/claude/work'); sys.path.insert(0, '/home/claude/shantae-dual/tests')
sys.path.insert(0, '/home/claude/shantae-dual/tools/re')
os.environ.setdefault('SHANTAE_ROM', '/home/claude/work/shantae.gbc')       # tools/re/objlist.py reads it
from playwright.sync_api import sync_playwright
from lzss import lzss
import mock_ra
from bfs import HK
from allobj import room_objects
from objlist import TYPES

ROOT = '/home/claude/shantae-dual'; DRIVE = ROOT + '/out/host/drive'; ROMF = '/home/claude/work/shantae.gbc'
WORK = '/home/claude/work/caravan_t'
OUT = sys.argv[1] if len(sys.argv) > 1 else WORK + '/shots'
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
rom = open(ROMF, 'rb').read()
mock_ra.use('gambatte')
FAILS = []
def check(where, ok, what):
    print('[%s] %s: %s' % ('ok' if ok else 'FAIL', where, what), flush=True)
    if not ok: FAILS.append('%s: %s' % (where, what))

# ------------------------------------------------------------------------------------------------ the game (driver)
def drive(lines):
    return subprocess.run([DRIVE, ROMF, '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=600).stdout
def u16(d, a): return d[a] | d[a + 1] << 8
def room_key(d):   # tools/re/bfs.py key_of, from a dump
    c = d[0xC9E9:0xC9E9 + 22]
    return '%02X:%02X00|%d|%d|%d|%d' % (c[17], c[16], u16(c, 0), u16(c, 3), u16(c, 11) + 160, u16(c, 13) + 128)
NIGHT, DAY = 0x80, 0x00
def place(name, warp, clock, step, spot, due):
    """The debug game warped to `warp` at the given clock (high byte), with $CA9D, $CAB9 and $C3FD poked."""
    p, st = '%s/%s.bin' % (WORK, name), '%s/%s.st' % (WORK, name)
    drive(['load /home/claude/work/st/d4.st', 'poke C3EA %02X' % clock, 'poke C3E9 00', 'poke CA9D %02X' % step, 'poke CAB9 %02X' % spot,
           'poke C3FD 00', 'warp %02X' % warp, 'run 300', 'poke CA9D %02X' % step, 'poke CAB9 %02X' % spot, 'poke C3FD %02X' % due,
           'run 4', 'dump ' + p, 'save ' + st])
    return p

PAIR = {1: ('MENS DESERT', 'NAGA WASTELAND'), 2: ('EAGLE WASTELAND', 'MUD BOG'), 3: ('RAIN STORM RIVER', 'SNAIL WASTELAND'),
        4: ('GHOST FOREST', 'ARCHER FOREST')}
SHORT = {1: ' MENS DESERT / NAGA', 2: ' EAGLE / MUD BOG', 3: ' RAIN STORM / SNAIL', 4: ' GHOST / ARCHER'}
def known(spot, night=True):
    return ['ZOMBIE CARAVAN TONIGHT' if night else 'ZOMBIE CARAVAN AT NIGHT', 'BETWEEN ' + PAIR[spot][0], 'AND ' + PAIR[spot][1]]
def moving(was, night=True):
    return ['ZOMBIE CARAVAN TONIGHT' if night else 'ZOMBIE CARAVAN AT NIGHT', 'IT MOVES: ONE OF THESE'] + [SHORT[s] for s in (1, 2, 3, 4) if s != was]
OLD = ['THE ZOMBIE CARAVAN ONLY', 'APPEARS AT NIGHT']
# name, warp, clock, $CA9D, $CAB9, $C3FD, night card rows, ways card rows, text no row may contain
CASES = [
    ('ghost_new_night', 0x14, NIGHT, 0, 4, 0, ['IT IS NIGHT'] + known(4), ['< ZOMBIE SWAMP', '> ARCHER FOREST', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE'] + OLD),
    ('archer_new_day', 0x15, DAY, 0, 4, 0, ['IT IS DAY'] + known(4, False), ['< GHOST FOREST', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE'] + OLD),
    ('mens_1', 0x19, NIGHT, 6, 1, 0, known(1), ['> NAGA WASTELAND', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('naga_1', 0x1E, NIGHT, 6, 1, 0, known(1), ['< MENS DESERT', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('eagle_2', 0x20, NIGHT, 6, 2, 0, known(2), ['> MUD BOG', 'SIDE BANDIT TOWN GATES', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('mudbog_2', 0x0B, NIGHT, 6, 2, 0, known(2), ['< EAGLE WASTELAND', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('rain_3', 0x0D, NIGHT, 6, 3, 0, known(3), ['> SNAIL WASTELAND', 'NIGHT> CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('snail_3', 0x1F, NIGHT, 6, 3, 0, known(3), ['< RAIN STORM RIVER', 'NIGHT< CARAVAN GATES'], ['IT MOVES', 'MAYBE']),
    ('ghost_elsewhere', 0x14, NIGHT, 6, 2, 0, known(2), ['> ARCHER FOREST'], ['NIGHT>', 'NIGHT<', 'IT MOVES']),
    ('mens_due', 0x19, NIGHT, 6, 1, 1, moving(1), ['> NAGA WASTELAND'], ['BETWEEN', 'NIGHT>', SHORT[1].strip()]),
    ('mudbog_due', 0x0B, NIGHT, 6, 1, 1, moving(1), ['< EAGLE WASTELAND', 'NIGHT< MAYBE CARAVAN'], ['BETWEEN', 'CARAVAN GATES']),
    ('ghost_moved_day', 0x14, DAY, 6, 4, 0, ['IT IS DAY'] + moving(4, False), ['> ARCHER FOREST'], ['BETWEEN', 'NIGHT>', SHORT[4].strip()]),
    ('gates_2', 0x1D, NIGHT, 6, 2, 0, known(2), ['< EAGLE WASTELAND', '> MUD BOG', 'DOOR ZOMBIE CARAVAN'], ['GHOST', 'ARCHER', 'IT MOVES']),
    ('gates_new', 0x1D, NIGHT, 0, 4, 0, known(4), ['< GHOST FOREST', '> ARCHER FOREST', 'DOOR ZOMBIE CARAVAN'], ['IT MOVES', 'MAYBE']),
]
DUMPS = []   # (name, path, night rows, ways rows, never)
print('== driver dumps', flush=True)
for name, warp, clock, step, spot, due, nr, wr, nv in CASES:
    p = place(name, warp, clock, step, spot, due); d = open(p, 'rb').read()
    ok = d[0xCAB9] == spot and d[0xCA9D] == step and d[0xC3FD] == due and bool(d[0xC3EA] & 0x80) == (clock == NIGHT or warp == 0x1D) and d[0xC39D] == 2
    check('dump ' + name, ok, 'CAB9 %d CA9D %d C3FD %d time %04X state %d room %s' % (d[0xCAB9], d[0xCA9D], d[0xC3FD], u16(d, 0xC3E9), d[0xC39D], room_key(d)))
    DUMPS.append((name, p, nr, wr, nv))
# played: a move due, Ghost Forest's right edge walked at night -> the game picks a new spot, and Shantae lands in Archer Forest
pb = place('walk_before', 0x14, NIGHT, 6, 4, 1); db = open(pb, 'rb').read()
H = HK.get(room_key(db)); px, py = u16(db, 0xCB43), u16(db, 0xCB45)
edges = [e for e in room_objects(H) if e['script'][0] == 0x0A and TYPES.get(e['script'][1], (0,))[0] == 106 and e['par'][0] == 2] if H else []
check('walk: Ghost Forest has a right edge', bool(edges), '%d right edges in %s' % (len(edges), room_key(db)))
DUMPS.append(('walk_before', pb, moving(4), ['> ARCHER FOREST'], ['BETWEEN', 'NIGHT>']))
if edges:
    e = edges[0]; x = e['x2'] - 28; y = py if e['y2'] <= py <= e['y1'] else e['y1'] - 24
    pa = WORK + '/walk_after.bin'
    drive(['load %s/walk_before.st' % WORK, 'run 2', 'poke FF70 3', 'poke D034 %02X' % (x & 255), 'poke D035 %02X' % (x >> 8),
           'poke D037 %02X' % (y & 255), 'poke D038 %02X' % (y >> 8), 'run 20', 'run 220 R', 'run 200', 'dump ' + pa])
    da = open(pa, 'rb').read(); new = da[0xCAB9]
    check('walk: the game picked a new spot', new in (1, 2, 3) and da[0xC3FD] == 0 and room_key(da).startswith('66:4000|1280|5120'),
          'CAB9 4 -> %d, C3FD %d, room %s' % (new, da[0xC3FD], room_key(da)))
    if new in PAIR: DUMPS.append(('walk_after', pa, known(new), ['< GHOST FOREST'], ['NIGHT<', 'IT MOVES', 'MAYBE']))
# played: nightfall with the caravan moving ($CA9D = 6) sets $C3FD, so tonight's spot isn't known
pd = place('dusk_before', 0x14, DAY, 6, 4, 0)
DUMPS.append(('dusk_before', pd, ['IT IS DAY'] + moving(4, False), [], ['BETWEEN']))
pn = WORK + '/dusk_after.bin'
drive(['load %s/dusk_before.st' % WORK, 'run 2', 'poke C3EA 7F', 'poke C3E9 F0', 'run 150', 'dump ' + pn])
dn = open(pn, 'rb').read()
check('nightfall sets $C3FD', dn[0xC3FD] == 1 and dn[0xC3EA] & 0x80, 'C3FD %d time %04X' % (dn[0xC3FD], u16(dn, 0xC3E9)))
DUMPS.append(('dusk_after', pn, ['IT IS NIGHT'] + moving(4), [], ['BETWEEN']))

# ------------------------------------------------------------------------------------------------ the page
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
tiles, _ = lzss(rom, 0x3964A3, 0x1800)
def video(d):   # as linktest.py
    v = d[0x18000:0x1C000] + d[0x1C000:0x1C080] + d[0xFE00:0xFEA0] + bytes([d[0xFF40], d[0xFF42], d[0xFF43], d[0xFF4A], d[0xFF4B]])
    return base64.b64encode(v).decode()
def dual_mock(d):   # linktest.py's Native mock (Shantae Dual), fed later dumps through __set
    return """
try { localStorage.setItem('sd.tour', '1'); } catch (e) {}     // Dual 0.62: the Link screen's tour seen
var romBin = atob('%s');
var D = '%s', V = %s, FONT = '%s';
var bin = atob(D), mem = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) mem[i] = bin.charCodeAt(i);
window.__set = function (d, v) { var b = atob(d); for (var i = 0; i < b.length; i++) mem[i] = b.charCodeAt(i); V = v; };
window.Native = { dual: function () { return true; }, running: function () { return true; }, version: function () { return '0.1'; },
  mem: function (spec) { var out = ''; spec.split(',').forEach(function (p) { var q = p.split(':'), wb = -1;
      if (/^w[0-7]$/.test(q[0])) { wb = +q[0][1]; q = q.slice(1); }
      var ad = parseInt(q[0], 16), n = q[1] ? +q[1] : 1;
      for (var k = 0; k < n; k++) { var a = (ad + k) & 0xFFFF, v = wb >= 0 && mem.length >= 0x18000 ? mem[0x10000 + wb * 0x1000 + (a & 0xFFF)] : mem[a];
        out += ('0' + (v | 0).toString(16)).slice(-2); } }); return out; },
  video: function () { return V; }, font: function () { return FONT; },
  rom: function (off, len) { return off + len <= romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  slots: function () { return '[]'; }, thumb: function () { return ''; }, saveSlot: function () { return true; }, loadSlot: function () { return true; },
  gbaMode: function () { return true; }, equip: function () { return true; }, overlay: function () { return false; },
  ff: function () { return false; }, input: function () {}, menu: function () {}, close: function () {} };
""" % (base64.b64encode(rom).decode(), base64.b64encode(d[:0x18000]).decode(), json.dumps(video(d)), base64.b64encode(tiles[0x1000:0x1800]).decode())
RA_REGIONS = [(0x8000, 0xA000), (0xA000, 0xC000), (0xC000, 0xD000), (0xD000, 0xE000), (0xFE00, 0xFE20),
              (0xFF00, 0xFF80), (0xFF80, 0x10000), (0xFF80, 0xFFFF), (0x10000, 0x12000), (0x14000, 0x16000), (0x12000, 0x14000)]
def ra_blocks(d):   # as linktest.py --ra: every block ra.js can ask for, as RetroArch (Gambatte) answers it
    out = {}
    for r0, r1 in RA_REGIONS:
        for pg in range(r0 & ~0xFF, r1, 0x100):
            s = max(r0, pg); n = min(r1, pg + 0x100) - s
            b, err = mock_ra.ra_read(d, s, n)
            if b is not None and len(b) == n: out['%d:%d' % (s, n)] = b.hex()
    return out
STATUS = dict(linked=True, state='PLAYING', system='game_boy', game='Shantae (USA)', crc='e994b59b', version='1.22.2', memErr='', host='127.0.0.1', port=55355, age=5)
ROMINFO = dict(name='Shantae (USA).gbc', crc='e994b59b', ok=True)
def ra_mock(d):   # playthrough.py's fake RetroArch, then Shantae Link's ra.js
    return """
try { localStorage.setItem('sd.tour', '1'); localStorage.setItem('sd.setupTour', '1'); } catch (e) {}   // Link 0.21: both tours seen
var romBin = atob('%s'), BLK = %s;
window.__setRA = function (b) { BLK = b; };
window.RA = { version: function () { return '0.15'; },
  read: function (csv) { return csv.split(',').map(function (it) { var q = it.split(':'), b = BLK[parseInt(q[0], 16) + ':' + q[1]];
      return b && b.length === +q[1] * 2 ? b : ''; }).join(','); },
  status: function () { return %s; }, send: function () {}, sendPaced: function () {}, write: function () {},
  rom: function (off, len) { return off < romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  setPace: function () {}, setHot: function () {}, beat: function () {}, lastHang: function () { return ''; },
  romInfo: function () { return %s; }, pickRom: function () {}, editHost: function () {} };
""" % (base64.b64encode(rom).decode(), json.dumps(ra_blocks(d)), json.dumps(json.dumps(STATUS)), json.dumps(json.dumps(ROMINFO))) + open(ROOT + '/linkapp/ra.js').read()

def card_box(W):   # link.js resize() and panel(), map.js drawCard: the card's x and width
    px, pw = (176, W - 180) if W >= 400 else (4, W - 8)
    ix, iw = px + 10, (pw // 8) * 8 - 20
    return ix + 38, min(iw - 40, 216)
def fit_of(W): return (card_box(W)[1] - 8) // 8        # characters that fit on a card row (map.js drawCard)
def want_moving_day(fit):    # ghost_moved_day: day, a move due from spot 4, two fireflies here (the card with the most rows)
    nar = fit < 26; t = 'ZOMBIE CARAVAN AT NIGHT'
    return ['IT IS DAY', 'AT NIGHT ENEMIES HAVE', 'DOUBLE HEALTH', 'FIREFLIES AT NIGHT: 2' if nar else 'FIREFLIES HERE AT NIGHT: 2',
            t if len(t) <= fit else t[7:], 'MOVES TO ONE OF:' if fit < 22 else 'IT MOVES: ONE OF THESE', SHORT[1], SHORT[2], SHORT[3],
            'FIREFLIES DIM ON MAP' if nar else 'FIREFLIES DIM ON THE MAP']
def want_known_night(fit):   # rain_3: night, spot 3 (the longest name), a firefly here
    nar = fit < 26; t = 'ZOMBIE CARAVAN TONIGHT'; a = 'BETWEEN RAIN STORM RIVER'
    return ['IT IS NIGHT', 'DOUBLE ENEMY HEALTH' if nar else 'ENEMIES HAVE DOUBLE HEALTH', 'FIREFLIES OUT HERE: 1',
            t if len(t) <= fit else t[7:], a if len(a) <= fit else 'RAIN STORM RIVER', 'AND SNAIL WASTELAND']
def feed(page, mode, d):
    if mode == 'ra': page.evaluate('(b) => __setRA(b)', ra_blocks(d))
    else: page.evaluate('([d, v]) => __set(d, v)', [base64.b64encode(d[:0x18000]).decode(), video(d)])
def rows(page, W):
    """The open card's rows: GbGfx.text calls right of the side buttons, joined where one ends at the next one's x."""
    cx, cw = card_box(W); by_y = {}
    for s, x, y, k, c in page.evaluate('window.__frame'):
        if x >= cx: by_y.setdefault(y, []).append((x, s, k))
    out = []
    for y in sorted(by_y):
        cur, end, x0 = None, None, None
        for x, s, k in sorted(by_y[y]):
            if cur is not None and abs(x - end) <= 1: cur += s; end = x + len(s) * 8 * k
            else:
                if cur is not None: out.append((cur, x0, y, end))
                cur, end, x0 = s, x + len(s) * 8 * k, x
        if cur is not None: out.append((cur, x0, y, end))
    return out
def open_card(page, k):
    page.evaluate("k => { if (ShantaeMap.cardOpen() !== k) ShantaeMap.card(k); }", k); page.wait_for_timeout(350)
def canvas(page): return page.evaluate("[document.getElementById('c').width, document.getElementById('c').height]")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    first = open(DUMPS[0][1], 'rb').read()
    for mode in ('dual', 'ra'):
        print('== page, %s mode' % mode, flush=True)
        ctx = br.new_context(viewport={'width': 640, 'height': 480}); page = ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.add_init_script(HOOKS + (dual_mock(first) if mode == 'dual' else ra_mock(first)))
        page.add_init_script("try { localStorage.setItem('sd.tab', JSON.stringify('world')); } catch (e) {}")
        page.goto('file://' + ROOT + '/app/assets/link/index.html'); page.wait_for_timeout(4500 if mode == 'ra' else 1500)
        for name, path, nr, wr, nv in DUMPS:
            feed(page, mode, open(path, 'rb').read()); page.wait_for_timeout(1600)
            W, Hc = canvas(page)
            for k, want in (('night', nr), ('ways', wr)):
                open_card(page, k)
                got = [r[0] for r in rows(page, W)]
                miss = [w for w in want if w not in got]
                bad = [r for r in got if any(n in r for n in nv)]
                check('%s %s %s card' % (mode, name, k), not miss and not bad,
                      'rows %s%s%s' % (got, ('; MISSING %s' % miss) if miss else '', ('; SHOULD NOT SHOW %s' % bad) if bad else ''))
                page.screenshot(path='%s/%s_%s_%s.png' % (OUT, mode, name, k))
            open_card(page, '')
        # the longest night cards (a move due by day with fireflies here: 11 rows; a known spot with the longest name) and
        # the ways card's caravan rows at four screen shapes and the three LINK BUTTONS sizes: every row drawn, whole (the
        # ways card cuts long names with a '.'), none past the card's right edge
        paths = dict((n, p) for n, p, *_ in DUMPS)
        for dname, wantf, ways in (('ghost_moved_day', want_moving_day, []),
                                   ('rain_3', want_known_night, ['> SNAIL WASTELAND', 'NIGHT> CARAVAN GATES']),
                                   ('mudbog_due', None, ['< EAGLE WASTELAND', 'NIGHT< MAYBE CARAVAN'])):
            feed(page, mode, open(paths[dname], 'rb').read()); page.wait_for_timeout(1600)
            for size in ('640x480', '854x480', '480x800', '413x360'):
                vw, vh = map(int, size.split('x')); page.set_viewport_size({'width': vw, 'height': vh}); page.wait_for_timeout(300)
                for big in (100, 150, 200):
                    page.evaluate("v => { localStorage.setItem('sd.buttons', JSON.stringify(v)); window.onLayout(); }", big)
                    page.wait_for_timeout(500)
                    W, Hc = canvas(page); cx, cw = card_box(W)
                    for k, want in (('night', wantf(fit_of(W)) if wantf else []), ('ways', ways)):
                        if not want: continue
                        open_card(page, k); rs = rows(page, W)
                        got = [r[0] for r in rs]; miss = [w for w in want if w not in got]
                        ys = [r[2] for r in rs if r[0] in want]                 # the card's rows: from the first wanted one to the last
                        wide = [r[0] for r in rs if ys and min(ys) <= r[2] <= max(ys) + 10 and r[3] > cx + cw - 2]
                        check('%s %s %s card %s buttons %d (%dx%d, %d a row)' % (mode, dname, k, size, big, W, Hc, fit_of(W)), not miss and not wide,
                              '%d rows%s%s' % (len(got), ('; MISSING %s' % miss) if miss else '', ('; PAST THE CARD %s' % wide) if wide else ''))
                        if big == 200 or size == '640x480': page.screenshot(path='%s/%s_%s_%s_size_%s_%d.png' % (OUT, mode, dname, k, size, big))
            page.set_viewport_size({'width': 640, 'height': 480})
            page.evaluate("localStorage.setItem('sd.buttons', '100'); window.onLayout();"); page.wait_for_timeout(300)
        check('%s page errors' % mode, not errs, errs[:5])
        ctx.close()
    br.close()
print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
