"""buttonstest.py DESCRIBE.json - SETTINGS > CONTROLS > CONTROLLER BUTTONS (Dual 0.65) in headless Chromium, fed the list Keymap.describe
gives for the defaults (KeymapTest writes it). River King Dual 0.23's test for Shantae's menu:
 - the rows are the functions in Keymap's order, a COMBOS heading, the COMBO KEY and the combos; a row's value is its keys joined ' / ',
   or NONE;
 - choosing a row asks Host.rebind with its Keymap row (the heading never counts), shows PRESS A BUTTON and the right toast; BACK while
   waiting cancels and stays on the page; onRebind(-1) and (-2) say why nothing changed; onRebind(n) reads the list again;
   RESET TO DEFAULT asks Host.resetBinds;
 - at four screens: the list's frame on the screen, no value cut short on any row (scrolled through), every toast and note fits;
 - CONTROLS: TOUCH PAD's note follows a controller coming and going while AUTO, and leaves when it's ON; GAMEPLAY: the REWIND row and
   its line naming the keys that hold it (Shantae's menu has notes, not River King's help lines), gone in the recomp alpha.
Uses /home/claude/work/shantae.gbc for the game's font (as menutest.py). Prints RESULT PASS or RESULT FAIL."""
import base64, json, math, os, sys
sys.path.insert(0, '/home/claude/work')
from lzss import lzss
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.environ.get('SD_WORK', '/home/claude/work')
binds = json.load(open(sys.argv[1]))
rom = open(os.path.join(WORK, 'shantae.gbc'), 'rb').read()
tiles, _ = lzss(rom, 0x3964A3, 0x1800)
font = base64.b64encode(tiles[0x1000:0x1800]).decode()
fails = []
def ck(ok, what):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok: fails.append(what)
info = {'version': '0.65', 'mode': 'pause', 'rom': {'present': True, 'ok': True, 'crc': 'e994b59b'}, 'auto': True, 'assets': False,
        'controller': True, 'rewindOk': True, 'settings': {'touch': 'auto', 'padOpacity': 70, 'overclock': True, 'gbaMode': True},
        'slots': [], 'screens': {}, 'linkShown': True}
init = """window.__calls = []; window.__binds = %s; window.__info = %s;
window.Host = { info: function(){ return JSON.stringify(__info); }, binds: function(){ return JSON.stringify(__binds); },
  font: function(){ return '%s'; }, titleMusic: function(){ return false; },
  set: function(k, v){ __calls.push(['set', k, v]); __info.settings[k] = v === 'true' ? true : v === 'false' ? false : v; },
  rebind: function(i){ __calls.push(['rebind', i]); }, cancelRebind: function(){ __calls.push(['cancel']); }, resetBinds: function(){ __calls.push(['reset']); },
  thumb: function(){ return ''; }, resume: function(){ __calls.push(['resume']); }, showLink: function(){} };""" % (json.dumps(binds), json.dumps(info), font)

# the list as the page should show it: a heading before the COMBO KEY
want, wantv = [], []
for x in binds:
    if x.get('head'): want.append(None); wantv.append('#' + x['head'])
    want.append(x['name']); wantv.append(' / '.join(x['keys']) if x['keys'] else 'NONE')
want += ['RESET TO DEFAULT', 'BACK']; wantv += ['', '']

def toast_fits(t, W): return math.ceil((len(t) * 8 + 20) / 8) * 8 <= W

with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files'])
    errs = []
    def open_page(w, h, extra=''):
        pg = b.new_page(viewport={'width': w, 'height': h})
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script("try { localStorage.setItem('sd.menuTour', '1'); localStorage.setItem('sd.tour', '1'); } catch (e) {}")   # both app tours seen
        pg.add_init_script(init + extra)
        pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(300)
        pg.evaluate("window.show('pause')")
        return pg
    def go_to(pg, i):
        n = 0
        while pg.evaluate('__menu.sel()') != i and n < 80: pg.evaluate("pad('down')"); n += 1
    def walk(pg, label):
        rows = pg.evaluate('__menu.rows()')
        if label not in rows: ck(False, 'no row %s on %s: %s' % (label, pg.evaluate('__menu.page()'), rows)); return
        go_to(pg, rows.index(label)); pg.evaluate("pad('ok')"); pg.wait_for_timeout(30)
    def note_after(pg, label):
        rows, vals = pg.evaluate('__menu.rows()'), pg.evaluate('__menu.values()')
        i = rows.index(label) if label in rows else -1
        return vals[i + 1] if 0 <= i < len(vals) - 1 and rows[i + 1] is None else ''

    pg = open_page(720, 480)
    walk(pg, 'SETTINGS'); walk(pg, 'CONTROLS')
    rows, vals = pg.evaluate('__menu.rows()'), pg.evaluate('__menu.values()')
    ck(rows == ['TOUCH PAD', None, 'PAD OPACITY', 'CONTROLLER BUTTONS', 'BACK'] and vals[1] == '#CONTROLLER ON: PAD HIDDEN',
       'CONTROLS with a controller: %s %s' % (rows, vals))
    pg.evaluate("__info.controller = false; refresh()")
    ck(pg.evaluate('__menu.values()')[1] == '#NO CONTROLLER: PAD SHOWN', 'the note follows the controller leaving: %s' % pg.evaluate('__menu.values()')[1])
    pg.evaluate("__info.settings.touch = 'on'; refresh()")
    ck(pg.evaluate('__menu.rows()') == ['TOUCH PAD', 'PAD OPACITY', 'CONTROLLER BUTTONS', 'BACK'], 'TOUCH PAD ON: no note')
    pg.evaluate("__info.settings.touch = 'auto'; __info.controller = true; refresh()")
    walk(pg, 'CONTROLLER BUTTONS')
    ck(pg.evaluate('__menu.page()') == 'buttons', 'on the buttons page')
    rows, vals = pg.evaluate('__menu.rows()'), pg.evaluate('__menu.values()')
    ck(rows == want, 'rows in Keymap order with the COMBOS heading: %s' % rows)
    ck(vals == wantv, 'values: %s' % vals)
    ci = rows.index('COMBO KEY')
    ck(vals[rows.index('B')] == 'B / KEY Z' and vals[rows.index('REWIND')] == 'NONE' and vals[rows.index('LINK PANEL')] == 'L1' and vals[ci] == 'L3'
       and vals[rows.index('REWIND', ci)] == 'L3 & X' and vals[rows.index('FAST FORWARD', ci)] == 'L3 & R1' and vals[ci - 1] == '#COMBOS',
       'B / KEY Z, LINK PANEL L1, REWIND NONE, COMBOS, COMBO KEY L3, the combos L3 & X and L3 & R1')
    ck(pg.evaluate('__menu.sel()') == 0, 'the page opens on UP')
    # choosing rows: the Keymap row, never counting the heading
    for name, start, row in (('B', 0, 4), ('LINK PANEL', 0, 14), ('REWIND', 0, 15), ('COMBO KEY', 0, 16), ('SAVE SLOT 1', 0, 17), ('REWIND', ci, 19), ('FAST FORWARD', ci, 20)):
        pg.evaluate('window.__calls = []')
        i = rows.index(name, start); go_to(pg, i)
        pg.evaluate("pad('ok')"); pg.wait_for_timeout(30)
        c = pg.evaluate('__calls'); v = pg.evaluate('__menu.values()')[i]; t = pg.evaluate('__menu.toast()')
        ck(c == [['rebind', row]] and v == 'PRESS A BUTTON', '%s asks rebind(%d): %s, shows %r, toast %r' % (name, row, c, v, t))
        if row > 16: ck(t == 'PRESS A BUTTON TO GO WITH L3', '%s: the toast says which key goes with L3' % name)
        elif row == 16: ck(t == 'PRESS THE NEW COMBO KEY', 'COMBO KEY: its toast')
        else: ck(t == '', '%s: no toast' % name)
        pg.evaluate("pad('down'); pad('ok')")
        ck(pg.evaluate('__menu.sel()') == i and pg.evaluate('__calls') == [['rebind', row]], '%s: the pad does nothing else while waiting' % name)
        pg.evaluate("pad('back')"); pg.wait_for_timeout(30)
        c = pg.evaluate('__calls'); v = pg.evaluate('__menu.values()')[i]
        ck(c[-1:] == [['cancel']] and v == wantv[i] and pg.evaluate('__menu.page()') == 'buttons' and pg.evaluate('__menu.toast()') == 'NOT CHANGED',
           '%s: BACK cancels, says NOT CHANGED and stays on the page (%s)' % (name, v))
    # the app's answers
    pg.evaluate('onRebind(-1)'); ck(pg.evaluate('__menu.toast()') == 'NOT CHANGED', 'onRebind(-1): NOT CHANGED')
    pg.evaluate('onRebind(-2)'); ck(pg.evaluate('__menu.toast()') == 'NO: THAT IS THE COMBO KEY', 'onRebind(-2): the combo key')
    pg.evaluate("__binds[4].keys = ['R3']; onRebind(4)")
    ck(pg.evaluate('__menu.values()')[rows.index('B')] == 'R3', 'onRebind(4) reads the list again')
    # a COMBO KEY with a long name: the toast still fits
    pg.evaluate("__binds[16].keys = ['RIGHT SHIFT']; onRebind(16)")
    go_to(pg, rows.index('SAVE SLOT 1')); pg.evaluate("pad('ok')")
    t = pg.evaluate('__menu.toast()'); W = pg.evaluate('__menu.W()')
    ck(t and toast_fits(t, W), 'COMBO KEY RIGHT SHIFT: the toast %r fits %d' % (t, W))
    pg.evaluate("pad('back')")
    pg.evaluate("__binds = %s; onRebind(4)" % json.dumps(binds))
    pg.evaluate('window.__calls = []'); walk(pg, 'RESET TO DEFAULT')
    ck(pg.evaluate('__calls') == [['reset']] and pg.evaluate('__menu.toast()') == 'DEFAULTS RESTORED', 'RESET TO DEFAULT asks resetBinds')
    pg.evaluate("pad('back')")
    ck(pg.evaluate('__menu.page()') == 'controls', 'BACK to CONTROLS')
    pg.evaluate("pad('back')"); walk(pg, 'GAMEPLAY')
    rows = pg.evaluate('__menu.rows()')
    ck('REWIND' in rows and pg.evaluate('__menu.values()')[rows.index('REWIND')] == 'ON', 'GAMEPLAY: REWIND ON by default')
    ck(note_after(pg, 'REWIND') == '#HOLD L3 & X TO REWIND', 'REWIND: its line names the combo: %r' % note_after(pg, 'REWIND'))
    # the line follows the keys as bound: its own key too, a long name, none at all
    rw = [i for i, x in enumerate(binds) if x['name'] == 'REWIND']
    pg.evaluate("__binds[%d].keys = ['Y']; refresh()" % rw[0])
    ck(note_after(pg, 'REWIND') == '#HOLD Y OR L3 & X TO REWIND', 'REWIND with its own key Y: %r' % note_after(pg, 'REWIND'))
    pg.evaluate("__binds[%d].keys = ['RIGHT SHIFT']; refresh()" % rw[0])
    n = note_after(pg, 'REWIND')
    ck(n == '#HOLD L3 & X TO REWIND', 'REWIND with RIGHT SHIFT too: the combo alone fits: %r' % n)
    pg.evaluate("__binds[%d].keys = []; __binds[%d].keys = []; refresh()" % (rw[0], rw[1]))
    ck(note_after(pg, 'REWIND') == '#NO KEY: SEE CONTROLS', 'REWIND with no key: %r' % note_after(pg, 'REWIND'))
    pg.evaluate("__binds = %s; refresh()" % json.dumps(binds))
    pg.evaluate('window.__calls = []'); go_to(pg, rows.index('REWIND')); pg.evaluate("pad('ok')")
    rows2 = pg.evaluate('__menu.rows()')
    ck(pg.evaluate('__calls') == [['set', 'rewind', 'false']] and pg.evaluate('__menu.values()')[rows2.index('REWIND')] == 'OFF'
       and note_after(pg, 'REWIND') == '', 'REWIND turns off, its line goes: %s' % pg.evaluate('__calls'))
    pg.evaluate("__info.rewindOk = false; refresh()")
    ck('REWIND' not in pg.evaluate('__menu.rows()'), 'no REWIND row where the app has none (the recomp alpha)')
    pg.close()

    # four screens: the Retroid Pocket's 1920 x 1080, a tall phone, 4:3, and the smallest the menu makes (256 wide)
    for w, h in ((1920, 1080), (1080, 1920), (640, 480), (256, 240)):
        pg = open_page(w, h); W = pg.evaluate('__menu.W()')
        walk(pg, 'SETTINGS'); walk(pg, 'CONTROLS')
        box = pg.evaluate('__menu.box()')
        notes = [v[1:] for v in pg.evaluate('__menu.values()') if v.startswith('#')]
        ck(all(len(t) * 8 <= box['w'] - 16 for t in notes), '%dx%d: the CONTROLS notes fit the frame %d: %s' % (w, h, box['w'], notes))
        walk(pg, 'CONTROLLER BUTTONS')
        box = pg.evaluate('__menu.box()')
        ck(box['x'] >= 0 and box['x'] + box['w'] <= W, '%dx%d (canvas %d): the list frame %d..%d on the screen' % (w, h, W, box['x'], box['x'] + box['w']))
        long_ = [(r, v) for r, v in zip(want, wantv) if r and len(r) * 8 + len(v) * 8 + 26 > box['listW']]
        ck(not long_, '%dx%d: every row fits %d: %s' % (w, h, box['listW'], long_))
        cut = set()
        rows = pg.evaluate('__menu.rows()')
        for i, r in enumerate(rows):
            if r: go_to(pg, i); cut |= set(pg.evaluate('__menu.cut()'))
        ck(not cut, '%dx%d: nothing cut short, scrolled through: %s' % (w, h, sorted(cut)))
        for t in ('PRESS A BUTTON TO GO WITH L3', 'PRESS THE NEW COMBO KEY', 'NOT CHANGED', 'NO: THAT IS THE COMBO KEY', 'DEFAULTS RESTORED'):
            if not toast_fits(t, W): ck(False, '%dx%d: the toast %r is wider than %d' % (w, h, t, W))
        pg.evaluate("pad('back'); pad('back')"); walk(pg, 'GAMEPLAY')
        box = pg.evaluate('__menu.box()')
        for longest in ("['Y']", "['RIGHT SHIFT']"):
            rw0 = [i for i, x in enumerate(binds) if x['name'] == 'REWIND'][0]
            pg.evaluate("__binds[%d].keys = %s; refresh()" % (rw0, longest))
            notes = [v[1:] for v in pg.evaluate('__menu.values()') if v.startswith('#')]
            ck(all(len(t) * 8 <= box['w'] - 16 for t in notes), '%dx%d: the GAMEPLAY notes fit the frame %d: %s' % (w, h, box['w'], notes))
        pg.close()
    ck(not errs, 'page errors %s' % errs)
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL %d: ' % len(fails) + '; '.join(fails))
sys.exit(1 if fails else 0)
