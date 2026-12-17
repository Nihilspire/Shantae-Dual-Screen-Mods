"""lhkit.py: linkhost for the 0.28-alpha tests (shop3ds.py, quiet3ds.py, tour3ds.py): runs it with TEXT=1 and reads back
what each drawing drew (its strings, with place, colour and size) and its INFO line (link_info: the view, FF, the tour's
card, the shop's entry, the logo's box), the other lines it printed, and the picture."""
import os, re, subprocess

ROMF = '/home/claude/work/shantae.gbc'
ST = '/home/claude/work/st/'
DRIVE = '/home/claude/shantae-dual/out/host/drive'
# linkscr.c's COL (the colour index linkhost prints)
BG, PANEL, SEL, INK, WHITE, GREY, LGREY, GOLD, GREEN, RED, HEART, HEART0, GEM, PURPLE, TEAL, DPURPLE, BLACK, DARK1, DARK2, LINE1, LINE2, DRED = range(22)
TAP_MENU = -2
FAILS, COUNT = [], [0]


def check(name, ok, info=''):
    COUNT[0] += 1
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else '   ' + str(info)[:600]), flush=True)
    if not ok: FAILS.append(name)


def result():
    print('%d checks, %d failed%s' % (COUNT[0], len(FAILS), (': ' + '; '.join(FAILS)) if FAILS else ''))
    print('RESULT ' + ('PASS' if not FAILS else 'FAIL'))
    return 1 if FAILS else 0


def info_of(s):
    d = {}
    for tok in s.split():
        if '=' in tok:
            k, v = tok.split('=', 1); d[k] = v
    return d


class Out:
    """One linkhost run: draws [{menu, t: [(text, x, y, colour, size)], info}], log (the other lines), ppm (bytes)."""
    def __init__(self, text, ppm=None):
        self.text, self.draws, self.log, self.ppm = text, [], [], ppm
        cur = None
        for ln in text.splitlines():
            if ln in ('DRAW', 'DRAW MENU'):
                cur = {'menu': ln != 'DRAW', 't': [], 'info': None}; self.draws.append(cur)
            elif ln.startswith('T ') and cur is not None:
                m = re.match(r'^T (-?\d+) (-?\d+) (-?\d+) (-?\d+) \|(.*)\|$', ln)
                if m: cur['t'].append((m.group(5), int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))))
            elif ln.startswith('INFO ') and cur is not None:
                cur['info'] = info_of(ln[5:])
            else:
                self.log.append(ln)

    def page_draws(self): return [d for d in self.draws if not d['menu']]

    def info(self):
        """What's on screen now: the last page drawing's INFO (an unchanged screen isn't drawn again, but says so)."""
        ds = [d for d in self.page_draws() if d['info']]
        return ds[-1]['info'] if ds else {}

    def strings(self):
        """The strings on screen: those of the last page drawing that drew (drew=1)."""
        for d in reversed(self.page_draws()):
            if d['info'] and d['info'].get('drew') == '1': return d['t']
        return []

    def menu_strings(self):
        for d in reversed(self.draws):
            if d['menu'] and d['t']: return d['t']
        return []

    def px(self, x, y):
        """The picture's pixel (r, g, b) at x, y (320 x 240)."""
        if not self.ppm: return None
        hdr = self.ppm.index(b'255\n') + 4
        o = hdr + (y * 320 + x) * 3
        return tuple(self.ppm[o:o + 3])


def run(lh, state, frames, steps, out_dir, env=None, sel=None, keep=None):
    os.makedirs(out_dir, exist_ok=True)
    ppm = keep or os.path.join(out_dir, 'x.ppm')
    args = [lh, ROMF, state, ppm, str(frames), ';'.join(s for s in steps if s)]
    if sel is not None: args.append(str(sel))
    e = dict(os.environ, TEXT='1')
    e.pop('TOUR', None)
    e.update(env or {})
    r = subprocess.run(args, capture_output=True, text=True, timeout=600, env=e)
    data = open(ppm, 'rb').read() if os.path.exists(ppm) else None
    return Out(r.stdout + r.stderr, data)


def drive(lines):
    return subprocess.run([DRIVE, ROMF, '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=900).stdout


def box_of(t):
    """A string's box: x, y, w, h (8 px a letter at its size)."""
    s, x, y, c, z = t
    return x, y, 8 * z * len(s), 8 * z


def overlap(a, b): return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def overlaps(ts):
    """Pairs of strings drawn over each other (spaces at the ends left out)."""
    bx = []
    for t in ts:
        s = t[0]; lead = len(s) - len(s.lstrip(' ')); body = s.strip(' ')
        if not body: continue
        x, y, w, h = box_of((body, t[1] + lead * 8 * t[4], t[2], t[3], t[4])); bx.append((t[0], (x, y, w, h)))
    return [(a[0], b[0]) for i, a in enumerate(bx) for b in bx[i + 1:] if overlap(a[1], b[1])]


def rgb565(r, g, b):
    """A colour as linkhost writes it: RGB565 widened again."""
    v = (r >> 3) << 11 | (g >> 2) << 5 | b >> 3
    return ((v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3)
