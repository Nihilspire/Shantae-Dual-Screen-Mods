"""ramock.py - the Link page in RetroArch mode (Shantae Link) for the page tests, Link 0.21: linkapp/ra.js over a fake
window.RA that answers what RetroArch's Gambatte core lets it read (tests/mock_ra.py), as linktest.py --ra,
caravantest.py and bosstest.py do, with what the 0.21 tests need on top. In the page:
  window.__setRA(blocks)   a new dump's blocks (blocks(d) here)
  window.__raStat          what GET_STATUS says (state PLAYING / PAUSED / CONTENTLESS, linked, crc, version, memErr)
  window.__raRom           the ROM picked (null: none; ok false: not Shantae (USA))
  window.__frames          true: the game's frame counter ($C377) moves, as when RetroArch runs the game
  window.__poke(a, v)      a byte of RetroArch's memory (any block holding it)
  window.__sent            the commands sent to RetroArch (FAST_FORWARD, MENU_TOGGLE, PICKROM...)
setup(state) gives the status and ROM of each of the setup screen's cases. Both tours are marked seen unless a test asks
for one (Dual Playbook 14: every harness marks both tours seen)."""
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_ra
ROOT = '/home/claude/shantae-dual'
ROM = open('/home/claude/work/shantae.gbc', 'rb').read()
ROMB64 = base64.b64encode(ROM).decode()
RA_JS = open(ROOT + '/linkapp/ra.js').read()
# every block ra.js may ask for: its REGIONS in 256-byte pages (as linktest.py --ra; the last region is out of reach)
REGIONS = [(0x8000, 0xA000), (0xA000, 0xC000), (0xC000, 0xD000), (0xD000, 0xE000), (0xFE00, 0xFE20),
           (0xFF00, 0xFF80), (0xFF80, 0x10000), (0xFF80, 0xFFFF), (0x10000, 0x12000), (0x14000, 0x16000), (0x12000, 0x14000)]
def blocks(d):
    out = {}
    for r0, r1 in REGIONS:
        for pg in range(r0 & ~0xFF, r1, 0x100):
            s = max(r0, pg); n = min(r1, pg + 0x100) - s
            b, err = mock_ra.ra_read(d, s, n)
            if b is not None and len(b) == n: out['%d:%d' % (s, n)] = b.hex()
    return out
STATUS = dict(linked=True, state='PLAYING', system='game_boy', game='Shantae (USA)', crc='e994b59b', version='1.22.2', memErr='',
              host='127.0.0.1', port=55355, age=5)
ROMINFO = dict(name='Shantae (USA).gbc', crc='e994b59b', ok=True)
SETUP = ('norom', 'badrom', 'noreply', 'nogame', 'wrong', 'nomap')
def setup(state):
    """(status, rom info, blocks kept) for one of the setup screen's cases ('' = the game can be read)."""
    s = dict(STATUS); r = dict(ROMINFO)
    if state == 'norom': r = None
    if state == 'badrom': r.update(crc='12345678', ok=False)
    if state == 'noreply': s.update(linked=False)
    if state == 'nogame': s.update(state='CONTENTLESS', game='', crc='')
    if state == 'wrong': s.update(game='Tetris', crc='46df91ad')
    if state == 'nomap': s.update(memErr='no memory map')
    return s, r, state != 'nomap'

def mock(d, state='', seen=True, setup_seen=True, frames=False, big=100, extra=''):
    """The init script: the fake RetroArch over dump d's memory, then ra.js. state: one of SETUP, or '' (playing)."""
    s, r, keep = setup(state)
    marks = []
    marks.append("localStorage.setItem('sd.tour', '1');" if seen else "localStorage.removeItem('sd.tour');")
    marks.append("localStorage.setItem('sd.setupTour', '1');" if setup_seen else "localStorage.removeItem('sd.setupTour');")
    return """
if (!sessionStorage.getItem('ra.first')) {        // the first load only: a reload keeps what the page did
  sessionStorage.setItem('ra.first', '1');
  try { %s localStorage.setItem('sd.buttons', '%d'); } catch (e) {}
}
var romBin = atob('%s'), BLK = %s;
window.__raStat = %s; window.__raRom = %s; window.__sent = []; window.__frames = %s;
window.__setRA = function (b) { BLK = b; };
window.__poke = function (a, v) { var h = ('0' + (v & 255).toString(16)).slice(-2);
  Object.keys(BLK).forEach(function (k) { var q = k.split(':'), s0 = +q[0], b = BLK[k];
    if (a >= s0 && a < s0 + +q[1]) BLK[k] = b.substr(0, (a - s0) * 2) + h + b.substr((a - s0) * 2 + 2); }); };
setInterval(function () {                            // the game runs: its frame counter ($C377, in the C300 block) moves
  if (!window.__frames || !BLK['49920:256']) return;
  var b = BLK['49920:256'], v = (parseInt(b.substr(0x77 * 2, 2), 16) + 1) & 255;
  BLK['49920:256'] = b.substr(0, 0x77 * 2) + ('0' + v.toString(16)).slice(-2) + b.substr(0x77 * 2 + 2);
}, 20);
window.RA = { version: function () { return '0.21'; },
  read: function (csv) { return csv.split(',').map(function (it) { var q = it.split(':'), b = BLK[parseInt(q[0], 16) + ':' + q[1]];
      return b && b.length === +q[1] * 2 ? b : ''; }).join(','); },
  status: function () { return JSON.stringify(window.__raStat); },
  send: function (c) { __sent.push(c); }, sendPaced: function (c, g) { __sent.push('PACED ' + g + 'ms ' + c); },
  write: function (ah, h) { __sent.push('WRITE ' + ah + ' ' + h); },
  rom: function (off, len) { return window.__raRom && off < romBin.length ? btoa(romBin.substr(off, len)) : ''; },
  setPace: function (h, f) { window.__pace = h + '/' + f; }, setHot: function (c) { window.__hot = c; },
  beat: function () {}, lastHang: function () { return ''; },
  romInfo: function () { return window.__raRom ? JSON.stringify(window.__raRom) : ''; },
  pickRom: function () { __sent.push('PICKROM'); }, editHost: function () { __sent.push('EDITHOST'); } };
""" % (' '.join(marks), big, ROMB64, json.dumps(blocks(d) if keep else {}), json.dumps(s), json.dumps(r),
       'true' if frames else 'false') + RA_JS + extra

def feed(pg, d, wait=0):
    """A new dump: its blocks, as RetroArch would answer them."""
    pg.evaluate('(b) => __setRA(b)', blocks(d))
    if wait: pg.wait_for_timeout(wait)

def set_state(pg, state, d=None):
    """Switch RetroArch to one of the setup cases ('' = playing; 'paused' = playing, paused); d: the blocks to serve."""
    if state == 'paused': s, r, keep = setup(''); s['state'] = 'PAUSED'
    else: s, r, keep = setup(state)
    pg.evaluate('([s, r]) => { window.__raStat = s; window.__raRom = r; }', [s, r])
    if d is not None or not keep: pg.evaluate('(b) => __setRA(b)', blocks(d) if keep else {})
