"""Puts the filmed frames together as a Retroid Pocket Duo: the game on the 1920x1080 top screen, the Link on the 1280x960 lower
one, pixel for pixel, the feature's name in the game's own lettering between them. The format is the playbook's (DUAL PLAYBOOK,
11-showcase-reel.md); this is its templates/showcase/duo_reel.py with Shantae's sizes: whole Game Boy pixels, a dragging finger. WSL python3.
  python3 duo_make.py sheet [01 ...]        contact sheets (OUT below), to check the takes first
  python3 duo_make.py make OUTDIR [01 ...]  each clip: PNG still and GIF (540 wide, 15 fps) in OUTDIR; its MP4 (2000x2240, 30 fps)
                                            only in /home/claude/work/duo/tmp, for the reel (Dec 2026, the user: "Include png and gif,
                                            no mp4 file, except for the combination reel, that can be mp4")
  python3 duo_make.py reel OUTDIR           title card + every clip, cross-faded, as the one MP4, and 00 Overview.png
Run it gently: nice -n 19 taskset -c 0-3 (encoding on every core lagged the PC)."""
import os, sys, json, subprocess, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import get_context
from PIL import Image, ImageDraw
from duo_titles import TITLES, EXTRA, APP, SUBTITLE
import duo_rig as rig
FILMS = rig.FILMS; TMP = rig.WORK + '/tmp'; os.makedirs(TMP, exist_ok=True)
ALL = dict(TITLES, **EXTRA)                                 # the reel's clips and any made on their own
TW, TH, BW, BH = 1920, 1080, 1280, 960                     # the panels of the Retroid Pocket Duo and Duo Lite
M, HINGE, RIM = 40, 120, 14; W, H = TW + 2 * M, TH + BH + HINGE + 2 * M
GOLD, BACK = (248, 208, 104), ((46, 18, 66), (14, 6, 24))  # the app's gold (GameView's OSD), Shantae's purple


def lettering(text, scale, rgb=GOLD):
    """the game's own font (the LZSS tileset in the ROM), 8x8 a letter, at a whole scale"""
    im = Image.new('RGBA', (8 * len(text), 8), (0, 0, 0, 0)); px = im.load()
    for k, ch in enumerate(text):
        o = ord(ch) * 16
        for y in range(8):
            lo, hi = rig.fonttiles[o + y * 2], rig.fonttiles[o + y * 2 + 1]
            for x in range(8):
                if (lo >> (7 - x) & 1) | (hi >> (7 - x) & 1) << 1 == 1: px[k * 8 + x, y] = tuple(rgb) + (255,)
    return im.resize((im.width * scale, 8 * scale), Image.NEAREST)


def backdrop(title):
    im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    for y in range(H): t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(p + (q - p) * t) for p, q in zip(*BACK)))
    for x, y, w, h in ((M, M, TW, TH), ((W - BW) // 2, M + TH + HINGE, BW, BH)):
        d.rounded_rectangle([x - RIM, y - RIM, x + w + RIM - 1, y + h + RIM - 1], 22, fill=(8, 7, 12), outline=(92, 62, 118), width=2)
    if title:                                              # in the middle of the band between the two screens
        sc = 7
        while sc > 2 and 8 * len(title) * sc > W - 2 * M - 40: sc -= 1
        t, s = lettering(title, sc), lettering(title, sc, (24, 8, 30)); x = (W - t.width) // 2; y = M + TH + RIM + (HINGE - 2 * RIM - t.height) // 2
        im.paste(s, (x + 5, y + 5), s); im.paste(t, (x, y), t)
    return im


class Clip:
    def __init__(self, k):
        self.k, self.title, self.dir = k, ALL[k], os.path.join(FILMS, k); self.m = json.load(open(os.path.join(self.dir, 'meta.json'))); self.bg = None
        self.keep = [i for i in range(self.m['frames']) if not any(a < i < b for a, b in self.m.get('cut', []))]
    def game(self, i):
        g = Image.open(os.path.join(self.dir, 'g%04d.png' % i)).convert('RGB')
        return g if g.size == (TW, TH) else g.resize((TW, TH), Image.NEAREST)      # WIDE VIEW fills the panel: 256x144 at 7.5, nearest as GameView
    def link(self, i):
        l = Image.open(os.path.join(self.dir, 'l%04d.png' % i)).convert('RGB'); l = l.resize((BW, BH), Image.NEAREST)
        for f, x, y in self.m.get('taps', []):             # a finger: a white disc, fading, for a third of a second
            if f <= i < f + 11: l = rig.disc(l, x * 2, y * 2, i - f)
        for f, x, y in self.m.get('drags', []):
            if f == i: l = rig.disc(l, x * 2, y * 2, 0, True)
        return l
    def frame(self, i):
        if self.bg is None: self.bg = backdrop(self.title)
        im = self.bg.copy(); im.paste(self.game(i), (M, M)); im.paste(self.link(i), ((W - BW) // 2, M + TH + HINGE)); return im
    def at(self, t): return self.frame(self.keep[min(len(self.keep) - 1, int(t * len(self.keep)))])
    def still(self):
        s = self.m.get('still', .5); return self.frame(s) if isinstance(s, int) else self.at(s)


def name(k): return '%s %s' % (k, ALL[k].replace(':', ' -').replace('/', '-').replace('?', ''))


def sheet(k):
    c = Clip(k); w = 400; h = w * H // W; n = 12; S = Image.new('RGB', (4 * w, 3 * h))
    for j in range(n): S.paste(c.at((j + .5) / n).resize((w, h), Image.BILINEAR), ((j % 4) * w, (j // 4) * h))
    p = os.path.join(rig.WORK, 'sheet_%s.png' % k); S.save(p); return k, p


def make(a):
    """a clip's still (PNG) and GIF in out; its MP4 stays in TMP, where the reel takes it from"""
    k, out = a; c = Clip(k); base = os.path.join(out, name(k)); tmp = TMP + '/duo_%s' % k
    c.still().save(base + '.png', optimize=True)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '30', '-i', '-', '-c:v', 'libx264', '-threads', '4', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp + '.mp4'], stdin=subprocess.PIPE)
    for i in c.keep: ff.stdin.write(c.frame(i).tobytes())
    ff.stdin.close(); ff.wait()
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp + '.mp4', '-vf', 'fps=15,scale=540:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=224:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4', tmp + '.gif'])
    if shutil.which('gifsicle'): subprocess.call(['gifsicle', '-O3', '--lossy=60', '-b', tmp + '.gif'])
    shutil.copy(tmp + '.gif', base + '.gif')
    return name(k), round(len(c.keep) / 30, 1), os.path.getsize(base + '.png') // 1024, os.path.getsize(base + '.gif') // 1024


def title_card():
    im = backdrop(''); sc = 22; im.paste((12, 4, 24), [M, M, M + TW, M + TH])
    while 8 * len(APP) * sc > TW - 160: sc -= 1
    t, s = lettering(APP, sc, (255, 214, 96)), lettering(APP, sc, (112, 40, 48)); x, y = (W - t.width) // 2, M + (TH - t.height) // 2; im.paste(s, (x + 10, y + 12), s); im.paste(t, (x, y), t)
    lx, ly = (W - BW) // 2, M + TH + HINGE
    p = Image.open(os.path.join(FILMS, 'waiting.png')).convert('RGB').resize((BW, BH), Image.NEAREST); im.paste(p, (lx, ly))      # the Link's waiting screen, as it is at the title
    u = lettering(SUBTITLE, 4); ub = lettering(SUBTITLE, 4, (24, 8, 30)); x = (W - u.width) // 2; y = M + TH + RIM + (HINGE - 2 * RIM - u.height) // 2
    im.paste(ub, (x + 4, y + 4), ub); im.paste(u, (x, y), u); f = TMP + '/duo_title.png'; im.save(f); return f


def reel(out):
    ks = sorted(TITLES); p = title_card()
    for k in ks:                                           # a clip not made since it was filmed (its MP4 is only kept in TMP)
        v = TMP + '/duo_%s.mp4' % k
        if not os.path.exists(v) or os.path.getmtime(v) < os.path.getmtime(os.path.join(FILMS, k, 'meta.json')): print(make((k, out)), flush=True)
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-t', '2.2', '-r', '30', '-i', p, '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', TMP + '/duo_00.mp4'])
    files = [TMP + '/duo_00.mp4'] + [TMP + '/duo_%s.mp4' % k for k in ks]
    dur = [float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f])) for f in files]
    F = 0.5; fl = ''.join('[%d:v]settb=AVTB,fps=30,format=yuv420p[v%d];' % (i, i) for i in range(len(files))); last = 'v0'; off = 0
    for i in range(1, len(files)): off += dur[i - 1] - F; fl += '[%s][v%d]xfade=transition=fade:duration=%g:offset=%.3f[x%d];' % (last, i, F, off, i); last = 'x%d' % i
    o = os.path.join(out, '00 %s - showcase reel.mp4' % APP)
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error'] + sum((['-threads', '1', '-i', f] for f in files), []) + ['-filter_complex', fl.rstrip(';'), '-map', '[%s]' % last, '-c:v', 'libx264', '-threads', '8', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', TMP + '/duo_all.mp4'])
    shutil.copy(TMP + '/duo_all.mp4', o); print(o, os.path.getsize(o) // 1024, 'KB', round(off + dur[-1], 1), 's')
    w = 296; h = w * H // W; S = Image.new('RGB', (6 * 300, len(ks) * (h + 10)), (14, 6, 24))
    for r, k in enumerate(ks):                             # each row: the still, then five moments
        c = Clip(k); S.paste(c.still().resize((w, h), Image.LANCZOS), (2, r * (h + 10) + 5))
        for j in range(5): S.paste(c.at((j + .5) / 5).resize((w, h), Image.LANCZOS), ((j + 1) * 300 + 2, r * (h + 10) + 5))
    S.save(os.path.join(out, '00 Overview.png'), optimize=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'reel': reel(sys.argv[2])
    else:
        out = sys.argv[2] if cmd == 'make' else None; ks = (sys.argv[3:] if cmd == 'make' else sys.argv[2:]) or sorted(TITLES)
        if out: os.makedirs(out, exist_ok=True)
        with get_context('spawn').Pool(4 if cmd == 'make' else 6) as p:
            for r in p.imap_unordered(make if cmd == 'make' else sheet, [(k, out) for k in ks] if cmd == 'make' else ks): print(r, flush=True)
