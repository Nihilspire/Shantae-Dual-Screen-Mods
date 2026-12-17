"""cardtest.py [OUTDIR] - RetroAchievements' cards over the game (0.64), on a desktop JVM (tests/CardLayoutTest.java).
CardLayout (GameView.drawCard's layout, plain Java) with every card Ra.java makes, taken from Ra itself through a
stand-in Core, Store and Ui: at every view width from 160 game pixels (a 10:9 view: a phone held upright, a square
screen) to 300, and at real screens through a port of GameView's picture sums (WIDE VIEW, STRETCH, INTEGER), each with
and without the card's picture. Checks: the heading whole (0.61-0.63 cut "ACHIEVEMENT UNLOCKED: 5 POINTS" to
"ACHIEVEMENT UNLOCKED..."), 2 lines beside the picture from 3:2 screens up, the Duo's exact lines, the title's 2 and the
description's 3, every line and the picture inside the card and apart, the card inside the view and the picture's rows.
Prints each screen's headings beside 0.63's, and where the app's own words (not RA's) are cut short.
The drawing itself (GameView, RomGfx's letters) is Android: only a device shows it.
OUTDIR: before-and-after previews with stand-in letters and a stand-in picture (nothing from the game: safe to share).
Run: wsl -d Ubuntu -e python3 /home/claude/shantae-dual/tests/cardtest.py [OUTDIR]"""
import json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = ROOT + '/app/src/com/jack/shantaedual/'
OUT = sys.argv[1] if len(sys.argv) > 1 else ''
SITES = 11   # the card calls CardLayoutTest.collect() reaches
fails = 0
n = len(re.findall(r'\bui\.card\(', open(SRC + 'Ra.java', encoding='utf-8').read()))
print(('PASS' if n == SITES else 'FAIL') + ': Ra.java has %d card calls, the test reaches %d%s' % (
    n, SITES, '' if n == SITES else ' (add the new one to CardLayoutTest.collect)'))
fails += n != SITES
with tempfile.TemporaryDirectory() as d:
    # --release 8 as tools/build_apk.sh compiles the app
    subprocess.run(['javac', '-nowarn', '--release', '8', '-encoding', 'UTF-8', '-d', d, SRC + 'CardLayout.java', SRC + 'Ra.java',
                    ROOT + '/tests/CardLayoutTest.java'], check=True)
    pv = os.path.join(d, 'preview.json')
    r = subprocess.run(['java', '-cp', d, 'com.jack.shantaedual.CardLayoutTest'] + ([pv] if OUT else []))
    fails += r.returncode != 0
    cards = json.load(open(pv, encoding='utf-8')) if OUT else []

if OUT:
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(OUT, exist_ok=True)
    S = 3   # screen pixels a game pixel
    FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'
    font = ImageFont.truetype(FONT, 8 * S) if os.path.exists(FONT) else ImageFont.load_default()
    label = ImageFont.truetype(FONT.replace('-Bold', ''), 5 * S) if os.path.exists(FONT) else ImageFont.load_default()
    HEAD, TITLE, DESC = (0xB0, 0x70, 0xE8), (0xF8, 0xE0, 0x70), (0xF8, 0xF0, 0xE0)

    def text(dr, s, x, y, col):
        # a stand-in for the game's letters: each in its own 8 x 8 cell, as RomGfx.text places them
        for i, ch in enumerate(s):
            if ch == ' ':
                continue
            bx = dr.textbbox((0, 0), ch, font=font)
            cx = x + i * 8 * S + (8 * S - (bx[2] - bx[0])) / 2 - bx[0]
            cy = y + (8 * S - (bx[3] - bx[1])) / 2 - bx[1]
            dr.text((cx, cy), ch, font=font, fill=col)

    def panel(c, ver, viewW):
        """The view's top (viewW x 144 game pixels, a stand-in for the game) with the card as `ver` draws it."""
        L = c if ver == '0.64' else dict(c['old'], headTop=False, headX=5 + (37 if c['picture'] else 0),
                                         textX=5 + (37 if c['picture'] else 0), imgY=5)
        W = int(round(viewW * S))
        im = Image.new('RGB', (W, 144 * S), (40, 52, 70))
        dr = ImageDraw.Draw(im, 'RGBA')
        for gx in range(0, W, 16 * S):   # a plain grid: the game's picture is not drawn
            dr.line([(gx, 0), (gx, 144 * S)], fill=(52, 66, 86))
        for gy in range(0, 144 * S, 16 * S):
            dr.line([(0, gy), (W, gy)], fill=(52, 66, 86))
        w, h = L['w'] * S, L['h'] * S
        m = min(4 * S, (W - w) / 2)
        left = max(m, min((W - w) / 2, W - m - w)); top = 4 * S
        dr.rectangle([left, top, left + w - 1, top + h - 1], fill=(0x18, 0x0A, 0x28, 0xE0))
        dr.rectangle([left, top, left + w - 1, top + h - 1], outline=(0xF8, 0xC0, 0x48), width=S)
        if c['picture']:
            ix, iy = left + 5 * S, top + L['imgY'] * S
            for k in range(4):
                for j in range(4):
                    dr.rectangle([ix + k * 8 * S, iy + j * 8 * S, ix + (k + 1) * 8 * S - 1, iy + (j + 1) * 8 * S - 1],
                                 fill=(150, 150, 165) if (k + j) % 2 else (95, 95, 110))
        y = top + 5 * S
        for s in L['head']:
            text(dr, s, left + L['headX'] * S, y, HEAD); y += 9 * S
        for s in L['title']:
            text(dr, s, left + L['textX'] * S, y, TITLE); y += 9 * S
        for s in L['desc']:
            text(dr, s, left + L['textX'] * S, y, DESC); y += 9 * S
        return im

    SHOW = ('Retroid Pocket Duo top, WIDE VIEW on', '3:2 (1440x960)', '4:3 (640x480)', 'phone upright, one screen (1080x2400)',
            'STRETCH, phone upright (1080x2400)')
    by = {}
    for c in cards:
        if c['screen'] in SHOW:
            by.setdefault(c['screen'], []).append(c)
    for screen, cs in by.items():
        rows = []
        for c in cs:
            a, b = panel(c, '0.63', c['oldViewW']), panel(c, '0.64', c['viewW'])
            cap = '%s, %s picture' % (c['kind'], 'with its' if c['picture'] else 'no')
            row = Image.new('RGB', (a.width + b.width + 12 * S, max(a.height, b.height) + 12 * S), (16, 16, 24))
            dr = ImageDraw.Draw(row)
            dr.text((0, 0), '0.63: ' + cap, font=label, fill=(200, 200, 210))
            dr.text((a.width + 12 * S, 0), '0.64', font=label, fill=(200, 200, 210))
            row.paste(a, (0, 8 * S)); row.paste(b, (a.width + 12 * S, 8 * S))
            rows.append(row)
        sheet = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows) + 14 * S), (16, 16, 24))
        ImageDraw.Draw(sheet).text((0, 2 * S), '%s (%dx%d): RA cards, 0.63 and 0.64. Stand-in letters, picture and game.'
                                   % (screen, cs[0]['W'], cs[0]['H']), font=label, fill=(240, 220, 120))
        y = 14 * S
        for r in rows:
            sheet.paste(r, (0, y)); y += r.height
        name = re.sub(r'[^A-Za-z0-9 ,.()+-]', '', screen.replace(':', '-')).strip()   # 4:3 -> 4-3 (no colons on Windows)
        sheet.save(os.path.join(OUT, 'RA cards - %s.png' % name))
    print('previews: %d sheets in %s' % (len(by), OUT))

print('cardtest: ' + ('all passed' if not fails else 'FAILED'))
sys.exit(1 if fails else 0)
