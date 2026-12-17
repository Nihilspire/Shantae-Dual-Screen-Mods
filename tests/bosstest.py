#!/usr/bin/env python3
"""bosstest.py [OUT] - the boss health on the Link page (Shantae Link 0.16, all bosses 0.17): in a boss fight the MAP tab shows the
boss's health instead of the map, and the small bar stays on the other tabs.

Dumps come from the desktop driver: Risky's ship (map $03; the opening talk is skipped with B), the Golem ($37, the "Golem stone room"
warp), Dribble Fountain's eye ($23), Twinkle Palace's mask ($3B), Risky in her hideout ($3D) and the Tinkertank ($39), and Cackle Mound's
knight: its scene has no warp id, so the dump comes from a copy of the ROM in WORK whose $37 dispatcher entry (0A:4C05) points at it
(25:609A). The health bytes are poked for low health and for a beaten boss (below zero, or 25 hits taken). Dual's Native mock and Shantae
Link's ra.js over a fake RetroArch (as caravantest.py); the text on screen is read from GbGfx.text. Checked: names, numbers, the boss
found in another slot and with map id 0 (a scene the game enters itself leaves $CBFD alone), the Tinkertank's cogs and stones, Risky not
shown on her ship (her +$63 = 64 is a fade value), the red numbers at a quarter health, the map back once the boss is beaten, the small
bar on the other tabs (not over the panel), and the panel inside the screen at four shapes and three LINK BUTTONS sizes. And (Link
0.21) OPTIONS in the Tinkertank's fight at the same shapes and sizes: nothing drawn under the boss strip, and in RetroArch mode
LOADED n goes in before the version line.
OUT gets screenshots of the panel (our own drawing) and the map's return (game art: keep out of chat). About 5 minutes.
Not covered: hitting a boss for real; the health addresses were found with forced hits (SHANTAE-RAM.md "Object nodes and bosses")."""
import base64, json, os, subprocess, sys
sys.path.insert(0, '/home/claude/work'); sys.path.insert(0, '/home/claude/shantae-dual/tests')
from playwright.sync_api import sync_playwright
from lzss import lzss
import mock_ra
ROOT = '/home/claude/shantae-dual'; DRIVE = ROOT + '/out/host/drive'; ROMF = '/home/claude/work/shantae.gbc'
WORK = '/home/claude/work/boss_t'
OUT = sys.argv[1] if len(sys.argv) > 1 else WORK + '/shots'
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
rom = open(ROMF, 'rb').read(); mock_ra.use('gambatte')
FAILS = []
def check(where, ok, what):
    print('[%s] %s: %s' % ('ok' if ok else 'FAIL', where, what), flush=True)
    if not ok: FAILS.append('%s: %s' % (where, what))

# ------------------------------------------------------------------------------------------------ the game (driver)
def drive(lines, romf=ROMF):
    return subprocess.run([DRIVE, romf, '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=900).stdout
MASH = ['run 4 B', 'run 10'] * 25
def fight(name, warp, batches, extra, romf=ROMF, wait=120, more=()):
    """The debug game warped to `warp`, the opening talk skipped with B, a little more time (and `more` lines); a dump."""
    p = '%s/%s.bin' % (WORK, name)
    drive(['load /home/claude/work/st/d4.st', 'warp %02X' % warp, 'run %d' % wait] + MASH * batches + ['run %d' % extra] + list(more) + ['dump ' + p], romf)
    return open(p, 'rb').read()
def cackle_rom():
    """A copy of the ROM for the driver only: map $37's dispatcher entry goes to Cackle Mound's boss room (25:609A). Never shipped."""
    p = WORK + '/cackle.gbc'; r = bytearray(rom); o = 0x0A * 0x4000 + 0x4C05 - 0x4000
    assert r[o:o + 6].hex() == 'cd4005004025'
    r[o + 3] = 0x9A; r[o + 4] = 0x60; open(p, 'wb').write(r); return p
def poke(d, addr, val):                         # a plain $Cxxx address is in the dump twice: the CPU space and WRAM bank 0
    b = bytearray(d); b[addr] = val & 0xFF
    if 0xC000 <= addr < 0xD000: b[0x10000 + addr - 0xC000] = val & 0xFF
    return bytes(b)
def u16(d, a): return d[a] | d[a + 1] << 8
NODE = lambda i, o: 0x13000 + i * 0x7E + o      # dump offset of node i's byte +o (WRAM bank 3)
def pokew(d, addr, val): return poke(poke(d, addr, val & 0xFF), addr + 1, val >> 8 & 0xFF)
def slot_of(d, bank, lo, hi):
    for n in range(32):
        if d[NODE(n, 0)] != 0xFF and d[NODE(n, 4)] == bank and lo <= u16(d, NODE(n, 2)) < hi: return n
    return -1
def move_slot(d, a, b):
    """The node table with the records of slots a and b swapped (a boss in another slot than the warp put it)."""
    e = bytearray(d); x = bytes(e[NODE(a, 0):NODE(a, 0) + 0x7E]); y = bytes(e[NODE(b, 0):NODE(b, 0) + 0x7E])
    e[NODE(a, 0):NODE(a, 0) + 0x7E] = y; e[NODE(b, 0):NODE(b, 0) + 0x7E] = x
    return bytes(e)
ship = fight('ship', 0x03, 5, 0)
check('ship fight dump', ship[0xC39D] == 2 and ship[0xCBFD] == 3 and ship[NODE(5, 0x64)] == 10 and ship[NODE(2, 0x63)] == 64,
      'state %d map %02X ship HP %d, node 2 +63 %d (a fade value)' % (ship[0xC39D], ship[0xCBFD], ship[NODE(5, 0x64)], ship[NODE(2, 0x63)]))
golem = fight('golem', 0x37, 6, 240)
check('golem fight dump', golem[0xC39D] == 2 and u16(golem, NODE(12, 0x64)) == 39 and golem[NODE(12, 4)] == 0x25,
      'state %d map %02X golem HP %d bank %02X' % (golem[0xC39D], golem[0xCBFD], u16(golem, NODE(12, 0x64)), golem[NODE(12, 4)]))
eye = fight('eye', 0x23, 6, 0)
check('eye fight dump', eye[0xC39D] == 2 and eye[0xC021] == 8 and eye[NODE(4, 4)] == 0x1B,
      'state %d map %02X C021 %d node4 bank %02X pc %04X' % (eye[0xC39D], eye[0xCBFD], eye[0xC021], eye[NODE(4, 4)], u16(eye, NODE(4, 2))))
risky = fight('risky', 0x3D, 6, 0)
check('hideout Risky dump', risky[0xC39D] == 2 and risky[NODE(2, 0x6A)] == 0 and risky[NODE(2, 4)] == 0x17,
      'state %d map %02X hits %d node2 bank %02X pc %04X' % (risky[0xC39D], risky[0xCBFD], risky[NODE(2, 0x6A)], risky[NODE(2, 4)], u16(risky, NODE(2, 2))))
knight = fight('knight', 0x37, 3, 0, cackle_rom(), 400)
kn = slot_of(knight, 0x25, 0x6600, 0x7300)
check('Cackle Mound fight dump', knight[0xC39D] == 2 and kn >= 0 and u16(knight, NODE(kn, 0x64)) == 29,
      'state %d slot %d HP %d pc %04X' % (knight[0xC39D], kn, u16(knight, NODE(kn, 0x64)), u16(knight, NODE(kn, 2))))
mask = fight('mask', 0x3B, 6, 400)
mn = slot_of(mask, 0x27, 0x6D00, 0x7780)
check('Twinkle Palace fight dump', mask[0xC39D] == 2 and mn >= 0 and u16(mask, NODE(mn, 0x6D)) == 11,
      'state %d slot %d HP %d pc %04X' % (mask[0xC39D], mn, u16(mask, NODE(mn, 0x6D)), u16(mask, NODE(mn, 2))))
# the Tinkertank: at the start only the first cog is loaded; then Shantae (node 1 here) is put by the core, so its node is there too
TX = 0xD000 + 0x7E
def stand(x, y, n): return (['poke %04X %02X' % p for p in ((TX + 0x34, x & 255), (TX + 0x35, x >> 8), (TX + 0x37, y & 255), (TX + 0x38, y >> 8))] + ['run 1']) * n
tank = fight('tank', 0x39, 2, 60, wait=400)
check('Tinkertank dump', tank[0xC39D] == 2 and slot_of(tank, 0x1B, 0x6CB0, 0x6CC6) >= 0 and tank[0xC015:0xC019] == bytes(4),
      'state %d manager slot %d C015-18 %s' % (tank[0xC39D], slot_of(tank, 0x1B, 0x6CB0, 0x6CC6), tank[0xC015:0xC019].hex()))
tank_core = fight('tank_core', 0x39, 2, 60, wait=400, more=stand(480, 650, 60))
cn = [n for n in range(32) if tank_core[NODE(n, 0)] != 0xFF and tank_core[NODE(n, 0x19)] == 0x1B and u16(tank_core, NODE(n, 0x1B)) in (0x71B9, 0x71E8)]
check('Tinkertank dump with the core', len(cn) == 1 and u16(tank_core, NODE(cn[0], 0x63)) == 39, 'core slots %s' % cn)
cn = cn[0] if cn else 0
flags = lambda d, *v: poke(poke(poke(poke(d, 0xC015, v[0]), 0xC016, v[1]), 0xC017, v[2]), 0xC018, v[3])
tank_two = flags(tank, 3, 1, 0, 0x82)                                        # one cog whole, one broken (its stone exposed), one stone broken, one done
tank_open = flags(tank_core, 3, 3, 3, 3)                                      # everything broken: only the core is left
tank_low = pokew(tank_open, NODE(cn, 0x63), 5); tank_dead = pokew(tank_open, NODE(cn, 0x63), 0xFFFF)
ship_low = poke(ship, NODE(5, 0x64), 2); ship_map0 = poke(ship, 0xCBFD, 0); ship_dead = poke(ship, NODE(5, 0x64), 0)
knight_low = pokew(knight, NODE(kn, 0x64), 6); knight_last = pokew(knight, NODE(kn, 0x64), 0); knight_dead = pokew(knight, NODE(kn, 0x64), 0xFFFF)
mask_low = pokew(mask, NODE(mn, 0x6D), 2); mask_last = pokew(mask, NODE(mn, 0x6D), 0); mask_dead = pokew(mask, NODE(mn, 0x6D), 0xFFFF)
golem_low = poke(poke(golem, NODE(12, 0x64), 5), NODE(12, 0x65), 0); golem_dead = poke(poke(golem, NODE(12, 0x64), 0xFF), NODE(12, 0x65), 0xFF)   # its health ends below zero
eye_low = poke(eye, 0xC021, 4); eye_dead = poke(poke(eye, 0xC021, 0xFE), 0xC022, 0xFF); eye_last = poke(eye, 0xC021, 0)
risky_low = poke(risky, NODE(2, 0x6A), 20); risky_dead = poke(risky, NODE(2, 0x6A), 25)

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
def video(d):
    v = d[0x18000:0x1C000] + d[0x1C000:0x1C080] + d[0xFE00:0xFEA0] + bytes([d[0xFF40], d[0xFF42], d[0xFF43], d[0xFF4A], d[0xFF4B]])
    return base64.b64encode(v).decode()
def dual_mock(d):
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
def ra_blocks(d):
    out = {}
    for r0, r1 in RA_REGIONS:
        for pg in range(r0 & ~0xFF, r1, 0x100):
            s = max(r0, pg); n = min(r1, pg + 0x100) - s
            b, err = mock_ra.ra_read(d, s, n)
            if b is not None and len(b) == n: out['%d:%d' % (s, n)] = b.hex()
    return out
STATUS = dict(linked=True, state='PLAYING', system='game_boy', game='Shantae (USA)', crc='e994b59b', version='1.22.2', memErr='', host='127.0.0.1', port=55355, age=5)
ROMINFO = dict(name='Shantae (USA).gbc', crc='e994b59b', ok=True)
def ra_mock(d):
    return """
try { localStorage.setItem('sd.tour', '1'); localStorage.setItem('sd.setupTour', '1'); } catch (e) {}   // Link 0.21: both tours seen
var romBin = atob('%s'), BLK = %s;
window.__setRA = function (b) { BLK = b; };
window.RA = { version: function () { return '0.16'; },
  read: function (csv) { return csv.split(',').map(function (it) { var q = it.split(':'), b = BLK[parseInt(q[0], 16) + ':' + q[1]];
      return b && b.length === +q[1] * 2 ? b : ''; }).join(','); },
  status: function () { return %s; }, send: function () {}, sendPaced: function () {}, write: function () {},
  rom: function (off, len) { return off < romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  setPace: function () {}, setHot: function () {}, beat: function () {}, lastHang: function () { return ''; },
  romInfo: function () { return %s; }, pickRom: function () {}, editHost: function () {} };
""" % (base64.b64encode(rom).decode(), json.dumps(ra_blocks(d)), json.dumps(json.dumps(STATUS)), json.dumps(json.dumps(ROMINFO))) + open(ROOT + '/linkapp/ra.js').read()
def feed(page, mode, d):
    if mode == 'ra': page.evaluate('(b) => __setRA(b)', ra_blocks(d))
    else: page.evaluate('([d, v]) => __set(d, v)', [base64.b64encode(d[:0x18000]).decode(), video(d)])
def texts(page): return page.evaluate('window.__frame')
def strings(page): return [t[0] for t in texts(page)]
def tab(page, name):
    page.evaluate("n => { localStorage.setItem('sd.tab', JSON.stringify(n)); }", name); page.reload()
    page.wait_for_timeout(4500 if page.evaluate('!!window.RA') else 1600)

with sync_playwright() as pw:
    br = pw.chromium.launch()
    for mode in ('dual', 'ra'):
        print('== page, %s mode' % mode, flush=True)
        ctx = br.new_context(viewport={'width': 640, 'height': 480}); page = ctx.new_page(); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.add_init_script(HOOKS + (dual_mock(ship) if mode == 'dual' else ra_mock(ship)))
        page.add_init_script("try { if (!sessionStorage.getItem('tabset')) { localStorage.setItem('sd.tab', JSON.stringify('world')); sessionStorage.setItem('tabset', '1'); } } catch (e) {}")   # the first load only
        page.goto('file://' + ROOT + '/app/assets/link/index.html'); page.wait_for_timeout(4500 if mode == 'ra' else 1600)
        def see(name, d, want, not_want, shot=None):
            feed(page, mode, d); page.wait_for_timeout(900)
            got = strings(page)
            miss = [w for w in want if w not in got]; bad = [w for w in not_want if w in got]
            check('%s %s' % (mode, name), not miss and not bad, 'texts %s%s%s' % ([t for t in got if t in want or t in not_want][:8], ('; MISSING %s' % miss) if miss else '', ('; SHOULD NOT SHOW %s' % bad) if bad else ''))
            if shot: page.screenshot(path='%s/%s_%s.png' % (OUT, mode, shot))
        # the MAP tab: the panel instead of the map
        see('ship fight, MAP: the panel', ship, ['TINKER SHIP', '10 / 10'], ['RISKY BOOTS'], 'ship_panel')
        see('ship fight, map id 0 (how the game enters it): the panel', ship_map0, ['TINKER SHIP', '10 / 10'], ['RISKY BOOTS'])
        see('ship fight, its slot moved (5 -> 11)', move_slot(ship, 5, 11), ['TINKER SHIP', '10 / 10'], ['RISKY BOOTS'])
        see('ship beaten: the map is back', ship_dead, ['x1'], ['TINKER SHIP', '10 / 10'])
        see('ship fight, ship low: 2 of 10', ship_low, ['TINKER SHIP', '2 / 10'], ['RISKY BOOTS'])
        red = [t for t in texts(page) if t[0] == '2 / 10']
        check('%s low health is red' % mode, bool(red) and red[0][4] == '#e0584a', red[:1])
        see('golem fight, MAP: the panel', golem, ['GOLEM', '40 / 40'], [], 'golem_panel')
        see('golem fight, 5 in the game: 6 shown', golem_low, ['GOLEM', '6 / 40'], [])
        see('golem beaten: the map is back', golem_dead, ['x1'], ['GOLEM', '40 / 40', '6 / 40'], 'golem_map_back')
        see('eye fight: the panel', eye, ['GIANT EYE', '9 / 9'], [], 'eye_panel')
        see('eye, 4 left', eye_low, ['GIANT EYE', '5 / 9'], [])
        see('eye, last hit left: 1 (0 in the game)', eye_last, ['GIANT EYE', '1 / 9'], [])
        see('eye beaten: the map is back', eye_dead, ['x1'], ['GIANT EYE', '9 / 9', '5 / 9', '1 / 9'])
        see('Golem, its slot moved (12 -> 20)', move_slot(golem, 12, 20), ['GOLEM', '40 / 40'], [])
        see('Cackle Mound: the panel', knight, ['HORNED KNIGHT', '30 / 30'], ['GOLEM'], 'knight_panel')
        see('Cackle Mound, 6 left', knight_low, ['HORNED KNIGHT', '7 / 30'], [])
        see('Cackle Mound, last hit left: 1 (0 in the game)', knight_last, ['HORNED KNIGHT', '1 / 30'], [])
        see('Cackle Mound beaten: the map is back', knight_dead, ['x1'], ['HORNED KNIGHT', '7 / 30', '1 / 30'])
        see('Cackle Mound, its slot moved', move_slot(knight, kn, 25), ['HORNED KNIGHT', '30 / 30'], [])
        see('Twinkle Palace: the panel', mask, ['DRAGON RIDER', '12 / 12'], [], 'mask_panel')
        see('Twinkle Palace, 2 left', mask_low, ['DRAGON RIDER', '3 / 12'], [])
        see('Twinkle Palace, last hit left: 1 (0 in the game)', mask_last, ['DRAGON RIDER', '1 / 12'], [])
        see('Twinkle Palace beaten: the map is back', mask_dead, ['x1'], ['DRAGON RIDER', '3 / 12', '1 / 12'])
        see('Tinkertank at the start', tank, ['TINKERTANK', '40 / 40', 'COGS LEFT', '4 / 4', 'STONES LEFT'], ['RISKY BOOTS'], 'tank_panel')
        check('%s Tinkertank boxes' % mode, strings(page).count('4 / 4') == 2, [s for s in strings(page) if '/ 4' in s])
        see('Tinkertank, cogs and stones going', tank_two, ['TINKERTANK', 'COGS LEFT', '1 / 4', 'STONES LEFT', '2 / 4'], ['4 / 4'])
        see('Tinkertank, all broken: only the core', tank_open, ['TINKERTANK', '40 / 40'], ['COGS LEFT', 'STONES LEFT'])
        see('Tinkertank, core at 5: 6 shown', tank_low, ['TINKERTANK', '6 / 40'], ['COGS LEFT'])
        see('Tinkertank beaten: the map is back', tank_dead, ['x1'], ['TINKERTANK', 'COGS LEFT', '40 / 40'])
        see('hideout Risky: the panel', risky, ['RISKY BOOTS', '25 / 25'], [], 'risky_panel')
        see('hideout Risky, her slot moved', move_slot(risky, 2, 26), ['RISKY BOOTS', '25 / 25'], [])
        see('hideout Risky, 5 left', risky_low, ['RISKY BOOTS', '5 / 25'], [])
        see('hideout Risky beaten: the map is back', risky_dead, ['x1'], ['RISKY BOOTS', '25 / 25', '5 / 25'])
        # the other tabs: the small bar, not the panel (and no boss on the MAP tab's cards)
        feed(page, mode, golem)
        for t in ('status', 'list'):
            tab(page, t); feed(page, mode, golem); page.wait_for_timeout(900)
            got = strings(page)
            check('%s %s tab: the small bar' % (mode, t), 'GOLEM' in got and '40/40' in got, [s for s in got if 'GOLEM' in s or '39' in s][:4])
        tab(page, 'world')
        feed(page, mode, golem); page.wait_for_timeout(900)
        check('%s MAP tab after the others: the panel again' % mode, 'GOLEM' in strings(page) and '40 / 40' in strings(page), strings(page)[:6])
        # shapes and button sizes: the panel's texts inside the canvas
        for size in ('640x480', '854x480', '480x800', '413x360'):
            vw, vh = map(int, size.split('x')); page.set_viewport_size({'width': vw, 'height': vh}); page.wait_for_timeout(300)
            for big in (100, 150, 200):
                page.evaluate("v => { localStorage.setItem('sd.buttons', JSON.stringify(v)); window.onLayout(); }", big); page.wait_for_timeout(600)
                W, H = page.evaluate("[document.getElementById('c').width, document.getElementById('c').height]")
                tx = texts(page); out = [t[0] for t in tx if t[0] in ('GOLEM', '40 / 40') and (t[1] < 0 or t[2] < 0 or t[1] + len(t[0]) * 8 * t[3] > W or t[2] + 8 * t[3] > H)]
                got = [t[0] for t in tx]
                check('%s panel %s buttons %d (%dx%d)' % (mode, size, big, W, H), 'GOLEM' in got and '40 / 40' in got and not out, ('cut: %s' % out) if out else 'texts present')
        # OPTIONS in the Tinkertank's fight, its three bars in the strip (Link 0.21's first build put APP TOUR on a row of its
        # own on narrow panes, which pushed the version line under the strip on a 256 x 223 page): nothing of OPTIONS reaches
        # below the pane, at four shapes and three LINK BUTTONS sizes, and in RetroArch mode with LOADED 2 up too (that line
        # goes in first, the version line only where it fits)
        tab(page, 'options')
        for size in ('640x480', '854x480', '480x800', '413x360'):
            vw, vh = map(int, size.split('x')); page.set_viewport_size({'width': vw, 'height': vh}); page.wait_for_timeout(300)
            for big in (100, 150, 200):
                page.evaluate("v => { localStorage.setItem('sd.buttons', JSON.stringify(v)); window.onLayout(); }", big)
                feed(page, mode, tank); page.wait_for_timeout(900)
                for step in (('as drawn', 'with LOADED 2 up') if mode == 'ra' else ('as drawn',)):
                    if step != 'as drawn':
                        for k in range(2):            # slot 2's LOAD arms (SURE?), the second tap loads: LOADED 2 for 3 s
                            row = [t for t in texts(page) if t[0] in ('SAVE', 'LOAD', 'SURE?')]
                            if not row: break
                            y0 = min(t[2] for t in row); ld = sorted([t for t in row if t[2] == y0], key=lambda t: t[1])[-1]   # SAVE1 LOAD1 SAVE2 LOAD2 across
                            W, H, L, T, RW, RH = page.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [c.width,c.height,r.left,r.top,r.width,r.height]})()")
                            page.mouse.click(L + (ld[1] + len(ld[0]) * 4 * ld[3]) * RW / W, T + (ld[2] + 4 * ld[3]) * RH / H); page.wait_for_timeout(250)
                    tx = texts(page); lab = [t for t in tx if t[0] in ('TINKERTANK', 'COGS LEFT', 'STONES LEFT')]
                    if len(lab) != 3: check('%s OPTIONS, Tinkertank, %s buttons %d %s: the strip' % (mode, size, big, step), False, [t[0] for t in tx][:12]); continue
                    top = min(t[2] for t in lab) - 4          # the pane's bottom: drawBoss puts a row's words 4 px under it
                    under = [(t[0], t[2]) for t in tx if t[2] < top and t[2] + 8 * t[3] > top]
                    got = [t[0] for t in tx]; ver = any(s.startswith('SHANTAE LINK') for s in got)
                    check('%s OPTIONS, Tinkertank, %s buttons %d %s: nothing under the strip' % (mode, size, big, step), not under,
                          'under: %s (pane bottom %d)' % (under, top) if under else 'version line %s, LOADED 2 %s' % (ver, 'LOADED 2' in got))
                    if step != 'as drawn':
                        check('%s OPTIONS, Tinkertank, %s buttons %d: LOADED 2 goes in before the version line' % (mode, size, big), not ver or 'LOADED 2' in got,
                              'version line %s, LOADED 2 %s' % (ver, 'LOADED 2' in got))
        tab(page, 'world')
        check('%s page errors' % mode, not errs, errs[:5])
        ctx.close()
    br.close()
print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
