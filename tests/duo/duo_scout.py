"""The reel's groundwork, kept in /home/claude/work/duo/st (only what's missing is made): duo_film.py starts from these. WSL python3:
  python3 duo_scout.py            everything (about 10 minutes; one process a file, two at a time)
  python3 duo_scout.py arrive 06  a place, 450 frames after the room warp: w06.st
  python3 duo_scout.py run 1F     a planned run to the right from there: run1FR.st and run1FR.json
  python3 duo_scout.py shop       Water Town's Item Shop with its list open: shop_list.st
  python3 duo_scout.py risky 13   Risky's fight in the hideout: risky0.st, and a planned 800-frame fight: riskylong_13.json"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from duo_rig import Core, plan, WORK
D4 = '/home/claude/work/st/d4.st'; OUT = os.environ.get('DUO_ST', WORK + '/st'); os.makedirs(OUT, exist_ok=True)
ARRIVE = ['02', '05', '06', '07', '09', '0A', '0B', '0E', '0F', '14', '15', '19', '1A', '1D', '1E', '1F', '24', '30', '36', '3A', '3D', '3E']
RUNS = ['02', '05', '06', '07', '09', '0A', '0B', '0E', '0F', '14', '15', '19', '1A', '1E', '1F', '24', '36', '3A']


def arrive(a):
    f = '%s/w%s.st' % (OUT, a)
    if not os.path.exists(f):
        c = Core(D4); c.warp(int(a, 16))
        for _ in range(45): c.run(10)
        c.save(f)
    return f


def run(a):
    f = '%s/run%sR.st' % (OUT, a)
    if os.path.exists(f.replace('.st', '.json')): return
    w = arrive(a); c = Core(w); c.load(w); c.poke(0xCA82, 20); c.poke(0xCA80, 20); c.run(2); c.save(f); room = c.room()[:2]
    def score(c): return -500 if c.state() != 2 or c.room()[:2] != room else c.w(0xD034) + 25 * c.peek(0xCA80)
    json.dump(plan(c, 300, score, ['RB', 'RB', 'RBA', 'R', 'RA', 'RW']), open(f.replace('.st', '.json'), 'w'))


def shop():
    """along Water Town's street to door 7, in, and B through the greeting"""
    f = OUT + '/shop_list.st'
    if os.path.exists(f): return
    w = arrive('30'); c = Core(w); c.load(w); c.poke(0xCA7D, 0xE7, 3); c.poke(0xCABA, 0, 0, 0, 0)
    for _ in range(400):
        c.run(2, 'R')
        if c.peek(0xCBD6) == 7: break
    c.run(20); c.run(6, 'U')
    for _ in range(9): c.run(30)
    c.poke(0xCABA, 0, 0, 0, 0)
    for _ in range(60): c.run(2, 'R')
    c.run(6, 'B'); c.run(40)
    for _ in range(4): c.run(6, 'B'); c.run(44)
    c.save(f)


def risky(seed):
    f0, f = OUT + '/risky0.st', '%s/riskylong_%d.json' % (OUT, seed)
    if not os.path.exists(f0):                             # the talk, read with B
        w = arrive('3D'); c = Core(w); c.load(w); seen = 0
        for _ in range(200):
            c.run(4, 'B'); c.run(10); seen = seen + 1 if c.state() == 2 else 0
            if seen >= 3: break
        c.run(30)
        for _ in range(15): c.poke(0xCA80, 12)
        c.poke(0xCA82, 28); c.poke(0xCA80, 28); c.save(f0)
    if os.path.exists(f): return
    c = Core(f0); c.load(f0); N2 = 0xD000 + 2 * 0x7E; hits = lambda: c.wram(3, N2 + 0x6A)
    def score(c): return 70 * hits() + 8 * c.peek(0xCA80) - abs(c.w3(N2 + 0x34) - c.w(0xD034)) * 0.06
    keys = plan(c, 800, score, ['', 'L', 'R', 'B', 'B', 'LB', 'RB', 'LA', 'RA'], n=7, look=6, samples=130, seed=seed, change=0.3, tail=16)      # only a charged elbow dash hurts her: B held, let go
    ev, hp, h = [], [], 0
    for i, k in enumerate(keys):
        c.run(2, k); hp.append(c.peek(0xCA80))
        if hits() != h: h = hits(); ev.append(i)
    json.dump(dict(keys=keys, hits=ev, hp=hp), open(f, 'w')); print('risky', seed, 'hits at', ev, flush=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'arrive': arrive(a[1])
    elif a and a[0] == 'run': run(a[1])
    elif a and a[0] == 'shop': shop()
    elif a and a[0] == 'risky': risky(int(a[1]))
    else:                                                  # gently: two at a time, at the lowest priority
        jobs = [['arrive', x] for x in ARRIVE] + [['run', x] for x in RUNS] + [['shop'], ['risky', '13']]; live = []
        for j in jobs:
            live.append(subprocess.Popen(['nice', '-n', '19', sys.executable, os.path.abspath(__file__)] + j))
            while len([p for p in live if p.poll() is None]) >= 2: live[0].wait() if live[0].poll() is None else live.pop(0)
        for p in live: p.wait()
