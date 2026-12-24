"""shoptest.py [OUT] [RENDERDIR] - the shop helper on the Link screen (Shantae Dual 0.66; link.js shopTick / drawShop).
The user (Dec 17): "We need a shop helper, that shows the item description, icon and description when in a shop".
On the driver (states made here from d4.st, kept in /home/claude/work/shop_t):
  - all five shops: warp to the town, walk in, talk, B through the greeting; the list's workspace ($CC8F-$CC96) and
    $C000 against the ROM's tables (decoded here, apart from link.js); every entry under the cursor;
  - the game's rules the card warns about: too few gems (no sale), a count at 99 (paid for, still 99), a buy that
    only partly fits (paid for, 99), gear she has (paid for again);
  - the moments around the list, a dump every 6 frames: the greeting, Buy it? and Yes (Thanks!), Buy it? and No,
    too few gems, Exit and No, Exit and Yes (Come again!).
In headless Chromium, the page fed those dumps:
  - the view is up exactly while the list is (by the node rule, worked out here apart from link.js): through Buy it?,
    Thanks!, No and too few gems, closed at Come again! (the quiet screen, as the greeting), the page after;
  - every entry of every shop: the town's name, the entry's name and icon (gear from her figure), price, how many she
    has, the game's own description (every word, every line shown), the warnings, the strip with the cursor's slot;
  - seven screen shapes, SINGLE SCREEN, LINK BUTTONS LARGE and LARGER: everything inside the panel, nothing overlapping,
    the panel clear of the tab bar; only FF to tap (and BACK TO GAME over the game); paused: dimmed, nothing to tap;
  - no ROM: no shop view;
  - Shantae Link (RetroArch mode) since Link 0.21: every entry of every shop with the same checks, and the same view as
    Dual's (box, taps, pixels) at four shapes; the moments around the list; RetroArch paused; FF; $CC00 a hot block.
And the list's node rule over every stored driver dump outside the shop folders: none may trip it.
OUT: previews with nothing from the game (the page's fallback font, stand-in words, empty icon frames): safe to share.
RENDERDIR: the real thing (game art, the ROM's font and text).
Run: wsl -d Ubuntu -e python3 /home/claude/shantae-dual/tests/shoptest.py [OUT] [RENDERDIR]   (about 5 minutes)"""
import base64, glob, json, os, re, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR
from playwright.sync_api import sync_playwright
ROOT = SR.ROOT; ROM = SR.rom; OUT = sys.argv[1] if len(sys.argv) > 1 else ''; REN = sys.argv[2] if len(sys.argv) > 2 else ''
for d in (OUT, REN):
    if d: os.makedirs(d, exist_ok=True)
PAGE = 'file://' + ROOT + '/app/assets/link/index.html'
WORK = '/home/claude/work'; WK = WORK + '/shop_t'; D4 = WORK + '/st/d4.st'
os.makedirs(WK, exist_ok=True)
fails = []; checks = [0]
def check(name, ok, info=''):
    checks[0] += 1
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(info)[:500]), flush=True)
    if not ok: fails.append(name)

# ---------------------------------------------------------------- the ROM's shop tables, decoded here
TABLES = [0x47FF, 0x488C, 0x4969, 0x4A32, 0x4AFB]                       # $C000 1-5
TOWNS = [('scuttle', 0x04, 5, 'SCUTTLE TOWN'), ('water', 0x30, 7, 'WATER TOWN'), ('oasis', 0x34, 6, 'OASIS TOWN'),
         ('caravan', 0x31, 6, 'ZOMBIE CARAVAN'), ('bandit', 0x35, 2, 'BANDIT TOWN')]   # name, warp, door ($CBD6), world.js name
ITEMS = ['SMALL VIAL', 'MEDIUM VIAL', 'LARGE VIAL', 'FLOAT MUFFIN', 'VANISH CREAM', 'EXIT CANDY', 'TWIN MINTS', 'GREEDY JAR',
         'STORM PUFF', 'FLASH BOLT', 'PIKE BALL', 'FIREBALL']             # shantae.js S.ITEMS ($CA70 + i)
GEAR = {0xCABC: (0, 'BOOT'), 0xCABB: (1, 'SASH'), 0xCABA: (2, 'CUFF'), 0xCABD: (3, 'TIARA')}
def off(bank, a): return bank * 0x4000 + a - 0x4000
def table(ptr):
    a = off(0x1F, ptr); n = ROM[a - 1]; out = []
    for i in range(n):
        e = ROM[a + 20 * i: a + 20 * i + 20]
        stock, qty, price, dest = struct.unpack('<H', e[0:2])[0], *struct.unpack('<HHH', e[11:17])
        blk = struct.unpack('<H', e[17:19])[0]; bank = e[19]
        ta = struct.unpack('<H', ROM[off(bank, blk): off(bank, blk) + 2])[0]
        t0 = off(bank, ta); text = ROM[t0: ROM.index(0xFF, t0)].decode('ascii')
        out.append(dict(short=e[2:11].decode('ascii').split(' ')[0], stock=stock, qty=qty, price=price, dest=dest,
                        text=' '.join(text.split()), name='EXIT' if not dest else ITEMS[dest - 0xCA70] if 0xCA70 <= dest < 0xCA7C else GEAR[dest][1]))
    return out
TAB = [table(p) for p in TABLES]
check('ROM: five shop tables (7, 11, 10, 10, 10 entries), each ending with Exit', [len(t) for t in TAB] == [7, 11, 10, 10, 10] and all(t[-1]['dest'] == 0 for t in TAB), [len(t) for t in TAB])
check('ROM: every entry is an item, a gear piece or Exit, with a description', all(e['dest'] == 0 or 0xCA70 <= e['dest'] < 0xCA7C or e['dest'] in GEAR for t in TAB for e in t)
      and all(len(e['text']) > 10 for t in TAB for e in t))
check('ROM: gear only in Water Town', [i for i, t in enumerate(TAB) if any(e['dest'] in GEAR for e in t)] == [1])

def expect(e, ram):
    """(name, have, warn, bad) for entry e with RAM bytes ram (a dump's CPU view)."""
    gems = ram[0xCA7D] | ram[0xCA7E] << 8
    need = 'NEED %d MORE GEM%s' % (e['price'] - gems, 'S' if e['price'] - gems > 1 else '') if gems < e['price'] else ''
    if not e['dest']: return ('EXIT', '', '', False)
    if 0xCA70 <= e['dest'] < 0xCA7C:
        n = ram[e['dest']]
        fitm = 'NO MORE WILL FIT' if n >= 99 else 'ONLY %d MORE WILL FIT' % (99 - n) if n + e['qty'] > 99 else ''
        warn = need or fitm
        return (e['name'], 'YOU HAVE %d' % n, warn, bool(warn))
    owned = ram[e['dest']] != 0
    warn = need
    return (e['name'], 'YOU HAVE IT ALREADY' if owned else "YOU DON'T HAVE IT", warn, bool(warn) or owned)

# ---------------------------------------------------------------- the list's node rule, worked out here
LO, HI = 0x6C91, 0x7360
def nodes(d):
    t = d[0x13000:0x13000 + 32 * 0x7E]
    return [(t[i * 0x7E], t[i * 0x7E + 4], t[i * 0x7E + 2] | t[i * 0x7E + 3] << 8) for i in range(32)]
def in_list(n): return n[0] != 0xFF and n[1] == 0x1A and LO <= n[2] < HI
class Rule:
    """The page's open/closed state, poll by poll (one poll or more per dump)."""
    def __init__(self): self.slot = -1
    def poll(self, d):
        if d[0xC39D] != 5: self.slot = -1; return None
        ns = nodes(d); s = next((i for i, n in enumerate(ns) if in_list(n)), -1); kept = False
        if s < 0 and self.slot >= 0 and ns[self.slot][0] != 0xFF and ns[self.slot][1] == 0x01: s = self.slot; kept = True
        self.slot = s
        if s < 0: return None
        ptr, bank, cnt, cur = d[0xCC8F] | d[0xCC90] << 8, d[0xCC91], d[0xCC92], d[0xCC96]
        if bank != 0x1F or ptr not in TABLES: return None
        t = TAB[TABLES.index(ptr)]
        if cnt != len(t) or cur >= cnt or (kept and not t[cur]['dest']): return None
        return (TABLES.index(ptr), cur)

# ---------------------------------------------------------------- the driver
class Drive:
    """A live pipe to the driver: commands answered in order, so the script can branch on RAM."""
    def __init__(self):
        self.p = subprocess.Popen([SR.DRIVE, SR.ROMF, '-'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.do('echo start')
    def do(self, *cmds):
        for c in cmds: self.p.stdin.write(c + '\n')
        self.p.stdin.write('echo @@\n'); self.p.stdin.flush(); out = []
        while True:
            ln = self.p.stdout.readline()
            if not ln: raise RuntimeError('driver ended: ' + ' | '.join(out))
            if ln.rstrip('\n') == '@@': return out
            out.append(ln.rstrip('\n'))
    def peek(self, a, n=1):
        v = [int(x, 16) for x in [x for x in self.do('peek %X %d' % (a, n)) if ':' in x][-1].split(':', 1)[1].split()]
        return v if n > 1 else v[0]
    def w(self, a): v = self.peek(a, 2); return v[0] | v[1] << 8
    def run(self, n, keys=''): self.do('run %d %s' % (n, keys) if keys else 'run %d' % n)
    def poke(self, a, *vals): self.do(*['poke %X %X' % (a + i, v) for i, v in enumerate(vals)])
    def listnode(self):
        for i in range(32):
            b = self.peek(0xD000 + i * 0x7E, 5)
            if in_list((b[0], b[4], b[2] | b[3] << 8)): return i
        return -1
    def close(self):
        try: self.p.stdin.close(); self.p.wait(5)
        except Exception: self.p.kill()

def visit(name, warp, door):
    """counter_<name>.st (at the counter, before talking) and list_<name>.st (the list up, cursor on the first entry)."""
    d = Drive(); d.do('load ' + D4, 'warp %X' % warp); d.run(450)
    d.poke(0xCA7D, 0xE7, 0x03)                                          # 999 gems
    for k in range(500):
        if d.peek(0xCBD6) == door: break
        d.run(2, 'R')
    d.run(20); d.run(6, 'U')
    for _ in range(9): d.run(30)
    for _ in range(60): d.run(2, 'R')
    d.do('save %s/counter_%s.st' % (WK, name))
    d.run(6, 'B'); d.run(40)
    for k in range(10):
        if d.listnode() >= 0: break
        d.run(6, 'B'); d.run(44)
    d.run(30)
    ok = d.listnode() >= 0
    if ok: d.do('save %s/list_%s.st' % (WK, name))
    d.close()
    return ok

print('-- the driver: the five shops')
for i, (name, warp, door, town) in enumerate(TOWNS):
    if not (os.path.exists('%s/list_%s.st' % (WK, name)) and os.path.exists('%s/counter_%s.st' % (WK, name))):
        check('%s: the list opened on the driver' % name, visit(name, warp, door))
DUMPS = {}
def entries(name, n):
    """Dumps with the cursor on each entry in turn (Down, then a wait)."""
    out = []
    for k in range(n):
        p = '%s/e_%s_%02d.bin' % (WK, name, k)
        if not os.path.exists(p):
            s = ['load %s/list_%s.st' % (WK, name), 'run 30'] + ['run 4 D', 'run 16'] * k + ['run 10', 'dump ' + p]
            subprocess.run([SR.DRIVE, SR.ROMF, '-'], input='\n'.join(s) + '\n', capture_output=True, text=True, check=True)
        out.append(open(p, 'rb').read())
    return out
for i, (name, warp, door, town) in enumerate(TOWNS):
    ds = entries(name, len(TAB[i])); DUMPS[name] = ds
    d = ds[0]
    check('%s: $C000 %d, the list\'s workspace: table 1F:%04X, %d entries' % (name, d[0xC000], d[0xCC8F] | d[0xCC90] << 8, d[0xCC92]),
          d[0xC000] == i + 1 and (d[0xCC8F] | d[0xCC90] << 8) == TABLES[i] and d[0xCC91] == 0x1F and d[0xCC92] == len(TAB[i]), (d[0xC000], d[0xCC8F:0xCC97].hex()))
    check('%s: $CC96 follows the cursor down every entry' % name, [x[0xCC96] for x in ds] == list(range(len(TAB[i]))), [x[0xCC96] for x in ds])
    sl = [next((k for k, n in enumerate(nodes(x)) if in_list(n)), -1) for x in ds]
    check('%s: the list in one node all the way (slot %d), $C39D 5' % (name, sl[0]), len(set(sl)) == 1 and sl[0] >= 0 and all(x[0xC39D] == 5 for x in ds), sl)

print('-- the driver: the game\'s rules the card warns about (Water Town)')
def buy(pokes, downs):
    """From the list: pokes, the cursor down `downs`, B through the description to Buy it? (1A:6FC0) or the game's own
    answer (bank $01), B (Yes), B through its answer back to the list (1A:6D84), time for the gems to count down."""
    d = Drive(); d.do('load %s/list_water.st' % WK); d.run(30); sl = d.listnode()
    def pc(): b = d.peek(0xD000 + sl * 0x7E, 5); return (b[4], b[2] | b[3] << 8)
    for a, v in pokes: d.poke(a, *v)
    for _ in range(downs): d.run(4, 'D'); d.run(16)
    d.run(40)
    asked = said = False
    for _ in range(8):
        d.run(4, 'B'); d.run(60)
        if pc() == (0x1A, 0x6FC0): asked = True; break
        if pc()[0] == 0x01: said = True; break
    if asked: d.run(4, 'B'); d.run(60)
    for _ in range(10):
        said = said or pc()[0] == 0x01
        if pc() == (0x1A, 0x6D84): break
        d.run(4, 'B'); d.run(60)
    d.run(400)
    r = dict(asked=asked, said=said, gems=d.w(0xCA7D), vial=d.peek(0xCA70), float=d.peek(0xCA73), boot=d.peek(0xCABC), list=pc() == (0x1A, 0x6D84))
    d.close(); return r
r = buy([(0xCA7D, (10, 0))], 0)
check('too few gems (10 for a 50-gem vial): no Buy it?, the game says so, no sale, the list back (%s)' % r, not r['asked'] and r['said'] and r['gems'] == 10 and r['vial'] == 10 and r['list'], r)
r = buy([(0xCA70, (99,))], 0)
check('99 vials: a vial still sold, 50 gems taken, still 99 (%s)' % r, r['asked'] and r['gems'] == 949 and r['vial'] == 99 and r['list'], r)
r = buy([(0xCA73, (97,))], 3)
check('97 muffins, five for 20: 20 gems taken, 99 (%s)' % r, r['asked'] and r['gems'] == 979 and r['float'] == 99 and r['list'], r)
r = buy([(0xCABC, (1,))], 6)
check('the boot she has: sold again for 300 gems (%s)' % r, r['asked'] and r['gems'] == 699 and r['boot'] == 2 and r['list'], r)

print('-- the driver: the moments around the list (a dump every 6 frames)')
SEQS = {   # name: (state, [(frames, keys)])
    'greet':  ('counter_water', [(6, 'B'), (40, '')] + [(6, 'B'), (44, '')] * 4 + [(60, '')]),
    'buy':    ('list_water', [(30, ''), (4, 'B'), (116, ''), (4, 'B'), (116, ''), (4, 'B'), (116, ''), (4, 'B'), (80, '')]),
    'buyno':  ('list_water', [(30, ''), (4, 'B'), (116, ''), (4, 'B'), (116, ''), (4, 'D'), (40, ''), (4, 'B'), (80, '')]),
    'poor':   ('list_water', [(30, ''), (4, 'B'), (116, ''), (4, 'B'), (116, ''), (4, 'B'), (116, ''), (4, 'B'), (80, '')]),
    'exitno': ('list_water', [(30, '')] + [(4, 'D'), (16, '')] * 10 + [(40, ''), (4, 'B'), (116, ''), (4, 'D'), (40, ''), (4, 'B'), (80, '')]),
    'exit':   ('list_water', [(30, '')] + [(4, 'D'), (16, '')] * 10 + [(40, ''), (4, 'B'), (116, ''), (4, 'B'), (116, ''), (4, 'B'), (120, '')]),
}   # B on Exit right after the last Down is dropped by the game: hence the 40 frames
SEQD = {}
for nm, (stf, steps) in SEQS.items():
    sd = '%s/seq_%s' % (WK, nm)
    if not os.path.exists(sd + '/done'):
        os.makedirs(sd, exist_ok=True)
        s = ['load %s/%s.st' % (WK, stf)] + (['poke CA7D A', 'poke CA7E 0'] if nm == 'poor' else []); k = 0
        for n, keys in steps:
            while n > 0:
                m = min(6, n); s += ['run %d %s' % (m, keys) if keys else 'run %d' % m, 'dump %s/%03d.bin' % (sd, k)]; k += 1; n -= m
        subprocess.run([SR.DRIVE, SR.ROMF, '-'], input='\n'.join(s) + '\n', capture_output=True, text=True, check=True)
        open(sd + '/done', 'w').write(str(k))
    SEQD[nm] = [open(p, 'rb').read() for p in sorted(glob.glob(sd + '/[0-9]*.bin'))]
def rule_run(ds):
    r = Rule(); return [r.poll(d) for d in ds]
E = {nm: rule_run(ds) for nm, ds in SEQD.items()}
def onoff(v): return ''.join('-' if x is None else 'x' for x in v)
for nm in SEQD: print('   %-7s %s' % (nm, onoff(E[nm])))
first = lambda v: next(i for i, x in enumerate(v) if x is not None)
check('greet: no list until the greeting is over, then the list', E['greet'][0] is None and E['greet'][-1] == (1, 0), onoff(E['greet']))
for nm in ('buy', 'buyno', 'poor', 'exitno'):
    check('%s: the list all the way through' % nm, all(x is not None for x in E[nm]), onoff(E[nm]))
pcs = lambda d, sl: '%02X:%04X' % (nodes(d)[sl][1], nodes(d)[sl][2])
sl7 = 7
check('buy: Buy it? (1A:6FC0) and Thanks! (bank $01) both seen', any(pcs(d, sl7) == '1A:6FC0' for d in SEQD['buy']) and any(nodes(d)[sl7][1] == 1 for d in SEQD['buy']))
check('buy: one vial bought, 50 gems', SEQD['buy'][-1][0xCA70] == 11 and (SEQD['buy'][-1][0xCA7D] | SEQD['buy'][-1][0xCA7E] << 8) == 949)
check('buyno: Buy it? (1A:6FC0), then No: nothing bought, the list back', any(pcs(d, sl7) == '1A:6FC0' for d in SEQD['buyno'])
      and SEQD['buyno'][-1][0xCA70] == 10 and pcs(SEQD['buyno'][-1], sl7) == '1A:6D84')
check('exitno: Exit\'s Yes/No (1A:715D), then No: the list back, the cursor one up from Exit (the game\'s way)', any(pcs(d, sl7) == '1A:715D' for d in SEQD['exitno'])
      and pcs(SEQD['exitno'][-1], sl7) == '1A:6D84' and SEQD['exitno'][-1][0xCC96] == 9, ([pcs(d, sl7) for d in SEQD['exitno'][-30::5]], SEQD['exitno'][-1][0xCC96]))
check('poor: no Buy it?, the game\'s text (bank $01), nothing bought', SEQD['poor'][-1][0xCA70] == 10 and any(nodes(d)[sl7][1] == 1 for d in SEQD['poor'])
      and not any(pcs(d, sl7) == '1A:6FC0' for d in SEQD['poor']))
ex = E['exit']; cut = next(i for i in range(first(ex), len(ex)) if ex[i] is None)
check('exit: the list through Exit\'s Yes/No (1A:715D), closed at Come again! (bank $01) and after',
      any(pcs(SEQD['exit'][i], sl7) == '1A:715D' for i in range(cut)) and nodes(SEQD['exit'][cut])[sl7][1] == 1 and all(x is None for x in ex[cut:]), onoff(ex))
check('exit: back in play at the end ($C39D 2, the shopkeeper idle at 1F:4745)', SEQD['exit'][-1][0xC39D] == 2 and pcs(SEQD['exit'][-1], sl7) == '1F:4745',
      (SEQD['exit'][-1][0xC39D], pcs(SEQD['exit'][-1], sl7)))

print('-- the list\'s node rule over the stored driver dumps (not the shops\')')
nd, hits = 0, []
for path in glob.glob(WORK + '/**/*.bin', recursive=True):
    if re.search(r'/shop(_t|3ds)?/', path): continue      # shop3ds: the 3DS shop test's own lists (native/ctr/test/shop3ds.py)
    try:
        if os.path.getsize(path) < 0x1C080: continue
        with open(path, 'rb') as f: f.seek(0x13000); t = f.read(32 * 0x7E)
    except OSError: continue
    nd += 1
    if any(in_list((t[i * 0x7E], t[i * 0x7E + 4], t[i * 0x7E + 2] | t[i * 0x7E + 3] << 8)) for i in range(32)): hits.append(path)
check('none of %d stored dumps has a node in 1A:%04X-%04X' % (nd, LO, HI), nd > 1000 and not hits, (nd, hits[:6]))

# ---------------------------------------------------------------- the page
def poke(d, pk):
    b = bytearray(d)
    for a, v in pk.items(): b[a] = v
    return bytes(b)
def js(d): return [base64.b64encode(d[:0x18000]).decode(), SR.video(d)]
EXTRA = """
window.__calls = [];
['ff', 'input', 'equip', 'close', 'menu', 'saveSlot', 'loadSlot'].forEach(function (k) { var f = Native[k];
  Native[k] = function () { if (!(k === 'ff' && arguments[0] === -1)) window.__calls.push(k + '(' + Array.prototype.join.call(arguments, ',') + ')'); return f.apply(this, arguments); }; });
Native.running = function () { return window.__running !== false; };
Native.paused = function () { return !!window.__paused; };
Native.overlay = function () { return !!window.__overlay; };
Native.panelOn = function () { return %s; };
Native.panel = function (o) { window.__calls.push('panel(' + o + ')'); };
Native.panelCompact = function (on) { window.__calls.push('panelCompact(' + on + ')'); };
Native.panelFull = function (on) { window.__calls.push('panelFull(' + on + ')'); };
Native.buttons = function () { return %d; };
try { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}
"""
NOROM = "\nNative.font = function () { return ''; }; Native.rom = function () { return ''; }; Native.video = function () { return ''; };"
# stand-in: the page's fallback font, nothing drawn from the ROM; the shop tables' numbers and pointers only, and stand-in words
STANDIN = """
Native.font = function () { return ''; };
(function () { var R0 = Native.rom, WORDS = ['Stand-in words for the game\\'s own description.', 'Stand-in words: the game\\'s description of this entry, as long as two lines.',
  'Stand-in words, short.'];
  Native.rom = function (off, len) {
    if (off >= 0x7C7FE && off < 0x7CC00) return R0(off, len);                       // bank $1F: the five tables
    if (off >= 0xA4000 && off < 0xA8000 && len === 2) return R0(off, len);          // bank $29: a description's address
    if (off >= 0xA4000 && off < 0xA8000) return btoa(WORDS[off % 3] + '\\xff');       // its words: stand-ins
    return ''; }; })();
"""
def page(b, vw, vh, dpr=1, panel=False, big=100, first=None, extra=''):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(SR.mock(first or DUMPS['water'][0]) + EXTRA % ('true' if panel else 'false', big) + extra)
    pg.goto(PAGE); pg.wait_for_timeout(900)
    return ctx, pg, errs
def feed(pg, d, wait=260): pg.evaluate('([d, v]) => window.__set(d, v)', js(d)); pg.wait_for_timeout(wait)
def S(pg): return pg.evaluate('_linkShop()')
def css(pg): return pg.evaluate("(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [r.left,r.top,r.width,r.height,c.width,c.height]})()")
def click(pg, x, y):
    r = css(pg); pg.mouse.click(r[0] + x * r[2] / r[4], r[1] + y * r[3] / r[5]); pg.wait_for_timeout(150)
def calls(pg): return pg.evaluate('window.__calls.slice()')
def inside(r, p): return r[0] >= p[0] and r[1] >= p[1] and r[0] + r[2] <= p[0] + p[2] and r[1] + r[3] <= p[1] + p[3]
def overlap(a, b): return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]

def card(pg, nm, ti, d, strip=True):
    """The view for dump d (shop ti, the cursor's entry): its words, its warnings, its layout."""
    s = S(pg); t = TAB[ti]; cur = d[0xCC96]; e = t[cur]; box = s['box']
    if not (s['on'] and s['view'] == 'shop' and box):
        check('%s: the shop view' % nm, False, (s['on'], s['view'])); return
    name, have, warn, bad = expect(e, d)
    ok = s['cur'] == cur and s['n'] == len(t) and s['town'] == ti and box['title'] == TOWNS[ti][3] + ' SHOP'
    ok = ok and box['name'] == name and box['have'] == have and box['warn'] == warn and box['bad'] == bad
    ok = ok and ' '.join(box['lines']) == e['text'] and box['shown'] == len(box['lines']) and box['icon'][5]
    words = [x[0] for x in box['said']]
    nl = box['nameLines']
    ok = ok and (' '.join(nl) == name if box['nameScale'] == 2 else len(nl) == 1 and (nl[0] == name or nl[0].endswith('.') and name.startswith(nl[0][:-1])))
    if e['dest']: ok = ok and str(e['price']) in words and (e['qty'] <= 1 or '%d FOR ' % e['qty'] in words)
    ok = ok and (not have or have in words) and (not warn or warn in words)       # drawn whole, not cut by fit()
    check('%s: %s (%s%s%s)' % (nm, name, have or '-', ', ' + warn if warn else '', '' if e['dest'] else ': ' + e['text']), ok,
          dict(cur=(s['cur'], cur), title=box['title'], name=box['name'], have=box['have'], warn=box['warn'], bad=box['bad'], lines=box['lines'], shown=box['shown'], said=words, nl=nl, want=(name, have, warn, bad, e['text'])))
    inner = box['inner']; rects = [x[1:] for x in box['said']] + [box['icon'][:4]] + [x[:4] for x in box['slots']]
    bad_in = [r for r in rects if not inside(r, inner)]
    bad_ov = [(a, b2) for i, a in enumerate(rects) for b2 in rects[i + 1:] if overlap(a, b2)]
    ff = box['ff']
    lay = not bad_in and not bad_ov and ff and box['panel'][1] + box['panel'][3] <= ff[1] and inside(box['panel'], [0, 0, s['W'], s['H']])
    if strip:
        lay = lay and len(box['slots']) == len(t) and [x[4] for x in box['slots']] == [k == cur for k in range(len(t))] \
              and [x[5] for x in box['slots']] == [expect(x, d)[3] for x in t]
    check('%s: inside the panel, nothing overlapping, the strip%s' % (nm, '' if strip else ' (any)'), lay, dict(outside=bad_in[:3], overlap=bad_ov[:3], slots=box['slots'], ff=ff, panel=box['panel']))
    check('%s: only FF to tap' % nm, s['taps'] == [ff], s['taps'])

with sync_playwright() as p:
    b = p.chromium.launch()
    print('-- every entry of every shop (640x480)')
    ctx, pg, errs = page(b, 640, 480)
    for ti, (name, warp, door, town) in enumerate(TOWNS):
        for k, d in enumerate(DUMPS[name]):
            feed(pg, d); card(pg, '%s %d' % (name, k), ti, d)
    g = S(pg)['gear']
    check('gear pictures from her figure (boot, sash, cuff, tiara): %s' % g, all(g) and all(x[0] >= 4 and x[1] >= 4 for x in g), g)
    check('every shop: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- the warnings (Water Town; gems, counts and gear poked into the dump)')
    ctx, pg, errs = page(b, 640, 480)
    base = DUMPS['water'][0]
    CASES = [('too few gems (10)', {0xCA7D: 10, 0xCA7E: 0}, [0, 3, 6, 10]),
             ('one gem short (49)', {0xCA7D: 49, 0xCA7E: 0}, [0]),
             ('none', {0xCA7D: 0, 0xCA7E: 0}, [1, 9]),
             ('counts at 99', {0xCA70 + i: 99 for i in range(12)}, [0, 3, 5]),
             ('partly fits', {0xCA70: 98, 0xCA73: 97, 0xCA75: 99, 0xCA79: 90}, [0, 3, 4, 5]),
             ('gear she has', {0xCABC: 1, 0xCABD: 1}, [6, 7, 9]),
             ('all of it at once', {0xCA7D: 30, 0xCA7E: 0, 0xCA73: 97, 0xCABC: 1}, [3, 6, 2]),
             ('gems 999 on 99s', {0xCA7D: 0xE7, 0xCA7E: 3, 0xCA70 + 9: 99}, [5])]          # entry 5: flash bolts ($CA79)
    for nm, pk, curs in CASES:
        for c in curs:
            d = poke(base, {**pk, 0xCC96: c}); feed(pg, d); card(pg, '%s, cursor %d' % (nm, c), 1, d)
    check('warnings: no page errors', not errs, errs[:2])
    ctx.close()

    print('-- screen shapes, SINGLE SCREEN, LINK BUTTONS: Water Town\'s entries')
    shapes = [('Duo lower 1240x1080', 1240, 1080, 1, False, 100), ('portrait 480x640', 480, 640, 1, False, 100), ('16:9 854x480', 854, 480, 1, False, 100),
              ('SINGLE SCREEN panel 1920x1080', 693, 1080, 1, True, 100), ('panel 2400x1600 at 2.5x', 344, 640, 2.5, True, 100),
              ('640x480 LINK BUTTONS LARGE', 640, 480, 1, False, 150), ('640x480 LINK BUTTONS LARGER', 640, 480, 1, False, 200),
              ('Duo lower LARGER', 1240, 1080, 1, False, 200), ('portrait LARGER', 480, 640, 1, False, 200)]
    for sn, vw, vh, dpr, panel, big in shapes:
        ctx, pg, errs = page(b, vw, vh, dpr, panel, big)
        for k, d in enumerate(DUMPS['water']):
            feed(pg, d, 200); card(pg, '%s: water %d' % (sn, k), 1, d)
        d = poke(base, {0xCA7D: 5, 0xCA7E: 0, 0xCA73: 97, 0xCC96: 3}); feed(pg, d); card(pg, '%s: muffin, all the warnings' % sn, 1, d)
        d = poke(base, {0xCABC: 1, 0xCA7D: 5, 0xCA7E: 0, 0xCC96: 6}); feed(pg, d); card(pg, '%s: boot she has, too few gems' % sn, 1, d)
        check('%s: no page errors' % sn, not errs, errs[:2])
        ctx.close()

    print('-- the moments around the list, as the page polls them')
    for nm, ds in SEQD.items():
        ctx, pg, errs = page(b, 640, 480, first=ds[0]); views = []
        for i, d in enumerate(ds):
            feed(pg, d, 130); s = S(pg); views.append(s['view'])
            want = E[nm][i]
            if (want is not None) != (s['on'] and s['view'] == 'shop') or (want and (s['town'], s['cur']) != want):
                check('%s: dump %d as the rule (%s)' % (nm, i, want), False, (s['on'], s['view'], s['town'], s['cur'])); break
        else: check('%s: all %d dumps as the rule (%s)' % (nm, len(ds), onoff(E[nm])), True)
        on = [i for i, x in enumerate(E[nm]) if x is not None]
        if nm == 'greet':        # the talk before the list: quiet once its two polls are in (0.65), then the shop
            vs = [views[i] for i in range(on[0]) if ds[i][0xC39D] == 5]
            check('greet: the quiet screen in the greeting (after its first two polls), then the shop (%s)' % vs, len(vs) > 4 and all(v == 'quiet' for v in vs[2:]) and views[on[0]] == 'shop', views)
        if nm == 'exit':         # Come again!: quiet at once (it was on all through the list), the page when she walks
            vs = [views[i] for i in range(on[-1] + 1, len(ds)) if ds[i][0xC39D] == 5]
            check('exit: the quiet screen from Come again! while the talk lasts (%s)' % vs, len(vs) >= 2 and all(v == 'quiet' for v in vs), views[on[-1]:])
            check('exit: the page once she walks again', views[-1] == 'page', views[-6:])
        check('%s: no page errors' % nm, not errs, errs[:2])
        ctx.close()

    print('-- paused, over the game, no ROM, Shantae Link')
    ctx, pg, errs = page(b, 640, 480); feed(pg, DUMPS['water'][3], 400)
    pg.evaluate("(function(){var c=document.getElementById('c');window.__img0=c.getContext('2d').getImageData(0,0,c.width,c.height).data;})()")
    pg.evaluate('window.__paused = true'); pg.wait_for_timeout(400); s = S(pg)
    near = pg.evaluate("""(function(){var c=document.getElementById('c'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,a=window.__img0,n=0,ok=0;
        for(var i=0;i<d.length;i+=4){n++;if(Math.abs(d[i]-a[i]*0.4)<=1.5&&Math.abs(d[i+1]-a[i+1]*0.4)<=1.5&&Math.abs(d[i+2]-a[i+2]*0.4)<=1.5)ok++;}return ok/n;})()""")
    check('paused: the shop view kept at 40%% (%.2f%% of its pixels), nothing to tap' % (100 * near), s['view'] == 'shop' and near >= 0.995 and s['taps'] == [], (s['view'], near, s['taps']))
    n0 = len(calls(pg)); click(pg, 620, 470); click(pg, 160, 120)
    check('paused: taps do nothing', calls(pg)[n0:] == [], calls(pg)[n0:])
    pg.evaluate('window.__paused = false'); pg.wait_for_timeout(300)
    ff = S(pg)['box']['ff']; click(pg, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2); on = pg.evaluate('!!window.__ff')
    click(pg, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2); off_ = not pg.evaluate('!!window.__ff')
    n0 = len(calls(pg))
    for fx, fy in ((0.5, 0.5), (0.1, 0.1), (0.1, 0.95), (0.5, 0.85), (0.9, 0.1)): click(pg, 320 * fx, 240 * fy)
    check('FF on and off from the shop view; other taps do nothing', on and off_ and calls(pg)[n0:] == [] and S(pg)['view'] == 'shop', (on, off_, calls(pg)[n0:]))
    check('paused and FF: no page errors', not errs, errs[:2])
    ctx.close()
    for sn, vw, vh, big in (('640x480', 640, 480, 100), ('Duo lower LARGER', 1240, 1080, 200)):
        ctx, pg, errs = page(b, vw, vh, big=big); pg.evaluate('window.__overlay = true'); feed(pg, DUMPS['water'][9], 400); s = S(pg)
        bk = [t for t in s['taps'] if t != s['box']['ff']]
        okb = len(bk) == 1 and bk[0][3] == 12 and bk[0][1] >= s['box']['ff'][1] and not overlap(bk[0], s['box']['ff']) and bk[0][0] >= 0
        n0 = len(calls(pg)); click(pg, bk[0][0] + bk[0][2] / 2, bk[0][1] + 6) if bk else None
        check('over the game (%s): BACK TO GAME in the tab bar\'s row, clear of FF, closes it' % sn, okb and calls(pg)[n0:] == ['close()'], (bk, s['box']['ff'], calls(pg)[n0:]))
        check('over the game (%s): no page errors' % sn, not errs, errs[:2])
        ctx.close()
    ctx, pg, errs = page(b, 640, 480, extra=NOROM); feed(pg, DUMPS['water'][0], 500); s = S(pg)
    check('no ROM: no shop view (the quiet screen: talk)', not s['on'] and s['view'] == 'quiet' and not errs, (s['on'], s['view'], errs[:2]))
    ctx.close()

    # Shantae Link 0.21 (the user, Dec 17: "Bring LINK up to date"): the shop view in RetroArch mode too (linkapp/ra.js over a
    # fake RetroArch, tests/ramock.py), the same checks as Dual's and pixel for pixel the same view, and $CC00 read with the
    # hot blocks so the cursor keeps up
    import ramock as RM
    RA_EXTRA = """
window.__calls = [];
['ff', 'input', 'equip', 'close', 'menu', 'saveSlot', 'loadSlot'].forEach(function (k) { var f = Native[k]; if (!f) return;
  Native[k] = function () { if (!(k === 'ff' && arguments[0] === -1)) window.__calls.push(k + '(' + Array.prototype.join.call(arguments, ',') + ')');
    var r = f.apply(this, arguments); if (k === 'ff') window.__ff = r; return r; }; });
try { localStorage.setItem('sd.tab', JSON.stringify('status')); localStorage.removeItem('sd.hall'); } catch (e) {}
"""
    def rpage(b, vw, vh, first, big=100):
        ctx = b.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(RM.mock(first, big=big, extra=RA_EXTRA))
        pg.goto(PAGE); pg.wait_for_timeout(1500)
        return ctx, pg, errs
    def pixels(pg): return pg.evaluate("document.getElementById('c').toDataURL()")
    print('-- Shantae Link (RetroArch mode): every entry of every shop, against Dual\'s page')
    for sn, vw, vh, big, towns in (('640x480', 640, 480, 100, [t[0] for t in TOWNS]), ('Duo lower 1240x1080', 1240, 1080, 100, ['water']),
                                   ('portrait 480x640', 480, 640, 100, ['water']), ('Duo lower LARGER', 1240, 1080, 200, ['water'])):
        ctx, pg, errs = page(b, vw, vh, big=big); rc, rp, rerrs = rpage(b, vw, vh, DUMPS['water'][0], big)
        diff = []
        for ti, (name, warp, door, town) in enumerate(TOWNS):
            if name not in towns: continue
            for k, d in enumerate(DUMPS[name]):
                feed(pg, d, 0); RM.feed(rp, d); pg.wait_for_timeout(300)
                card(rp, 'RA %s: %s %d' % (sn, name, k), ti, d)
                sd_, sr_ = S(pg), S(rp)
                if sd_['box'] != sr_['box'] or sd_['taps'] != sr_['taps'] or pixels(pg) != pixels(rp): diff.append('%s %d' % (name, k))
        check('RA %s: the same view as Dual\'s, box, taps and pixels (%s)' % (sn, ', '.join(towns)), not diff, diff[:6])
        check('RA %s: no page errors' % sn, not errs and not rerrs, (errs[:2], rerrs[:2]))
        if sn == '640x480':
            check('RA: $CC00 (the cursor) among the hot blocks', 'cc00' in (rp.evaluate('window.__hot') or '').split(','), rp.evaluate('window.__hot'))
        rc.close(); ctx.close()
    print('-- Shantae Link (RetroArch mode): the moments around the list')
    for nm, ds in SEQD.items():
        rc, rp, rerrs = rpage(b, 640, 480, ds[0])
        for i, d in enumerate(ds):
            RM.feed(rp, d, 130); s = S(rp); want = E[nm][i]
            if (want is not None) != (s['on'] and s['view'] == 'shop') or (want and (s['town'], s['cur']) != want):
                check('RA %s: dump %d as the rule (%s)' % (nm, i, want), False, (s['on'], s['view'], s['town'], s['cur'])); break
        else: check('RA %s: all %d dumps as the rule (%s)' % (nm, len(ds), onoff(E[nm])), True)
        check('RA %s: no page errors' % nm, not rerrs, rerrs[:2])
        rc.close()
    rc, rp, rerrs = rpage(b, 640, 480, DUMPS['water'][3]); rp.wait_for_timeout(300)
    rp.evaluate("(function(){var c=document.getElementById('c');window.__img0=c.getContext('2d').getImageData(0,0,c.width,c.height).data;})()")
    RM.set_state(rp, 'paused'); rp.wait_for_timeout(500); s = S(rp)
    near = rp.evaluate("""(function(){var c=document.getElementById('c'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,a=window.__img0,n=0,ok=0;
        for(var i=0;i<d.length;i+=4){n++;if(Math.abs(d[i]-a[i]*0.4)<=1.5&&Math.abs(d[i+1]-a[i+1]*0.4)<=1.5&&Math.abs(d[i+2]-a[i+2]*0.4)<=1.5)ok++;}return ok/n;})()""")
    check('RA paused (GET_STATUS PAUSED): the shop view kept at 40%% (%.2f%% of its pixels), nothing to tap' % (100 * near), s['view'] == 'shop' and near >= 0.995 and s['taps'] == [], (s['view'], near, s['taps']))
    RM.set_state(rp, ''); rp.wait_for_timeout(400)
    ff = S(rp)['box']['ff']; n0 = len(rp.evaluate('__sent')); click(rp, ff[0] + ff[2] / 2, ff[1] + ff[3] / 2)
    check('RA: FF from the shop view toggles RetroArch\'s fast-forward', rp.evaluate('__sent')[n0:] == ['FAST_FORWARD'] and S(rp)['view'] == 'shop', rp.evaluate('__sent')[n0:])
    check('RA paused and FF: no page errors', not rerrs, rerrs[:2])
    rc.close()

    if OUT:
        for sn, vw, vh, dpr, panel, big, k, pk in (('640x480 flash bolts', 640, 480, 1, False, 100, 5, {}),
                                                   ('640x480 boot she has, too few gems', 640, 480, 1, False, 100, 6, {0xCABC: 1, 0xCA7D: 250, 0xCA7E: 0}),
                                                   ('Duo lower LINK BUTTONS LARGER, muffins partly fit', 1240, 1080, 1, False, 200, 3, {0xCA73: 97}),
                                                   ('portrait 480x640 exit', 480, 640, 1, False, 100, 10, {})):
            c2, p2, e2 = page(b, vw, vh, dpr, panel, big, extra=STANDIN)
            feed(p2, poke(DUMPS['water'][k], pk), 500); s = S(p2)
            check('preview %s: the shop view, stand-in words, no icon from the ROM' % sn, s['on'] and s['box'] and s['box']['lines'][0].startswith('Stand-in') and not e2, (s['on'], e2[:2]))
            p2.screenshot(path='%s/preview shop %s.png' % (OUT, sn)); c2.close()
        print('previews (nothing from the game) in', OUT)
    if REN:
        for ti, (name, warp, door, town) in enumerate(TOWNS):
            c2, p2, e2 = page(b, 640, 480)
            for k, d in enumerate(DUMPS[name]): feed(p2, d, 300); p2.screenshot(path='%s/shop %s %02d 640x480.png' % (REN, name, k))
            c2.close()
        for sn, vw, vh, dpr, panel, big in (('Duo lower 1240x1080', 1240, 1080, 1, False, 100), ('portrait 480x640', 480, 640, 1, False, 100),
                                            ('16x9 854x480', 854, 480, 1, False, 100), ('panel 1920x1080', 693, 1080, 1, True, 100), ('Duo lower LARGER', 1240, 1080, 1, False, 200)):
            c2, p2, e2 = page(b, vw, vh, dpr, panel, big)
            for k in (3, 6, 10):
                feed(p2, poke(DUMPS['water'][k], {0xCABC: 1} if k == 6 else {}), 300); p2.screenshot(path='%s/shop water %02d %s.png' % (REN, k, sn))
            c2.close()
        print('renders (game art) in', REN)
    b.close()

print('\n%d checks, %d failed' % (checks[0], len(fails)))
print('RESULT', 'PASS' if not fails else 'FAIL')
sys.exit(1 if fails else 0)
