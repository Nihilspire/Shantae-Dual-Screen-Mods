#!/usr/bin/env python3
"""tests/cheevos/menutest.py [OUT] [--standin] - RetroAchievements in the menus (0.61, Dual Playbook 13), in headless
Chromium with a stand-in Host. Wario Land 2 Dual 0.14's tests/ramenutest.py for this menu. Checked:
  - the pause menu's ACHIEVEMENTS row (under SAVE STATES, only while a set is loaded), the launcher's (under SAVE STATES),
    SETTINGS' RETROACHIEVEMENTS row (before SYSTEM, ON / OFF, left and right don't switch it; none without RA, as in the
    recomp alpha);
  - the RETROACHIEVEMENTS page in each state MainActivity.raJson gives (off, not logged in, logging in, failed, token
    expired, logged in with a set, fetching, no set, could not load): its rows and what they call, its lines;
  - the ACHIEVEMENTS page from tests/cheevos/jvm's saved list (run tests/cheevos/jvm/jvm.sh first), with made-up badge
    pictures as file:// URLs, as the app gives them: the groups in rc_client's order, the pictures placed and loaded, the
    pad (rows, groups, wrapping through BACK), a tap on a row, a finger's drag, BACK to the row it came from;
  - Ra.say's lines as toasts (none on the RETROACHIEVEMENTS page, long ones shortened);
  - at six shapes (4:3, 16:9, portrait, very wide, square, the Retroid Pocket Duo's lower screen): every word drawn in
    the game's letters, inside the screen, none over another; the list's words inside its frame.
OUT (default /home/claude/work/cheevos/menu) gets screenshots: the ROM font (game art, keep out of chat), or with
--standin a system font and nothing from the game (safe to share). The badges are made up."""
import base64, json, os, struct, sys, zlib
from playwright.sync_api import sync_playwright

ROOT = '/home/claude/shantae-dual'
WORK = '/home/claude/work'
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
STANDIN = '--standin' in sys.argv
OUT = ARGS[0] if ARGS else WORK + '/cheevos/menu' + ('_standin' if STANDIN else '')
PICS = OUT + '/pics'
os.makedirs(PICS, exist_ok=True)
if STANDIN:
    FONT = ''
else:
    sys.path.insert(0, WORK)
    from lzss import lzss
    tiles, _ = lzss(open(WORK + '/shantae.gbc', 'rb').read(), 0x3964A3, 0x1800)
    FONT = base64.b64encode(tiles[0x1000:0x1800]).decode()
CAPS0 = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,/':;-%!?\"()+#$")  # what the game's font draws as itself
CAPS = CAPS0 | set('>')                                               # the app's own words ('>': the font's right arrow, a sub-page mark)
LETTERS = CAPS | set('abcdefghijklmnopqrstuvwxyz')                    # RA's titles and descriptions keep their case
RA_LETTERS = CAPS0 | set('abcdefghijklmnopqrstuvwxyz')                # RA's words (Ra.plain): no marks
fails = checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    fails += not ok
    print(('PASS ' if ok else 'FAIL ') + what, flush=True)


def png(path, seed):
    """A made-up 64 x 64 picture: rings in two colours (nothing of RA's or the game's)."""
    rows = b''
    for y in range(64):
        rows += b'\0' + b''.join(bytes(((seed * 40 + 60) & 255, (x * 4) & 255, 200 - (seed * 30 & 127))) if ((x - 32) ** 2 + (y - 32) ** 2) // 90 % 2
                                 else bytes((30, 40 + seed * 20 & 255, 90)) for x in range(64))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 64, 64, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


# the ACHIEVEMENTS list: the JVM test's (Ra.achievementsJson) with made-up pictures as file:// URLs, a long one and one
# unlocked long ago added
LIST = json.load(open(WORK + '/cheevos/jvm/list_almost.json', encoding='utf-8'))
for i, r in enumerate(LIST['list']):
    if r['badge']:
        r['badge'] = 'file://%s/b%d.png' % (PICS, i)
        png('%s/b%d.png' % (PICS, i), i)
LIST['icon'] = 'file://%s/icon.png' % PICS
png(PICS + '/icon.png', 7)
LIST['list'].insert([r['b'] for r in LIST['list']].index(3), {'b': 1, 'id': 900099, 'pts': 25, 'title': 'A Very Long Title That Goes On Past The Line It Is In',
                     'desc': 'A description long enough to need three lines or more on the smallest screen the menu is drawn on, '
                             'and cut at the end if it runs past them all', 'prog': '', 'pct': 0, 'time': 0, 'type': 3, 'rarity': 0.5,
                     'badge': 'file://%s/b0.png' % PICS})
LIST['list'].append({'b': 2, 'id': 900098, 'pts': 10, 'title': 'Unlocked Long Ago', 'desc': 'From an earlier session (the server\'s time)',
                     'prog': '', 'pct': 0, 'time': 1767268800, 'type': 0, 'rarity': 12.34, 'badge': 'file://%s/b1.png' % PICS})
LIST['total'] += 2
LIST['unlocked'] += 1

USER = {'on': True, 'user': 'TestUser', 'points': '1234', 'saved': 'TestUser', 'state': 'in', 'err': ''}
RA_STATES = {
    'off':      {'on': False, 'user': '', 'points': '', 'saved': '', 'state': 'none', 'err': ''},
    'nologin':  {'on': True, 'user': '', 'points': '', 'saved': '', 'state': 'none', 'err': ''},
    'busy':     {'on': True, 'user': '', 'points': '', 'saved': 'TestUser', 'state': 'busy', 'err': ''},
    'failed':   {'on': True, 'user': '', 'points': '', 'saved': '', 'state': 'failed', 'err': 'Invalid User/Password combination. Please try again'},
    'expired':  {'on': True, 'user': '', 'points': '', 'saved': '', 'state': 'none', 'err': 'The access token has expired. Please log in again.'},
    'set':      dict(USER, game="MOCK SET (not RA's)", unlocked='2', total='7'),
    'loading':  dict(USER, loading=True),
    'noset':    dict(USER, noSet=True),
    'gameerr':  dict(USER, gameErr='No response from the server, it might be down for maintenance'),
    'absent':   None,   # no RetroAchievements in the app (the recomp alpha): no rows for it
}
SAYS = {'off': ('NOT LOGGED IN', 'OFF: NOTHING IS SENT TO RETROACHIEVEMENTS.ORG'),
        'nologin': ('NOT LOGGED IN', 'SOFTCORE ONLY - YOUR NAME, UNLOCKS AND THE GAME YOU PLAY GO TO RETROACHIEVEMENTS.ORG'),
        'busy': ('LOGGING IN AS TESTUSER...',), 'failed': ('COULD NOT LOG IN: INVALID USER/PASSWORD COMBINATION. PLEASE TRY AGAIN.',),
        'expired': ('THE ACCESS TOKEN HAS EXPIRED. PLEASE LOG IN AGAIN.',),
        'set': ('LOGGED IN AS TESTUSER - 1234 POINTS', "MOCK SET (NOT RA'S): 2 OF 7 UNLOCKED"),
        'loading': ('FETCHING THE ACHIEVEMENTS...',), 'noset': ('RETROACHIEVEMENTS HAS NO SET FOR THIS ROM',),
        'gameerr': ('NO ACHIEVEMENTS THIS GAME: NO RESPONSE FROM THE SERVER',)}


def init(mode, ra):
    return """
try { localStorage.setItem('sd.menuTour', '1'); localStorage.setItem('sd.tour', '1'); } catch (e) {}   // 0.62: the tours seen
var S = {aspect:'square',bezels:true,integer:false,color:'lcd',touch:'auto',padOpacity:70,split:'auto',swap:false,side:false,useExternal:true,
  layout:'second',linkButtons:100,skipLauncher:false,audio:true,gbaMode:true,overclock:true,music:false};
window.__calls = []; window.RA = %s; window.LIST = %s;
window.Host = { info: function () { var o = {version:'0.61', mode:%s, rom:{present:true,ok:true,crc:'e994b59b'}, auto:true, settings:S,
    screens:{how:'hinge'}, linkShown:true, slots:[{n:1,time:Date.now()-3600e3},{n:2,time:0},{n:3,time:0},{n:4,time:0}]};
    if (RA) o.ra = RA; return JSON.stringify(o); },
  font: function () { return %s; }, thumb: function () { return ''; }, set: function (k, v) { S[k] = v === 'true' ? true : v === 'false' ? false : v; },
  binds: function () { return '[]'; }, rebind: function () {}, resume: function () { __calls.push('resume'); }, start: function () {}, quit: function () {},
  reset: function () {}, showLink: function () {}, titleMusic: function () { return false; }, dev: function () { return ''; }, pickRom: function () {},
  save: function () { return true; }, load: function () { return true; }, exit: function () {},
  raOn: function (v) { __calls.push('raOn ' + v); RA.on = !!v; }, raLogin: function () { __calls.push('raLogin'); },
  raLogout: function () { __calls.push('raLogout'); }, raList: function () { return RA && RA.game ? JSON.stringify(LIST) : 'null'; } };
// the words drawn since the sky was last painted (a new frame): [text, x, y, scale, colour]
(function () {
  window.__texts = [];
  var di = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function (im) {
    var c = this.canvas;
    if (c && c.id === 'c' && arguments.length === 3 && arguments[1] === 0 && arguments[2] === 0 && im.width === c.width && im.height === c.height) window.__texts = [];
    return di.apply(this, arguments);
  };
  var g; Object.defineProperty(window, 'GbGfx', { configurable: true, get: function () { return g; }, set: function (v) {
    g = v; var t = v.text; v.text = function (ctx, s, x, y, col, sc) { if (ctx && ctx.canvas && ctx.canvas.id === 'c') window.__texts.push([String(s), x, y, sc || 1, String(col)]); return t.apply(this, arguments); };
  } });
})();
""" % (json.dumps(ra), json.dumps(LIST), json.dumps(mode), json.dumps(FONT))


def open_menu(b, vw, vh, mode, ra):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, has_touch=True); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(init(mode, ra))
    pg.goto('file://%s/app/assets/menu/index.html' % ROOT); pg.wait_for_timeout(400)
    return ctx, pg, errs
def pad(pg, k): pg.evaluate("pad('%s')" % k); pg.wait_for_timeout(15)
def st(pg): return pg.evaluate('_achState()')
def calls(pg): return pg.evaluate('__calls.splice(0)')
def texts(pg): pg.wait_for_timeout(260); return [t for t in pg.evaluate('__texts') if t[0].strip()]    # after the next redraw
def to_row(pg, label):
    """Down to the row labelled `label` on the page shown (notes are skipped as the pad skips them), then OK."""
    s = st(pg)
    if label not in s['rows0']: return False
    for _ in range(len(s['rows0']) + 1):
        s = st(pg)
        if s['rows0'][s['sel0']] == label: break
        pad(pg, 'down')
    pad(pg, 'ok'); pg.wait_for_timeout(120)
    return True
def box(t): return (t[1], t[2], len(t[0]) * 8 * t[3], 8 * t[3])
def overlap(a, b): return min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 0 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0
def fits(T, W, H):
    """Every word inside the screen, none over another (a word's own shadow, up to 2 px off, aside: the launcher's
    Shantae has one 2 px down and right), in the game's letters."""
    out = [t[0] for t in T if not (t[1] >= 0 and t[2] >= 0 and t[1] + len(t[0]) * 8 * t[3] <= W and t[2] + 8 * t[3] <= H)]
    over = [(a[0], b[0]) for i, a in enumerate(T) for b in T[i + 1:] if overlap(box(a), box(b))
            and not (a[0] == b[0] and abs(a[1] - b[1]) <= 2 and abs(a[2] - b[2]) <= 2)]
    font = [t[0] for t in T if not set(t[0]) <= LETTERS]
    return out, over, font
def shot(pg, name): pg.screenshot(path='%s/%s.png' % (OUT, name))


SIZES = ((640, 480, '4x3'), (854, 480, '16x9'), (480, 854, 'portrait'), (1280, 400, 'very_wide'), (600, 600, 'square'),
         (1240, 1080, 'duo_lower'))
with sync_playwright() as p:
    b = p.chromium.launch()
    for vw, vh, sz in SIZES:
        # ---------------------------------------------------------------- the rows, SETTINGS, the RETROACHIEVEMENTS page per state
        for stn, ra in RA_STATES.items():
            ctx, pg, errs = open_menu(b, vw, vh, 'pause', ra)
            s = st(pg); W, H = s['W'], s['H']; n = min(W - 16, 232) // 8
            rows = s['rows0']
            if stn == 'set':
                check(rows[:3] == ['RESUME', 'SAVE STATES', 'ACHIEVEMENTS'], f'{sz}: pause menu, ACHIEVEMENTS under SAVE STATES ({rows[:4]})')
                shot(pg, f'{sz}_pause')
            else:
                check('ACHIEVEMENTS' not in rows, f'{sz} {stn}: no ACHIEVEMENTS row without a set')
            to_row(pg, 'SETTINGS')
            s = st(pg); rows = s['rows0']
            if ra is None:
                check('RETROACHIEVEMENTS' not in rows and rows[-2:] == ['SYSTEM', 'BACK'], f'{sz}: no RetroAchievements, no row ({rows})')
                check(not errs, f'{sz} {stn}: no page errors {errs}')
                ctx.close(); continue
            i = rows.index('RETROACHIEVEMENTS') if 'RETROACHIEVEMENTS' in rows else -1
            check(i >= 0 and rows[i + 1] == 'SYSTEM' and s['values'][i] == ('ON' if ra['on'] else 'OFF'),
                  f'{sz} {stn}: SETTINGS has RETROACHIEVEMENTS {s["values"][i] if i >= 0 else "-"} before SYSTEM')
            while st(pg)['rows0'][st(pg)['sel0']] != 'RETROACHIEVEMENTS': pad(pg, 'down')
            pad(pg, 'left'); pad(pg, 'right')
            check(calls(pg) == [] and st(pg)['page'] == 'settings', f'{sz} {stn}: left and right on its row change nothing')
            T = texts(pg); out, over, font = fits(T, W, H)
            check(not out and not over and not font and all(any(t[0] == r for t in T) for r in rows),
                  f'{sz} {stn}: SETTINGS fits, every row drawn {out} {over} {font}')
            if stn == 'off': shot(pg, f'{sz}_settings')
            pad(pg, 'ok'); pg.wait_for_timeout(120)
            s = st(pg)
            lines = [l[0] for l in s['raLines'] if l[0]]
            text = ' '.join(lines)
            check(s['page'] == 'ra' and all(set(l) <= CAPS and len(l) <= n for l in lines) and all(set(r) <= CAPS for r in s['rows0']),
                  f'{sz} {stn}: RETROACHIEVEMENTS page, words in capitals within {n} letters a line: {lines}')
            check(all(w in text for w in SAYS[stn]), f'{sz} {stn}: says {SAYS[stn]}')
            r0 = s['rows0']
            check(r0[0] == 'RETROACHIEVEMENTS' and s['values'][0] == ('ON' if ra['on'] else 'OFF') and ('LOG OUT' in r0) == bool(ra['user'])
                  and ('ACHIEVEMENTS' in r0) == bool(ra['on'] and ra.get('game')) and ('LOGGING IN...' in r0) == (stn == 'busy')
                  and ('LOG IN' in r0) == (not ra['user'] and stn != 'busy') and 'BACK' in r0,
                  f'{sz} {stn}: rows {[r for r in r0 if r][:5]}')
            T = texts(pg); out, over, font = fits(T, W, H)
            title = [t for t in T if t[0] == 'RETROACHIEVEMENTS' and t[2] < 40]
            drawn = [t[0] for t in T]
            check(not out and not over and not font, f'{sz} {stn}: the page fits {out} {over} {font}')
            check(all(l in drawn for l in lines) and all(r in drawn for r in r0 if r),
                  f'{sz} {stn}: every row and line on the screen (none scrolled away) {[l for l in lines + r0 if l and l not in drawn]}')
            check(bool(title) and title[0][3] == (2 if 17 * 16 <= W - 8 else 1), f'{sz} {stn}: the title at x{title[0][3] if title else "-"} ({W} wide)')
            shot(pg, f'{sz}_ra_{stn}')
            if stn == 'off':
                pad(pg, 'ok'); pg.wait_for_timeout(100)
                check(calls(pg) == ['raOn true'], f'{sz}: OK on the first row turns it on')
            if stn == 'nologin':
                to_row(pg, 'LOG IN')
                check(calls(pg) == ['raLogin'], f'{sz}: LOG IN asks the app for its box')
            if stn == 'busy':
                to_row(pg, 'LOGGING IN...')
                check(calls(pg) == [], f'{sz}: LOGGING IN... (dim) does nothing')
            if stn == 'set':
                to_row(pg, 'LOG OUT')
                check(calls(pg) == ['raLogout'], f'{sz}: LOG OUT')
                # Ra.say on this page: its own lines say it, no toast
                pg.evaluate("say('LOGGED IN AS TESTUSER')")
                check(not any(t[0] == 'LOGGED IN AS TESTUSER' for t in texts(pg)), f'{sz}: say() on the RETROACHIEVEMENTS page: no toast')
                # its ACHIEVEMENTS row, and BACK from the list to it
                to_row(pg, 'ACHIEVEMENTS'); pg.wait_for_timeout(150)
                check(st(pg)['page'] == 'ach', f'{sz}: ACHIEVEMENTS from the RETROACHIEVEMENTS page')
                pad(pg, 'back')
                s = st(pg)
                check(s['page'] == 'ra' and s['rows0'][s['sel0']] == 'ACHIEVEMENTS', f'{sz}: B goes back to its row ({s["page"]}, {s["rows0"][s["sel0"]]})')
            check(not errs, f'{sz} {stn}: no page errors {errs}')
            ctx.close()

        # ---------------------------------------------------------------- the launcher
        for stn in ('set', 'nologin'):
            ctx, pg, errs = open_menu(b, vw, vh, 'launcher', RA_STATES[stn])
            rows = st(pg)['rows0']
            # 0.65: the standard rows (0.61-0.64: CONTINUE, NEW GAME, LOAD STATE, [ACHIEVEMENTS], SETTINGS, EXIT)
            want = ['CONTINUE', 'START GAME', 'SAVE STATES'] + (['ACHIEVEMENTS'] if stn == 'set' else []) + ['CHANGE ROM', 'SETTINGS', 'EXIT']
            check(rows == want, f'{sz} launcher {stn}: {rows}')
            T = texts(pg); out, over, font = fits(T, st(pg)['W'], st(pg)['H'])
            check(not out and not over and not font, f'{sz} launcher {stn}: fits {out} {over} {font}')
            check(not errs, f'{sz} launcher {stn}: no page errors {errs}')
            ctx.close()

        # ---------------------------------------------------------------- ACHIEVEMENTS from the pause menu
        ctx, pg, errs = open_menu(b, vw, vh, 'pause', RA_STATES['set'])
        to_row(pg, 'ACHIEVEMENTS'); pg.wait_for_timeout(600)
        pg.evaluate('refresh()'); pg.wait_for_timeout(300)   # drawn again once the pictures have come, as the app does
        s = st(pg); W, H, V = s['W'], s['H'], s['view']; nA = len(LIST['list'])
        heads = [r['text'] for r in s['rows'] if r['kind'] == 'head']
        check(s['page'] == 'ach' and s['n'] == nA, f'{sz}: ACHIEVEMENTS, {s["n"]} listed')
        check([h.split(':')[0] for h in heads] == ['RECENTLY UNLOCKED', 'ALMOST THERE', 'LOCKED', 'NOT CHECKED BY THIS APP', 'UNLOCKED'],
              f'{sz}: the groups in rc_client\'s order {heads}')
        check(s['summary'] and all(len(l) * 8 <= W - 8 for l in s['summary']) and 'SOFTCORE' in ' '.join(s['summary'])
              and "MOCK SET (NOT RA'S)" in ' '.join(s['summary']), f'{sz}: the summary fits and says SOFTCORE {s["summary"]}')
        words, heads_t = [], [r['text'] for r in s['rows'] if r['kind'] == 'head']
        for r in s['rows']:
            for k in ('title', 'desc', 'st', 'pts'):
                v = r.get(k)
                if isinstance(v, list): words += [str(x) for x in v]
                elif v: words.append(str(v))
        tw = (V['w'] - 10) - (32 + 2 + 6) - 4          # a row's words, right of its badge
        long_ = [t for t in words if len(t) * 8 > tw] + [t for t in heads_t if len(t) * 8 > V['w'] - 4]   # a heading: the list's width
        check(all(set(t) <= RA_LETTERS for t in words + heads_t) and not long_,
              f'{sz}: every word in the game\'s letters, every line within the list ({tw // 8} letters, headings {(V["w"] - 4) // 8}) {long_}')
        st_all = ' '.join(' '.join(r.get('st') or []) for r in s['rows'])
        check('UNLOCKED 1 JAN 2026' in st_all and '12% OF PLAYERS HAVE IT' in st_all and 'PROGRESS ' in st_all and 'MISSABLE' in st_all
              and 'WIN CONDITION' in st_all and "THIS APP CAN'T CHECK IT" in st_all, f'{sz}: the status lines (dates, rarity, progress, kinds)')
        i99 = [a['id'] for a in LIST['list']].index(900099)
        long1 = [r for r in s['rows'] if r['kind'] == 'ach' and r['i'] == i99][0]
        def whole_or_cut(lines, full, most):
            """At most `most` lines: the whole text, or cut at a word with "..." on the last of exactly `most`."""
            j = ' '.join(lines)
            if not j.endswith('...'): return len(lines) <= most and j == full
            body = j[:-3]
            return (len(lines) == most and full.startswith(body) and len(body) < len(full) and full[len(body)] in ' ,.:;-'
                    and not body.endswith((' ', ',')))
        check(whole_or_cut(long1['title'], LIST['list'][i99]['title'], 2) and whole_or_cut(long1['desc'], LIST['list'][i99]['desc'], 4)
              and (W > 320 or long1['title'][-1].endswith('...')),
              f'{sz}: a long title in 2 lines at most, a long description in 4, whole or cut at a word {long1["title"]} {long1["desc"]}')
        T = texts(pg)
        # words the list's window clips (a row half in view) are left out of the fit check: they're cut where the window is
        inview = lambda t: V['x'] <= t[1] and t[1] + len(t[0]) * 8 * t[3] <= V['x'] + V['w'] and V['y'] <= t[2] and t[2] + 8 * t[3] <= V['y'] + V['h']
        clipped = lambda t: t[1] >= V['x'] and t[1] < V['x'] + V['w'] and t[2] + 8 > V['y'] - 8 and t[2] < V['y'] + V['h'] + 8 and not inview(t)
        T2 = [t for t in T if not clipped(t) or t[0] in ('^',)]
        out, over, font = fits(T2, W, H)
        check(not out and not over and not font, f'{sz}: ACHIEVEMENTS fits {out} {over} {font}')
        pics = s['pics']
        badges = [q for q in pics if q['s'] == 32]
        check(len([q for q in pics if q['shown']]) >= 3 and all(q['u'].startswith('file:///') for q in pics) and any(q['s'] == 24 for q in pics),
              f'{sz}: pictures queued and loaded from file:// ({len([q for q in pics if q["shown"]])} of {len(pics)}; the icon by the heading)')
        check(all(V['x'] <= q['x'] and q['x'] + q['s'] <= V['x'] + V['w'] for q in badges), f'{sz}: badges inside the list\'s width')
        # a badge sits 4 px under its row's top (pic() at y + 3, inside its 1 px edge)
        row_of = lambda q: next((r for r in s['rows'] if r['kind'] == 'ach' and abs(V['y'] + r['y'] - s['top'] + 4 - q['y']) <= 1), None)
        greys = [(q['grey'], LIST['list'][row_of(q)['i']]['time'] <= 0) for q in badges if row_of(q)]
        check(greys and all(g == locked for g, locked in greys), f'{sz}: locked badges grey, won ones in colour {greys}')
        check(pg.evaluate('[document.getElementById("pics").width, document.getElementById("pics").height]') == [vw, vh],
              f'{sz}: the pictures\' layer at the screen\'s own pixels')
        shot(pg, f'{sz}_ach')
        # the pad: down a row, groups by left and right, up from the first to BACK and down again
        groups = [r['i'] for r in s['rows'] if r['kind'] == 'head']
        pad(pg, 'right'); g1 = st(pg)['sel']
        pad(pg, 'right'); g2 = st(pg)['sel']
        pad(pg, 'left'); g3 = st(pg)['sel']
        check(g1 == groups[1] and g2 == groups[2] and g3 == groups[1], f'{sz}: right and left jump a group ({g1}, {g2}, {g3}; groups {groups})')
        pad(pg, 'left'); pad(pg, 'left'); pad(pg, 'up'); u = st(pg)['sel']; pad(pg, 'down'); d = st(pg)['sel']
        check(u == nA and d == 0, f'{sz}: up from the first is BACK, down from BACK the first ({u}, {d})')
        # a tap on a row picks it; a finger's drag scrolls by the pixel
        hits = {h[0]: h for h in st(pg)['hits']}
        k = max(int(h[3:]) for h in hits if h.startswith('ach'))
        h = hits['ach%d' % k]
        pg.mouse.click((h[1] + h[3] / 2) * vw / W, (h[2] + h[4] / 2) * vh / H); pg.wait_for_timeout(60)
        check(st(pg)['sel'] == k, f'{sz}: a tap on row {k} picks it ({st(pg)["sel"]})')
        top0 = st(pg)['top']
        pg.evaluate("""(function () { var cv = document.getElementById('c');
          function t(type, y) { var tt = new Touch({identifier: 1, target: cv, clientX: innerWidth / 2, clientY: y});
            cv.dispatchEvent(new TouchEvent(type, {touches: type === 'touchend' ? [] : [tt], changedTouches: [tt], bubbles: true})); }
          t('touchstart', innerHeight * 0.6); t('touchmove', innerHeight * 0.5); t('touchend', innerHeight * 0.5); })()""")
        pg.wait_for_timeout(60)
        top1 = st(pg)['top']; lay_total = max(r['y'] + r['h'] for r in s['rows'])
        check(top1 > top0 or lay_total <= V['h'], f'{sz}: a drag up scrolls the list ({top0} -> {top1})')
        # a toast (Ra.say) over the list: the pictures under it not drawn over it
        pg.evaluate("say('LOGGED IN AS TESTUSER')")
        T = texts(pg)
        check(any(t[0] == 'LOGGED IN AS TESTUSER' for t in T), f'{sz}: say() elsewhere is a toast')
        # down to BACK (scrolled to the end), then OK: back to the pause menu, on ACHIEVEMENTS
        pad(pg, 'left'); pad(pg, 'left'); pad(pg, 'left'); pad(pg, 'left'); pad(pg, 'left')
        for _ in range(nA): pad(pg, 'down')
        pg.wait_for_timeout(300)
        s2 = st(pg)
        check(s2['sel'] == nA and (s2['top'] > 0 or lay_total <= V['h']), f'{sz}: down to BACK (scrolled to {s2["top"]}; view {V["h"]} of {lay_total})')
        shot(pg, f'{sz}_ach_end')
        pad(pg, 'ok'); pg.wait_for_timeout(150)
        s3 = st(pg)
        check(s3['page'] == 'main' and s3['rows0'][s3['sel0']] == 'ACHIEVEMENTS' and not s3['pics'],
              f'{sz}: BACK to the pause menu, on ACHIEVEMENTS, no pictures left ({s3["page"]}, {s3["rows0"][s3["sel0"]]})')
        # the BACK button by a tap, from the list again
        to_row(pg, 'ACHIEVEMENTS'); pg.wait_for_timeout(100)
        bb = {h[0]: h for h in st(pg)['hits']}['back']
        pg.mouse.click((bb[1] + bb[3] / 2) * vw / W, (bb[2] + bb[4] / 2) * vh / H); pg.wait_for_timeout(100)
        check(st(pg)['page'] == 'main', f'{sz}: a tap on BACK goes back')
        check(not overlap(bb[1:], (V['x'], V['y'], V['w'], V['h'])), f'{sz}: BACK clear of the list')
        # long lines from Ra.say shortened to fit
        pg.evaluate("say('LOG IN AGAIN: THE ACCESS TOKEN HAS EXPIRED. PLEASE LOG IN AGAIN.')")
        T = texts(pg); out, over, font = fits(T, W, H)
        toast = [t[0] for t in T if t[2] == H - 28]
        check(not out and not font and toast and (len(toast[0]) * 8 + 20 <= W), f'{sz}: a long say() shortened to {toast} ({W} wide)')
        check(not errs, f'{sz} ACHIEVEMENTS: no page errors {errs}')
        ctx.close()

        # ---------------------------------------------------------------- the list read again (refresh) and an empty one
        ctx, pg, errs = open_menu(b, vw, vh, 'pause', RA_STATES['set'])
        to_row(pg, 'ACHIEVEMENTS'); pg.wait_for_timeout(100)
        pg.evaluate("LIST.unlocked += 1; LIST.list[LIST.list.length - 2].time = 1767268800; refresh()")
        check(st(pg)['ach']['unlocked'] == LIST['unlocked'] + 1, f'{sz}: refresh() reads the list again')
        pg.evaluate("RA.game = ''; refresh()")
        T = texts(pg); out, over, font = fits(T, st(pg)['W'], st(pg)['H'])
        check(st(pg)['n'] == 0 and any(t[0].startswith('NO ACHIEVEMENTS LOADED') for t in T) and not out and not over,
              f'{sz}: no list: says so, fits {out} {over}')
        check(not errs, f'{sz} refresh: no page errors {errs}')
        ctx.close()
    b.close()
print('ALL PASS (%d checks)' % checks if not fails else '%d of %d FAILED' % (fails, checks))
print('pictures in', OUT, '(system font, nothing from the game)' if STANDIN else '(the ROM font: game art, keep out of chat)')
sys.exit(1 if fails else 0)
