"""tests/save (0.65): SaveFile.gameFiles, the import's check, against the game's own verdict on the driver.

Shantae checks its files only on the file screen (04:4CA2 for each, its answer in the file object's +$18: 0 when it takes
the file); picking one it doesn't take starts a new game there and writes over it. So for each test file: boot the
driver with it as the battery save, press START at the title, and read the three file objects' answers; SaveFile's
answer (its main(), on the PC's JVM) must be the same for every file. Files: the game's own new-game save, the debug
game's save block (d4.st) in each file with the check word, and damaged ones (a byte, the word, its byte order, a sum
not inverted), blank ones (00, FF, Snes9x's 0x60), random ones, the zero block with the word FFFF (taken by the formula).
Then the game loads one: the debug game's file 1, picked on the file screen, puts its 204 bytes in the save block
($CA70) and the game plays ($C39D 2) without writing the battery save.

Makes WORK/save/new.srm (the game's own save, file 1) and WORK/save/three.srm (files 1-3) for SaveFileTest.java.
usage: verdict.py   (run.sh compiles SaveFile.java into WORK/save/java first)"""
import os, random, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.environ.get('SHANTAE_WORK', '/home/claude/work')
D = WORK + '/save'
DRIVE, ROM = ROOT + '/out/host/drive', WORK + '/shantae.gbc'
os.makedirs(D, exist_ok=True)
ok = bad = 0


def check(what, c, info=''):
    global ok, bad
    ok += bool(c); bad += not c
    print(('ok   ' if c else 'FAIL ') + what + (' ' + info if info and not c else ''), flush=True)
    return c


def drive(lines):
    r = subprocess.run([DRIVE, ROM, '-'], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=600)
    if r.returncode: raise SystemExit('driver failed: ' + r.stderr[-500:])
    return r.stdout


TO_FILES = ['run 1500', 'run 8 T', 'run 192']            # the title, START, the file screen drawn


def file_screen(srm):
    """The game's answer for each file: {file: 0 taken / 1 not}, from the file objects (bank 05 74C0-7520, +$63 the file)."""
    dump = D + '/fs.bin'
    drive(['sramload ' + srm] + TO_FILES + ['dump ' + dump])
    d = open(dump, 'rb').read(); w3 = 0x10000 + 3 * 0x1000; out = {}
    for i in range(32):
        n = d[w3 + i * 0x7E:w3 + (i + 1) * 0x7E]
        if n[0] != 0xFF and n[4] == 5 and 0x74C0 <= (n[2] | n[3] << 8) <= 0x7520 and n[0x63] < 3: out[n[0x63]] = n[0x18]
    return out


def java(paths):
    r = subprocess.run(['java', '-cp', D + '/java', 'com.jack.shantaedual.SaveFile'] + paths, capture_output=True, text=True)
    if r.returncode: raise SystemExit('SaveFile failed: ' + r.stderr[-500:])
    return {l.split()[0]: (int(l.split()[1]), l.split()[2]) for l in r.stdout.splitlines()}


def word(b): w = ~sum(b) & 0xFFFF; return bytes([w & 255, w >> 8])


def save_with(files, fill=0xFF):
    s = bytearray([fill] * 0x2000)
    for f, (blk, wd) in files.items(): s[f * 0x400:f * 0x400 + 204] = blk; s[f * 0x400 + 204:f * 0x400 + 206] = wd
    return bytes(s)


# ------------------------------------------------------------------ the files
drive(TO_FILES + ['run 8 A', 'run 142', 'run 8 A', 'run 142', 'sramsave ' + D + '/new.srm'])     # a new game in file 1
new = open(D + '/new.srm', 'rb').read()
drive(['load %s/st/d4.st' % WORK, 'dump ' + D + '/d4.bin'])
blk = open(D + '/d4.bin', 'rb').read()[0xCA70:0xCB3C]
check('the debug game\'s save block is 204 bytes, not blank', len(blk) == 204 and len(set(blk)) > 4)
rnd = random.Random(65)
cases = {
    'new': new,
    'd4_1': save_with({0: (blk, word(blk))}), 'd4_2': save_with({1: (blk, word(blk))}), 'd4_3': save_with({2: (blk, word(blk))}),
    'three': save_with({0: (blk, word(blk)), 1: (new[:204], new[204:206]), 2: (blk, word(blk))}),
    'd4_1_on_00': save_with({0: (blk, word(blk))}, 0x00), 'd4_1_on_60': save_with({0: (blk, word(blk))}, 0x60),
    'byte': save_with({0: (blk[:100] + bytes([blk[100] ^ 4]) + blk[101:], word(blk))}),
    'word_plus1': save_with({0: (blk, bytes([(word(blk)[0] + 1) & 255, word(blk)[1]]))}),
    'word_swapped': save_with({0: (blk, word(blk)[::-1])}),
    'not_inverted': save_with({0: (blk, bytes([sum(blk) & 255, sum(blk) >> 8 & 255]))}),
    'all_ff': bytes([0xFF] * 0x2000), 'all_00': bytes(0x2000), 'all_60': bytes([0x60] * 0x2000),
    'random': bytes(rnd.getrandbits(8) for _ in range(0x2000)),
    'zero_ffff': save_with({1: (bytes(204), b'\xff\xff')}),
    'file3_only_damaged': save_with({0: (blk, word(blk)), 1: (blk, word(blk)), 2: (blk[:-1] + bytes([blk[-1] ^ 1]), word(blk))}),
}
paths = {}
for name, data in cases.items():
    assert len(data) == 0x2000, name
    paths[name] = '%s/v_%s.srm' % (D, name)
    open(paths[name], 'wb').write(data)
open(D + '/three.srm', 'wb').write(cases['three'])

# ------------------------------------------------------------------ SaveFile's answer against the file screen's
ours = java(list(paths.values()))
want = {'new': 1, 'd4_1': 1, 'd4_2': 2, 'd4_3': 4, 'three': 7, 'd4_1_on_00': 1, 'd4_1_on_60': 1, 'byte': 0, 'word_plus1': 0,
        'word_swapped': 0, 'not_inverted': 0, 'all_ff': 0, 'all_00': 0, 'all_60': 0, 'random': 0, 'zero_ffff': 2,
        'file3_only_damaged': 3}
for name, p in paths.items():
    g = file_screen(p)
    if not check('%s: the file screen has its three files' % name, sorted(g) == [0, 1, 2], str(g)): continue
    game = sum(1 << f for f, v in g.items() if v == 0)
    mask, err = ours[p]
    check('%s: SaveFile %d, the game %d%s' % (name, mask, game, '' if mask else ' (' + err.replace('_', ' ') + ')'),
          mask == game and game == want[name], 'expected %d' % want[name])

# ------------------------------------------------------------------ the game loads what it takes
# (the debug game's file only: the new game's file plays the opening again when picked, and a new game started over it
# would write the same bytes, so it can't tell a load from a new game)
for name, src in (('d4_1', blk),):
    drive(['sramload ' + paths[name]] + TO_FILES + ['run 8 A', 'run 142', 'run 8 A', 'run 142', 'run 300',
                                                    'dump ' + D + '/ld.bin', 'sramsave ' + D + '/ld.srm'])
    d = open(D + '/ld.bin', 'rb').read()
    check('%s: file 1 picked: the game plays ($C39D %02X)' % (name, d[0xC39D]), d[0xC39D] == 2)
    check('%s: its 204 bytes are the game\'s save block' % name, d[0xCA70:0xCB3C] == src)
    check('%s: the battery save not written over' % name, open(D + '/ld.srm', 'rb').read() == open(paths[name], 'rb').read())
print('verdict: %d ok, %d failed' % (ok, bad))
sys.exit(1 if bad else 0)
