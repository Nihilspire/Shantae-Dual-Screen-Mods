#!/usr/bin/env python3
"""openmaptest.py [OUT] [--old=APK_OR_DIR] - the map in open areas (Shantae Link 0.18).

The labyrinths and Risky's Hideout are whole regions: the map shows a window of screens around Shantae. Until 0.17 the x1 view fitted
a square 9 x 9 screen window to the pane's width (about 1/8 size) from a picture at half detail, and fine patterns (the hideout's bricks)
broke up into a grey dither (the user's report, Nov 26). Checked here, on desktop-driver dumps, Dual's Native mock, 640x480:
  - open areas (Golem Mine, Cackle Mound, Twinkle Palace, Risky's Hideout when the driver gets there): the window is at most 7 x 7
    screens (so it is drawn at full detail), x1 shows about 2.5 screens (scale 0.5 to 1), x2 twice that, ALL the same as x1;
  - other places (overworld areas, a cave, a town street, a gate room): pixel for pixel the 0.17 page's map at x1 and x2;
  - no page errors.
--old: the page to compare with. Default: the 0.17 page with Dual 0.59's smoke-test fixes on top (/home/claude/work/openmap_t/page017_059,
made by fixes.py in Renders\\Link smoke test 2026-11-30\\harness), since 0.59 changed some normal places on purpose (titles, door labels);
Shantae Link 0.17.apk beside the repo when that folder is missing. OUT gets the shots (game art: keep out of chat)."""
import base64, json, os, sys, zipfile, tempfile, subprocess, shutil
sys.path.insert(0, '/home/claude/work')
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
from lzss import lzss
ROOT = '/home/claude/shantae-dual'; DRIVE = ROOT + '/out/host/drive'; ROMF = '/home/claude/work/shantae.gbc'
WORK = '/home/claude/work/openmap_t'; os.makedirs(WORK, exist_ok=True)
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), WORK + '/shots'); os.makedirs(OUT, exist_ok=True)
OLD = '/home/claude/work/openmap_t/page017_059'
if not os.path.isdir(OLD): OLD = os.path.join(os.path.dirname(os.path.realpath(ROOT)), 'Shantae Link 0.17.apk')
for a in sys.argv[1:]:
    if a.startswith('--old='): OLD = a[6:]
rom = open(ROMF, 'rb').read()
FAILS = []
def check(where, ok, what):
    print('[%s] %s: %s' % ('ok' if ok else 'FAIL', where, what), flush=True)
    if not ok: FAILS.append('%s: %s' % (where, what))

# ------------------------------------------------------------------ the old page: its scripts over this index.html (no ra.js)
oldroot = tempfile.mkdtemp(prefix='page017_')
shutil.copytree(ROOT + '/app/assets/link', oldroot + '/link')
if os.path.isdir(OLD):
    for f in os.listdir(OLD):
        if f.endswith('.js') and f != 'ra.js': shutil.copy(os.path.join(OLD, f), oldroot + '/link/' + f)
else:
    with zipfile.ZipFile(OLD) as z:
        for n in z.namelist():
            if n.startswith('assets/link/') and n.endswith('.js') and not n.endswith('/ra.js'): open(oldroot + '/link/' + n.split('/')[-1], 'wb').write(z.read(n))
print('old page from', OLD)

# ------------------------------------------------------------------ dumps
MASH = ['run 4 B', 'run 10'] * 25
def dump(name, lines):
    p = '%s/%s.bin' % (WORK, name)
    subprocess.run([DRIVE, ROMF, '-'], input='\n'.join(['load /home/claude/work/st/d4.st'] + lines + ['dump ' + p]) + '\n', capture_output=True, text=True, timeout=600)
    return open(p, 'rb').read()
def warp(w, extra=()): return ['warp %02X' % w, 'run 450'] + list(extra)
OPEN = [('Golem Mine', dump('golem', warp(0x07))), ('Cackle Mound', dump('cackle', warp(0x0A))), ('Twinkle Palace', dump('twinkle', warp(0x3A)))]
hide = dump('hideout', warp(0x3C, MASH * 4 + ['run 300']))
if hide[0xC39D] == 2 and hide[0xC9FA] == 0xD4: OPEN.append(("Risky's Hideout", hide))
else: print('(Risky\'s Hideout: the driver did not reach play there: state %d region %02X; not checked)' % (hide[0xC39D], hide[0xC9FA]))
NORMAL = [('Scarecrow Field', dump('scarecrow', warp(0x02))), ('Spiderwood Forest', dump('spiderwood', warp(0x06))), ('Mount Pointy', dump('pointy', warp(0x0E))),
          ('a cave', dump('cave', warp(0x24))), ('Water Town street', dump('watertown', warp(0x30))), ('a gate room', dump('gate', warp(0x17)))]
for name, d in OPEN + NORMAL:
    check('dump ' + name, d[0xC39D] in (2, 5), 'state %d region %02X:%02X00' % (d[0xC39D], d[0xC9FA], d[0xC9F9]))

# ------------------------------------------------------------------ the page
tiles, _ = lzss(rom, 0x3964A3, 0x1800)
def video(d):
    v = d[0x18000:0x1C000] + d[0x1C000:0x1C080] + d[0xFE00:0xFEA0] + bytes([d[0xFF40], d[0xFF42], d[0xFF43], d[0xFF4A], d[0xFF4B]])
    return base64.b64encode(v).decode()
def mock(d):
    return """
try { localStorage.setItem('sd.tour', '1'); } catch (e) {}     // Dual 0.62: the Link screen's tour seen
var romBin = atob('%s'), D = '%s', V = %s, FONT = '%s';
var bin = atob(D), mem = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) mem[i] = bin.charCodeAt(i);
window.Native = { dual: function () { return true; }, running: function () { return true; }, version: function () { return '0.1'; },
  mem: function (spec) { var out = ''; spec.split(',').forEach(function (p) { var q = p.split(':'), wb = -1;
      if (/^w[0-7]$/.test(q[0])) { wb = +q[0][1]; q = q.slice(1); }
      var ad = parseInt(q[0], 16), n = q[1] ? +q[1] : 1;
      for (var k = 0; k < n; k++) { var a = (ad + k) & 0xFFFF, v = wb >= 0 ? mem[0x10000 + wb * 0x1000 + (a & 0xFFF)] : mem[a];
        out += ('0' + (v | 0).toString(16)).slice(-2); } }); return out; },
  video: function () { return V; }, font: function () { return FONT; },
  rom: function (off, len) { return off + len <= romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  slots: function () { return '[]'; }, thumb: function () { return ''; }, saveSlot: function () { return true; }, loadSlot: function () { return true; },
  gbaMode: function () { return true; }, equip: function () { return true; }, overlay: function () { return false; },
  ff: function () { return false; }, input: function () {}, menu: function () {}, close: function () {} };
""" % (base64.b64encode(rom).decode(), base64.b64encode(d[:0x18000]).decode(), json.dumps(video(d)), base64.b64encode(tiles[0x1000:0x1800]).decode())
def shot(br, page_dir, d, zoom, path):
    ctx = br.new_context(viewport={'width': 640, 'height': 480}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(mock(d))
    pg.add_init_script("try { localStorage.setItem('sd.tab', JSON.stringify('world')); localStorage.setItem('sd.worldView', JSON.stringify('map')); localStorage.setItem('sd.mapZoom', '%d'); } catch (e) {}" % zoom)
    pg.goto('file://%s/index.html' % page_dir); pg.wait_for_timeout(3500)
    pg.screenshot(path=path)
    v = pg.evaluate('[ShantaeMap._view(), ShantaeMap._info()]')
    ctx.close()
    return v, errs

with sync_playwright() as pw:
    br = pw.chromium.launch()
    for name, d in OPEN:
        tag = name.split()[0].lower().strip("'")
        (v1, i1), e1 = shot(br, ROOT + '/app/assets/link', d, 1, '%s/open_%s_x1.png' % (OUT, tag))
        (v2, i2), e2 = shot(br, ROOT + '/app/assets/link', d, 2, '%s/open_%s_x2.png' % (OUT, tag))
        (v0, i0), e0 = shot(br, ROOT + '/app/assets/link', d, 0, '%s/open_%s_all.png' % (OUT, tag))
        pk = (i1.get('pk') or '').split(','); w, h = (int(pk[5]), int(pk[6])) if len(pk) == 7 else (0, 0)
        check('%s: window at most 7 x 7 screens' % name, 0 < w <= 1792 and 0 < h <= 1792, 'window %d x %d' % (w, h))
        check('%s: drawn and checked' % name, bool(i1.get('full')), i1)
        s1, s2, s0 = v1[6], v2[6], v0[6]
        check('%s: x1 about 2.5 screens' % name, s1 is not None and 0.5 <= s1 <= 1.0, 'scale %s' % s1)
        check('%s: x2 closer, ALL as x1' % name, s2 is not None and s0 is not None and abs(s2 - 2 * s1) < 0.01 and abs(s0 - s1) < 0.01, 'x2 %s, ALL %s' % (s2, s0))
        check('%s: no page errors' % name, not (e1 or e2 or e0), (e1 + e2 + e0)[:3])
    for name, d in NORMAL:
        tag = name.split()[0].lower()
        for z in (1, 2):
            pn, pe = '%s/norm_%s_x%d_new.png' % (OUT, tag, z), '%s/norm_%s_x%d_old.png' % (OUT, tag, z)
            (vn, inew), en = shot(br, ROOT + '/app/assets/link', d, z, pn)
            (vo, iold), eo = shot(br, oldroot + '/link', d, z, pe)
            diff = ImageChops.difference(Image.open(pn).convert('RGB'), Image.open(pe).convert('RGB')).getbbox()
            check('%s x%d: as the 0.17 page' % (name, z), diff is None and inew.get('pk') == iold.get('pk') and abs((vn[6] or 0) - (vo[6] or 0)) < 1e-9,
                  'differs in %s, scale %s / %s' % (diff, vn[6], vo[6]) if diff or vn[6] != vo[6] else 'identical (scale %s)' % vn[6])
            check('%s x%d: no page errors' % (name, z), not en, en[:3])
    br.close()
shutil.rmtree(os.path.dirname(oldroot + '/link'), ignore_errors=True)
print('\n%d failed' % len(FAILS) if FAILS else '\nall passed')
for f in FAILS: print('  ' + f)
sys.exit(1 if FAILS else 0)
