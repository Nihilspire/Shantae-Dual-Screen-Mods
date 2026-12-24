"""launchertest.py - the launcher's and pause menu's rows and foot (Dual 0.65, Dual Playbook 05 "Launcher and pause", Portrait of Ruin
Dual 0.35's standard), SETTINGS > SYSTEM's rows and licence lines, and IMPORT SAVE's question, in headless Chromium on a mock Host:
 - launcher with no ROM: START GAME and SAVE STATES dim, the cursor on PICK ROM, the pad never stops on a dim row, a tap on one does
   nothing; with a ROM: CONTINUE (with a place), START GAME (asks LOSE CONTINUE'S PLACE? only when there's a place), SAVE STATES (dim
   with no slot saved), ACHIEVEMENTS (with a set), CHANGE ROM, SETTINGS, EXIT;
 - pause: RESUME, LINK SCREEN (LINK PANEL in SINGLE SCREEN; none while Link shows), SAVE STATES, ACHIEVEMENTS (with a set), SIGNED
   CARDS (0.67, with an ending card signed), SETTINGS, RESET, QUIT TO TITLE;
 - SETTINGS' rows; the launcher's has SIGNED CARDS before SYSTEM once there's one (its first page keeps the standard rows);
 - the foot: version, GAMBATTE (GPL V2), how the screens are used, on one line or two, inside the screen, under the list, at five sizes;
 - SYSTEM: CHANGE ROM / PICK ROM, IMPORT SAVE (launcher only: QUIT TO TITLE FIRST in play), EXPORT SAVE, the licence lines;
 - importAsk(): REPLACE SAVE AND STATES? with NO first; NO, B and a tap on NO cancel (Host.importCancel); YES confirms.
Uses /home/claude/work/shantae.gbc for the game's font. Prints RESULT PASS or RESULT FAIL."""
import base64, json, os, sys
sys.path.insert(0, '/home/claude/work')
from lzss import lzss
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rom = open('/home/claude/work/shantae.gbc', 'rb').read()
tiles, _ = lzss(rom, 0x3964A3, 0x1800)
font = base64.b64encode(tiles[0x1000:0x1800]).decode()
fails = []
def ck(ok, what):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok: fails.append(what)

def base_info(mode, **kw):
    i = {'version': '0.65', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': 'e994b59b'}, 'auto': True, 'assets': True,
         'controller': False, 'rewindOk': True, 'settings': {'touch': 'auto', 'padOpacity': 70, 'layout': 'second'},
         'slots': [{'n': 1, 'time': 1765000000000}, {'n': 2, 'time': 0}, {'n': 3, 'time': 0}, {'n': 4, 'time': 0}],
         'screens': {'how': 'hinge', 'source': 'display', 'model': 'Retroid Pocket Duo', 'size': '1920X1080'}, 'linkShown': True}
    i.update(kw)
    return i
HOST = """window.__calls = []; window.__info = %s;
window.Host = { info: function(){ return JSON.stringify(__info); }, binds: function(){ return '[]'; }, font: function(){ return '%s'; },
  titleMusic: function(){ return false; }, set: function(k, v){ __info.settings[k] = v === 'true' ? true : v === 'false' ? false : v; },
  thumb: function(){ return ''; }, start: function(c){ __calls.push(['start', c]); }, pickRom: function(){ __calls.push(['pickRom']); },
  exit: function(){ __calls.push(['exit']); }, resume: function(){ __calls.push(['resume']); }, showLink: function(o){ __calls.push(['showLink', o]); },
  quit: function(){ __calls.push(['quit']); }, reset: function(){ __calls.push(['reset']); },
  importSave: function(){ __calls.push(['importSave']); }, exportSave: function(){ __calls.push(['exportSave']); },
  importConfirm: function(){ __calls.push(['importConfirm']); }, importCancel: function(){ __calls.push(['importCancel']); },
  raList: function(){ return JSON.stringify({ list: [] }); }, cards: function(){ return '[]'; } };"""

with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files'])
    errs = []
    def open_page(info, w=640, h=480):
        pg = b.new_page(viewport={'width': w, 'height': h})
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script("try { localStorage.setItem('sd.menuTour', '1'); localStorage.setItem('sd.tour', '1'); } catch (e) {}")
        pg.add_init_script(HOST % (json.dumps(info), font))
        pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(250)
        pg.evaluate("window.show(__info.mode)")
        return pg
    def rows(pg): return pg.evaluate('__menu.rows()')
    def label(pg): r = rows(pg); return r[pg.evaluate('__menu.sel()')]
    def walk(pg, name):
        r = rows(pg)
        if name not in r: ck(False, 'no row %s on %s: %s' % (name, pg.evaluate('__menu.page()'), r)); return
        for _ in range(len(r) + 1):
            if label(pg) == name: break
            pg.evaluate("pad('down')")
        pg.evaluate("pad('ok')"); pg.wait_for_timeout(20)

    # --- launcher, no ROM
    pg = open_page(base_info('launcher', rom={'present': False}, auto=False, slots=[], assets=False))
    r, d = rows(pg), pg.evaluate('__menu.dims()')
    ck(r == ['START GAME', 'SAVE STATES', 'PICK ROM', 'SETTINGS', 'EXIT'], 'launcher, no ROM: %s' % r)
    ck(d[:3] == [True, True, False], 'START GAME and SAVE STATES dim before there is a ROM: %s' % d)
    ck(label(pg) == 'PICK ROM', 'the cursor starts on PICK ROM: %s' % label(pg))
    seen = set()
    for k in ['down'] * 6 + ['up'] * 6:
        pg.evaluate("pad('%s')" % k); seen.add(label(pg))
    ck(not seen & {'START GAME', 'SAVE STATES'}, 'the pad passes the dim rows: %s' % sorted(seen))
    # a tap on START GAME (dim; where the tour's box says its row is): nothing happens, the cursor stays
    pg.evaluate('window.__calls = []')
    while label(pg) != 'PICK ROM': pg.evaluate("pad('down')")
    W, H = pg.evaluate('__menu.W()'), pg.evaluate('__menu.H()')
    sg = pg.evaluate('_menuTour()')['box']['rows']['START GAME']
    pg.mouse.click((sg[0] + sg[2] / 2) * 640 / W, (sg[1] + sg[3] / 2) * 480 / H); pg.wait_for_timeout(20)
    ck(pg.evaluate('__calls') == [] and label(pg) == 'PICK ROM' and pg.evaluate('__menu.confirm()') == '',
       'a tap on the dim START GAME does nothing: %s, on %s' % (pg.evaluate('__calls'), label(pg)))
    walk(pg, 'PICK ROM'); ck(pg.evaluate('__calls') == [['pickRom']], 'PICK ROM asks Host.pickRom: %s' % pg.evaluate('__calls'))
    foot = pg.evaluate('__menu.foot()')
    ck(foot[0].startswith('v0.65 - GAMBATTE (GPL V2)') and 'DUAL SCREEN (DISPLAY)' in ' '.join(foot), 'the foot: %s' % foot)
    pg.close()

    # --- launcher with a ROM, a place to continue, a saved slot, a set
    for kw, want in (({}, ['CONTINUE', 'START GAME', 'SAVE STATES', 'CHANGE ROM', 'SETTINGS', 'EXIT']),
                     ({'auto': False}, ['START GAME', 'SAVE STATES', 'CHANGE ROM', 'SETTINGS', 'EXIT']),
                     ({'ra': {'on': True, 'game': 'Shantae', 'unlocked': 1, 'total': 50}}, ['CONTINUE', 'START GAME', 'SAVE STATES', 'ACHIEVEMENTS', 'CHANGE ROM', 'SETTINGS', 'EXIT']),
                     ({'cards': 2}, ['CONTINUE', 'START GAME', 'SAVE STATES', 'CHANGE ROM', 'SETTINGS', 'EXIT'])):
        pg = open_page(base_info('launcher', **kw))
        r = rows(pg)
        ck(r == want, 'launcher %s: %s' % (kw or 'with a place', r))
        ck(label(pg) == want[0] and not any(pg.evaluate('__menu.dims()')), 'starts on %s, nothing dim: %s' % (want[0], label(pg)))
        pg.evaluate('window.__calls = []'); walk(pg, 'START GAME')
        q = pg.evaluate('__menu.confirm()')
        if kw.get('auto') is False:
            ck(q == '' and pg.evaluate('__calls') == [['start', False]], 'START GAME with no place starts at once: %s' % pg.evaluate('__calls'))
        else:
            ck(q == "LOSE CONTINUE'S PLACE?" and pg.evaluate('__calls') == [], 'START GAME asks first: %r' % q)
            pg.evaluate("pad('ok')")                                   # NO is picked first
            ck(pg.evaluate('__calls') == [] and pg.evaluate('__menu.confirm()') == '', 'NO keeps CONTINUE')
        pg.close()
    pg = open_page(base_info('launcher', slots=[{'n': n, 'time': 0} for n in (1, 2, 3, 4)]))
    d = dict(zip(rows(pg), pg.evaluate('__menu.dims()')))
    ck(d.get('SAVE STATES') is True and d.get('START GAME') is False, 'SAVE STATES dim with no slot saved: %s' % d)
    pg.close()

    # --- pause
    for kw, want in (({}, ['RESUME', 'SAVE STATES', 'SETTINGS', 'RESET', 'QUIT TO TITLE']),
                     ({'linkShown': False}, ['RESUME', 'LINK SCREEN', 'SAVE STATES', 'SETTINGS', 'RESET', 'QUIT TO TITLE']),
                     ({'linkShown': False, 'settings': {'layout': 'single'}}, ['RESUME', 'LINK PANEL', 'SAVE STATES', 'SETTINGS', 'RESET', 'QUIT TO TITLE']),
                     ({'ra': {'on': True, 'game': 'Shantae', 'unlocked': 1, 'total': 50}}, ['RESUME', 'SAVE STATES', 'ACHIEVEMENTS', 'SETTINGS', 'RESET', 'QUIT TO TITLE']),
                     ({'cards': 0}, ['RESUME', 'SAVE STATES', 'SETTINGS', 'RESET', 'QUIT TO TITLE']),
                     ({'cards': 1}, ['RESUME', 'SAVE STATES', 'SIGNED CARDS', 'SETTINGS', 'RESET', 'QUIT TO TITLE']),
                     ({'cards': 3, 'linkShown': False, 'ra': {'on': True, 'game': 'Shantae', 'unlocked': 1, 'total': 50}},
                      ['RESUME', 'LINK SCREEN', 'SAVE STATES', 'ACHIEVEMENTS', 'SIGNED CARDS', 'SETTINGS', 'RESET', 'QUIT TO TITLE'])):
        pg = open_page(base_info('pause', **kw))
        ck(rows(pg) == want, 'pause %s: %s' % (kw or '(Link showing)', rows(pg)))
        if 'LINK PANEL' in want or 'LINK SCREEN' in want:
            pg.evaluate('window.__calls = []'); walk(pg, want[1])
            ck(pg.evaluate('__calls') == [['showLink', True]], '%s shows Link: %s' % (want[1], pg.evaluate('__calls')))
        pg.close()

    # --- SETTINGS' rows: SIGNED CARDS on the launcher once a card is signed (0.67), and all of them on the screen at 640x480
    STD = ['DISPLAY', 'SCREENS', 'CONTROLS', 'SOUND', 'GAMEPLAY']
    for mode in ('launcher', 'pause'):
        for kw, more in (({}, []), ({'cards': 1}, ['SIGNED CARDS'] if mode == 'launcher' else []),
                         ({'cards': 1, 'ra': {'on': True, 'game': 'Shantae', 'unlocked': 1, 'total': 50}}, ['RETROACHIEVEMENTS'] + (['SIGNED CARDS'] if mode == 'launcher' else []))):
            pg = open_page(base_info(mode, **kw)); walk(pg, 'SETTINGS')
            ck(rows(pg) == STD + more + ['SYSTEM', 'BACK'], 'SETTINGS (%s, %s): %s' % (mode, ', '.join(kw) or 'no cards', rows(pg)))
            if 'SIGNED CARDS' in more:
                walk(pg, 'SIGNED CARDS'); ck(pg.evaluate('__menu.page()') == 'cards', 'SIGNED CARDS opens its page'); pg.evaluate("pad('back')")
                ck(pg.evaluate('__menu.page()') == 'settings' and label(pg) == 'SIGNED CARDS', 'B goes back to its row: %s, %s' % (pg.evaluate('__menu.page()'), label(pg)))
            pg.close()

    # --- the foot at five sizes: inside the screen, under the list, one line where it fits
    for w, h in ((1920, 1080), (1080, 1920), (640, 480), (256, 240), (2400, 1080)):
        pg = open_page(base_info('launcher', ra={'on': True, 'game': 'Shantae', 'unlocked': 1, 'total': 50}), w, h)
        W, H = pg.evaluate('__menu.W()'), pg.evaluate('__menu.H()')
        foot, box = pg.evaluate('__menu.foot()'), pg.evaluate('__menu.box()')
        ck(all(len(l) * 8 <= W - 8 for l in foot), '%dx%d (%dx%d): the foot fits: %s' % (w, h, W, H, foot))
        ck(len(foot) == (1 if len('v0.65 - GAMBATTE (GPL V2) - DUAL SCREEN (DISPLAY)') * 8 <= W - 8 else 2), '%dx%d: one line where it fits: %s' % (w, h, foot))
        tb = pg.evaluate('_menuTour()')['box']
        bottom = max(v[1] + v[3] for v in tb['rows'].values())
        ck(bottom <= H - 10 * len(foot) - 2, '%dx%d: the list (to %d) clear of the foot (from %d)' % (w, h, bottom, H - 10 * len(foot)))
        ck(len(tb['rows']) == 7, '%dx%d: all seven rows shown: %s' % (w, h, list(tb['rows'])))
        pg.close()

    # --- SYSTEM, and the import question
    for mode in ('launcher', 'pause'):
        pg = open_page(base_info(mode))
        if mode == 'pause': walk(pg, 'SETTINGS')
        else: walk(pg, 'SETTINGS')
        walk(pg, 'SYSTEM')
        r, v = rows(pg), pg.evaluate('__menu.values()')
        notes = [x[1:] for x in v if x.startswith('#')]
        want = ['CHANGE ROM', 'SKIP LAUNCHER', 'RECORD TITLE MUSIC', 'IMPORT SAVE', 'EXPORT SAVE'] + (['APP TOUR'] if mode == 'launcher' else [])
        ck([x for x in r if x] == want + ['BACK'], 'SYSTEM (%s): %s' % (mode, r))
        ck(notes == ['SHANTAE DUAL 0.65', 'GAMBATTE (GPL V2)', 'RCHEEVOS (MIT)', 'WIDE VIEW: POLYFORM NC 1.0', 'TEXTS: ASSETS/LICENSES', 'RETROID POCKET 1920X1080'],
           'SYSTEM notes: %s' % notes)
        box = pg.evaluate('__menu.box()')
        ck(all(len(t) * 8 <= box['w'] - 16 for t in notes), 'SYSTEM notes fit the frame %d' % box['w'])
        pg.evaluate('window.__calls = []'); walk(pg, 'IMPORT SAVE')
        if mode == 'pause':
            ck(pg.evaluate('__calls') == [] and pg.evaluate('__menu.toast()') == 'QUIT TO TITLE FIRST', 'IMPORT SAVE in play: QUIT TO TITLE FIRST')
        else:
            ck(pg.evaluate('__calls') == [['importSave']], 'IMPORT SAVE asks Host.importSave: %s' % pg.evaluate('__calls'))
        pg.evaluate('window.__calls = []'); walk(pg, 'EXPORT SAVE')
        ck(pg.evaluate('__calls') == [['exportSave']], 'EXPORT SAVE asks Host.exportSave (%s)' % mode)
        pg.close()
    pg = open_page(base_info('launcher'))
    for keys, want in ((['ok'], [['importCancel']]), (['back'], [['importCancel']]), (['left', 'ok'], [['importConfirm']]), (['right', 'right', 'ok'], [['importCancel']])):
        pg.evaluate('window.__calls = []; importAsk()')
        ck(pg.evaluate('__menu.confirm()') == 'REPLACE SAVE AND STATES?', 'importAsk asks')
        for k in keys: pg.evaluate("pad('%s')" % k)
        ck(pg.evaluate('__calls') == want and pg.evaluate('__menu.confirm()') == '', 'importAsk then %s: %s' % (keys, pg.evaluate('__calls')))
    # a tap on NO (the right half of the box's lower part)
    pg.evaluate('window.__calls = []; importAsk()')
    W, H = pg.evaluate('__menu.W()'), pg.evaluate('__menu.H()')
    vw, vh = 640, 480
    pg.mouse.click((W / 2 + 30) * vw / W, (H / 2 + 8) * vh / H)
    ck(pg.evaluate('__calls') == [['importCancel']], 'a tap on NO cancels: %s' % pg.evaluate('__calls'))
    pg.evaluate('window.__calls = []; importAsk()')
    pg.mouse.click((W / 2 - 30) * vw / W, (H / 2 + 8) * vh / H)
    ck(pg.evaluate('__calls') == [['importConfirm']], 'a tap on YES confirms: %s' % pg.evaluate('__calls'))
    pg.close()
    ck(not errs, 'page errors %s' % errs)
    # HD-2D EFFECTS (0.68): under PLAYTEST CODES, all off at first; not in the recomp alpha; why, when they can't run
    FX = ['SUN RAYS', 'GLOW', 'DEPTH BLUR', 'LAYER DEPTH', 'COLOR + VIGNETTE']; KEYS = ['gfxRays', 'gfxGlow', 'gfxBlur', 'gfxDepth', 'gfxColor']
    for w, h in ((640, 480), (1920, 1080), (480, 800), (320, 240)):
        for mode in ('launcher', 'pause'):
            i0 = base_info(mode, gfxOk=True, gfxCant=''); i0['settings']['devUnlock'] = True
            pg = open_page(i0, w, h)
            for r in ('SETTINGS', 'GAMEPLAY', 'PLAYTEST CODES', 'HD-2D EFFECTS'): walk(pg, r)
            r = rows(pg); at = '%s %dx%d ' % (mode, w, h)
            ck(pg.evaluate('__menu.page()') == 'gfx' and [q for q in r if q in FX] == FX, at + 'HD-2D EFFECTS has its five rows: %s' % r)
            ck(('#RESUME TO SEE A CHANGE' in pg.evaluate('__menu.values()')) == (mode == 'pause'), at + 'the pause menu says when a change shows')
            ck(pg.evaluate('__menu.cut()') == [], at + 'every line fits the list')
            for n, k in zip(FX, KEYS):
                walk(pg, n); on = pg.evaluate("__info.settings['%s']" % k); pg.evaluate("window.pad('ok')")
                ck(on is True and pg.evaluate("__info.settings['%s']" % k) is False, at + n + ' goes on and off')
            pg.close()
    for cant, want in (('NEEDS ANDROID 10', 'ANDROID 10 OR NEWER'), ('eglSwapBuffers 12301', 'RESTART THE APP TO RETRY')):
        i0 = base_info('pause', gfxOk=True, gfxCant=cant); i0['settings']['devUnlock'] = True; pg = open_page(i0)
        for r in ('SETTINGS', 'GAMEPLAY', 'PLAYTEST CODES', 'HD-2D EFFECTS'): walk(pg, r)
        ck('#' + want in pg.evaluate('__menu.values()') and pg.evaluate('__menu.cut()') == [], cant + ': the page says ' + want); pg.close()
    i0 = base_info('pause', gfxOk=False); i0['settings']['devUnlock'] = True; pg = open_page(i0)
    for r in ('SETTINGS', 'GAMEPLAY', 'PLAYTEST CODES'): walk(pg, r)
    ck('HD-2D EFFECTS' not in rows(pg), 'benched since 0.70 (gfxOk false, as Shantae Dual itself sends now): no HD-2D EFFECTS row'); pg.close()
    i0 = base_info('launcher', gfxOk=True); i0['settings'].update({k: True for k in KEYS}, devUnlock=True); pg = open_page(i0)
    for k in ['up', 'up', 'down', 'down', 'left', 'right', 'left', 'right', 'back', 'ok']: pg.evaluate("window.pad('%s')" % k)
    ck(pg.evaluate("[__info.settings.devUnlock].concat(%s.map(function(k){return __info.settings[k];}))" % json.dumps(KEYS)) == [False] * 6, 'hiding the codes turns the effects off'); pg.close()
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL %d: ' % len(fails) + '; '.join(fails))
sys.exit(1 if fails else 0)
