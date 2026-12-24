"""signcard.py - signing the end card in the page tests (0.67, TAP TO SIGN; Dual Playbook 05 "Tap to sign: the field fills the
screen"). Used by signtest.py, cardsmalltest.py and playthrough.py. Everything goes through real pointer events on the canvas,
aimed at what _linkCard() says the page drew.

App stands in for the Dual's Java round a page whose Native logs its calls in window.__calls ('panel true', 'compact true',
'full true'...): sync() does what MainActivity does with each of them (setPanel, setPanelCompact, setPanelFull, stepBack, openMenu
and DualLayout's rectangles), giving the page's window the size it would have and calling the page back (onPanel, onPanelShut,
onPadShut). Its rules are copied from the Java by hand, so a change there belongs here too; the panel's and the box's sizes
come from the real PanelGeom, on a desktop JVM (geom()). Sizes in device px; dpr is the screen's density (px a dp)."""
import os, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STROKES = ([(0.1, 0.7), (0.2, 0.3), (0.3, 0.7), (0.4, 0.3)], [(0.5, 0.6), (0.7, 0.4), (0.9, 0.6)], [(0.15, 0.85), (0.85, 0.85)])
WAIT = 320          # past the 250 ms in which the page drops a double tap's second tap


def native(panel=False, dev=False, cards='null'):
    """What the Dual's mock Native needs on top of showreel.mock(): the panel's, the field's and the kept cards' calls."""
    return """
window.__calls = []; window.__cards = %s; window.__sent = 0;
Native.panelOn = function () { return %s; };
Native.panel = function (o) { __calls.push('panel ' + !!o); };
Native.panelCompact = function (o) { __calls.push('compact ' + !!o); };
Native.panelFull = function (o) { __calls.push('full ' + !!o); };
Native.saveCards = function (s) { window.__cards = s; window.__sent++; };
Native.signedCards = function () { return window.__cards || '[]'; };
Native.devUsed = function () { return %s; };
Native.paused = function () { return !!window.__paused; };
""" % (cards, 'true' if panel else 'false', 'true' if dev else 'false')


def geom(screens):
    """{(W, H): (panel's width, the box's width, its height)} from PanelGeom.java itself."""
    src = """package com.jack.shantaedual;
public class SignGeom { public static void main(String[] a) { for (int i = 0; i < a.length; i += 2) { int W = Integer.parseInt(a[i]), H = Integer.parseInt(a[i + 1]);
  System.out.println(W + " " + H + " " + PanelGeom.width(W, H) + " " + PanelGeom.compactW(W, H) + " " + PanelGeom.compactH(W, H)); } } }"""
    out = {}
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d + '/com/jack/shantaedual'); open(d + '/com/jack/shantaedual/SignGeom.java', 'w').write(src)
        subprocess.run(['javac', '-d', d, ROOT + '/app/src/com/jack/shantaedual/PanelGeom.java', d + '/com/jack/shantaedual/SignGeom.java'], check=True)
        for l in subprocess.run(['java', '-cp', d, 'com.jack.shantaedual.SignGeom'] + [str(v) for s in screens for v in s], capture_output=True, text=True, check=True).stdout.split('\n'):
            if l.strip():
                W, H, pw, cw, ch = map(int, l.split()); out[(W, H)] = (pw, cw, ch)
    return out


# ---------------------------------------------------------------- the page
def card(pg): return pg.evaluate('_linkCard()')


def css_rect(pg):
    """The canvas in the window: left, top, width, height (CSS px, which are dp)."""
    return pg.evaluate("(function(){var r=document.getElementById('c').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()")


def at(pg, x, y):
    """Page px to the window's CSS px."""
    r, c = css_rect(pg), card(pg)
    return r[0] + x * r[2] / c['W'], r[1] + y * r[3] / c['H']


def buttons(c):
    """The buttons on show, the field's or the card's: {label: [x, y, w, h, on]}, in page px, the part that takes taps."""
    return {q[0]: q[1:] for q in (c['pad'] or c['box'])['buttons']} if c['pad'] or c['box'] and 'buttons' in c['box'] else {}


def click_page(pg, x, y, wait=60):
    pg.mouse.click(*at(pg, x, y)); pg.wait_for_timeout(wait)


def press(pg, label, wait=60):
    """Click one of the card's or the field's buttons by its name. False when it isn't there."""
    b = buttons(card(pg)).get(label)
    if b: click_page(pg, b[0] + b[2] / 2, b[1] + b[3] / 2, wait)
    return bool(b)


def field_at(pg, fx, fy):
    """A place on the open signing field, in shares of its box, to CSS px."""
    p = card(pg)['pad']
    return at(pg, p['x'] + fx * p['w'], p['y'] + fy * p['h'])


def strokes(pg, what=STROKES, steps=6):
    """Strokes on the open signing field, given in shares of its box."""
    for st in what:
        pg.mouse.move(*field_at(pg, *st[0])); pg.mouse.down()
        for q in st[1:]: pg.mouse.move(*field_at(pg, *q), steps=steps)
        pg.mouse.up()
    pg.wait_for_timeout(60)


def open_pad(pg, app=None):
    """A tap on the card's field (TAP TO SIGN, or the ink on it), and past the wait a double tap is dropped in."""
    f = card(pg)['box']['field']
    click_page(pg, f[0] + f[2] / 2, f[1] + f[3] / 2)
    if app: app.sync()
    pg.wait_for_timeout(WAIT)
    return card(pg)['view'] == 'pad'


def sign(pg, app=None, save=False, what=STROKES):
    """Written on the open signing field; SAVE there, or BACK to the card with the ink unsaved."""
    if not open_pad(pg, app): return False
    strokes(pg, what)
    press(pg, 'SAVE' if save else 'BACK')
    if app: app.sync()
    pg.wait_for_timeout(WAIT)
    return True


def bounds(ink):
    xs, ys = [p[0] for s in ink for p in s], [p[1] for s in ink for p in s]
    return min(xs), min(ys), max(xs), max(ys)


def shape(ink):
    """Width over height of what's written."""
    b = bounds(ink)
    return (b[2] - b[0]) / max(1e-6, b[3] - b[1])


class Touch:
    """Real touches, two fingers' worth, through the browser's input (Input.dispatchTouchEvent)."""
    def __init__(self, pg):
        self.c, self.on = pg.context.new_cdp_session(pg), {}

    def send(self, kind):
        self.c.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': p[0], 'y': p[1], 'id': i} for i, p in self.on.items()]})

    def down(self, i, p): self.on[i] = p; self.send('touchStart')
    def move(self, i, p): self.on[i] = p; self.send('touchMove')
    def up(self, i): self.on.pop(i); self.send('touchMove' if self.on else 'touchEnd')   # touchEnd lifts every finger; a point left out, its own
    def cancel(self): self.on.clear(); self.send('touchCancel')
    def tap(self, i, p): self.down(i, p); self.up(i)


# ---------------------------------------------------------------- the app's side
class App:
    """MainActivity's side of the panel, the box and the signing field, in one layout (mode), each with its window's or its
    second display's size:
      second    a second display: the page fills it
      single    SINGLE SCREEN: the slide-in panel
      side      the Link panel beside the game on one screen
      lr, tb    SPLIT, with HINGE GAP in dp (gap)
      hinge     a Duo spanned over both screens (gap: the hinge in px)
      overlay   Link over the game (the pause menu's LINK SCREEN), the whole window
      link      Shantae Link: no app side, the page fills the screen"""
    def __init__(self, pg, mode, win, dpr, gap=0, sizes=None):
        self.pg, self.mode, self.win, self.dpr, self.gap, self.sizes = pg, mode, win, dpr, gap, sizes
        self.open = False                          # SINGLE SCREEN's panel: the player opens it (set_panel(True))
        self.overlay = mode == 'overlay'
        self.compact = self.full = self.menu = False
        self.log, self.size = [], None
        self.fit()

    def rect(self):
        """DualLayout.compute: the Link pane's size in px."""
        W, H = self.win
        if self.mode == 'single':
            pw, cw, ch = self.sizes[self.win]
            return (W, H) if self.full else (cw, ch) if self.compact else (pw, H)
        if self.mode in ('second', 'link', 'overlay'): return W, H
        if self.mode == 'hinge': return (W - self.gap) // 2, H            # its own screen, the hinge between
        if self.full and (self.mode == 'side' or not self.gap): return W, H
        if self.mode == 'side': return W - min(int(H * 1.36 + 0.5), W * 2 // 3), H
        g = int(self.gap * self.dpr + 0.5)
        return (W - (W + g) // 2, H) if self.mode == 'lr' else (W, H - (H + g) // 2)

    def fit(self):
        s = self.rect()
        if s != self.size:
            self.size = s
            self.pg.set_viewport_size({'width': max(1, round(s[0] / self.dpr)), 'height': max(1, round(s[1] / self.dpr))})
            self.pg.wait_for_timeout(60)

    def visible(self):
        """linkVisibleSomewhere()."""
        return self.open if self.mode == 'single' else self.overlay if self.mode == 'overlay' else True

    def js(self, fn, arg=''): self.pg.evaluate('window.%s && %s(%s)' % (fn, fn, arg))

    def set_panel(self, on):
        if on and (self.mode != 'single' or self.menu or self.full): return
        if not on and (self.compact or self.full and self.mode == 'single'):
            box = self.compact
            self.compact = self.full = False
            if box: self.js('onPanelShut')
        if self.open != on: self.js('onPanel', 'true' if on else 'false')
        self.open = on

    def set_compact(self, on):
        v = on and self.mode == 'single' and self.open
        if self.compact == v and not self.full: return
        self.compact, self.full = v, False

    def set_full(self, on):
        if on and (self.menu or not self.visible()): self.js('onPadShut'); return
        self.full = on

    def drop_full(self):
        if self.full: self.full = False; self.js('onPadShut')

    def sync(self):
        """Every call the page made since, done in turn as the UI thread would. Gives them."""
        new = self.pg.evaluate('window.__calls ? window.__calls.splice(0) : []')
        for c in new:
            what, on = c.split(' '); on = on == 'true'
            {'panel': self.set_panel, 'compact': self.set_compact, 'full': self.set_full}[what](on)
        self.log += new
        self.fit()
        return new

    def step_back(self):
        """MainActivity.stepBack: the controller's BACK or PAUSE MENU. Gives the step it took."""
        if self.full: self.drop_full(); r = 'fold'
        elif self.overlay and self.mode == 'overlay': self.overlay = False; r = 'overlay'
        elif self.open: self.set_panel(False); r = 'shut'
        else: self.open_menu(); r = 'menu'
        self.sync()
        return r

    def open_menu(self):
        self.drop_full(); self.set_panel(False); self.menu = True
        self.pg.evaluate('window.__paused = true')
        self.sync()

    def close_menu(self):
        self.menu = False
        self.pg.evaluate('window.__paused = false')
