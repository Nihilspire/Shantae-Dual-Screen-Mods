"""monstertest.py [OUT.png] - the bestiary on the Link page (headless Chromium, mock Native from a driver dump).
Every entry's picture decodes from the ROM, every type in the list is a real type the game has, and an entry saved before the
list grew (46 in 0.30-0.45) keeps its index. OUT: the MONSTERS list with everything met (game art: not for chat)."""
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showreel as SR
from playwright.sync_api import sync_playwright
DUMP = '/home/claude/work/ws/df.bin' if os.path.exists('/home/claude/work/ws/df.bin') else '/home/claude/work/dancetest/a14.bin'
d = open(DUMP, 'rb').read(); pal = d[0xC400:0xC440].hex()
OUT = sys.argv[1] if len(sys.argv) > 1 else ''
fails = []
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 640, 'height': 480}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(SR.mock(d))
    pg.goto('file://' + SR.ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1200)
    n = pg.evaluate('ShantaeMonsters.LIST.length')
    store = {str(i): {'seen': 1, 'pal': pal, 'night': False} for i in range(n)}
    res = pg.evaluate('''(store) => { localStorage.setItem('sd.mon2', JSON.stringify(store)); location.reload(); return true; }''', store)
    pg.wait_for_timeout(1200)
    out = pg.evaluate('''() => { var M = ShantaeMonsters, r = [];
        for (var i = 0; i < M.LIST.length; i++) { var c = M.image(i, Native); r.push([i, M.LIST[i][1], c ? c.width : 0, c ? c.height : 0]); }
        return r; }''')
    bad = [o for o in out if not o[2]]
    print('entries', n, 'pictures that decode', n - len(bad), 'failed', bad)
    print('last six:', out[-6:])
    if bad or n != 50: fails.append('pictures %s n %d' % (bad, n))
    # the types exist in the game's type table (0A:4000, $40 lo hi bank each)
    rom = open(SR.ROMF, 'rb').read(); ntypes = 0
    while rom[0x0A * 0x4000 + 4 * ntypes] == 0x40: ntypes += 1
    types = pg.evaluate('ShantaeMonsters.LIST.map(function (e) { return e[0]; })')
    odd = [t for ts in types for t in ts if not 0 <= t < ntypes]
    print('types in the table: %d; list types outside it: %s' % (ntypes, odd or 'none'))
    if odd: fails.append('types %s' % odd)
    # an old list (46 entries) still reads: index 45 is RISKY BOOTS, 46-49 are new
    names = pg.evaluate('ShantaeMonsters.LIST.map(function (e) { return e[1]; })')
    if names[45] != 'RISKY BOOTS' or names[46:] != ['EYE BUBBLE', 'MERMAN', 'WATER SPIRIT', 'SEA URCHIN']: fails.append('order %s' % names[44:])
    # detection: a live object whose script is at the start of each new type lights its entry (node 1, on screen)
    tstart = {}
    for t in (26, 27, 28, 29):
        o = 0x0A * 0x4000 + 4 * t; tstart[t] = (rom[o + 3], rom[o + 1] | rom[o + 2] << 8)
    lit = pg.evaluate('''([starts, pal]) => { var M = ShantaeMonsters, got = {};
        localStorage.removeItem('sd.mon2'); M.reset();
        Object.keys(starts).forEach(function (t) {
          var bank = starts[t][0], pc = starts[t][1] + 1, h = function (v) { return ('0' + v.toString(16)).slice(-2); };
          var hex = '00000000' + pal;                                   // camera 0,0 and the OBJ palettes
          for (var i = 0; i < 32 && 0xD000 + i * 0x7E + 0x7E <= 0xE000; i++) {
            if (i === 1) hex += '00' + '00' + h(pc & 255) + h(pc >> 8) + h(bank) + h(60) + '00' + '00' + h(60) + '00';
            else hex += 'ff00000000' + '0000000000';
          }
          var N2 = { mem: function () { return hex; }, rom: Native.rom };
          for (var k = 0; k < 3; k++) M.update(N2, { state: 2, night: false });
        });
        for (var i = 0; i < M.LIST.length; i++) if (M.seen(i)) got[i] = M.LIST[i][1];
        return got; }''', [{str(k): v for k, v in tstart.items()}, pal])
    print('lit by a live object of each new type:', lit)
    if sorted(lit.values()) != sorted(['EYE BUBBLE', 'MERMAN', 'WATER SPIRIT', 'SEA URCHIN']): fails.append('detect %s' % lit)
    if OUT:
        pg.evaluate("localStorage.setItem('sd.mon2', JSON.stringify(%s))" % json.dumps(json.dumps(store)))
        pg.evaluate("localStorage.setItem('sd.tab', JSON.stringify('list'))"); pg.reload(); pg.wait_for_timeout(1200); pg.screenshot(path=OUT)
    print('page errors:', errs or 'none')
    if errs: fails.append('errors')
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL ' + '; '.join(fails))
