"""Auto dance (Dual 0.56; clip 16 of the Dec 2026 reel, 14 of the Nov one): her own Select pops the dance list up on the Link, a tap there
dances it on the game's beat, as the app does it (DanceBeat.java; here duo_beat.py, checked against the Java class at the end).
Monkey, then the Elephant, then Warp 1, on Mount Pointy (no one comes by there: in Scarecrow Field a scarecrow broke the warp dance).
duo_film.py films it with the others (its start state keeps the name 14): the Monkey only, about 7 s. On its own, WSL python3:
  python3 duo_auto.py [16] [full]          films /home/claude/work/duo/film/16 (duo_rig.py; the rig finds the list's rows by their words);
                                           full: all three dances, 31 s"""
import os, sys, json, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duo_rig as rig
from duo_rig import Core, Rig, plan, with_browser, ROOT
from duo_core import BITS
from duo_beat import Beat, where
from duo_film import start, arrive, progress


class BeatRig(Rig):
    """the rig, with the page's dances played as MainActivity 0.56 plays them: one at a time, joined to her own Select's beat"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.beat = Beat(); self.joins = []
    def cel(self): return self.c.wram(3, 0x2E)
    def game(self, keys, frames=2):
        c = self.c
        for _ in range(frames):
            for q in self.p.cmds() if self.gf % 2 == 0 else ():
                if q[0] == 'input' and not self.queue:              # Emu.queueInput's job, between frames
                    steps = [[int(v) for v in s.split(':')] for s in q[1].split(',')]
                    on, at = self.beat.on, self.beat.at; cel = self.cel() if on else 0
                    self.queue = self.beat.join(steps, self.gf, cel)
                    self.joins.append(dict(film=self.n, gf=self.gf, on=on, at=at, cel=cel, sent=q[1], played=','.join('%d:%d' % tuple(s) for s in self.queue)))
            k = keys or ''
            held = sum(1 << BITS[ch] for ch in set(k) if ch in BITS)
            s = 'E' in k and 'T' not in k
            press = s and not self.sel and c.state() == 2
            if press: self.p.ev('() => { window.onSelect && onSelect() }')
            self.sel = s
            if self.beat.on: self.beat.check(held, where(c))
            if press: self.beat.select(self.gf, where(c), self.cel())
            if self.queue:
                b, _n = self.queue[0]; k += ''.join(ch for ch, i in BITS.items() if b >> i & 1)
                self.queue[0][1] -= 1
                if self.queue[0][1] <= 0: self.queue.pop(0)
            c.run(1, k); self.gf += 1
            if self.gf % 10 == 0: self.snap = c.snap(); self.theme.sample(c, self.snap)
    def row(self, name):
        """the middle of a dance's name in the list (page pixels)"""
        for t, x, y, s in self.p.ev('() => window.__frame || []'):
            if t == name: return round(x + len(t) * 4 * s), round(y + 4 * s)
        raise RuntimeError('%s is not on the Link' % name)


def java_check(joins):
    """each dance as DanceBeat.java would have played it, beside what was played"""
    d = tempfile.mkdtemp()
    subprocess.run(['javac', '-d', d, ROOT + '/app/src/com/jack/shantaedual/DanceBeat.java', ROOT + '/tests/DanceBeatTest.java'], check=True)
    lines = ['%d %s %02X S0:6:45' % (j['gf'] - j['at'], j['sent'], j['cel']) if j['on'] else '10 %s %02X' % (j['sent'], j['cel']) for j in joins]
    out = subprocess.run(['java', '-cp', d, 'com.jack.shantaedual.DanceBeatTest'], input='\n'.join(lines) + '\n', capture_output=True, text=True, check=True).stdout.split()
    return [dict(j, java=o, same=o == j['played']) for o, j in zip(out, joins)]


def clip_auto(b, k='16', full=False):
    """the reel's clip: the Monkey (about 7 s); full: then the Elephant and Warp 1 too (31 s, the Nov 2026 clip 14)"""
    def build(c): arrive(c, 0x0E); progress(c); c.run(60)
    f, _ = start('14', build); c = Core(f)
    r = BeatRig(b, c, k)
    here = c.mark(); c.run(6, 'E'); c.run(18)                # Warp 1 once beforehand, so the map has read the town on an earlier visit
    for k in 'DULR': c.run(3, k); c.run(61)
    c.run(400); r.warm(3); c.back(here); r.warm(3)
    log = []
    def until(cond, most, keys=''):
        for i in range(most):
            r.frame(keys)
            if cond(): return i + 1
        return -most
    def select():
        for _ in range(3): r.frame2('E', 'E')                # her own Select, 6 game frames: the list pops up, the beat starts
    def dance(name, done, most=200):
        select(); r.film((24, ''))                         # the list, and her dance pose
        r.mark(name); r.tap(*r.row(name))
        n = until(done, most); log.append((name, n, '%02X' % r.cel(), c.xy())); return n
    def moves(seq):
        """a few steps out and back as the animal (a drop is to her right)"""
        x0 = c.w(0xD034)
        for n, k in seq: r.film((n, k))
        log.append(('moves', c.w(0xD034) - x0))
    def back():
        """her own Select turns the animal back; the game takes it only with her standing still, so wait for that (and try again)"""
        for attempt in range(4):
            last, still = None, 0
            while still < 8: r.frame(''); xy = c.xy(); still = still + 1 if xy == last else 0; last = xy
            select(); n = until(lambda: r.cel() == 0x45, 90)
            if n > 0: log.append(('back', attempt, n, '%02X' % r.cel())); r.film((10, '')); return
        raise RuntimeError('she stays the %02X' % r.cel())

    r.film((14, ''))
    dance('MONKEY', lambda: r.cel() == 0x60); r.film((16, ''))
    moves([(8, 'R'), (6, ''), (5, 'A'), (20, ''), (8, 'L'), (8, '')])     # film frames; tried on the core: she stays in the room
    if not full:
        r.film((12, '')); checked = java_check(r.joins); print(json.dumps(log)); print(json.dumps(checked, indent=1), flush=True)
        r.done(still=r.marks['MONKEY'] + 4, log=log, joins=checked); return
    r.film((8, '')); back()
    dance('ELEPHANT', lambda: r.cel() == 0x6F); r.film((16, ''))
    moves([(6, 'R'), (10, ''), (6, 'L'), (6, '')])         # further right is the next room
    r.film((8, '')); back()
    x0, y0 = c.xy()
    dance('WARP 1', lambda: abs(c.xy()[0] - x0) > 64 or abs(c.xy()[1] - y0) > 64, most=420)
    r.mark('arrived'); r.film((80, ''))
    checked = java_check(r.joins)
    print(json.dumps(log)); print(json.dumps(checked, indent=1), flush=True)
    r.done(still=r.marks['MONKEY'] + 4, log=log, joins=checked)


if __name__ == '__main__':                                 # python3 duo_auto.py [CLIP] [full]
    with_browser(lambda b: clip_auto(b, *[a for a in sys.argv[1:2] if a != 'full'], full='full' in sys.argv))
