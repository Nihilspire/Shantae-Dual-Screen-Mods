#!/usr/bin/env python3
"""fxtest.py OUT [ID ...]: the HD-2D effects' picture (GfxRenderer through gfxbench) in every warp place (0.68).
  off     no effect: the plain picture, to the bit
  alone   the status bar, talk boxes and the black outside a room are never touched, with everything on
  light   how much 16 x 16 blocks rise and fall with everything on; nothing burnt white that wasn't, no black room lit
  still   a walk of 24 frames in a row: no block of the background jumps where the plain picture doesn't
  sun     no rays in the caves and rooms: SUN RAYS alone changes nothing there
OUT gets pictures (plain beside everything on): game art, for Renders only. One part of the places at a time: ID ... picks them."""
import os, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gfxbench import Bench, RAYS, GLOW, BLUR, DEPTH, COLOR
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W = '/home/claude/work'
OUT = sys.argv[1]; IDS = sys.argv[2:] or '02 04 05 07 0E 0F 1D 24 31 3E'.split(); ALL = RAYS | GLOW | BLUR | DEPTH | COLOR; N = 24
os.makedirs(OUT, exist_ok=True); D = os.path.join(W, 'gfx', 'fx_' + IDS[0]); os.makedirs(D, exist_ok=True)
l = ['view 256', 'gfx 1']
for q in IDS:
    l += ['load %s/st/d4.st' % W, 'oc 1', 'warp ' + q, 'run 500']
    for i in range(N): l += ['run 1 R', 'gfxpack %s_%02d.pk' % (q, i)]
open(D + '/s.txt', 'w').write('\n'.join(l) + '\n'); subprocess.run([ROOT + '/out/host/drive', W + '/shantae.gbc', 's.txt'], cwd=D, check=True, capture_output=True)
b = Bench(512, 288); jobs = []; fails = checks = 0
for q in IDS:
    f = [D + '/%s_%02d.pk' % (q, i) for i in range(N)]
    jobs += [(q + 'plain', 0, 1, [f[0]]), (q + 'on', ALL, 40, [f[0]]), (q + 'sun', RAYS, 40, [f[0]]), (q + 'walk', ALL, -40, f)]
s = b.run(jobs); print('live GL objects', b.live, 'uniforms not found', b.missing)
def ok(c, what):
    global fails, checks
    checks += 1
    if not c: fails += 1; print('FAIL', what)
def blocks(a): h, w = a.shape[0] // 16 * 16, a.shape[1] // 16 * 16; return a[:h, :w].reshape(h // 16, 16, w // 16, 16, -1).mean(axis=(1, 3))
def load(p):
    a = np.fromfile(p, np.uint8); h = a[:128].view(np.int32); w, hh = h[1], h[2]
    c = a[128:128 + w * hh].reshape(hh, w); v = a[128 + w * hh:].view(np.uint16)[:w * hh].reshape(hh, w).astype(int)
    r, g, bl = v >> 11, v >> 5 & 63, v & 31; return h, c, np.dstack([r * 255 / 31, g * 255 / 63, bl * 255 / 31])
for q in IDS:
    h, c, pic = load(D + '/%s_00.pk' % q); w = h[1]; ix = (np.arange(512) + .5) * w // 512; iy = (np.arange(288) + .5) * 144 // 288
    ix, iy = ix.astype(int), iy.astype(int); C = c[iy][:, ix]; P = pic[iy][:, ix]; plain, on, sun = (s[q + k].astype(float) for k in ('plain', 'on', 'sun'))
    ok(np.abs(plain - P).max() <= 1.01, '%s off: %.1f' % (q, np.abs(plain - P).max()))
    alone = C == 0x80; ok(np.abs(on - plain)[alone].max(initial=0) == 0, q + ' alone')
    lum = lambda a: a @ [.30, .59, .11]
    d = blocks(lum(on)[..., None] - lum(plain)[..., None]); Lp = blocks(lum(plain)[..., None])
    white = ((on.min(2) > 250) & (plain.min(2) < 225)).mean()
    ok(d.max() < 60 and d.min() > -75 and white < .01, '%s light: up %.0f down %.0f burnt %.3f' % (q, d.max(), d.min(), white))
    out = h[3] & 8; far = np.abs(sun - plain).max()
    ok((far > 3) if out else (far == 0), '%s sun: outside %d, change %.0f' % (q, bool(out), far))
    jump = 0; at = ()
    for i in range(1, N):
        a0, a1 = s['%swalk_%d' % (q, i - 1)].astype(float), s['%swalk_%d' % (q, i)].astype(float); p0, p1 = load(D + '/%s_%02d.pk' % (q, i - 1)), load(D + '/%s_%02d.pk' % (q, i))
        if p0[0][1] != p1[0][1] or np.abs(p0[0][5:7] - p1[0][5:7]).max() > 3: continue        # a fall: all of it moves
        fx = np.abs(blocks(lum(a1)[..., None] - lum(a0)[..., None])); pl = np.abs(blocks((lum(p1[2]) - lum(p0[2]))[iy][:, ix][..., None])); 
        near = np.pad(pl[..., 0], 1, mode='edge'); near = np.max([near[1 + j:near.shape[0] - 1 + j, 1 + k:near.shape[1] - 1 + k] for j in (-1, 0, 1) for k in (-1, 0, 1)], 0)
        v = np.where(near < 1.5, fx[..., 0], 0)
        if v.max() > jump: jump = v.max(); at = (i, *np.unravel_index(v.argmax(), v.shape))
    ok(jump < 5, '%s still: a block jumps by %.1f at %s' % (q, jump, at))
    print('%s flags %2d  up %3.0f down %4.0f  mean %+5.1f  burnt %.4f  jump %.1f' % (q, h[3], d.max(), d.min(), d.mean(), white, jump))
    Image.fromarray(np.concatenate([s[q + 'plain'], s[q + 'on']], 1)).save('%s/%s.png' % (OUT, q))
print('%d checks, %d failed' % (checks, fails)); sys.exit(fails > 0)
