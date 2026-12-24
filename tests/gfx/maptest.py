#!/usr/bin/env python3
"""maptest.py [OLD_DRIVE]: what each pixel is (native/gfxmap.inc, 0.68), on the desktop driver.
  same   the effects' map on, off, and (with OLD_DRIVE) the last release's driver: RAM, VRAM, sound and picture byte for byte
  match  the picture made again from the tiles and sprites the map was read from, against the real one, in every warp place,
         at views 160 and 256, walking both ways, and in the kept states
  speed  what the map costs a frame
"""
import concurrent.futures as cf, glob, hashlib, os, shutil, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W = '/home/claude/work'
DRIVE = ROOT + '/out/host/drive'; ROM = W + '/shantae.gbc'; OLD = sys.argv[1] if len(sys.argv) > 1 else None
IDS = '00 01 02 04 05 06 07 08 09 0A 0B 0D 0E 0F 10 14 15 16 17 18 19 1A 1B 1C 1D 1E 1F 20 22 24 26 28 2B 2F 30 31 34 35 36 39 3A 3E'.split()
T = tempfile.mkdtemp(prefix='gfxmap', dir=W); fails = checks = 0

def drive(exe, lines, tag):
    d = os.path.join(T, tag); os.makedirs(d, exist_ok=True); rom = os.path.join(d, 'shantae.gbc'); os.path.exists(rom) or os.symlink(ROM, rom)
    f = os.path.join(d, 's.txt'); open(f, 'w').write('\n'.join(lines) + '\n')
    r = subprocess.run([exe, rom, f], cwd=d, capture_output=True, text=True)
    assert r.returncode == 0, (tag, r.stdout[-300:], r.stderr[-300:]); return d, r.stdout
def ok(c, what):
    global fails, checks
    checks += 1
    if not c: fails += 1; print('FAIL', what)

def same_job(a):
    who, view, ids = a; exe = OLD if who == 'old' else DRIVE; l = ['view %d' % view]
    if who == 'on': l.append('gfx 1')
    for q in ids:
        l += ['load %s/st/d4.st' % W, 'oc 1', 'warp ' + q, 'run 140', 'wav %s.wav 60 R' % q]
        for n, k in enumerate(('R', 'RB', 'L', 'LA')): l += ['run 45 ' + k, 'shot %s_%d.ppm' % (q, n)]
        l += ['wav %s_b.wav 30 L' % q, 'dump %s.bin' % q]
    d, _ = drive(exe, l, '%s_%d_%s' % (who, view, ids[0]))
    return who, view, {f: hashlib.sha256(open(os.path.join(d, f), 'rb').read()).hexdigest() for f in sorted(os.listdir(d)) if f.endswith(('.wav', '.ppm', '.bin'))}

def match_job(a):
    view, kind, items = a; l = ['view %d' % view, 'gfx 1']
    for q in items:
        if kind == 'warp':
            l += ['load %s/st/d4.st' % W, 'oc 1', 'warp ' + q, 'run 300', 'gfxcheck %s.a' % q]
            for n, k in enumerate(('R', 'RB', 'R', 'RA', 'L', 'LB', 'U', 'D')): l += ['run 37 ' + k, 'gfxcheck %s.%d' % (q, n)]
        else: l += ['load ' + q, 'run 3', 'gfxcheck %s.a' % os.path.basename(q), 'run 40 R', 'gfxcheck %s.b' % os.path.basename(q)]
    return drive(DRIVE, l, 'match_%d_%s_%s' % (view, kind, os.path.basename(items[0])))[1]

def chunks(x, n): return [x[i::n] for i in range(n) if x[i::n]]
with cf.ThreadPoolExecutor(6) as ex:
    res = list(ex.map(same_job, [(w, v, c) for w in ['off', 'on'] + (['old'] if OLD else []) for v in (160, 256) for c in chunks(IDS, 2)]))
    st = sorted(glob.glob(W + '/st/*.st'))
    out = ''.join(ex.map(match_job, [(v, 'warp', c) for v in (160, 256) for c in chunks(IDS, 2)] + [(256, 'state', c) for c in chunks(st, 3)]))
by = {}
for who, view, h in res: by.setdefault((who, view), {}).update(h)
for v in (160, 256):
    base = by[('off', v)]; ok(len(base) == len(IDS) * 7, 'files made at view %d: %d' % (v, len(base)))
    for who in ('on', 'old'):
        if (who, v) not in by: continue
        diff = [f for f in base if by[(who, v)].get(f) != base[f]]
        ok(not diff, 'view %d, %s differs from off: %s' % (v, who, diff[:8])); print('same: view %d off = %s, %d files (%d differ)' % (v, who, len(base), len(diff)))
n = field = px = worst = 0; bad = []
for line in out.splitlines():
    p = line.split()
    if not p or p[0] != 'gfxcheck': continue
    c, o = int(p[p.index('compared') + 1]), int(p[p.index('other') + 1]); n += 1; field += int(p[p.index('flags') + 1]) & 1; px += c
    if o: bad.append((o, p[1], p[3]))
bad.sort(reverse=True)
print('match: %d pictures, %d in a level, %d pixels compared; %d pictures with any pixel different: %s' % (n, field, px, len(bad), bad[:14]))
ok(n == len(IDS) * 18 + len(st) * 2 and field > n * .6 and px > 1e7, 'enough compared')
ok(sum(b[0] for b in bad) < px * .0005, 'pixels different: %d of %d' % (sum(b[0] for b in bad), px))
def cost(on):
    best = 9e9
    for _ in range(3):
        t = time.time(); drive(DRIVE, ['view 256', 'gfx %d' % on, 'load %s/st/d4.st' % W, 'warp 0E', 'run 3000 R'], 'cost'); best = min(best, time.time() - t)
    return best
a, b = cost(0), cost(1); print('speed: 3000 frames %.2f s without, %.2f s with: %.3f ms a frame on this PC' % (a, b, (b - a) / 3))
shutil.rmtree(T); print('%d checks, %d failed' % (checks, fails)); sys.exit(fails > 0)
