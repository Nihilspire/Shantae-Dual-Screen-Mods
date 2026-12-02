"""mapdump.py OUTDIR - every area's whole map as a PNG, with its treasure marked and labelled (game art: for the Renders folder only).

For each warp place (the 68 the dev warp reaches) the driver arrives and dumps RAM/VRAM. The maps those dumps are in are drawn whole from
the ROM's level data (SHANTAE-RAM.md "Level data"), with the area's own live tiles and BG colours. A map holds several places; each 8-connected
group of drawn 256-pixel sectors is a picture of its own, named from world.js where a known room corner falls in it. Treasure comes from
the map's object lists, as the Link map reads them (map.js roomObjects): heart holders (105), fireflies (104, night only), baby squids
(38) and talismans (99-102), each with its number in the game's own tables. Also writes treasure.txt, every one with its position."""
import collections, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DRIVE = ROOT + '/out/host/drive'; ROMF = os.environ.get('SHANTAE_ROM', '/home/claude/work/shantae.gbc')
WORK = '/home/claude/work/ws/maps'
rom = open(ROMF, 'rb').read()
def rb(b, a): return rom[a if a < 0x4000 else b * 0x4000 + a - 0x4000] if (a < 0x4000 or b * 0x4000 + a - 0x4000 < len(rom)) else 0
def rw(b, a): return rb(b, a) | rb(b, a + 1) << 8
def w(d, a): return d[a] | d[a + 1] << 8
def rgb(lo, hi):
    c = lo | hi << 8
    return ((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31)

# ---- names (world.js, read as text so the two stay one list)
def names():
    t = open(ROOT + '/app/assets/link/world.js', encoding='utf-8').read()
    R = {}
    for k, q, n in re.findall(r"'([0-9A-F]{2}:[0-9A-F]{2}\|\d+\|\d+)': \[(['\"])(.+?)\2", t):
        b, x, y = k.split('|'); R[(b, int(x), int(y))] = n
    t2 = re.search(r'var LABS = \{(.*?)\};', t, re.S).group(1)
    for tb, q, n in re.findall(r"0x([0-9A-F]{2}): \{ name: (['\"])(.+?)\2", t2): R[('LAB', int(tb, 16))] = n   # keyed by $C9FA
    for n, x, y in re.findall(r"(\d+): \[(\d+), (\d+)\]", re.search(r'var CAVE_AT = \{(.*?)\};', t, re.S).group(1)):
        R[('B8:46', int(x), int(y))] = 'CAVE ' + n
    for n, y in re.findall(r"\{ name: '([^']+)', map: 0x[0-9A-F]+, y: (\d+)", t): R[('9B:67', 0, int(y))] = n
    return R

# ---- the warps' dumps
def dumps():
    os.makedirs(WORK, exist_ok=True)
    out = {}
    s = ''
    for n in range(0x44):
        p = '%s/w%02X.bin' % (WORK, n)
        if not os.path.exists(p): s += 'load /home/claude/work/st/d4.st\nwarp %02X\nrun 450\ndump %s\n' % (n, p)
    if s: subprocess.run([DRIVE, ROMF, '-'], input=s, capture_output=True, text=True)
    for n in range(0x44):
        p = '%s/w%02X.bin' % (WORK, n)
        if os.path.exists(p): out[n] = open(p, 'rb').read()
    return out

class Map:
    def __init__(s, d):
        s.d = d; s.v = d[0x18000:0x1C000]; s.lcdc = d[0xFF40]
        s.th, s.tb, s.df = d[0xC9F9], d[0xC9FA], d[0xFFDF]
        s.oh, s.ob = d[0xC39A], d[0xC39B]
        s.pal = [[rgb(d[0x1C000 + p * 8 + q * 2], d[0x1C001 + p * 8 + q * 2]) for q in range(4)] for p in range(8)]
        s.tc = {}
    def sector(s, sx, sy):
        e = (s.th << 8) + sy * 64 + sx * 2
        if e < 0x4000 or e + 1 >= 0x8000: return False
        page, bank = rb(s.tb, e), rb(s.tb, e + 1)
        return 0x40 <= page < 0x80 and bank and bank * 0x4000 < len(rom)
    def tile(s, X, Y):
        e = (s.th << 8) + (Y >> 8) * 64 + (X >> 8) * 2
        page, sb = rb(s.tb, e), rb(s.tb, e + 1)
        if not 0x40 <= page < 0x80 or not sb: return None
        a = (page << 8) + ((Y >> 4) & 15) * 32 + ((X >> 4) & 15) * 2
        w0, w1 = rb(sb, a), rb(sb, a + 1); da = (w1 << 8) | (w0 & 0xF0)
        if da < 0x4000 or da > 0x7FF0: return None
        q = ((Y >> 3) & 1) * 2 + ((X >> 3) & 1); b = s.df + (w0 & 15)
        return rb(b, da + q), rb(b, da + 4 + q)
    def pixels(s, t, at):
        k = t << 8 | at
        if k not in s.tc:
            idx = t if s.lcdc & 0x10 else (256 + t if t < 128 else t); off = (0x2000 if at & 8 else 0) + idx * 16
            pal = s.pal[at & 7]; im = Image.new('RGB', (8, 8)); px = im.load()
            for y in range(8):
                ry = 7 - y if at & 0x40 else y; lo, hi = s.v[off + ry * 2], s.v[off + ry * 2 + 1]
                for x in range(8):
                    rx = 7 - x if at & 0x20 else x
                    px[x, y] = pal[((lo >> (7 - rx)) & 1) | ((hi >> (7 - rx)) & 1) << 1]
            s.tc[k] = im
        return s.tc[k]
    def pictures(s):
        drawn = {(x, y) for y in range(32) for x in range(32) if s.sector(x, y)}
        seen, out = set(), []
        for c in sorted(drawn, key=lambda c: (c[1], c[0])):
            if c in seen: continue
            stack, group = [c], []
            seen.add(c)
            while stack:
                x, y = stack.pop(); group.append((x, y))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        n = (x + dx, y + dy)
                        if n in drawn and n not in seen: seen.add(n); stack.append(n)
            out.append(group)
        return out
    def treasure(s):
        KINDS = {38: 'BABY SQUID', 99: 'TALISMAN', 100: 'TALISMAN', 101: 'TALISMAN', 102: 'TALISMAN', 104: 'FIREFLY', 105: 'HEART HOLDER'}
        out, seen = [], set()
        for r in range(32):
            for c in range(32):
                a = ((s.oh + (r >> 1)) << 8) | ((r & 1) << 7) | (c * 4)
                if a >= 0x8000 or not s.ob: continue
                p, bk = rw(s.ob, a), rb(s.ob, a + 2)
                if not bk or not 0x4000 <= p < 0x8000: continue
                for i in range(min(rb(bk, p), 40)):
                    e = p + 1 + 17 * i
                    if rb(bk, e + 12) != 0x0A: continue
                    sa = rw(bk, e + 10)
                    if sa < 0x4000 or sa & 3: continue
                    k = KINDS.get((sa - 0x4000) >> 2)
                    if not k: continue
                    x, y = (rw(bk, e + 2) + rw(bk, e)) // 2, (rw(bk, e + 6) + rw(bk, e + 4)) // 2
                    n = rb(bk, e + 13 + (3 if k == 'BABY SQUID' else 0))
                    if (k, x, y) in seen: continue
                    seen.add((k, x, y)); out.append((k, n, x, y))          # the tables count from 1
        return out

COL = {'HEART HOLDER': (255, 70, 110), 'FIREFLY': (255, 230, 60), 'BABY SQUID': (90, 220, 255), 'TALISMAN': (190, 120, 255)}
def font(sz):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
        if os.path.exists(f): return ImageFont.truetype(f, sz)
    return ImageFont.load_default()

def main(out):
    os.makedirs(out, exist_ok=True)
    R = names(); D = dumps()
    bymap = collections.defaultdict(list)
    for n, d in D.items():
        if d[0xC9FA] and d[0xC9F9]: bymap[(d[0xC9FA], d[0xC9F9])].append((n, d))
    F12, F16 = font(12), font(16)
    report = []; files = 0
    for (tb, th), lst in sorted(bymap.items()):
        mk = '%02X:%02X' % (tb, th)
        maps = [Map(d) for n, d in lst]
        m0 = maps[0]; tre = m0.treasure()
        pics = sorted(m0.pictures(), key=len, reverse=True); part = collections.Counter()
        for gi, group in enumerate(pics):
            x0 = min(x for x, y in group) * 256; y0 = min(y for x, y in group) * 256
            x1 = (max(x for x, y in group) + 1) * 256; y1 = (max(y for x, y in group) + 1) * 256
            # each sector in the tiles and colours of the nearest place a warp arrives at (a map holds several places, each with
            # its own tileset: the five town streets, the three wastelands)
            # its tileset: the dump whose room (C9E9/C9EC, size C9F4+160 x C9F6+128) holds the sector, else the nearest camera
            cams = [(w(mm.d, 0xC9FB) + 80, w(mm.d, 0xC9FD) + 72, mm) for mm in maps]
            rooms = [(w(mm.d, 0xC9E9), w(mm.d, 0xC9EC), w(mm.d, 0xC9F4) + 160, w(mm.d, 0xC9F6) + 128, mm) for mm in maps]
            near = {}
            for sx, sy in group:
                cx, cy = sx * 256 + 128, sy * 256 + 128
                inside = [r for r in rooms if r[0] <= cx < r[0] + r[2] and r[1] <= cy < r[1] + r[3]]
                near[(sx, sy)] = min(inside, key=lambda r: r[2] * r[3])[4] if inside else \
                    min(cams, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2)[2]
            im = Image.new('RGB', (x1 - x0, y1 - y0), (0, 0, 0)); used = [x1, y1, x0, y0]
            gs = set(group)
            for Y in range(y0, y1, 8):
                for X in range(x0, x1, 8):
                    if (X >> 8, Y >> 8) not in gs: continue
                    m = near[(X >> 8, Y >> 8)]
                    t = m.tile(X, Y)
                    if t is None: continue
                    im.paste(m.pixels(*t), (X - x0, Y - y0))
                    used = [min(used[0], X), min(used[1], Y), max(used[2], X + 8), max(used[3], Y + 8)]
            if used[0] >= used[2]: continue
            here = [(k, n, x, y) for k, n, x, y in tre if (x >> 8, y >> 8) in gs]
            # name: known room corners in this picture (world.js), else the labyrinth, else the map and corner
            places = sorted({(key[1], key[2], v) for key, v in R.items() if key[0] == mk and (key[1] >> 8, key[2] >> 8) in gs})
            nm = sorted({v for x, y, v in places})
            if not nm and ('LAB', tb) in R: nm = [R[('LAB', tb)]]
            if len(nm) > 3 and all(v.startswith('CAVE ') for v in nm): nm = ['CAVES']
            title = ' + '.join(nm) if nm else 'UNNAMED ROOMS, MAP %s AT %d %d' % (mk, used[0], used[1])
            part[title] += 1
            if part[title] > 1: title += ' (part %d)' % part[title]
            im = im.crop((used[0] - x0, used[1] - y0, used[2] - x0, used[3] - y0)); ox, oy = used[0], used[1]
            S = 2 if max(im.size) <= 2048 else 1
            im = im.resize((im.width * S, im.height * S), Image.NEAREST)
            canvas = Image.new('RGB', (im.width, im.height + 34), (16, 12, 24)); canvas.paste(im, (0, 34))
            dr = ImageDraw.Draw(canvas)
            cnt = collections.Counter(k for k, *_ in here)
            dr.text((8, 7), title + ('    ' + ', '.join('%d %s' % (v, k.lower() if v == 1 else k.lower()[:-1] + 'ies' if k.endswith('Y') else k.lower() + 's') for k, v in sorted(cnt.items())) if cnt else '    no treasure'),
                    font=F16, fill=(255, 216, 102))
            if len(nm) > 1:                                  # several places in one picture: each name at its room's corner
                done = set()
                for x, y, v in places:
                    if v in done: continue
                    done.add(v)
                    dr.text(((x - ox) * S + 6, (y - oy) * S + 34 + 6), v, font=F16, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
            for k, n, x, y in sorted(here, key=lambda h: (h[3], h[2])):
                cx, cy = (x - ox) * S, (y - oy) * S + 34; c = COL[k]; r = 9 * S
                dr.rectangle((cx - r, cy - r, cx + r, cy + r), outline=(0, 0, 0), width=5)
                dr.rectangle((cx - r, cy - r, cx + r, cy + r), outline=c, width=3)
                lab = '%s %d%s' % (k, n, ' (night)' if k == 'FIREFLY' else '')
                tx, ty = cx + r + 4, cy - 8
                if tx + 8 * len(lab) > canvas.width: tx = cx - r - 4 - int(dr.textlength(lab, font=F12))
                dr.text((tx, ty), lab, font=F12, fill=c, stroke_width=3, stroke_fill=(0, 0, 0))
                report.append('%-34s %-13s %2d   x %5d  y %5d' % (title[:34], k, n, x, y))
            fn = ' '.join(p[:1] + p[1:].lower() for p in re.sub(r'[\\/:*?"<>|,]', '', title).split(' ')).strip() or mk.replace(':', '-')
            canvas.save('%s/%s.png' % (out, fn)); files += 1
            print('%-48s %5dx%-5d %s' % (fn, canvas.width, canvas.height, dict(cnt)), flush=True)
    open(out + '/treasure.txt', 'w').write('Treasure the levels place (object lists), by area: kind, its number in the game\'s table, world position\n\n' + '\n'.join(report) + '\n')
    print(files, 'maps,', len(report), 'treasure')

if __name__ == '__main__':
    main(sys.argv[1])
