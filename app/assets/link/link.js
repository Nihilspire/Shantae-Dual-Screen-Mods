/* link.js - Shantae Link: the companion screen of Shantae Dual. Reads the game's RAM through window.Native
 * (MainActivity.LinkBridge) and draws in the game's own font and text-box frames from the player's ROM.
 * Item, stone and talisman icons are built from the player's ROM (the inventory screen's tilesets and palettes),
 * so nothing from the game ships with the app. */
(function () {
  'use strict';
  var G = GbGfx, S = Shantae;
  var N = window.Native || null;
  var DUAL = !!(N && N.dual);
  var RA = !!(N && N.ra);                    // Shantae Link: the game runs in RetroArch (linkapp/ra.js builds Native)
  var LOOK = window.SdScreen || null, plain = false;   // SCREEN LOOK (0.70, screen.js): Shantae Dual's setting (Shantae Link has none, so it stays off there); plain: what was just drawn goes without it
  if (LOOK && N && N.screen) LOOK.set(N.screen());
  window.onScreen = function (v) { if (LOOK) { LOOK.set(v); draw(); } };      // the setting changed, in the pause menu or the launcher
  var cv = document.getElementById('c'), ctx = cv.getContext('2d');
  var W = 256, H = 240, layout = {}, tabs = [], tab = 'status', buttons = [];
  var st = null, tickN = 0, signs = null;
  var store = window.localStorage || { getItem: function () { return null; }, setItem: function () {} };
  function load(k, d) { try { var v = JSON.parse(store.getItem(k)); return v == null ? d : v; } catch (e) { return d; } }
  function save(k, v) { try { store.setItem(k, JSON.stringify(v)); } catch (e) {} }
  var C = { white: '#f8f0e0', ink: '#f8e070', red: '#e0584a', dred: '#702830', purple: '#b070e8', dpurple: '#3a1858',
            gold: '#f8c048', grey: '#887898', lgrey: '#c8b8d8', green: '#78e098', teal: '#68d8f0', sel: '#5a2a78',
            heart: '#f85878', heart0: '#5a3048', gem: '#78e0f8', sky: '#58a8f8', night: '#4838a8', sun: '#f8d048', moon: '#f8f0c0' };
  var BOX = S.FONT_FRAME;
  window.onAssets = function () { draw(); };

  // ------------------------------------------------------------------ ROM data (font, signposts)
  function loadRom() {
    if (!N) return;
    if (!G.hasFont()) { var f = G.b64(N.font ? N.font() : ''); if (f.length >= 0x800) G.setFont(f); }
    if (!signs && N.rom) {
      var t = G.b64(N.rom(0xA5F00, 0x600)), s = '';
      for (var i = 0; i < t.length; i++) s += t[i] >= 32 && t[i] < 127 ? String.fromCharCode(t[i]) : '|';
      var re = /Welcome to (?:the )?([A-Za-z\- ]+?)\.\s+West:\s*([A-Za-z\- ]+?),\s*East:\s*([A-Za-z\- ]+?)\|/g, m, list = [];
      while ((m = re.exec(s))) list.push({ name: tidy(m[1]), west: tidy(m[2]), east: tidy(m[3]) });
      if (list.length) signs = order(list);
    }
  }
  function tidy(s) { return s.replace(/- /g, '-').replace(/\s+/g, ' ').trim().toUpperCase(); }
  /** Follow East links into one chain (the overworld is a ring); signs that don't link go at the end. */
  function order(list) {
    var by = {}; list.forEach(function (s) { by[s.name] = s; });
    var start = list[0], out = [], seen = {};
    // walk back west as far as the signs go, so the chain starts at an end of the ring
    for (var k = 0; k < list.length && by[start.west] && !seen[start.west]; k++) { seen[start.name] = 1; start = by[start.west]; }
    seen = {};
    for (var s = start; s && !seen[s.name]; s = by[s.east]) { seen[s.name] = 1; out.push(s); }
    list.forEach(function (s) { if (!seen[s.name]) out.push(s); });
    return out;
  }

  // ------------------------------------------------------------------ icons, built from the ROM (0.31)
  // The inventory screen's tilesets are LZSS in the ROM (7A:6515 for VRAM bank 0, 7A:7113 for bank 1, $1800 each) and
  // its BG palettes sit there as loaded (7A:7C30, 64 bytes). Each icon is 2x2 tiles of that screen's BG map: tile,
  // CGB attribute, in map order (tiles are $8800-addressed). So every icon is there from the first boot, owned or not;
  // 0.17-0.30 copied them from VRAM the first time the in-game inventory was open.
  var ICON_MAP = {
    item0: '800C810CB00CB10C', item1: '0002010230023102', item2: '0A0F1E071A0F5C07', item3: 'FE07FF07D80CD90C',
    item4: '0402050214021502', item5: 'A40CA50CB40CB50C', item6: '2202230232023302', item7: 'A00FA10FA20FA22F',
    item8: '820C830CB20CB30C', item9: '3F07AF074F07BF07', item10: 'A60CA70CB60CB70C', item11: '020F030F120F130F',
    stone0: 'A400A500B400B500', stone1: '2603270336033703', stone2: 'A80EA90EB80EB90E', stone3: 'A200A300B200B300',
    tal0: '2806290638062E06', tal1: 'A600A700B600B700', tal2: '0803082318031823', tal3: '8600870096009700',
    squid: '8000802090009020', firefly: 'C606C626D606D626' };
  var icons = null;
  try { store.removeItem('sd.icons2'); store.removeItem('sd.icons'); } catch (e) {}
  function lzss(s, n) {              // Okumura LZSS: 4 KB ring of spaces from $FEE, flags LSB first, 1 = literal
    var ring = new Uint8Array(4096), r = 0xFEE, out = new Uint8Array(n), o = 0, p = 0, c, j;
    for (j = 0; j < 4096; j++) ring[j] = 32;
    while (o < n && p < s.length) {
      for (var f = s[p++], b = 0; b < 8 && o < n; b++, f >>= 1) {
        if (f & 1) { c = s[p++]; out[o++] = c; ring[r] = c; r = (r + 1) & 0xFFF; continue; }
        var lo = s[p++], hi = s[p++], pos = lo | (hi & 0xF0) << 4, k = (hi & 15) + 3;
        for (j = 0; j < k && o < n; j++) { c = ring[(pos + j) & 0xFFF]; out[o++] = c; ring[r] = c; r = (r + 1) & 0xFFF; }
      }
    }
    return out;
  }
  function iconCanvas(bank, pal, e) {
    var c = document.createElement('canvas'); c.width = 16; c.height = 16;
    var x = c.getContext('2d');
    for (var k = 0; k < 4; k++) {
      var t = parseInt(e.substr(k * 4, 2), 16), at = parseInt(e.substr(k * 4 + 2, 2), 16), p = at & 7, cols = [];
      var px = G.decode(bank[at >> 3 & 1], (t < 128 ? 256 + t : t) * 16);
      for (var q = 0; q < 4; q++) cols.push(G.cgb(pal[p * 8 + q * 2], pal[p * 8 + q * 2 + 1]));
      G.drawTile(x, px, (k & 1) * 8, (k >> 1) * 8, cols, !!(at & 0x20), !!(at & 0x40));
    }
    // the inventory panel colour behind some icons: clear it when it fills the corners
    var d = x.getImageData(0, 0, 16, 16), px2 = d.data, key = function (i) { return px2[i * 4] + ',' + px2[i * 4 + 1] + ',' + px2[i * 4 + 2] + ',' + px2[i * 4 + 3]; };
    var corners = [0, 15, 240, 255].map(key), bg = corners[0];
    var lum = px2[0] * 0.3 + px2[1] * 0.59 + px2[2] * 0.11;
    if (px2[3] && lum > 96 && corners.filter(function (k) { return k === bg; }).length >= 3) {
      for (var i = 0; i < 256; i++) if (key(i) === bg) px2[i * 4 + 3] = 0;
      x.putImageData(d, 0, 0);
    }
    return c;
  }
  function buildIcons() {
    if (icons || !N || !N.rom) return;
    var s0 = G.b64(N.rom(0x1EA515, 0xC00)), s1 = G.b64(N.rom(0x1EB113, 0xAE0)), pal = G.b64(N.rom(0x1EBC30, 64));
    if (s0.length < 0xC00 || s1.length < 0xAE0 || pal.length < 64) return;     // no ROM yet (Shantae Link: PICK ROM)
    var bank = [lzss(s0, 0x1800), lzss(s1, 0x1800)];
    icons = {};
    for (var k in ICON_MAP) icons[k] = iconCanvas(bank, pal, ICON_MAP[k]);
    try { figure = buildFigure(bank, pal); } catch (e) { figure = null; }
  }
  function iconImage(key) { return icons && icons[key] || null; }

  // ------------------------------------------------------------------ the game's logo, from the ROM (0.65, the quiet screen)
  // The logo as the title screen shows it (SHANTAE-RAM.md "Title screen"), the top 6 rows of the picture:
  //  - the BG: a 20 x 18 map of (tile, attribute) at 0x342B85 and its palettes at 0x34221C. The letters are the palette-1
  //    cells (bank 0, no flips). The title draws its BG with signed tile numbers (LCDC bit 4 off, the $8800 mode), so tile t
  //    is at $9000 + 16t: 0x1000 + 16t in the bank-0 tileset, LZSS at 0x3417D6, which the game unpacks to $8000.
  //  - 18 sprites, 8 x 16, the letters' highlights: the game switches sprites on at the top of the frame (LCDC reads OBJ off
  //    at the frame's end). Their palettes are at 0x3773B4 and their tiles in the raw runs after them in bank $DD (tile t at
  //    0x377475 + 16t below $10, 0x377502 + 16t below $24); the title's scripts put them at the same spots on every frame
  //    (LOGO_SPR: OAM y, x, tile, attribute, from the driver).
  // The red backdrop (the cells of palettes 0 and 5) is keyed away: a flood fill from those cells over their palettes' reds.
  // What's left is the logo, cut to its ink: 1887 pixels, 119 x 40. Built against the driver's title, pixel for pixel.
  var LOGO_SPR = [[28, 127, 1, 10], [28, 111, 3, 10], [28, 95, 5, 10], [28, 80, 7, 10], [28, 72, 9, 10], [19, 50, 11, 10], [16, 33, 13, 10],
                  [16, 25, 15, 10], [47, 134, 17, 8], [47, 126, 19, 8], [47, 116, 21, 8], [47, 66, 23, 8], [47, 51, 25, 8], [47, 43, 27, 8],
                  [47, 35, 29, 8], [47, 27, 31, 8], [47, 78, 33, 8], [47, 107, 35, 8]];
  var logo = null, logoTried = false;
  function buildLogo() {
    if (logo || logoTried || !N || !N.rom) return;
    var map = G.b64(N.rom(0x342B85, 240)), pal = G.b64(N.rom(0x34221C, 64)), src = G.b64(N.rom(0x3417D6, 0xA10)), blk = G.b64(N.rom(0x3773B4, 0x390));
    if (map.length < 240 || pal.length < 64 || src.length < 0xA10 || blk.length < 0x390) return;      // no ROM yet
    logoTried = true;
    var set0 = lzss(src, 0x1550), BW = 160, BH = 48, rgb = new Int32Array(BW * BH), seen = new Uint8Array(BW * BH), back = {}, queue = [];
    function bits(T, a, x, y) { return (T[a + 2 * y] >> (7 - x) & 1) | (T[a + 2 * y + 1] >> (7 - x) & 1) << 1; }
    function colour(P, p, q) { return P[p * 8 + q * 2] | P[p * 8 + q * 2 + 1] << 8; }   // blk starts with the sprites' palettes
    for (var q0 = 0; q0 < 4; q0++) { back[colour(pal, 0, q0)] = 1; back[colour(pal, 5, q0)] = 1; }
    for (var y = 0; y < BH; y++) for (var x = 0; x < BW; x++) {
      var k = y * BW + x, o = 2 * ((y >> 3) * 20 + (x >> 3)), t = map[o], at = map[o + 1], c = -1;
      for (var s = 0; s < LOGO_SPR.length && c < 0; s++) {        // the first sprite in OAM order with ink here (none overlap)
        var e = LOGO_SPR[s], X = x - e[1] + 8, Y = y - e[0] + 16;
        if (X < 0 || X > 7 || Y < 0 || Y > 15) continue;
        var tt = (e[2] & 0xFE) | (Y >> 3), v = bits(blk, tt < 0x10 ? 0xC1 + 16 * tt : 0x14E + 16 * tt, X, Y & 7);
        if (v) c = colour(blk, e[3] & 7, v);
      }
      if (c >= 0) rgb[k] = c;                                       // over the BG: no cell here has BG priority
      else if ((at & 7) === 1) rgb[k] = colour(pal, 1, bits(set0, 0x1000 + 16 * t, x & 7, y & 7));
      else { seen[k] = 1; queue.push(k); }                          // the backdrop
    }
    for (var qi = 0; qi < queue.length; qi++) {
      var k1 = queue[qi], x1 = k1 % BW, y1 = (k1 - x1) / BW;
      for (var d = 0; d < 4; d++) {
        var u = x1 + (d === 0 ? 1 : d === 1 ? -1 : 0), w = y1 + (d === 2 ? 1 : d === 3 ? -1 : 0), n = w * BW + u;
        if (u < 0 || w < 0 || u >= BW || w >= BH || seen[n] || !back[rgb[n]]) continue;
        seen[n] = 1; queue.push(n);
      }
    }
    var x0 = BW, y0 = BH, xe = -1, ye = -1, ink = 0;
    for (var k2 = 0; k2 < BW * BH; k2++) if (!seen[k2]) {
      var x2 = k2 % BW, y2 = (k2 - x2) / BW; ink++;
      if (x2 < x0) x0 = x2; if (x2 > xe) xe = x2; if (y2 < y0) y0 = y2; if (y2 > ye) ye = y2;
    }
    if (ink < 500) return;                                          // not Shantae's title (a bad dump): the name instead
    var cv2 = document.createElement('canvas'); cv2.width = xe - x0 + 1; cv2.height = ye - y0 + 1;
    var c2 = cv2.getContext('2d'), im = c2.createImageData(cv2.width, cv2.height);
    for (var yy = y0; yy <= ye; yy++) for (var xx = x0; xx <= xe; xx++) {
      var kk = yy * BW + xx, o2 = ((yy - y0) * cv2.width + xx - x0) * 4, cc = rgb[kk];
      if (seen[kk]) continue;
      im.data[o2] = (cc & 31) * 255 / 31 | 0; im.data[o2 + 1] = (cc >> 5 & 31) * 255 / 31 | 0; im.data[o2 + 2] = (cc >> 10 & 31) * 255 / 31 | 0; im.data[o2 + 3] = 255;
    }
    c2.putImageData(im, 0, 0);
    logo = { img: cv2, w: cv2.width, h: cv2.height, ink: ink };
  }
  // ------------------------------------------------------------------ Shantae as the inventory draws her (0.32)
  // 0.16-0.27 cut her from the extracted inventory screen; now all from the ROM. The inventory's BG map is 20x18
  // (tile, attribute) words at 7A:7C72 (after "14 12", right behind its palettes); the left panel, columns 1-9 and
  // rows 1-17, is her backdrop. Her sprites are object cels in bank 7B (the menu's nodes 0-6): body, two of face and
  // hair, and one per Fighter's Gear piece; OBJ palettes at 7B:427A. A cel's sprites sit at screen (dx, dy - 24).
  // Drawn as the game stacks them (lower OAM first = on top): body, gear (boot, cuff, sash, tiara), then face and hair.
  var FIG = { body: 0x42BA, boot: 0x47DF, cuff: 0x4768, sash: 0x46CB, tiara: 0x462E, face: [0x44F9, 0x48EE] };
  var figure = null;
  function buildFigure(bank, bgp) {
    var map = G.b64(N.rom(0x1EBC70, 2 + 720)), opal = G.b64(N.rom(0x1EC27A, 64)), B = G.b64(N.rom(0x7B * 0x4000, 0x4000));
    if (map[0] !== 20 || map[1] !== 18 || opal.length < 64 || B.length < 0x4000) return null;
    function canvas() { var c = document.createElement('canvas'); c.width = 72; c.height = 136; return c; }
    function cols(pal, p, see0) { var a = []; for (var q = 0; q < 4; q++) a.push(q || see0 ? G.cgb(pal[p * 8 + q * 2], pal[p * 8 + q * 2 + 1]) : null); return a; }
    var body = canvas(), bx = body.getContext('2d');
    for (var r = 1; r < 18; r++) for (var c = 1; c < 10; c++) {
      var o = 2 + 2 * (r * 20 + c), t = map[o], at = map[o + 1];
      G.drawTile(bx, G.decode(bank[at >> 3 & 1], (t < 128 ? 256 + t : t) * 16), (c - 1) * 8, (r - 1) * 8, cols(bgp, at & 7, true), !!(at & 0x20), !!(at & 0x40));
    }
    bx.fillStyle = '#000'; bx.fillRect(0, 112, 16, 24); bx.fillRect(0, 127, 72, 9);   // the menu's B button corner and the bar under her feet
    function w16(a) { return B[a - 0x4000] | B[a - 0x3FFF] << 8; }
    function cel(cp, x) {
      var lp = w16(cp), tb = w16(cp + 8), n = B[lp + 0x20 - 0x4000];
      for (var k = 0; k < n; k++) {
        var e = lp + 0x23 + 3 * k - 0x4000, dy = B[e], dx = B[e + 1], at = B[e + 2], cl = cols(opal, at & 7, false);
        for (var h = 0; h < 2; h++)
          G.drawTile(x, G.decode(B, tb + 1 + (2 * k + h) * 16 - 0x4000), dx - 8, dy - 32 + ((at & 0x40) ? 1 - h : h) * 8, cl, !!(at & 0x20), !!(at & 0x40));
      }
    }
    cel(FIG.body, bx);
    var f = { body: body, top: canvas() };
    ['boot', 'cuff', 'sash', 'tiara'].forEach(function (g) { f[g] = canvas(); cel(FIG[g], f[g].getContext('2d')); });
    FIG.face.forEach(function (cp) { cel(cp, f.top.getContext('2d')); });
    return f;
  }
  window.ShantaeIcons = { get: iconImage, keys: function () { return Object.keys(ICON_MAP); } };   // tests/icontest.py

  // ------------------------------------------------------------------ layout
  // LINK BUTTONS (0.48, Dual's SETTINGS > SCREENS): for small screens, BIG 1.5 (LARGE) or 2 (LARGER) makes the tab bar
  // that much taller with the gear, the note and FF as cells in it, the dance list's rows taller (over the whole page,
  // dragged when they don't all fit), PROGRESS's views taller, and lets a small button take a tap just outside it.
  // BIG 1 (NORMAL) draws as before. Dual answers N.buttons() (percent); elsewhere the page's own 'sd.buttons'.
  var BIG = 1, DP = 1;                                     // DP (0.67): page pixels in a dp, for the signing field's buttons and pen
  function readBig() {
    var v = 100;
    try { v = +(DUAL && N.buttons ? N.buttons() : load('sd.buttons', 100)); } catch (e) {}
    BIG = v >= 200 ? 2 : v >= 150 ? 1.5 : 1;
  }
  function resize() {
    readBig();
    var r = innerWidth / Math.max(1, innerHeight);
    var inPanel = !!(DUAL && N.panelOn && N.panelOn());
    if (compact && !inPanel) compact = false;               // 0.65: the small end card is SINGLE SCREEN's; elsewhere it's full size
    if (inPanel) {                                           // SINGLE SCREEN's panel: whole screen pixels per page pixel, so the font stays even
      var d = window.devicePixelRatio || 1, pw = Math.round(innerWidth * d), ph = Math.round(innerHeight * d);
      var n = Math.max(1, Math.min(Math.floor(ph / 240), Math.floor(pw / 256)));
      W = Math.floor(pw / n); H = Math.floor(ph / n); DP = d / n;
      cv.style.width = (W * n / d) + 'px'; cv.style.height = (H * n / d) + 'px';
    } else {
      cv.style.width = cv.style.height = '';
      if (r >= 1.3) { H = 240; W = Math.round(240 * r); } else { W = 256; H = Math.round(256 / r); }
      DP = H / Math.max(1, innerHeight);
    }
    if (cv.width !== W || cv.height !== H) signing = null;  // 0.67: a stroke ends with the size it was written at
    cv.width = W; cv.height = H; ctx.imageSmoothingEnabled = false;
    var tabH = Math.round(16 * BIG);
    layout.tabY = H - tabH;
    if (W >= 400) {                        // landscape: status always on the left, tabs on the right
      layout.side = { x: 4, y: 4, w: 168, h: H - 8 };
      layout.pane = { x: 176, y: 4, w: W - 180, h: H - tabH - 8 };
      layout.tabX = 176;
      tabs = ['world', 'list'];                          // OPTIONS: the gear (0.14); DANCES: pops up on Select (0.15)
    } else {
      layout.side = null;
      layout.pane = { x: 4, y: 4, w: W - 8, h: H - tabH - 8 };
      layout.tabX = 0;
      tabs = ['status', 'world', 'list'];
    }
    if (tab === 'dances') tab = 'world';
    draw();
  }
  addEventListener('resize', resize);
  window.onLayout = resize;

  // ------------------------------------------------------------------ polling
  // Freeze report (Shantae Link 0.9, as Xenogears Link): the app keeps the stage the page was last in if it stops for 4 s
  function stage(s) { if (N && N.beat) N.beat(s); }
  var hangMsg = N && N.lastHang ? N.lastHang() : '';
  function tick() {
    tickN++;
    stage('rom'); loadRom();
    stage('read');
    var hex = N && N.running && N.running() ? N.mem(S.SPEC) : '';
    st = hex && hex.length >= 2 * S.SPEC_LEN ? S.parse(hex) : null;
    trackStats(); readBoss(); readCredits(); shopTick(); quietTick(); tourTick();
    stage('monsters');
    if (st && window.ShantaeMonsters && N && N.rom) ShantaeMonsters.update(N, st);
    if (st && window.ShantaeMap && ShantaeMap.setNight) { ShantaeMap.setNight(st.night, ((st.night ? 0x10000 : 0x8000) - st.time) / 4); if (ShantaeMap.setCaravan) ShantaeMap.setCaravan(st.caravan); }   // Link 0.15: the caravan
    stage('icons'); buildIcons();
    stage('map');
    if (window.ShantaeMap && (tab === 'world' && worldView === 'map' || tickN % 5 === 0)) ShantaeMap.update(N, !!st);   // every tick on the map; kept warm otherwise
    stage('draw'); draw();
    stage('idle');
  }
  window.onSession = window.onRom = function () {
    signs = null; logo = null; logoTried = false; if (window.ShantaeMap) ShantaeMap.reset(); loadRom();
    if (padOn) onPadShut(); else draw();                   // 0.67: a signing field left open in the launcher folds (the app didn't count it as open there)
  };
  window.onDev = function () { draw(); };

  // ------------------------------------------------------------------ drawing helpers
  function pad(n, w) { n = String(n); while (n.length < w) n = '0' + n; return n; }
  function mmss(frames) { var s = Math.max(0, Math.round(frames / 59.7275)); return Math.floor(s / 60) + ':' + pad(s % 60, 2); }
  /** Dual 0.59: s cut to n characters, a cut marked with "." as the map title's. */
  function fit(s, n) { s = String(s); if (s.length <= n) return s; if (n < 2) return s.substr(0, Math.max(0, n)); return s.substr(0, n - 1).replace(/\s+$/, '') + '.'; }
  /** A framed panel with a title; extra = [text, colour] drawn after the title (the map's dusk/dawn timer). */
  function panel(x, y, w, h, title, extra) {
    // extra = [text, colour, icon(ctx, x, y) or null, tap fn or null]: drawn after the title (the map's dusk/dawn timer:
    // 0.24 a sun/moon icon before it, and a tap on it opens the night card)
    var tw = Math.floor(w / 8), th = Math.floor(h / 8), ex = extra && extra[0] ? extra[0] : '', ic = extra && extra[2], gap = ic ? 24 : 16;
    var tx = x + 12 + (title ? title.length * 8 : 0), ty = y;
    G.frame(ctx, x, y, tw, th, BOX);
    if (title) { ctx.fillStyle = '#000'; ctx.fillRect(x + 10, y, title.length * 8 + (ex ? ex.length * 8 + gap : 0) + 4, 8); G.text(ctx, title, x + 12, y, C.gold); }
    if (ex) {
      if (ic) ic(ctx, tx + 8, ty);
      G.text(ctx, ex, tx + gap, ty, extra[1]);
      if (extra[3]) { tap(tx + 4, ty - 4, gap - 4 + ex.length * 8 + 4, 16, extra[3]); mark('timer', tx + 6, ty - 2, gap - 4 + ex.length * 8, 12); }
    }
    return { x: x + 10, y: y + 10, w: tw * 8 - 20, h: th * 8 - 20 };
  }
  /** 8x8 sun (day) / crescent moon (night) for the panel title's timer, drawn here. */
  var SUN = ['...#....', '.#.#.#..', '..###...', '#######.', '..###...', '.#.#.#..', '...#....', '........'];
  var MOON = ['..####..', '.###....', '###.....', '###.....', '###.....', '.###....', '..####..', '........'];
  function dayIcon(night, col) {
    return function (c, x, y) {
      var rows = night ? MOON : SUN; c.fillStyle = col;
      rows.forEach(function (r, j) { for (var i = 0; i < 8; i++) if (r[i] === '#') c.fillRect(x + i, y + j, 1, 1); });
    };
  }
  // ------------------------------------------------------------------ DANCES pop-up (0.15)
  // Select in play starts a dance, and the host calls onSelect(): the dance list pops up over the pane and closes once
  // Shantae moves (the dance ended, she transformed or warped), after 20 s, or on a tap. The note button by the gear
  // opens it by hand (closed by a tap). The DANCES tab is gone.
  var dancePop = null, danceScroll = 0;                 // danceScroll: LINK BUTTONS, how far the list is dragged
  window.onSelect = function () { if (!st || st.state !== 2) return; stats.dances++; statsDirty = true; dancePop = { t: Date.now(), x: st.x, y: st.y, map: st.map }; danceScroll = 0; draw(); };
  function danceTick() {
    if (!dancePop || dancePop.manual) return;
    var age = Date.now() - dancePop.t;
    if (!st || age > 20000 || st.map !== dancePop.map ||
        (age > 600 && (Math.abs(st.x - dancePop.x) > 3 || Math.abs(st.y - dancePop.y) > 3))) dancePop = null;
  }
  function drawDancePop() {
    if (BIG > 1) {                                       // LINK BUTTONS: over the whole page, so the taller rows fit
      var bw = Math.min(W - 8, 320), bx = Math.round((W - bw) / 2);
      ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(0, 0, W, H);
      var bp = panel(bx, 4, bw, H - 8, 'DANCES');
      tap(0, 0, W, H, function () { dancePop = null; }, function (dx, dy) { danceScroll -= dy; });   // a tap closes it, a drag scrolls
      drawDancesBig(bp);
      return;
    }
    var P = layout.pane, w = Math.min(P.w, 240), h = Math.min(P.h, 12 * 11 + 70), x = P.x + Math.round((P.w - w) / 2), y = P.y + 14;
    ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(P.x, P.y, P.w, P.h);
    var p = panel(x, y, w, h, 'DANCES');
    tap(P.x, P.y, P.w, P.h, function () { dancePop = null; });   // before the rows, so a row's tap wins (last one hit)
    drawDances(p);
  }
  // 0.33, Shantae Dual only: tap a learned dance and the app dances it. Select starts the beat; input k is taken when
  // pressed at frame 18 + 64k after it (a window of about 24 frames; SHANTAE-RAM.md "Dance timing"). N.input plays
  // the presses on the game's own frames, so fast-forward keeps the beat. Shantae Link can't press buttons.
  var DANCE_BITS = { U: 16, D: 32, L: 64, R: 128, A: 256, B: 1 }, autoDance = null;
  function canAutoDance() { return DUAL && N.input && st && st.state === 2; }
  function danceFor(i) {
    var keys = S.DANCES[i][1], seq = ['4:2'];
    for (var k = 0; k < keys.length; k++) seq.push('0:' + (k ? 61 : 18), DANCE_BITS[keys[k]] + ':3');
    N.input(seq.join(','));
    autoDance = { i: i, until: Date.now() + (20 + 64 * keys.length) * 17 };
    stats.dances++; statsDirty = true;                    // the host's onSelect only sees the player's own Select
    dancePop = null;
    if (N.panelOn && N.panelOn() && N.panel) N.panel(false);   // SINGLE SCREEN: out of the way, to watch the dance
  }
  var NOTE = ['....####', '....#..#', '....#..#', '....#..#', '..###.##', '.####.##', '.####...', '..##....'];
  /** A cell of the tab bar, drawn as the tabs and FF are (LINK BUTTONS puts the note and the gear there). */
  function barCell(x, y, w, h, on) {
    ctx.fillStyle = on ? C.sel : '#1a0c24'; ctx.fillRect(x + 1, y, w - 2, h);
    ctx.fillStyle = on ? C.gold : C.dred; ctx.fillRect(x + 1, y, w - 2, 1);
  }
  function noteButton(x, y, bw, bh, cell) {             // cell: LINK BUTTONS, a w x h tab-bar cell, the note at 2x
    var on = !!dancePop, s = cell ? 2 : 1; bw = bw || 16; bh = bh || 12;
    if (cell) barCell(x, y, bw, bh, on);
    else {
      ctx.fillStyle = on ? C.sel : '#1a0c24'; ctx.fillRect(x, y, bw, bh);
      if (on) { ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, bw - 1, bh - 1); }
    }
    ctx.fillStyle = on ? C.gold : C.lgrey;
    var gx = cell ? x + Math.floor((bw - 8 * s) / 2) : x + 4, gy = y + Math.floor((bh - 8 * s) / 2);
    NOTE.forEach(function (row, j) { for (var i = 0; i < 8; i++) if (row[i] === '#') ctx.fillRect(gx + i * s, gy + j * s, s, s); });
    var fn = function () { dancePop = dancePop ? null : { t: Date.now(), manual: true }; danceScroll = 0; };
    if (cell) tap(x, y, bw, bh, fn); else tap(x - 2, y - 2, bw + 4, bh + 6, fn);
    mark('note', x, y, bw, bh);
  }
  /** OPTIONS as a gear at the panel's top right (0.14); tap again to go back to the tab you were on. */
  var GEAR = ['....##....', '.#.####.#.', '.########.', '..##..##..', '###....###', '###....###', '..##..##..', '.########.', '.#.####.#.', '....##....'];
  var lastTab = 'world';
  function gearButton(x, y, bw, bh, cell) {             // cell: LINK BUTTONS, a w x h cell, the gear at 2x
    var on = tab === 'options', s = cell ? 2 : 1; bw = bw || 16; bh = bh || 12;
    if (cell) barCell(x, y, bw, bh, on);
    else {
      ctx.fillStyle = on ? C.sel : '#1a0c24'; ctx.fillRect(x, y, bw, bh);
      if (on) { ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, bw - 1, bh - 1); }
    }
    ctx.fillStyle = on ? C.gold : C.lgrey;
    var gx = cell ? x + Math.floor((bw - 10 * s) / 2) : x + 3, gy = y + Math.floor((bh - 10 * s) / 2);
    GEAR.forEach(function (row, j) { for (var i = 0; i < 10; i++) if (row[i] === '#') ctx.fillRect(gx + i * s, gy + j * s, s, s); });
    var fn = function () {
      if (tab === 'options') tab = tabs.indexOf(lastTab) >= 0 ? lastTab : tabs[0];
      else { lastTab = tab; tab = 'options'; }
      save('sd.tab', tab);
    };
    if (cell) tap(x, y, bw, bh, fn); else tap(x - 4, y - 2, bw + 8, bh + 6, fn);
    mark('gear', x, y, bw, bh);
  }
  function heartsRow(x, y, cur, max, perRow) {
    var n = Math.ceil(max / 4);
    for (var i = 0; i < n; i++) {
      var hx = x + (i % perRow) * 9, hy = y + Math.floor(i / perRow) * 9, fill = Math.max(0, Math.min(4, cur - i * 4));
      G.glyph(ctx, G.ICON.HEART0, hx, hy, C.heart0, C.heart0);
      if (fill > 0) {                                   // quarter hearts: clip the full heart from the left
        ctx.save(); ctx.beginPath(); ctx.rect(hx, hy, fill * 2, 8); ctx.clip();
        G.glyph(ctx, G.ICON.HEART, hx, hy, C.heart, '#f8a8b8'); ctx.restore();
      }
    }
    return Math.ceil(n / perRow) * 9;
  }
  function dot(x, y, on, col) { ctx.fillStyle = on ? col : '#2a1838'; ctx.fillRect(x, y, 6, 6); if (on) { ctx.fillStyle = '#fff'; ctx.fillRect(x + 1, y + 1, 1, 1); } }
  function sunMoon(x, y, night, frac) {                // 12x12 day/night dial drawn here (no game art)
    ctx.fillStyle = night ? '#1a1048' : '#285898'; ctx.fillRect(x, y, 14, 14);
    ctx.fillStyle = night ? C.moon : C.sun;
    for (var dy = -4; dy <= 4; dy++) { var w = Math.round(Math.sqrt(16 - dy * dy)); ctx.fillRect(x + 7 - w, y + 7 + dy, w * 2, 1); }
    if (night) { ctx.fillStyle = '#1a1048'; for (dy = -4; dy <= 3; dy++) { w = Math.round(Math.sqrt(12 - dy * dy)); ctx.fillRect(x + 9 - w, y + 6 + dy, w * 2, 1); } }
    ctx.fillStyle = '#000'; ctx.fillRect(x, y + 15, 14, 2);
    ctx.fillStyle = night ? C.purple : C.gold; ctx.fillRect(x, y + 15, Math.round(14 * frac), 2);
  }
  function arrow(x, y, k, col) {                       // dance inputs, 8x8, drawn here
    ctx.fillStyle = col;
    var P = { U: [[3, 1, 2, 1], [2, 2, 4, 1], [1, 3, 6, 1], [3, 4, 2, 3]], D: [[3, 1, 2, 3], [1, 4, 6, 1], [2, 5, 4, 1], [3, 6, 2, 1]],
              L: [[1, 3, 1, 2], [2, 2, 1, 4], [3, 1, 1, 6], [4, 3, 3, 2]], R: [[6, 3, 1, 2], [5, 2, 1, 4], [4, 1, 1, 6], [1, 3, 3, 2]] }[k];
    if (P) { P.forEach(function (r) { ctx.fillRect(x + r[0], y + r[1], r[2], r[3]); }); return; }
    G.text(ctx, k, x, y, col);
  }
  function tap(x, y, w, h, fn, drag) { buttons.push({ x: x, y: y, w: w, h: h, fn: fn, drag: drag }); }

  // ------------------------------------------------------------------ SHANTAE (status + items in one; tap an item to equip)
  var itemMsg = '', itemMsgT = 0;
  function drawStatus(p) {
    var x = p.x, y = p.y, w = p.w;
    if (!st) return;
    if (figure && w >= 140 && p.h >= 168) return drawStatusFigure(p, figure);
    // hearts, and gems on the right
    var gx = x + w - 34;
    G.glyph(ctx, G.ICON.GEM, gx, y, C.gem, '#3878a8'); G.text(ctx, pad(Math.min(999, st.gems), 3), gx + 10, y, C.white);
    y += 2 + heartsRow(x, y, st.hearts, st.maxHearts, Math.max(5, Math.floor((w - 40) / 9)));
    // day / night: dial + time to the change
    var t = st.time, night = st.night, left = ((night ? 0x10000 : 0x8000) - t) / 4;
    sunMoon(x, y + 1, night, (t & 0x7FFF) / 0x8000);
    G.text(ctx, (night ? 'DAWN IN ' : 'DUSK IN ') + mmss(left), x + 18, y + 5, night ? C.purple : C.gold);
    y += 22;
    // the 12 items: icon + count, tap to equip; the equipped one is lit and named below
    var cols = w >= 200 ? 6 : 4, cw = Math.floor(w / cols), side = cw >= 34, ch = side ? 20 : 28;
    mark('items', x, y, cols * cw - 2, Math.ceil(12 / cols) * ch - 2);
    for (var i = 0; i < 12; i++) {
      var ix = x + (i % cols) * cw, iy = y + Math.floor(i / cols) * ch, n = st.items[i], on = i === st.equipped;
      if (on) { ctx.fillStyle = C.sel; ctx.fillRect(ix, iy, cw - 2, ch - 2); }
      var im = iconImage('item' + i);
      if (im) { ctx.globalAlpha = n ? 1 : 0.25; ctx.drawImage(im, ix + 1, iy + 1); ctx.globalAlpha = 1; }
      else { ctx.fillStyle = n ? C.dpurple : '#1a0c24'; ctx.fillRect(ix + 1, iy + 1, 16, 16); G.textC(ctx, String(i + 1), ix + 9, iy + 5, n ? C.ink : C.grey); }
      if (n) G.text(ctx, String(Math.min(99, n)), side ? ix + 19 : ix + 1, side ? iy + 5 : iy + 18, on ? C.gold : C.white);
      (function (idx, cnt) { tap(ix, iy, cw - 2, ch - 2, function () {
        if (!cnt) { itemMsg = 'NONE LEFT'; itemMsgT = tickN + 20; return; }
        if (N && N.equip && N.equip(idx)) { itemMsg = ''; itemMsgT = 0; }
      }); })(i, n);
    }
    y += Math.ceil(12 / cols) * ch + 1;
    var e = st.equipped < 12 && st.items[st.equipped] > 0 ? st.equipped : -1, maxc = Math.floor(w / 8);
    if (itemMsgT > tickN) G.text(ctx, itemMsg, x, y, C.red);
    else if (e >= 0) { G.text(ctx, S.ITEMS[e], x, y, C.gold); var note = S.ITEM_NOTE[e].toUpperCase();
      if (S.ITEMS[e].length + 3 + note.length <= maxc) G.text(ctx, '- ' + note, x + (S.ITEMS[e].length + 1) * 8, y, C.lgrey); }
    else G.text(ctx, 'TAP AN ITEM TO EQUIP', x, y, C.grey);
    y += 13;
    // stones and talismans in one row, then Fighter's Gear (lit once bought)
    for (i = 0; i < 4; i++) iconOrDot('stone' + i, st.stones[i], x + i * 17, y, C.teal);
    for (i = 0; i < 4; i++) iconOrDot('tal' + i, st.talismans[i], x + 72 + i * 17, y, C.ink);
    y += 19;
    var gx2 = x, gap = Math.max(4, Math.floor((w - 136) / 3));         // BOOT SASH CUFF TIARA = 136 px of text
    S.GEAR.forEach(function (g) { G.text(ctx, g[0], gx2, y, st.gear[S.GEAR.indexOf(g)] ? C.white : '#4a3858'); gx2 += g[0].length * 8 + gap; });
    y += 13;
    // only what matters right now: squids to hand in
    if (st.squids > 0 && y + 8 <= p.y + p.h) G.text(ctx, (w >= 180 ? 'SQUIDS TO HAND IN ' : 'SQUIDS HELD ') + Math.min(99, st.squids), x, y, C.teal);
  }
  /** A framed 18 px slot with the game's icon: full colour when owned, a faint silhouette when not (0.17: the tab
   *  read as empty early in the game, when nothing is owned yet). */
  function slotIcon(key, have, x, y, col) {
    ctx.fillStyle = have ? C.dpurple : '#140a1e'; ctx.fillRect(x, y, 18, 18);
    ctx.strokeStyle = have ? C.lgrey : '#3a2a4e'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, 17, 17);
    var im = iconImage(key);
    if (im) { ctx.globalAlpha = have ? 1 : 0.3; ctx.drawImage(im, x + 1, y + 1); ctx.globalAlpha = 1; }
    else if (have) { ctx.fillStyle = col; ctx.fillRect(x + 4, y + 4, 10, 10); }
  }

  /** SHANTAE with the figure: hearts and gems, then Shantae (gear on her) beside items, stones, talismans and the rest. */
  function drawStatusFigure(p, F) {
    var x = p.x, y = p.y, w = p.w, i;
    var gx = x + w - 34;
    G.glyph(ctx, G.ICON.GEM, gx, y, C.gem, '#3878a8'); G.text(ctx, pad(Math.min(999, st.gems), 3), gx + 10, y, C.white);
    y += 2 + heartsRow(x, y, st.hearts, st.maxHearts, Math.max(5, Math.floor((w - 40) / 9)));
    var t = st.time, night = st.night, left = ((night ? 0x10000 : 0x8000) - t) / 4;
    sunMoon(x, y + 1, night, (t & 0x7FFF) / 0x8000);
    G.text(ctx, (night ? 'DAWN IN ' : 'DUSK IN ') + mmss(left), x + 18, y + 5, night ? C.purple : C.gold);
    y += 22;
    // Shantae, framed, gear she has on her and the rest faint
    var fy = y;
    ctx.fillStyle = C.dred; ctx.fillRect(x - 1, fy - 1, 74, 138);
    ctx.drawImage(F.body, x, fy);
    ['boot', 'cuff', 'sash', 'tiara'].forEach(function (g) { ctx.globalAlpha = st.gear[['boot', 'sash', 'cuff', 'tiara'].indexOf(g)] ? 1 : 0.22; ctx.drawImage(F[g], x, fy); });
    ctx.globalAlpha = 1;
    ctx.drawImage(F.top, x, fy);
    var got = st.gear.filter(Boolean).length;
    // right of her: the 12 items (tap to equip), stones and talismans, squids, fireflies and gear, the equipped item
    var rx = x + 80, rw = w - 80, cols = rw >= 6 * 34 ? 6 : 4, cw = Math.floor(rw / cols), side = cw >= 34, ch = side ? 20 : 28, ry = fy;
    mark('items', rx, ry, (cols - 1) * cw + Math.max(cw - 2, 18), Math.ceil(12 / cols) * ch - (side ? 2 : 0));   // the 18 px slots and narrow columns' counts
    for (i = 0; i < 12; i++) {
      var ix = rx + (i % cols) * cw, iy = ry + Math.floor(i / cols) * ch, n = st.items[i], on = i === st.equipped && n > 0;
      if (on) { ctx.fillStyle = C.sel; ctx.fillRect(ix, iy, cw - 2, ch - 2); ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(ix + 0.5, iy + 0.5, cw - 3, ch - 3); }
      slotIcon('item' + i, n > 0, ix, iy, C.ink);
      if (n && !side) { ctx.strokeStyle = on ? C.gold : C.lgrey; ctx.lineWidth = 1; ctx.strokeRect(ix + 0.5, iy + 17.5, 17, 10); }   // Dual 0.59: narrow columns
      if (n) G.text(ctx, String(Math.min(99, n)), side ? ix + 19 : ix + 1, side ? iy + 5 : iy + 18, on ? C.gold : C.white);
      (function (idx, cnt) { tap(ix, iy, cw - 2, ch - 2, function () {
        if (!cnt) { itemMsg = 'NONE LEFT'; itemMsgT = tickN + 20; return; }
        if (N && N.equip && N.equip(idx)) { itemMsg = ''; itemMsgT = 0; }
      }); })(i, n);
    }
    ry += Math.ceil(12 / cols) * ch + 4;
    var oneRow = rw >= 8 * 19 + 8;
    for (i = 0; i < 4; i++) slotIcon('stone' + i, st.stones[i], rx + i * 19, ry, C.teal);
    for (i = 0; i < 4; i++) slotIcon('tal' + i, st.talismans[i], oneRow ? rx + 82 + i * 19 : rx + i * 19, oneRow ? ry : ry + 20, C.ink);
    ry += oneRow ? 22 : 42;
    var sq = iconImage('squid'), ff = iconImage('firefly'), third = Math.floor(rw / 3), wide = rw >= 180;
    if (sq) ctx.drawImage(sq, rx, ry); G.text(ctx, String(Math.min(99, st.squids)), rx + 18, ry + 5, C.teal);
    if (ff) ctx.drawImage(ff, rx + (wide ? third : Math.floor(rw / 2)), ry); G.text(ctx, String(Math.min(99, st.fireflies)), rx + (wide ? third : Math.floor(rw / 2)) + 18, ry + 5, C.ink);
    var gearAt = wide ? [rx + 2 * third, ry + 5] : [rx, ry + 24];
    G.text(ctx, 'GEAR ' + got + '/4', gearAt[0], gearAt[1], got === 4 ? C.gold : C.lgrey);
    ry = gearAt[1] + 14;
    // the equipped item and what it does: beside her if there's room, else below
    var e = st.equipped < 12 && st.items[st.equipped] > 0 ? st.equipped : -1;
    var tx = rx, ty = ry, maxc = Math.floor(rw / 8);
    if (ty + 18 > fy + 136) { tx = x; ty = Math.max(fy + 142, ry); maxc = Math.floor(w / 8); }
    if (ty + 8 <= p.y + p.h) {
      if (itemMsgT > tickN) G.text(ctx, itemMsg, tx, ty, C.red);
      else if (e >= 0) {
        G.text(ctx, fit(S.ITEMS[e], maxc), tx, ty, C.gold);
        if (ty + 18 <= p.y + p.h) G.text(ctx, fit(S.ITEM_NOTE[e].toUpperCase(), maxc), tx, ty + 10, C.lgrey);
      } else G.text(ctx, fit('TAP AN ITEM TO EQUIP', maxc), tx, ty, C.grey);
    }
    // below her, room permitting: what each gear piece she has lets her do
    y = Math.max(fy + 142, ty + 24);
    var mc = Math.floor(w / 8);
    S.GEAR.forEach(function (g, k) {
      if (!st.gear[k] || y + 8 > p.y + p.h) return;
      G.text(ctx, fit(g[0] + ' ' + g[1].toUpperCase(), mc), x, y, C.lgrey); y += 10;
    });
  }
  function iconOrDot(key, have, x, y, col) {
    var im = iconImage(key);
    if (im) { ctx.globalAlpha = have ? 1 : 0.25; ctx.drawImage(im, x, y); ctx.globalAlpha = 1; }
    else { ctx.fillStyle = have ? col : '#2a1838'; ctx.fillRect(x + 3, y + 3, 10, 10); if (have) { ctx.fillStyle = '#fff'; ctx.fillRect(x + 4, y + 4, 2, 2); } }
  }

  // ------------------------------------------------------------------ DANCES
  function drawDances(p) {
    if (!st) return;
    var y = p.y, gba = !(N && N.gbaMode) || N.gbaMode(), auto = canAutoDance(), busy = autoDance && Date.now() < autoDance.until;
    var head = busy ? 'DANCING...' : auto ? 'TAP TO AUTOMATICALLY PERFORM:' : 'SELECT, THEN ON THE BEAT:';
    if (head.length * 8 > p.w && auto && !busy) { G.text(ctx, 'TAP TO AUTOMATICALLY', p.x, y, C.lgrey); y += 10; head = 'PERFORM:'; }
    G.text(ctx, head, p.x, y, busy ? C.gold : C.lgrey); y += 12;
    S.DANCES.forEach(function (d, i) {
      if (i === 10 && !gba && !st.dances[10]) return;
      var have = st.dances[i], on = busy && autoDance.i === i;
      if (on) { ctx.fillStyle = C.sel; ctx.fillRect(p.x - 2, y - 2, p.w + 4, 11); }
      G.text(ctx, have ? d[0] : '?????', p.x, y, on ? C.gold : have ? C.ink : C.grey);
      var ax = p.x + Math.max(88, p.w - d[1].length * 9 - 2);
      for (var k = 0; k < d[1].length; k++) arrow(ax + k * 9, y, d[1][k], have ? C.white : '#4a3858');
      if (auto && have && !busy) (function (idx) { tap(p.x - 2, y - 2, p.w + 4, 11, function () { danceFor(idx); }); })(i);
      y += 11;
    });
    var n = st.dances.filter(Boolean).length;
    G.text(ctx, n + ' OF ' + (gba || st.dances[10] ? 11 : 10) + ' LEARNED', p.x, y + 4, C.gold);   // Tinkerbat shown once learned
  }
  /** LINK BUTTONS: the dance list with rows BIG times as tall, each learned one a bar to tap. When they don't all fit, a
   *  drag scrolls them (rows and the pop-up's background pass a drag on), and MORE BELOW / MORE ABOVE says so. */
  function drawDancesBig(p) {
    if (!st) return;
    var y = p.y, gba = !(N && N.gbaMode) || N.gbaMode(), auto = canAutoDance(), busy = autoDance && Date.now() < autoDance.until;
    var head = busy ? 'DANCING...' : auto ? 'TAP TO AUTOMATICALLY PERFORM:' : 'SELECT, THEN ON THE BEAT:';
    if (head.length * 8 > p.w && auto && !busy) { G.text(ctx, 'TAP TO AUTOMATICALLY', p.x, y, C.lgrey); y += 10; head = 'PERFORM:'; }
    G.text(ctx, head, p.x, y, busy ? C.gold : C.lgrey); y += 12;
    var list = [];
    S.DANCES.forEach(function (d, i) { if (!(i === 10 && !gba && !st.dances[10])) list.push(i); });
    var rh = Math.round(11 * BIG), top = y, areaH = p.y + p.h - 12 - top, maxS = Math.max(0, list.length * rh - areaH);
    danceScroll = Math.max(0, Math.min(danceScroll, maxS));
    var scroll = maxS ? function (dx, dy) { danceScroll -= dy; } : null;
    ctx.save(); ctx.beginPath(); ctx.rect(p.x - 2, top, p.w + 4, areaH); ctx.clip();
    list.forEach(function (i, k) {
      var d = S.DANCES[i], ry = top + k * rh - danceScroll, have = st.dances[i], on = busy && autoDance.i === i, can = auto && have && !busy;
      if (ry + rh <= top || ry >= top + areaH) return;
      if (on || can) { ctx.fillStyle = on ? C.sel : '#1a0c24'; ctx.fillRect(p.x - 2, ry + 1, p.w + 4, rh - 2); }
      var ty = ry + Math.floor((rh - 8) / 2);
      G.text(ctx, have ? d[0] : '?????', p.x, ty, on ? C.gold : have ? C.ink : C.grey);
      var ax = p.x + Math.max(88, p.w - d[1].length * 9 - 2);
      for (var q = 0; q < d[1].length; q++) arrow(ax + q * 9, ty, d[1][q], have ? C.white : '#4a3858');
      var y0 = Math.max(ry, top), y1 = Math.min(ry + rh, top + areaH);     // only the part of the row that shows takes taps
      if (can && y1 - y0 >= rh / 2) tap(p.x - 2, y0, p.w + 4, y1 - y0, function () { danceFor(i); }, scroll);
    });
    ctx.restore();
    var n = st.dances.filter(Boolean).length, fy = p.y + p.h - 8;
    G.text(ctx, n + ' OF ' + (gba || st.dances[10] ? 11 : 10) + ' LEARNED', p.x, fy, C.gold);
    if (maxS) G.textR(ctx, danceScroll < maxS ? 'MORE BELOW' : 'MORE ABOVE', p.x + p.w, fy, C.lgrey);
  }

  // ------------------------------------------------------------------ WORLD (signposts from the ROM)
  var worldScroll = 0, worldView = load('sd.worldView', 'map');
  function drawWorld(p) {
    if (window.ShantaeMap) {                     // the room from the game's level data, or the signposts
      if (worldView === 'map') {                 // 0.12: the map fills the pane; details are on cards from its side buttons
        if (boss.length) { drawBossPanel(p); return; }   // Link 0.16: a boss fight: its health instead of the map
        var r = ShantaeMap.draw(ctx, p, G, C, function (k) { return k === 'heart' ? null : iconImage(k); });
        if (r.box) tap(r.box.x, r.box.y, r.box.w, r.box.h, function () { ShantaeMap.zoom(); },   // tap the map: x1 / x2 / ALL;
                       function (dx, dy) { ShantaeMap.pan(dx, dy); });                          // drag it to scroll
        r.side.forEach(function (b) {
          tap(b.x, b.y, b.w, b.h, b.key === 'signs' ? function () { worldView = 'signs'; save('sd.worldView', worldView); }
                                                    : function () { ShantaeMap.card(b.key); });
        });
        if (r.card) tap(r.card.x, r.card.y, r.card.w, r.card.h, function () { ShantaeMap.card(ShantaeMap.cardOpen()); });   // tap the card: close
        if (TOUR_OK) {                                   // Dual 0.62, the tour: the zoom tag in the map's corner (map.js draws it so) and the side buttons
          if (r.box && ShantaeMap.zoomLevel) { var zl = ShantaeMap.zoomLevel(), zt = zl ? 'x' + zl : 'ALL'; mark('zoom', r.box.x + r.box.w - zt.length * 8 - 4, r.box.y, zt.length * 8 + 4, 11); }
          if (r.side.length) { var s0 = r.side[0], s1 = r.side[r.side.length - 1]; mark('side', s0.x, s0.y, s0.w, s1.y + s1.h - s0.y); }
        }
        return;
      }
      var bw = Math.min(p.w, 96);
      button('MAP', p.x + p.w - bw, p.y + p.h - 12, bw, function () { worldView = 'map'; save('sd.worldView', worldView); });
      p = { x: p.x, y: p.y, w: p.w, h: p.h - 16 };
    }
    var y = p.y;
    if (!signs) { G.text(ctx, 'NO SIGNPOSTS', p.x, y, C.grey); return; }
    G.text(ctx, 'SEQUIN LAND SIGNPOSTS', p.x, y, C.gold); y += 12;
    // 0.25: a list you drag up and down (worldScroll in pixels), clipped to the pane, with a position bar
    var rowH = 20, top = y, viewH = p.y + p.h - y, total = signs.length * rowH, maxS = Math.max(0, total - viewH);
    worldScroll = Math.max(0, Math.min(worldScroll, maxS));
    ctx.save(); ctx.beginPath(); ctx.rect(p.x, top, p.w, viewH); ctx.clip();
    var lw = maxS ? p.w - 6 : p.w;
    for (var i = Math.floor(worldScroll / rowH); i < signs.length; i++) {
      var s = signs[i], yy = top + i * rowH - worldScroll;
      if (yy > top + viewH) break;
      ctx.fillStyle = C.dpurple; ctx.fillRect(p.x, yy, lw, rowH - 3);
      G.text(ctx, s.name, p.x + 4, yy + 1, C.ink);
      // Dual 0.59: the two names share the row's room by their length (a fixed half each cut SPIDERWOOD FOREST with room
      // to spare); "." marks a cut
      var room = Math.floor((lw - 26) / 8), wn = s.west.length, en = s.east.length, half = Math.floor((room - 1) / 2);
      if (wn + 1 + en > room) { if (wn > half && en > half) { wn = half; en = room - 1 - half; } else if (wn > half) wn = room - 1 - en; else en = room - 1 - wn; }
      var wt = fit(s.west, wn), et = fit(s.east, en);
      arrow(p.x + 4, yy + 9, 'L', C.grey); G.text(ctx, wt, p.x + 13, yy + 9, C.lgrey);
      G.text(ctx, et, p.x + lw - et.length * 8 - 13, yy + 9, C.lgrey); arrow(p.x + lw - 12, yy + 9, 'R', C.grey);
    }
    ctx.restore();
    if (maxS) {
      var bh = Math.max(12, Math.round(viewH * viewH / total)), by = top + Math.round((viewH - bh) * worldScroll / maxS);
      ctx.fillStyle = '#2a1838'; ctx.fillRect(p.x + p.w - 3, top, 3, viewH);
      ctx.fillStyle = C.gold; ctx.fillRect(p.x + p.w - 3, by, 3, bh);
      tap(p.x, top, p.w, viewH, function () {}, function (dx, dy) { worldScroll = Math.max(0, Math.min(maxS, worldScroll - dy)); });
    }
  }

  // ------------------------------------------------------------------ PROGRESS (0.20: was 100%): ITEMS / MONSTERS / STORY / STATS
  var progView = load('sd.progView', 'items');
  try { localStorage.removeItem('sd.mon1'); } catch (e) {}              // the 0.20-0.26 list (other entries, cut pictures)
  function drawProgress(p) {
    if (!st) return;
    var views = [['items', 'ITEMS'], ['monsters', Math.floor(p.w / 4) >= 68 ? 'MONSTERS' : 'MOBS'], ['story', 'STORY'], ['stats', 'STATS']], bw = Math.floor(p.w / views.length);
    var vh = Math.round(12 * BIG);                       // LINK BUTTONS: the view buttons BIG times as tall
    mark('views', p.x, p.y, views.length * bw - 2, vh);
    views.forEach(function (v, i) {
      var on = progView === v[0], x = p.x + i * bw;
      ctx.fillStyle = on ? C.sel : C.dpurple; ctx.fillRect(x, p.y, bw - 2, vh);
      if (on) { ctx.fillStyle = C.gold; ctx.fillRect(x, p.y + vh - 1, bw - 2, 1); }
      G.textC(ctx, v[1], x + bw / 2 - 1, p.y + Math.floor((vh - 8) / 2), on ? C.white : C.lgrey);
      tap(x, p.y, bw - 2, vh, function () { progView = v[0]; save('sd.progView', progView); });
    });
    var q = { x: p.x, y: p.y + vh + 4, w: p.w, h: p.h - vh - 4 };
    if (progView === 'story') drawStory(q); else if (progView === 'stats') drawStats(q); else if (progView === 'monsters') drawMonsters(q); else drawList(q);
  }

  // Monster list (0.20, back in 0.30): every enemy, lit up with its picture (decoded from the ROM) the first time it's
  // on screen (monsters.js). Unmet ones show where to look.
  var monScroll = 0, monPick = -1;
  function drawMonsters(p) {
    var MS = window.ShantaeMonsters, L = MS ? MS.LIST : [];
    if (!L.length) { G.text(ctx, 'NO MONSTER LIST', p.x, p.y, C.grey); return; }
    var seen = MS.count();
    G.text(ctx, 'MET ' + seen + ' OF ' + L.length, p.x, p.y, C.gold);
    ctx.fillStyle = '#2a1838'; ctx.fillRect(p.x, p.y + 10, p.w, 3); ctx.fillStyle = C.gold; ctx.fillRect(p.x, p.y + 10, Math.round(p.w * seen / L.length), 3);
    var cell = 40, cols = Math.max(1, Math.floor(p.w / cell)), cw = Math.floor(p.w / cols);
    var top = p.y + 18, infoH = 22, rows = Math.max(1, Math.floor((p.h - 18 - infoH) / cell)), pages = Math.ceil(L.length / (cols * rows));
    monScroll = Math.max(0, Math.min(monScroll, pages - 1));
    var start = monScroll * cols * rows;
    for (var k = 0; k < cols * rows && start + k < L.length; k++) {
      var x = p.x + (k % cols) * cw, y = top + Math.floor(k / cols) * cell, on = MS.seen(start + k);
      ctx.fillStyle = monPick === start + k ? C.sel : on ? C.dpurple : '#140a1e'; ctx.fillRect(x + 1, y + 1, cw - 2, cell - 2);
      ctx.strokeStyle = monPick === start + k ? C.gold : on ? '#9a7ab8' : '#3a2a4e'; ctx.lineWidth = 1; ctx.strokeRect(x + 1.5, y + 1.5, cw - 3, cell - 3);
      var im = on ? MS.image(start + k, N) : null;
      if (im) {
        var sc = Math.min(1, (cw - 6) / im.width, (cell - 6) / im.height);
        ctx.drawImage(im, Math.round(x + (cw - im.width * sc) / 2), Math.round(y + (cell - im.height * sc) / 2), Math.round(im.width * sc), Math.round(im.height * sc));
      } else G.textC(ctx, on ? '!' : '?', x + cw / 2, y + cell / 2 - 4, on ? C.ink : monPick === start + k ? C.lgrey : '#4a3a5e');
      (function (idx) { tap(x, y, cw, cell, function () { monPick = monPick === idx ? -1 : idx; }); })(start + k);
    }
    var iy = p.y + p.h - infoH + 2, maxc = Math.floor(p.w / 8), pgl = pages > 1 ? (monScroll + 1) + '/' + pages + ' >' : '';
    if (monPick >= 0 && L[monPick]) {
      var m = L[monPick], met = MS.seen(monPick);
      G.text(ctx, fit(met ? m[1] : '???', maxc), p.x, iy, met ? C.white : C.grey);
      G.text(ctx, fit(m[2], maxc - (pgl ? pgl.length + 1 : 0)), p.x, iy + 10, C.lgrey);   // Dual 0.59: stops before the page button
    } else G.text(ctx, 'TAP ONE FOR ITS NAME', p.x, iy + 4, C.grey);
    if (pages > 1) {
      G.textR(ctx, pgl, p.x + p.w, iy + 10, C.gold);
      tap(p.x + p.w - 64, iy, 64, infoH, function () { monScroll = (monScroll + 1) % pages; monPick = -1; });
    }
  }

  // Stats, counted on this device while the game runs (play-state frames from the game's own frame counter $C377;
  // a jump in that counter = a state or save was loaded, and that tick's changes aren't counted).
  var STATS0 = { t: 0, gemsIn: 0, gemsOut: 0, items: 0, hearts: 0, deaths: 0, dances: 0, nights: 0, since: 0 };
  var stats = load('sd.stats', null) || {}, statsDirty = false, prevSt = null, statArm = 0;
  Object.keys(STATS0).forEach(function (k) { if (typeof stats[k] !== 'number') stats[k] = STATS0[k]; });
  if (!stats.since) { stats.since = Date.now(); statsDirty = true; }
  function trackStats() {
    var cur = st && st.inGame ? st : null, pv = prevSt;
    prevSt = cur ? { frames: cur.frames, gems: cur.gems, items: cur.items.slice(), hearts: cur.hearts, night: cur.night, map: cur.map } : null;
    if (!cur || !pv) return;
    var df = (cur.frames - pv.frames) & 0xFFFF;
    if (df === 0) return;                                              // paused
    if (df > 600) return;                                              // a load: skip this tick's differences
    stats.t += df;
    var dg = cur.gems - pv.gems;
    if (dg > 0) stats.gemsIn += dg; else stats.gemsOut -= dg;
    for (var i = 0; i < 12; i++) if (cur.items[i] < pv.items[i]) stats.items += pv.items[i] - cur.items[i];
    if (cur.hearts < pv.hearts) stats.hearts += pv.hearts - cur.hearts;
    if (pv.hearts > 0 && cur.hearts === 0) stats.deaths++;
    if (!pv.night && cur.night) stats.nights++;
    statsDirty = true;
    if (statsDirty && tickN % 30 === 0) { save('sd.stats', stats); statsDirty = false; }
  }
  function hms(frames) { var s = Math.floor(frames / 59.7275); return Math.floor(s / 3600) + ':' + pad(Math.floor(s / 60) % 60, 2) + ':' + pad(s % 60, 2); }
  function drawStats(p) {
    if (runPick >= 0 && hall.length && !appCards()) { drawRuns(p); return; }
    var rows = [['PLAY TIME', hms(stats.t)], ['GEMS EARNED', String(stats.gemsIn)], ['GEMS SPENT', String(stats.gemsOut)],
                ['ITEMS USED', String(stats.items)], ['HEARTS LOST', (stats.hearts / 4).toFixed(stats.hearts % 4 ? 2 : 0)],
                ['TIMES DOWN', String(stats.deaths)], ['DANCES', String(stats.dances)], ['NIGHTS', String(stats.nights)]];
    var runsH = hall.length && !appCards() ? 16 : 0;                  // the SIGNED RUNS button above the bottom line (0.67: Dual's are in its menus)
    var y = p.y, rh = p.h - runsH >= rows.length * 13 + 30 ? 13 : 11;
    if (runsH) button('SIGNED RUNS (' + hall.length + ')', p.x, p.y + p.h - 12 - runsH, p.w, function () { runPick = 0; });
    rows.forEach(function (r, i) {
      if (y + 10 > p.y + p.h - 14 - runsH) return;
      ctx.fillStyle = i % 2 ? '#1a0c24' : C.dpurple; ctx.fillRect(p.x, y, p.w, rh - 2);
      G.text(ctx, r[0], p.x + 3, y + (rh - 10) / 2 + 1, C.lgrey);
      G.textR(ctx, r[1], p.x + p.w - 3, y + (rh - 10) / 2 + 1, C.white);
      y += rh;
    });
    var d = new Date(stats.since), since = 'SINCE ' + pad(d.getMonth() + 1, 2) + '/' + pad(d.getDate(), 2) + '/' + String(d.getFullYear()).slice(2);
    var by = p.y + p.h - 12, rw = Math.min(64, Math.floor(p.w / 3));
    G.text(ctx, since, p.x, by + 2, C.grey);
    var armed = statArm > tickN;
    button(armed ? 'SURE?' : 'RESET', p.x + p.w - rw, by, rw, function () {
      if (statArm <= tickN) { statArm = tickN + 40; return; }
      stats = JSON.parse(JSON.stringify(STATS0)); stats.since = Date.now(); save('sd.stats', stats); statArm = 0;
    });
  }

  // STATS > SIGNED RUNS (0.47 / Link 0.14): the runs the ending card saved (sd.hall), newest first, with the signature. Since
  // 0.67 in Shantae Link alone: Shantae Dual has them as SIGNED CARDS in the launcher and the pause menu (sendCards)
  var runPick = -1, runPics = {};
  /** A signature kept as a picture (before 0.67), cropped to its ink (null while it loads, false when blank). */
  function runPic(r) {
    var key = String(r.t);
    if (runPics[key] !== undefined) return runPics[key];
    runPics[key] = null;
    var im = new Image();
    im.onload = function () {
      var oc = document.createElement('canvas'); oc.width = im.width; oc.height = im.height;
      var ox = oc.getContext('2d'); ox.drawImage(im, 0, 0);
      var d = ox.getImageData(0, 0, im.width, im.height).data, x0 = im.width, y0 = im.height, x1 = -1, y1 = -1;
      for (var y = 0; y < im.height; y++) for (var x = 0; x < im.width; x++)
        if (d[(y * im.width + x) * 4 + 3]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      runPics[key] = x1 < 0 ? false : { im: im, x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
      draw();
    };
    im.onerror = function () { runPics[key] = false; };
    im.src = r.sig || '';
    return null;
  }
  function drawRuns(p) {
    var n = hall.length; runPick = Math.max(0, Math.min(runPick, n - 1));
    var r = hall[n - 1 - runPick], y = p.y;
    G.text(ctx, 'SIGNED RUN ' + (runPick + 1) + ' OF ' + n, p.x, y, C.gold); y += 12;
    G.text(ctx, (r.date || '') + '  ' + (r.clock || ''), p.x, y, C.white); y += 12;
    [['PLAY TIME', hms(r.frames || 0)], ['COMPLETION', (r.percent || 0) + '%'], ['MONSTERS MET', String(r.monsters || 0)], ['TIMES DOWN', String(r.deaths || 0)]]
      .forEach(function (row) { G.text(ctx, row[0], p.x, y, C.lgrey); G.textR(ctx, row[1], p.x + p.w, y, C.white); y += 10; });
    if (r.dev) { G.text(ctx, 'DEV CODES USED', p.x, y, C.red); y += 10; }
    y += 2;
    var by = p.y + p.h - 12, bh = Math.max(12, by - 4 - y), pic = r.u ? null : runPic(r);
    ctx.fillStyle = '#100820'; ctx.fillRect(p.x, y, p.w, bh);
    if (r.u) drawInk(r.s || [], p.x, y, p.w, bh);                     // 0.67: kept as strokes
    else if (pic) {
      var sc = Math.min(1, (p.w - 8) / pic.w, (bh - 8) / pic.h), dw = Math.max(1, Math.round(pic.w * sc)), dh = Math.max(1, Math.round(pic.h * sc));
      ctx.imageSmoothingEnabled = sc < 1;
      ctx.drawImage(pic.im, pic.x, pic.y, pic.w, pic.h, p.x + Math.round((p.w - dw) / 2), y + Math.round((bh - dh) / 2), dw, dh);
      ctx.imageSmoothingEnabled = false;
    } else if (pic === false) G.textC(ctx, 'NO SIGNATURE', p.x + p.w / 2, y + bh / 2 - 4, C.grey);
    var bw = Math.floor((p.w - 8) / 3);
    button('BACK', p.x, by, bw, function () { runPick = -1; });
    if (n > 1) {
      button('<', p.x + bw + 4, by, bw, function () { runPick = (runPick + n - 1) % n; });
      button('>', p.x + 2 * (bw + 4), by, bw, function () { runPick = (runPick + 1) % n; });
    }
  }

  // Story hint, hidden until tapped: the next step from the stones and transformation dances she has.
  var storyOpen = false;
  var STORY = [
    ['THE STEAM ENGINE', 'Risky stole Scuttle Town\'s steam engine. Head east through Scarecrow Field and Spiderwood Forest to Water Town, then into the Dribble Fountain labyrinth.'],
    ['DRIBBLE FOUNTAIN', 'You have the Monkey dance: climb walls with it in Dribble Fountain, find the boss and win the Dribble Stone.'],
    ['THE GOLEM STONE', 'Next stone: head for Oasis Town in the desert, then find the Golem Mine.'],
    ['GOLEM MINE', 'You have the Elephant dance: smash through blocks in the Golem Mine and beat its boss for the Golem Stone.'],
    ['THE ZOMBIE CARAVAN', 'Find the Zombie Caravan. It only appears at night. Rottytops can take you to the Cackle Mound labyrinth.'],
    ['CACKLE MOUND', 'You have the Spider dance: climb webs and walls in Cackle Mound and beat its boss for the Simmer Stone.'],
    ['THE TWINKLE STONE', 'Last stone: the Twinkle Palace near the top of Mount Pointy. Bandit Town is on the way.'],
    ['TWINKLE PALACE', 'You have the Harpy dance: fly through Twinkle Palace and beat its boss for the Twinkle Stone.'],
    ['RISKY BOOTS', 'All four stones are yours. Take the fight to Risky Boots and her Tinkertank.']];
  function storyStep() {
    var sd = st.stones, dn = st.dances;
    for (var k = 0; k < 4; k++) if (!sd[k]) return k * 2 + (dn[k] ? 1 : 0);
    return 8;
  }
  function drawStory(p) {
    var step = storyStep(), y = p.y, i;
    G.text(ctx, 'STONES', p.x, y + 4, C.lgrey);
    for (i = 0; i < 4; i++) slotIcon('stone' + i, st.stones[i], p.x + 56 + i * 20, y, C.teal);
    y += 22;
    G.text(ctx, 'STEP ' + (step + 1) + ' OF ' + STORY.length, p.x, y, C.gold);
    ctx.fillStyle = '#2a1838'; ctx.fillRect(p.x, y + 10, p.w, 3); ctx.fillStyle = C.gold; ctx.fillRect(p.x, y + 10, Math.round(p.w * step / (STORY.length - 1)), 3);
    y += 20;
    var bottom = p.y + p.h;
    if (!storyOpen) {
      ctx.fillStyle = C.dpurple; ctx.fillRect(p.x, y, p.w, 28);
      ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(p.x + 0.5, y + 0.5, p.w - 1, 27);
      G.textC(ctx, 'TAP TO SHOW A HINT', p.x + p.w / 2, y + 6, C.white);
      G.textC(ctx, '(SPOILS THE NEXT STEP)', p.x + p.w / 2, y + 16, C.grey);
      tap(p.x, y, p.w, 28, function () { storyOpen = true; });
      return;
    }
    var h = STORY[step];
    G.text(ctx, h[0], p.x, y, C.ink); y += 12;
    var maxc = Math.floor(p.w / 8), line = '';
    h[1].toUpperCase().split(' ').forEach(function (w) {
      if ((line + ' ' + w).trim().length > maxc) { if (y + 8 <= bottom - 10) G.text(ctx, line, p.x, y, C.lgrey); y += 10; line = w; }
      else line = (line + ' ' + w).trim();
    });
    if (line && y + 8 <= bottom - 10) G.text(ctx, line, p.x, y, C.lgrey);
    G.text(ctx, 'TAP TO HIDE', p.x, bottom - 8, C.grey);
    tap(p.x, p.y + 42, p.w, p.h - 42, function () { storyOpen = false; });
  }

  // Boss health (0.20; the MAP tab's panel Link 0.16; all bosses Link 0.17). A boss is an object node (WRAM bank 3, 32 of them
  // every $7E from $D000): the one that runs the boss's script. Which slot that is differs from fight to fight, so every slot
  // is looked at, and the map id ($CBFD) isn't used: only warps and reloads write it, a scene the game enters itself leaves
  // it alone. Each entry: the script bank and the PC windows its fight uses (no other object of that fight does), the full
  // health, and where the health is: hp (8-bit, node offset), hp16 (16-bit, below zero when beaten), addr (a plain 16-bit
  // address) or hits ([node offset, hits it takes]: a count that goes up). Found by forcing hits in the emulator until the
  // boss died (SHANTAE-RAM.md "Object nodes and bosses").
  var boss = [], bossSlot = {}, bossTick = 0, tankSlot = -1;
  var BOSSES = [{ id: 'ship', name: 'TINKER SHIP', bank: 0x1A, win: [[0x5300, 0x5600]], hp: 0x64, full: 10 },                  // 1 off a hit
                { id: 'eye', name: 'GIANT EYE', bank: 0x1B, win: [[0x4FE0, 0x5750]], addr: 0xC021, full: 8 },                  // Dribble Fountain, 2 off a hit
                { id: 'golem', name: 'GOLEM', bank: 0x25, win: [[0x5575, 0x55D4]], hp16: 0x64, full: 39 },                     // Golem Mine, 2 off a hit
                { id: 'knight', name: 'HORNED KNIGHT', bank: 0x25, win: [[0x6600, 0x7300]], hp16: 0x64, full: 29 },            // Cackle Mound, 1 off a whip hit
                { id: 'mask', name: 'DRAGON RIDER', bank: 0x27, win: [[0x6D00, 0x7780]], hp16: 0x6D, full: 11 },               // Twinkle Palace (Link 0.19: the user's name for it), 1 off a whip hit while it's down
                { id: 'tank', name: 'TINKERTANK', bank: 0x1B, win: [[0x6CB0, 0x6CC6]], tank: true, full: 39 },                 // four cogs, their stones, then the core
                { id: 'risky', name: 'RISKY BOOTS', bank: 0x17, win: [[0x4FF0, 0x6600], [0x6610, 0x6F00]], hits: [0x6A, 25], full: 25 }];
  var SLOTS = [], SLOT_SPEC = '', HOOK_SPEC = '';                       // +0 state, +2..+4 script PC and bank; +$19..+$1C the per-frame hook
  for (var si = 0; si < 32; si++) SLOTS.push((0xD000 + si * 0x7E).toString(16));
  SLOT_SPEC = SLOTS.map(function (s) { return 'w3:' + s + ':5'; }).join(',');
  HOOK_SPEC = SLOTS.map(function (s) { return 'w3:' + (parseInt(s, 16) + 0x19).toString(16) + ':4'; }).join(',');
  function byteAt(h, i) { return parseInt(h.substr(i * 2, 2), 16); }
  function wordAt(h, i) { return byteAt(h, i) | byteAt(h, i + 1) << 8; }
  /** Does node record h (its first 5 bytes) run boss b's script? ($FF state: the slot is free.) */
  function runsBoss(h, b) {
    if (!h || h.length < 10 || byteAt(h, 0) === 0xFF || byteAt(h, 4) !== b.bank) return false;
    var pc = wordAt(h, 2);
    return b.win.some(function (w) { return pc >= w[0] && pc < w[1]; });
  }
  function scanBosses() {
    var h = N.mem(SLOT_SPEC);
    bossSlot = {};
    if (!h || h.length < 320) return;
    BOSSES.forEach(function (b) {
      for (var i = 0; i < 32; i++) if (runsBoss(h.substr(i * 10, 10), b)) { bossSlot[b.id] = i; break; }
    });
    tankSlot = -1;                                                     // the Tinkertank's core: the node with the core's hook
    if (bossSlot.tank !== undefined) {
      var k = N.mem(HOOK_SPEC);
      for (var j = 0; k && k.length >= 256 && j < 32; j++) {
        var r = k.substr(j * 8, 8), hk = wordAt(r, 2);
        if (byteAt(r, 0) === 0x1B && byteAt(r, 1) === 0xC3 && hk >= 0x71A0 && hk < 0x7300) { tankSlot = j; break; }
      }
    }
  }
  function readBoss() {
    boss = [];
    if (!st || st.state !== 2 || !N || !N.mem) { bossSlot = {}; tankSlot = -1; return; }
    if (bossTick++ % 3 === 0) scanBosses();                            // 3 times a second; a boss that's up is read every tick
    BOSSES.forEach(function (b) {
      if (bossSlot[b.id] === undefined) return;
      var node = 0xD000 + bossSlot[b.id] * 0x7E, hex = function (o) { return 'w3:' + (node + o).toString(16) + ':'; };
      var h = N.mem(hex(0) + '5'), v;
      if (!runsBoss(h, b)) { delete bossSlot[b.id]; return; }
      if (b.tank) { readTank(b); return; }
      if (b.addr) v = N.mem(b.addr.toString(16) + ':2');
      else if (b.hits) v = N.mem(hex(b.hits[0]) + '1');
      else v = N.mem(hex(b.hp16 || b.hp) + (b.hp16 ? '2' : '1'));
      if (!v) return;
      var hp = b.hits ? Math.max(0, b.hits[1] - byteAt(v, 0)) : (b.hp16 || b.addr) ? wordAt(v, 0) : byteAt(v, 0);
      var full = b.full;
      if (b.hp16 || b.addr) {                                          // a 16-bit count ends below zero: beaten
        if (hp > 0x7FFF || hp > 999) return;
        hp++; full++;                                                  // Link 0.19: shown one more, so the last hit is at 1 and 0 is beaten
      } else if (hp <= 0) return;                                      // (the ship and Risky are beaten at 0 already)
      boss.push({ name: b.name, hp: hp, max: Math.max(full, hp) });
    });
  }
  /** The Tinkertank: how many cogs and stones are left ($C015-$C018, one per corner: 0 whole, 1 cog broken, 2 and 3 its stone too;
   *  the coloured stones were called lamps until Link 0.19) and the core behind the shutter (39, only hit once all four stones are
   *  broken; no node while it's off the screen). */
  function readTank(b) {
    var f = N.mem('c015:4'), core = b.full;
    if (!f || f.length < 8) return;
    if (tankSlot >= 0) {
      var c = N.mem('w3:' + (0xD000 + tankSlot * 0x7E + 0x63).toString(16) + ':2');
      if (c && c.length >= 4) core = wordAt(c, 0);
      if (core > 0x7FFF) return;                                        // beaten
    }
    var cogs = 0, stones = 0;
    for (var i = 0; i < 4; i++) { var v = byteAt(f, i) & 0x7F; if (!v) cogs++; if (v < 2) stones++; }
    boss.push({ name: b.name, hp: Math.min(b.full, core) + 1, max: b.full + 1 });   // the core is beaten below zero: one more shown
    if (cogs) boss.push({ name: 'COGS LEFT', hp: cogs, max: 4 });
    if (stones) boss.push({ name: 'STONES LEFT', hp: stones, max: 4 });
  }
  /** The MAP tab shows the boss's health instead of the map while a fight is on (Link 0.16). */
  function bossPanel() { return boss.length > 0 && tab === 'world' && worldView === 'map'; }
  /** Every other view shows the small bars (Link 0.16). Dual 0.59: in a strip of their own at the bottom of the pane, a
   *  12 px row each (name, bar, numbers), and the view gets the room above it: they used to cover the page's bottom right
   *  (SIGNPOSTS' MAP button, STATS' RESET, the hint and monster pages). bossStrip() is the strip's height. */
  function bossStrip() { return boss.length && !bossPanel() ? boss.length * 14 : 0; }
  function drawBoss(p) {
    if (!bossStrip()) return;
    boss.forEach(function (b, i) {
      var x = p.x, w = p.w, y = p.y + p.h + 2 + i * 14, nums = b.hp + '/' + b.max;
      ctx.fillStyle = 'rgba(12,4,24,0.92)'; ctx.fillRect(x, y, w, 12);
      ctx.strokeStyle = C.red; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, 11);
      G.text(ctx, b.name, x + 3, y + 2, C.white); G.textR(ctx, nums, x + w - 3, y + 2, C.lgrey);
      var bx = x + 3 + b.name.length * 8 + 6, bw = x + w - 3 - nums.length * 8 - 6 - bx;
      if (bw < 8) return;
      ctx.fillStyle = '#3a1020'; ctx.fillRect(bx, y + 4, bw, 4);
      ctx.fillStyle = b.hp * 4 <= b.max ? C.red : C.heart; ctx.fillRect(bx, y + 4, Math.round(bw * b.hp / Math.max(1, b.max)), 4);
    });
  }
  /** The boss's health over the whole MAP pane: name, bar and numbers, one box per boss (Risky's ship fight has two). */
  function drawBossPanel(p) {
    var n = boss.length, gap = 8, bh = Math.max(44, Math.min(84, Math.floor((p.h - gap * (n + 1)) / n)));
    var y = p.y + Math.max(gap, Math.floor((p.h - n * bh - (n - 1) * gap) / 2)), w = p.w;
    boss.forEach(function (b, i) {
      var yy = y + i * (bh + gap), frac = Math.max(0, Math.min(1, b.hp / Math.max(1, b.max))), low = b.hp * 4 <= b.max;
      var sc = b.name.length * 16 <= w - 16 ? 2 : 1, by = yy + bh - 26, bw = w - 16;
      ctx.fillStyle = 'rgba(12,4,24,0.92)'; ctx.fillRect(p.x, yy, w, bh);
      ctx.strokeStyle = C.red; ctx.lineWidth = 1; ctx.strokeRect(p.x + 0.5, yy + 0.5, w - 1, bh - 1);
      G.textC(ctx, b.name, p.x + w / 2, yy + 6, C.white, sc);
      ctx.fillStyle = '#3a1020'; ctx.fillRect(p.x + 8, by, bw, 10);
      ctx.fillStyle = low ? C.red : C.heart; ctx.fillRect(p.x + 8, by, Math.round(bw * frac), 10);
      ctx.fillStyle = 'rgba(12,4,24,0.55)';
      for (var k = 1; k < 10; k++) ctx.fillRect(p.x + 8 + Math.round(bw * k / 10), by, 1, 10);
      G.textC(ctx, b.hp + ' / ' + b.max, p.x + w / 2, yy + bh - 12, low ? C.red : C.lgrey);
    });
  }

  // ------------------------------------------------------------------ SHOP (Dual 0.66; Shantae Link 0.21 too)
  // The user (Dec 17): "We need a shop helper, that shows the item description, icon and description when in a shop".
  // Then (Dec 17): "Bring LINK up to date": Shantae Link shows it too (in RetroArch mode $CC00's block is read with the hot
  // ones while the page asks for it, so the cursor keeps up; ra.js setHot).
  // While a shop's list is up on the game screen, the Link screen shows the entry the game's cursor is on, in place of the
  // quiet screen: its icon (the inventory's from the ROM; a gear piece cut from Shantae's figure), its name, the game's own
  // description (the words the shop types out two lines at a time, whole, from the ROM), the price, how many she has, and
  // what the game doesn't warn about: it takes the gems for a purchase that won't fit (counts stop at 99) and for gear she
  // has (sold again, even where its list shows OUT). Too few gems, the game says so; here, how many more. The shop's entries
  // run along the bottom, the cursor's framed, those not worth buying now faint. Nothing to tap but FF (and BACK TO GAME
  // over the game). SHANTAE-RAM.md "Shops", all seen on the driver:
  //  - the list is the script 1A:6C91, run in the shopkeeper's node (the five shops' code at 1F:47A1 picks a table by
  //    $C000), with its Buy it? and Exit's Yes/No. Open from a poll that finds a node in 1A:6C91-735F (none did in 12,471
  //    other driver dumps and 820 states), and while that node is there or in the game's text code (bank $01: Thanks!,
  //    too few gems), but not for Exit's Yes: its "Come again!" is that text code too, with the list gone, and then the
  //    node goes back to its own script. The slot differs (9 in Scuttle Town, else 7);
  //  - $CC8F-$CC91 the table's first entry (far pointer, bank $1F), $CC92 its entries, $CC96 the cursor's (all left
  //    behind when the list goes, so never read without the script);
  //  - an entry, 20 bytes: [stock flag's address, or 0][name and price, 9 letters][how many][price][the count's address]
  //    [far pointer to the description: the text's address, the text, $FF]. A purchase adds to the count, 99 at most, and
  //    clears the stock flag (the gear's, $CAC2-$CAC5): the list then shows OUT. Not read here: a new game and every file
  //    load set the flags again, gear or not, and OUT gear still sells. The gear's own count says if she has it.
  var SHOP_SCRIPT = [0x6C91, 0x7360], SHOP_TABLES = [0x47FF, 0x488C, 0x4969, 0x4A32, 0x4AFB];   // $C000 1-5, as world.js TOWNS
  var SHOP_GEAR = { 0xCABC: 0, 0xCABB: 1, 0xCABA: 2, 0xCABD: 3 };                 // the count's address -> S.GEAR and st.gear
  var shop = null, shopSlot = -1, shopTables = {}, shopBox = null, gearPics = {};
  /** The shop table whose first entry is at 1F:ptr, from the ROM (null until there is one). */
  function shopTable(ptr) {
    if (shopTables[ptr]) return shopTables[ptr];
    if (ptr < 0x4001 || ptr >= 0x8000) return null;
    var raw = G.b64(N.rom(0x1F * 0x4000 + ptr - 0x4001, 1 + 20 * 16)), n = raw[0], list = [];
    if (!(n >= 1 && n <= 16) || raw.length < 1 + 20 * n) return null;
    for (var i = 0; i < n; i++) {
      var e = 1 + 20 * i, name = '', text = '', k;
      var w = function (o) { return raw[e + o] | raw[e + o + 1] << 8; };
      for (k = 2; k < 11; k++) name += String.fromCharCode(raw[e + k]);
      var tb = raw[e + 19], at = w(17), hd = at >= 0x4000 && at < 0x7FFF ? G.b64(N.rom(tb * 0x4000 + at - 0x4000, 2)) : [], ta = hd[0] | hd[1] << 8;
      if (hd.length === 2 && ta >= 0x4000 && ta < 0x8000) {
        var tx = G.b64(N.rom(tb * 0x4000 + ta - 0x4000, 160));
        for (k = 0; k < tx.length && tx[k] !== 0xFF; k++) text += tx[k] >= 32 && tx[k] < 127 ? String.fromCharCode(tx[k]) : ' ';
      }
      list.push({ short: name.split(' ')[0], qty: w(11), price: w(13), dest: w(15), text: text.replace(/\s+/g, ' ').trim() });
    }
    return (shopTables[ptr] = { n: n, list: list, town: SHOP_TABLES.indexOf(ptr) });
  }
  function shopTick() {
    if (!(DUAL || RA) || !st || st.state !== 5 || !N || !N.mem || !N.rom) { shop = null; shopSlot = -1; return; }
    var h = N.mem(SLOT_SPEC), slot = -1, kept = false, i, r;
    if (!h || h.length < 320) { shop = null; shopSlot = -1; return; }
    for (i = 0; i < 32 && slot < 0; i++) {
      r = h.substr(i * 10, 10);
      if (byteAt(r, 0) !== 0xFF && byteAt(r, 4) === 0x1A && wordAt(r, 2) >= SHOP_SCRIPT[0] && wordAt(r, 2) < SHOP_SCRIPT[1]) slot = i;
    }
    if (slot < 0 && shopSlot >= 0) {                           // Thanks! and too few gems: the game's text code
      r = h.substr(shopSlot * 10, 10);
      if (byteAt(r, 0) !== 0xFF && byteAt(r, 4) === 0x01) { slot = shopSlot; kept = true; }
    }
    shopSlot = slot;
    var ws = slot >= 0 ? N.mem('CC8F:8') : '';
    var t = ws && ws.length >= 16 && byteAt(ws, 2) === 0x1F ? shopTable(wordAt(ws, 0)) : null, cur = t ? byteAt(ws, 7) : 0;
    shop = t && byteAt(ws, 3) === t.n && cur < t.n && !(kept && !t.list[cur].dest) ? { t: t, cur: cur } : null;   // Exit: Come again!
  }
  /** Gear piece gi (S.GEAR's order) as Shantae's figure wears it, cut to its pixels; of the boots, one (the bigger). */
  function gearPic(gi) {
    var g = ['boot', 'sash', 'cuff', 'tiara'][gi];
    if (gearPics[g]) return gearPics[g];
    if (!figure || !figure[g]) return null;
    var c = figure[g], cw = c.width, ch = c.height, d = c.getContext('2d').getImageData(0, 0, cw, ch).data, part = new Int32Array(cw * ch), best = 0, bestN = 0, n = 0;
    for (var i = 0; i < cw * ch; i++) if (d[i * 4 + 3] && !part[i]) {         // its pieces, 8-connected
      var q = [i], k = 0; part[i] = ++n;
      for (; k < q.length; k++) {
        var x = q[k] % cw, y = (q[k] - x) / cw;
        for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
          var u = x + dx, v = y + dy, j = v * cw + u;
          if (u >= 0 && v >= 0 && u < cw && v < ch && d[j * 4 + 3] && !part[j]) { part[j] = n; q.push(j); }
        }
      }
      if (q.length > bestN) { bestN = q.length; best = n; }
    }
    var x0 = cw, y0 = ch, x1 = -1, y1 = -1;
    for (i = 0; i < cw * ch; i++) if (part[i] && (g !== 'boot' || part[i] === best)) {
      var px = i % cw, py = (i - px) / cw;
      if (px < x0) x0 = px; if (px > x1) x1 = px; if (py < y0) y0 = py; if (py > y1) y1 = py;
    }
    if (x1 < 0) return null;
    var o = document.createElement('canvas'), og = o.getContext('2d'); o.width = x1 - x0 + 1; o.height = y1 - y0 + 1;
    og.drawImage(c, x0, y0, o.width, o.height, 0, 0, o.width, o.height);
    if (g === 'boot') {                                       // the other boot, if it reaches into this box: away
      var od = og.getImageData(0, 0, o.width, o.height);
      for (var yy = 0; yy < o.height; yy++) for (var xx = 0; xx < o.width; xx++) if (part[(y0 + yy) * cw + x0 + xx] !== best) od.data[(yy * o.width + xx) * 4 + 3] = 0;
      og.putImageData(od, 0, 0);
    }
    return (gearPics[g] = o);
  }
  /** Shop entry e as it stands for her: name, icon, how many she has, and what's wrong with buying it now. */
  function shopEntry(e) {
    var ii = e.dest >= 0xCA70 && e.dest < 0xCA7C ? e.dest - 0xCA70 : -1, gi = SHOP_GEAR[e.dest], fitMsg = '';
    var o = { name: e.short.toUpperCase(), icon: null, have: '', haveBad: false, warn: '', bad: false, exit: !e.dest };
    if (ii >= 0) {
      var n = st.items[ii];
      o.name = S.ITEMS[ii]; o.icon = iconImage('item' + ii); o.have = 'YOU HAVE ' + n;
      if (n >= 99) fitMsg = 'NO MORE WILL FIT';                          // the game still takes the gems
      else if (n + e.qty > 99) fitMsg = 'ONLY ' + (99 - n) + ' MORE WILL FIT';
    } else if (gi !== undefined) {
      o.name = S.GEAR[gi][0]; o.icon = gearPic(gi);
      o.haveBad = !!st.gear[gi]; o.have = o.haveBad ? 'YOU HAVE IT ALREADY' : 'YOU DON\'T HAVE IT';   // OUT, and sold again
    } else if (o.exit) o.name = 'EXIT';
    if (!o.exit && st.gems < e.price) o.warn = 'NEED ' + (e.price - st.gems) + ' MORE GEM' + (e.price - st.gems > 1 ? 'S' : '');
    else o.warn = fitMsg;
    o.bad = !o.exit && (!!o.warn || o.haveBad);
    return o;
  }
  /** im centred in a box-wide square at x, y: s times as big, or the most whole times that fit; bigger than the box, its
   *  middle at 1x (the boot in a strip slot). */
  function drawFit(im, x, y, box, s) {
    var k = Math.min(s, box / im.width, box / im.height);
    ctx.imageSmoothingEnabled = false;
    if (k < 1) {
      var cw = Math.min(im.width, box), ch = Math.min(im.height, box);
      ctx.drawImage(im, (im.width - cw) >> 1, (im.height - ch) >> 1, cw, ch, x + ((box - cw) >> 1), y + ((box - ch) >> 1), cw, ch);
      return;
    }
    k = Math.floor(k);
    ctx.drawImage(im, x + ((box - im.width * k) >> 1), y + ((box - im.height * k) >> 1), im.width * k, im.height * k);
  }
  function drawShop() {
    cardView = 'shop';
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    var t = shop.t, e = t.list[shop.cur], o = shopEntry(e), towns = window.ShantaeWorld && ShantaeWorld.TOWNS, said = [];
    function put(s, x, y, col, sc) { sc = sc || 1; G.text(ctx, s, x, y, col, sc); said.push([s, x, y, s.length * 8 * sc, 8 * sc]); }
    var gem = String(Math.min(999, st.gems)), room = Math.floor((W - 8) / 8) - 3;
    var title = t.town >= 0 && towns && towns[t.town] ? towns[t.town].name + ' SHOP' : 'SHOP';
    if (title.length + 3 + gem.length > room) title = 'SHOP';
    var p = panel(4, 4, W - 8, layout.tabY - 8, title, [gem, C.white, function (c, x, y) { G.glyph(c, G.ICON.GEM, x, y, C.gem, '#3878a8'); }]);
    // the entry: its icon framed, and beside it the name, the price, how many she has, what's wrong
    var s = p.h >= 150 && p.w >= 200 ? 3 : 2, bx = 16 * s + 4, x = p.x, y = p.y;
    ctx.fillStyle = C.dpurple; ctx.fillRect(x, y, bx, bx);
    ctx.strokeStyle = o.bad ? C.red : C.lgrey; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, bx - 1, bx - 1);
    if (o.exit) { ctx.save(); ctx.translate(x + 2 + 4 * s, y + 2 + 4 * s); ctx.scale(s, s); arrow(0, 0, 'R', C.gold); ctx.restore(); }
    else if (o.icon) drawFit(o.icon, x + 2, y + 2, 16 * s, s);
    var tx = x + bx + 8, mc = Math.floor((p.x + p.w - tx) / 8), ny = y + 2, nl = [fit(o.name, mc)], ns = 1, wd = o.name.split(' ');
    if (o.name.length * 2 <= mc) { nl = [o.name]; ns = 2; }                 // the name at 2x on a line, or on two, else at 1x
    else for (var k = wd.length - 1; k > 0 && ns === 1; k--) {
      var a = wd.slice(0, k).join(' '), b = wd.slice(k).join(' ');
      if (a.length * 2 <= mc && b.length * 2 <= mc) { nl = [a, b]; ns = 2; }
    }
    nl.forEach(function (ln) { put(ln, tx, ny, C.gold, ns); ny += ns === 2 ? 18 : 10; });
    ny += ns === 2 ? 4 : 2;
    if (!o.exit) {
      var pre = e.qty > 1 ? e.qty + ' FOR ' : '';
      if (pre) put(pre, tx, ny, C.white);
      G.glyph(ctx, G.ICON.GEM, tx + pre.length * 8, ny, C.gem, '#3878a8'); put(String(e.price), tx + pre.length * 8 + 10, ny, C.white); ny += 11;
      put(fit(o.have, mc), tx, ny, o.haveBad ? C.red : C.lgrey); ny += 11;
      if (o.warn) { put(fit(o.warn, mc), tx, ny, C.red); ny += 11; }
    }
    y = Math.max(y + bx, ny - 3) + 8;
    // the game's own words, then the shop's entries along the bottom (when there's room for both)
    var lines = tourWrap(e.text, Math.floor(p.w / 8)), per = Math.max(1, Math.floor((p.w + 2) / 20)), rows = Math.ceil(t.n / per);
    var sh = rows * 20 - 2, strip = rows <= 2 && y + lines.length * 10 + 6 + sh <= p.y + p.h, bottom = strip ? p.y + p.h - sh - 6 : p.y + p.h;
    var shown = 0;
    lines.forEach(function (ln) { if (y + 8 <= bottom) { put(ln, p.x, y, C.white); y += 10; shown++; } });
    var slots = [];
    if (strip) {
      var sy = p.y + p.h - sh, sx0 = p.x + Math.floor((p.w - (Math.min(per, t.n) * 20 - 2)) / 2);
      t.list.forEach(function (en, k) {
        var sx = sx0 + (k % per) * 20, yy = sy + Math.floor(k / per) * 20, eo = shopEntry(en), on = k === shop.cur;
        ctx.fillStyle = on ? C.sel : C.dpurple; ctx.fillRect(sx, yy, 18, 18);
        ctx.strokeStyle = on ? C.gold : '#3a2a4e'; ctx.lineWidth = 1; ctx.strokeRect(sx + 0.5, yy + 0.5, 17, 17);
        ctx.globalAlpha = eo.bad && !on ? 0.35 : 1;
        if (eo.exit) arrow(sx + 5, yy + 5, 'R', C.gold);
        else if (eo.icon) drawFit(eo.icon, sx + 1, yy + 1, 16, 1);
        ctx.globalAlpha = 1;
        slots.push([sx, yy, 18, 18, on, eo.bad]);
      });
    }
    var cell = Math.round(28 * BIG);
    if (N.ff) ffButton(W - cell, layout.tabY, cell, H - layout.tabY);
    if (N.overlay && N.overlay()) button('BACK TO GAME', 4, layout.tabY + Math.floor((H - layout.tabY - 12) / 2), 100, function () { N.close(); });
    shopBox = { panel: [4, 4, Math.floor((W - 8) / 8) * 8, Math.floor((layout.tabY - 8) / 8) * 8], inner: [p.x, p.y, p.w, p.h], title: title,
                icon: [x, p.y, bx, bx, s, !!o.icon || o.exit], name: o.name, nameLines: nl, nameScale: ns, have: o.have, warn: o.warn, bad: o.bad, said: said,
                lines: lines, shown: shown, slots: slots, ff: N.ff ? [W - cell, layout.tabY, cell, H - layout.tabY] : null };
    danceTick();
  }
  // tests/shoptest.py: what the shop view drew and what can be tapped
  window._linkShop = function () {
    return { on: !!shop, view: cardView, slot: shopSlot, cur: shop ? shop.cur : -1, n: shop ? shop.t.n : 0, town: shop ? shop.t.town : -1,
             entries: shop ? shop.t.list.map(function (e) { return [e.short, e.qty, e.price, e.dest, e.text]; }) : null,
             gear: [0, 1, 2, 3].map(function (g) { var c = gearPic(g); return c ? [c.width, c.height] : null; }),
             box: cardView === 'shop' ? shopBox : null, W: W, H: H, big: BIG, taps: buttons.map(function (b) { return [b.x, b.y, b.w, b.h]; }) };
  };

  // ------------------------------------------------------------------ 100% checklist
  var listOpen = load('sd.listOpen', 'heart'), hintStart = 0;
  /** The 100% checklist rows [key, name, have, of] and the overall percentage (PROGRESS tab and the ending card). */
  function completion(st) {
    var holders = Math.max(0, Math.min(7, Math.round((st.maxHearts - 12) / 4)));
    var warps = [5, 6, 7, 8, 9].filter(function (k) { return st.dances[k]; }).length;
    var tals = st.talismans.filter(Boolean).length, gear = st.gear.filter(Boolean).length;
    var dances = st.dances.slice(0, 10).filter(Boolean).length + (st.dances[10] ? 1 : 0);
    // Tinkerbat (GBA only) counts in GBA mode or once learned, as on the dance list: a GBC game used to top out at 98%
    var gba = !(N && N.gbaMode) || N.gbaMode(), danceAll = gba || st.dances[10] ? 11 : 10;
    var squidFlags = st.squidGot ? st.squidGot.filter(Boolean).length : 0;
    var squidsFound = Math.min(20, Math.max(squidFlags, warps * 4 + st.squids));   // the pick-up flags; old estimate as a floor
    var rows = [['heart', 'HEART HOLDERS', holders, 7], ['firefly', 'FIREFLIES', Math.min(12, st.fireflies), 12],
                ['squid', 'WARP SQUIDS', squidsFound, 20], ['talisman', 'TALISMANS', tals, 4], ['gear', 'FIGHTER GEAR', gear, 4],
                ['dance', 'DANCES', dances, danceAll]];
    var done = 0, total = 0; rows.forEach(function (r) { done += r[2]; total += r[3]; });
    return { rows: rows, done: done, total: total, percent: Math.floor(done * 100 / total) };
  }
  function drawList(p) {
    if (!st) return;
    var cp = completion(st), rows = cp.rows, done = cp.done, total = cp.total;
    var y = p.y, openRow = null;
    G.text(ctx, 'COMPLETION ' + Math.floor(done * 100 / total) + '%', p.x, y, C.gold);
    ctx.fillStyle = '#2a1838'; ctx.fillRect(p.x, y + 10, p.w, 4); ctx.fillStyle = C.gold; ctx.fillRect(p.x, y + 10, Math.round(p.w * done / total), 4);
    y += 20;
    rows.forEach(function (r) {
      var open = listOpen === r[0], full = r[2] >= r[3];
      ctx.fillStyle = open ? C.sel : C.dpurple; ctx.fillRect(p.x, y, p.w, 11);
      G.text(ctx, (open ? '-' : '+') + r[1], p.x + 2, y + 2, full ? C.green : C.ink);
      G.textR(ctx, r[2] + '/' + r[3], p.x + p.w - 2, y + 2, full ? C.green : C.white);
      (function (k) { tap(p.x, y, p.w, 11, function () { listOpen = listOpen === k ? '' : k; hintStart = 0; save('sd.listOpen', listOpen); }); })(r[0]);
      y += 13;
      if (open) openRow = r;
    });
    y += 4;
    if (openRow) y = hints(openRow[0], p, y, openRow[2] >= openRow[3]);
    else G.text(ctx, 'TAP A ROW FOR HINTS', p.x, y, C.grey);
    if (openRow && openRow[0] === 'squid' && y < p.y + p.h - 10) G.text(ctx, p.w >= 250 ? 'SQUIDS ARE MARKED ON THE MAP' : 'MARKED ON THE MAP', p.x, y, C.grey);
  }
  function hints(kind, p, y, full) {
    var list = S.HINTS[kind] || [], maxc = Math.floor((p.w - 10) / 8), bottom = p.y + p.h - 8;
    if (kind === 'gear') list = S.GEAR.map(function (g, i) { return (st.gear[i] ? '* ' : '  ') + g[0] + ': ' + g[1]; }).concat(['Water Town shop: 300/400/500/900']);
    if (kind === 'dance') list = ['Each labyrinth\'s Guardian Genie', '4 squids to a town\'s mother: warp', '12 fireflies: Healing dance',
                                  !(N && N.gbaMode) || N.gbaMode() || st.dances[10] ? 'GBA mode: Tinkerbat (Bandit Town)' : 'Tinkerbat: GBA only, not counted'];
    if (kind === 'talisman') list = list.map(function (h, i) { return (st.talismans[i] ? '* ' : '  ') + h; });
    if (kind === 'squid' && st.squidGot) list = list.map(function (h, i) {          // 5 per labyrinth, in squid-number order
      var got = st.squidGot.slice(i * 5, i * 5 + 5).filter(Boolean).length;
      return (got === 5 ? '* ' : '  ') + h.replace(/: 5$/, ': ' + got + '/5');
    });
    // word-wrap every hint, then show as many whole hints as fit from hintStart; tap the hints to page
    var wrapped = list.map(function (h) {
      var lines = [], line = '';
      h.toUpperCase().split(' ').forEach(function (w) {
        if ((line + ' ' + w).trim().length > maxc) { lines.push(line); line = w; } else line = (line + ' ' + w).trim();
      });
      if (line) lines.push(line);
      return lines;
    });
    if (hintStart >= wrapped.length) hintStart = 0;
    var y0 = y, i = hintStart, shown = 0;
    for (; i < wrapped.length && y + wrapped[i].length * 9 <= bottom; i++, shown++) {
      wrapped[i].forEach(function (ln, k) { G.text(ctx, ln, p.x + 6, y + k * 9, C.lgrey); });
      y += wrapped[i].length * 9 + 2;
    }
    if (shown < wrapped.length) {
      G.textR(ctx, (hintStart + 1) + '-' + (hintStart + shown) + '/' + wrapped.length + ' >', p.x + p.w, bottom, C.gold);
      tap(p.x, y0, p.w, bottom - y0 + 8, function () { hintStart = i >= wrapped.length ? 0 : i; });
    }
    return y + 2;
  }

  // ------------------------------------------------------------------ OPTIONS (save slots, pause)
  var slotArm = null, optMsg = '', optMsgT = 0, thumbCache = {};
  function drawOptions(p) {
    var x = p.x, y = p.y, slots = [];
    if ((DUAL || RA) && N.slots) { try { slots = JSON.parse(N.slots()); } catch (e) {} }
    G.text(ctx, RA ? 'RETROARCH STATE SLOTS' : 'SAVE STATES', x, y, C.gold); y += 12;
    if (DUAL && !RA) y = drawStates(p, y, slots);           // Dual 0.60: the save-state standard (Dual Playbook 12-save-states.md)
    else {                                                   // Shantae Link's RetroArch rows, as they were
      var cw = Math.floor((p.w - 6) / 2), th = RA ? 6 : Math.min(54, Math.floor((p.h - 90) / 2) - 12), tw = RA ? 0 : Math.round(th * 10 / 9);
      slots.forEach(function (sl, i) {
        var cx = x + (i % 2) * (cw + 6), cy = y + Math.floor(i / 2) * (th + 26);
        ctx.fillStyle = C.dpurple; ctx.fillRect(cx, cy, cw, th + 22);
        var im = sl.time && !RA ? slotThumb(sl) : null;   // RetroArch keeps its own thumbnails out of reach
        if (im) ctx.drawImage(im, cx + 3, cy + 3, tw, th);
        else if (tw) { ctx.fillStyle = '#100818'; ctx.fillRect(cx + 3, cy + 3, tw, th); }
        G.text(ctx, String(sl.n), cx + tw + 7, cy + 4, C.ink);
        var armed = slotArm && slotArm.n === sl.n;
        button(armed && slotArm.what === 'save' ? 'SURE?' : 'SAVE', cx + 3, cy + th + 7, Math.floor(cw / 2) - 4, function () {
          if (!(slotArm && slotArm.n === sl.n && slotArm.what === 'save') && sl.time) { slotArm = { n: sl.n, what: 'save' }; return; }
          slotArm = null; var ok = N.saveSlot(sl.n); delete thumbCache[sl.n]; optMsg = ok ? 'SAVED ' + sl.n : 'FAILED'; optMsgT = tickN + 30;
        });
        // RA: RetroArch's own slots can't be listed, so LOAD is always offered
        if (sl.time || RA) button(armed && slotArm.what === 'load' ? 'SURE?' : 'LOAD', cx + Math.floor(cw / 2) + 1, cy + th + 7, Math.floor(cw / 2) - 4, function () {
          if (!(slotArm && slotArm.n === sl.n && slotArm.what === 'load')) { slotArm = { n: sl.n, what: 'load' }; return; }
          slotArm = null; var ok = N.loadSlot(sl.n); optMsg = ok ? 'LOADED ' + sl.n : 'FAILED'; optMsgT = tickN + 30;
        });
      });
      y += 2 * (th + 26) + 4;
    }
    if (DUAL || RA) {                                        // Dual 0.62: APP TOUR beside PAUSE GAME while a game is in play (the tour is about it)
      var tourW = TOUR_OK && st && st.inGame ? Math.floor((p.w - 4) / 2) : 0, menuL = RA ? 'RETROARCH MENU' : 'PAUSE GAME';
      // Link 0.21: RETROARCH MENU is too long for half the row (panes under 244 px): APP TOUR takes what it leaves, and a row
      // of its own only where that's less than its label (no pane is that narrow today)
      var menuW = menuL.length * 8 + 8;
      if (RA && tourW && p.w - tourW - 4 < menuW) tourW = p.w - 4 - menuW >= 9 * 8 ? p.w - 4 - menuW : -1;
      button(menuL, x, y, tourW > 0 ? p.w - tourW - 4 : p.w, function () { N.menu(); });
      if (tourW > 0) button('APP TOUR', x + p.w - tourW, y, tourW, function () { tourStart(); });
      y += 16;
      if (tourW < 0) { button('APP TOUR', x, y, p.w, function () { tourStart(); }); y += 16; }
    }
    if (DUAL && N.overlay && N.overlay()) { button('BACK TO GAME', x, y, p.w, function () { N.close(); }); y += 16; }
    if (RA) {
      button('PICK ROM', x, y, p.w, function () { N.pickRom(); }); y += 16;
    }
    y += 2;
    if (RA) {      // Link 0.21: under the buttons SAVED n or LOADED n first, then the version line, each only where it fits (Dual
      var msg = optMsgT > tickN ? optMsg : '', room = p.y + p.h - y;   // 0.60's rule): a boss strip on a 256 x 223 page leaves one line or none
      if (room >= (msg ? 18 : 8)) G.text(ctx, 'SHANTAE LINK ' + N.version(), x, y, C.grey);
      if (msg && room >= 8) G.text(ctx, msg, x, room >= 18 ? y + 10 : y, C.gold);
      return;
    }
    if (!(DUAL && !RA) || y + 8 <= p.y + p.h) G.text(ctx, 'SHANTAE LINK ' + (DUAL || RA ? N.version() : ''), x, y, C.grey);   // Dual 0.60: unless the cards took its room
    if (optMsgT > tickN && !(DUAL && !RA)) G.text(ctx, optMsg, x, y + 10, C.gold);   // Dual 0.60: in the line under the cards
  }
  function slotThumb(sl) {
    var c = thumbCache[sl.n];
    if (c && c.time === sl.time) return c.img;
    var e = thumbCache[sl.n] = { time: sl.time, img: null, none: false };       // none: the slot has no picture (Dual 0.60: the logo)
    var url = DUAL && N.thumb ? N.thumb(sl.n) : '';
    if (url) { var im = new Image(); im.onload = function () { e.img = im; }; im.onerror = function () { e.none = true; }; im.src = url; }
    else e.none = true;
    return null;
  }

  // SAVE STATES in Shantae Dual (0.60, Dual Playbook 12-save-states.md; Shantae Link's RetroArch rows stay as they were): the
  // same four slots and files as the pause menu's page (slot1-4.st and their .png pictures). A card: the picture in its own
  // shape (16:9 with WIDE VIEW; the logo, dimmed, when a used slot has none; a dim EMPTY frame on an empty one), SLOT n and the
  // date, SAVE and LOAD. SAVE on an empty slot saves at once; SAVE on a used slot and LOAD arm first (red, SURE?) and a second
  // tap on the same button acts. Another button disarms, and so do a tap on nothing and 3 s. LOAD on an empty slot is dim, and
  // both buttons are with no game running. A load closes SINGLE SCREEN's panel or the overlay; the game shows LOADED SLOT n.
  var MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  function when(t) {                                         // [day, time] in local time: TODAY, YESTERDAY or NOV 3, and 9:05
    var d = new Date(t), now = new Date(), day0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    var day = t >= day0 ? 'TODAY' : t >= day0 - 864e5 ? 'YESTERDAY' : MON[d.getMonth()] + ' ' + d.getDate();
    return [day, d.getHours() + ':' + (d.getMinutes() < 10 ? '0' : '') + d.getMinutes()];
  }
  function drawStates(p, y, slots) {
    if (slotArm && slotArm.t && Date.now() - slotArm.t >= 3000) slotArm = null;
    var live = !!(N.running && N.running()), below = 16 + (N.overlay && N.overlay() ? 16 : 0) + 12, hintH = 22, gap = 4;
    var room = function (b) { return Math.min(120, Math.floor((p.y + p.h - y - b - hintH - gap) / 2) - 2); };
    var cw = Math.floor((p.w - 6) / 2), ch = room(below);
    if (ch < 36) ch = room(below - 12);                       // too tight for two lines of words: the version line goes instead
    // the picture beside the words (three lines of them: the longest date takes two) or above them, whichever shows it bigger;
    // with room for neither (the Tinkertank's three boss rows on a small screen), the words alone
    var phS = ch - 21, pwS = Math.min(Math.round(phS * 1.8), cw - 82), phT = ch - 41, pwT = cw - 6;
    var big = function (w, h) { return w < 20 || h < 12 ? 0 : Math.min(w / 160, h / 144); };
    var sideOk = big(pwS, phS) > 0 && phS >= 28, topOk = big(pwT, phT) > 0;
    var mode = sideOk && (!topOk || big(pwS, phS) >= big(pwT, phT)) ? 'side' : topOk ? 'top' : 'words';
    [1, 2, 3, 4].forEach(function (n, i) {
      var sl = slots.filter(function (q) { return q.n === n; })[0] || { n: n, time: 0 };
      stateCard(sl, p.x + (i % 2) * (cw + 6), y + Math.floor(i / 2) * (ch + gap), cw, ch, mode, mode === 'side' ? pwS : pwT, mode === 'side' ? phS : phT, live);
    });
    // the line under the cards: what the second tap will do, or what the last one did
    var hy = y + 2 * (ch + gap) + 1, maxc = Math.floor(p.w / 8), lines = [], col = C.green;
    if (slotArm && slotArm.t) {
      col = C.red;
      lines = slotArm.what === 'save' ? ['TAP AGAIN TO SAVE OVER SLOT ' + slotArm.n + '.'] : ['TAP AGAIN TO LOAD SLOT ' + slotArm.n + '.', 'PLAY SINCE THEN IS LOST.'];
      if (lines.join(' ').length <= maxc) lines = [lines.join(' ')];
    } else if (optMsgT > tickN) { lines = [optMsg]; if (/FAILED/.test(optMsg)) col = C.red; }
    lines.forEach(function (l, k) { G.text(ctx, fit(l, maxc), p.x, hy + k * 10, col); });
    return hy + hintH;
  }
  function stateCard(sl, x, y, w, h, mode, pw, ph, live) {
    ctx.fillStyle = C.dpurple; ctx.fillRect(x, y, w, h);
    var px = x + 3, py = y + 3, side = mode === 'side', d = sl.time ? when(sl.time) : null;
    if (mode === 'words') {                                  // no room for the picture: SLOT n and the time, then the day
      G.text(ctx, 'SLOT ' + sl.n, px, py, C.ink);
      if (d) G.textR(ctx, d[1], x + w - 3, py, C.teal);
      if (h >= 36) G.text(ctx, d ? d[0] : 'EMPTY', px, py + 10, d ? C.teal : C.grey);     // ends a pixel above the buttons
      else if (!d) G.textR(ctx, 'EMPTY', x + w - 3, py, C.grey);
    } else {
      statePic(sl, px, py, pw, ph);
      var tx = side ? px + pw + 4 : px, ty = side ? py + 1 : py + ph + 2, tw = side ? x + w - 3 - tx : w - 6;
      G.text(ctx, 'SLOT ' + sl.n, tx, ty, C.ink);
      if (!d) G.text(ctx, 'EMPTY', tx, ty + 10, C.grey);
      else if ((d[0].length + 1 + d[1].length) * 8 <= tw) G.text(ctx, d[0] + ' ' + d[1], tx, ty + 10, C.teal);
      else if (side) { G.text(ctx, d[0], tx, ty + 10, C.teal); G.text(ctx, d[1], tx, ty + 20, C.teal); }
      else { G.textR(ctx, d[1], tx + tw, ty, C.teal); G.text(ctx, d[0], tx, ty + 10, C.teal); }
    }
    var by = y + h - 15, bw = Math.floor((w - 9) / 2);
    stateButton(sl, 'save', px, by, bw, live);
    stateButton(sl, 'load', px + bw + 3, by, w - 9 - bw, live && !!sl.time);
  }
  function statePic(sl, x, y, w, h) {
    if (!sl.time) {                                          // an empty slot: a dim frame with EMPTY
      ctx.fillStyle = '#0c0614'; ctx.fillRect(x, y, w, h);
      ctx.strokeStyle = '#3a2a4e'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
      if (w >= 44 && h >= 10) G.textC(ctx, 'EMPTY', x + w / 2, y + Math.floor(h / 2) - 4, '#5a4a6e');
      return;
    }
    ctx.fillStyle = '#000'; ctx.fillRect(x, y, w, h);
    var im = slotThumb(sl), c = thumbCache[sl.n];
    if (im) {                                                // the whole picture in its own shape
      var s = Math.min(w / im.width, h / im.height), dw = Math.max(1, Math.round(im.width * s)), dh = Math.max(1, Math.round(im.height * s));
      ctx.drawImage(im, x + Math.round((w - dw) / 2), y + Math.round((h - dh) / 2), dw, dh);
    } else if (c && c.none) G.textC(ctx, w >= 60 ? 'Shantae' : 'S', x + w / 2, y + Math.floor(h / 2) - 4, '#5a3a6a');   // no picture: the logo, dimmed
  }
  function stateButton(sl, what, x, y, w, on) {
    var armed = !!(slotArm && slotArm.t && slotArm.n === sl.n && slotArm.what === what);
    ctx.fillStyle = armed ? C.red : on ? C.sel : '#1a0c24'; ctx.fillRect(x, y, w, 12);
    ctx.fillStyle = armed ? C.dred : on ? C.red : '#2a1838'; ctx.fillRect(x, y + 11, w, 1);
    G.textC(ctx, armed ? 'SURE?' : what === 'save' ? 'SAVE' : 'LOAD', x + w / 2, y + 2, armed ? '#0c0418' : on ? C.white : '#4a3858');
    tap(x, y, w, 12, function () {
      if (!on) { slotArm = null; return; }                   // dim: nothing, but it still disarms
      if ((what === 'load' || sl.time) && !armed) { slotArm = { n: sl.n, what: what, t: Date.now() }; optMsgT = 0; return; }
      slotArm = null;
      if (what === 'save') { var ok = N.saveSlot(sl.n); delete thumbCache[sl.n]; optMsg = ok ? 'SAVED TO SLOT ' + sl.n : 'SAVE FAILED'; optMsgT = tickN + 30; return; }
      if (!N.loadSlot(sl.n)) { optMsg = 'LOAD FAILED'; optMsgT = tickN + 30; return; }
      optMsg = 'LOADED SLOT ' + sl.n; optMsgT = tickN + 30;
      if (N.panelOn && N.panelOn() && N.panel) N.panel(false);       // a load closes the sheet
      else if (N.overlay && N.overlay() && N.close) N.close();
    });
    buttons[buttons.length - 1].slot = true;                     // any other button clears the arm (pointerdown)
  }
  function button(label, x, y, w, fn) {
    ctx.fillStyle = C.sel; ctx.fillRect(x, y, w, 12);
    ctx.fillStyle = C.red; ctx.fillRect(x, y + 11, w, 1);
    G.textC(ctx, label, x + w / 2, y + 2, C.white);
    tap(x, y, w, 12, fn);
  }

  // ------------------------------------------------------------------ the Link screen's tour (Dual 0.62)
  /* The user (Dec 4): "Let's add an app tour to both the in game link screen and the launcher. Make sure it shows where to
   * tap, what a screen does etc." The Dual Playbook's tour (Xenogears, Secret of Mana Dual 0.30-0.31), as the launcher's
   * (menu.js): a card with SKIP (BACK after the first) and NEXT (DONE on the last), and a gold frame (#ffd23c) round the part
   * it talks about, the rest dimmed; the card in the bigger room above or below the frame, or beside a tall one. Shantae
   * Dual, and Shantae Link since 0.21 ("Bring LINK up to date", Dec 17), with its own words where it differs (RetroArch's
   * state slots and menu, its fast-forward, a dance list without auto dance) and a tour of its setup screen as well (below:
   * the Dual Playbook's start-screen tour for Link apps). It starts by itself once a game has been in
   * play for 3 s with nothing else up (a boss, the dance list, the ending, the pause menu), until it has been seen to the end
   * or skipped (localStorage sd.tour); APP TOUR in OPTIONS shows it again. Each step picks the tab it is about before the
   * page draws, and the parts the page draws say where they are (mark()); the steps come from the layout, never from what
   * was drawn, so a part that isn't there (a map still being read) leaves its card unframed in the middle. A boss fight,
   * the dance list or the ending hides the tour until they're gone. The player's tab, map view and map card come back at
   * the end. Touch only, as the rest of the page. Words: whole sentences in the game's letters (it has lower case), the
   * page's buttons and labels in capitals as they read on the screen. */
  var TOUR_OK = DUAL || RA, tourAt = -1, tourBox = {}, tourCard = null, tourBack = null, tourCalmT = 0, tourFrames = -1;
  var tourDone = TOUR_OK && !!load('sd.tour', 0);
  function mark(k, x, y, w, h) { if (TOUR_OK) tourBox[k] = [x, y, w, h]; }
  function tourLive() { return tourAt >= 0 && !!st && st.inGame && !credits && !cardUp() && !boss.length && !dancePop && !quietOn && !shop; }   // 0.65: it waits out a quiet screen (0.66: a shop; 0.67: a card kept past its ending)
  /** [id, title, words, tab, map view, the part it frames (mark()'s key)]. */
  function tourSteps() {
    var side = !!layout.side, list = [], pw = Math.floor(layout.pane.w / 8) * 8 - 20;
    var mobs = Math.floor(pw / 4) >= 68 ? 'MONSTERS' : 'MOBS';            // as drawProgress names it
    list.push(['tabs', 'THE LINK SCREEN', side
      ? 'This screen follows your game as you play, with Shantae\'s status on the left. Tap these tabs to switch between the map and your progress. The game keeps running during this tour.'
      : 'This screen follows your game as you play. Tap these tabs to switch between Shantae\'s status, the map and your progress. The game keeps running during this tour.',
      'world', 'map', 'tabs']);
    list.push(['shantae', 'SHANTAE', 'Tap one of Shantae\'s items to equip it, without opening the game\'s menu. Her hearts, gems, stones, gear and more are shown here too.',
      side ? 'world' : 'status', 'map', 'items']);
    if (window.ShantaeMap) {          // ALL is x1's scale left where you drag it (map.js viewport), so not called a zoom here
      list.push(['map', 'THE MAP', 'This is a map of where you are. The white box shows where the game\'s camera is, and the blinking dot is Shantae. Tap the map to switch between x1, x2 and ALL (shown in its corner), and drag it to look around.',
        'world', 'map', 'zoom']);
      list.push(['buttons', 'MAP BUTTONS', 'These buttons open cards about this place: where its exits lead, a town\'s doors, what is left to find and more. Tap a card to close it. The bottom one lists Sequin Land\'s signposts instead.',
        'world', 'map', 'side']);
      list.push(['time', 'DUSK AND DAWN', 'The map\'s title shows where you are and how long until dusk or dawn. Tap the time to see what night brings: enemies with double health, fireflies and the Zombie Caravan.',
        'world', 'map', 'timer']);
    }
    list.push(['progress', 'PROGRESS', 'ITEMS shows what is left to collect, with hints. ' + mobs + ' lists the game\'s enemies and lights up each one you meet. STORY gives a hint for what to do next. STATS shows your play time, gems and more.',
      'list', null, 'views']);
    list.push(['dances', 'DANCES', RA
      ? 'The music note opens your list of dances, with the buttons for each one: press Select, then each button on the beat. When you press Select to dance, the list opens by itself.'
      : 'The music note opens your list of dances. Tap one you have learned and Shantae dances it for you. When you press Select to dance, the list opens by itself.',
      'list', null, 'note']);
    if (N.ff) list.push(['ff', 'FAST-FORWARD', RA
      ? 'Tap this to turn RetroArch\'s fast-forward on. Tap it again to go back to normal speed.'
      : 'Tap this to run the game three times as fast, with no sound. Tap it again to go back to normal speed.', 'list', null, 'ff']);
    list.push(['options', 'OPTIONS', RA
      ? 'The gear opens OPTIONS: RetroArch\'s state slots 1 to 4, RETROARCH MENU for RetroArch\'s own menu, APP TOUR to see this tour again, and PICK ROM. Tap the gear again to go back.'
      : 'The gear opens OPTIONS: your four save state slots, PAUSE GAME for the pause menu, and APP TOUR to see this tour again. Tap the gear again to go back.',
      'options', null, 'gear']);
    return list;
  }
  function tourStart() {
    if (!TOUR_OK || tourAt >= 0) return;
    var open = window.ShantaeMap && ShantaeMap.cardOpen ? ShantaeMap.cardOpen() : '';
    tourBack = { tab: tab, view: worldView, card: open };
    if (open) ShantaeMap.card(open);                     // closed while the tour shows the map
    tourAt = 0; tourCalmT = 0;
  }
  function tourEnd(seen) {
    if (tourAt >= 0 && tourBack) {                       // the player's tab, map view and card as they were
      tab = tabs.indexOf(tourBack.tab) >= 0 || tourBack.tab === 'options' ? tourBack.tab : tabs[0];
      worldView = tourBack.view;
      if (tourBack.card && window.ShantaeMap && !ShantaeMap.cardOpen()) ShantaeMap.card(tourBack.card);
    }
    tourAt = -1; tourBack = null; tourCard = null;
    if (seen) { tourDone = true; save('sd.tour', 1); }
  }
  function tourStep(d) {
    var n = tourSteps().length;
    if (tourAt + d < 0 || tourAt + d >= n) { tourEnd(true); return; }
    tourAt += d;
  }
  function tourApply() {                                 // the step's tab and map view (not saved: the player's come back at the end)
    var list = tourSteps(), s = list[Math.min(tourAt, list.length - 1)];
    tab = s[3]; if (s[4]) worldView = s[4];
  }
  /** Each tick: the first tour starts once a game has been running for 3 s with nothing else up (its frame counter moving:
   *  not paused). In play or a town's street or a talk (states 2 and 5: towns are walked in 5, SHANTAE-RAM.md "Towns"). */
  function tourTick() {
    if (!TOUR_OK) return;
    var f = st ? st.frames : -1, moved = f !== tourFrames;
    tourFrames = f;
    if (tourAt >= 0 || tourDone) { tourCalmT = 0; return; }
    var calm = moved && !!st && st.inGame && !credits && !cardUp() && !boss.length && !dancePop && !quietOn && !shop && !(autoDance && Date.now() < autoDance.until);
    if (!calm) tourCalmT = 0;
    else if (!tourCalmT) tourCalmT = Date.now();
    else if (Date.now() - tourCalmT >= 3000) tourStart();
  }
  function tourWrap(s, n) {                              // lines of at most n letters (a longer word is cut), as menu.js
    var out = [], line = '';
    String(s || '').split(' ').forEach(function (w) {
      if (!w) return;
      while (w.length > n) { if (line) { out.push(line); line = ''; } out.push(w.substr(0, n)); w = w.substr(n); }
      var t = line ? line + ' ' + w : w;
      if (t.length <= n) line = t; else { out.push(line); line = w; }
    });
    if (line) out.push(line);
    return out;
  }
  /** Where the card goes: the bigger room above or below the frame (at the screen's width, up to 320), then the other; then
   *  beside it, the wider side first (a tall part: the map's side buttons); with no frame, the middle. In whole tiles (the
   *  game's frame): the title 8 down, lines every 10, the buttons 7 off the bottom. 2 px from the screen's edges and 1 clear
   *  of the frame's gold line. Nowhere clear: the middle, over the part (at: 'over'; tests/tourtest.py fails it). */
  function tourPlace(r, text, bh) {
    var full = Math.floor(Math.min(W - 16, 320) / 8) * 8;
    function fit(w, x0, y0, x1, y1, cy) {                // w wide in [x0, x1) x [y0, y1): in its middle, or centred on cy (beside)
      var lines = tourWrap(text, Math.floor((w - 20) / 8)), h = Math.ceil((28 + bh + 10 * lines.length) / 8) * 8;
      if (w < 176 || w > x1 - x0 || h > y1 - y0) return null;     // 176: the longest title and n/N on one line
      var y = cy == null ? y0 + ((y1 - y0 - h) >> 1) : Math.max(y0, Math.min(y1 - h, Math.round(cy - h / 2)));
      return { x: x0 + ((x1 - x0 - w) >> 1), y: y, w: w, h: h, lines: lines };
    }
    var c, k;
    if (!r) { c = fit(full, 0, 2, W, H - 2); if (c) { c.at = 'middle'; return c; } }
    else {
      var rooms = [['above', 2, r[1] - 4], ['below', r[1] + r[3] + 4, H - 2]];
      if (rooms[1][2] - rooms[1][1] > rooms[0][2] - rooms[0][1]) rooms.reverse();
      for (k = 0; k < 2; k++) { c = fit(full, 0, rooms[k][1], W, rooms[k][2]); if (c) { c.at = rooms[k][0]; return c; } }
      var sides = [['left', 2, r[0] - 4], ['right', r[0] + r[2] + 4, W - 2]];
      if (sides[1][2] - sides[1][1] > sides[0][2] - sides[0][1]) sides.reverse();
      for (k = 0; k < 2; k++) {
        c = fit(Math.floor(Math.min(sides[k][2] - sides[k][1], 320) / 8) * 8, sides[k][1], 2, sides[k][2], H - 2, r[1] + r[3] / 2);
        if (c) { c.at = sides[k][0]; return c; }
      }
    }
    var lines = tourWrap(text, Math.floor((full - 20) / 8)), h = Math.ceil((28 + bh + 10 * lines.length) / 8) * 8;
    return { x: (W - full) >> 1, y: Math.max(0, (H - h) >> 1), w: full, h: h, lines: lines, at: 'over' };
  }
  function tourButton(label, x, y, w, h, main) {
    ctx.fillStyle = main ? C.sel : C.dpurple; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = main ? C.gold : C.dred; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    G.textC(ctx, label, x + w / 2, y + Math.floor((h - 8) / 2), main ? C.white : C.ink);
  }
  /** The card over the page, everything dimmed but the framed part. Its whole-screen catch-all goes in before its buttons (a
   *  tap acts on the last button hit): nothing under the card answers while it's up. The buttons grow with LINK BUTTONS. */
  function drawTour() { tourAt = drawTourCard(tourSteps(), tourAt, tourStep, 'link'); }
  /** One step's card from list (tourSteps' shape) over what was just drawn; step(d) answers its buttons. Gives the step shown. */
  function drawTourCard(list, at, step, kind) {
    var i = Math.min(at, list.length - 1), s = list[i], last = i === list.length - 1, r = tourBox[s[5]] || null;
    if (r) { var rx = Math.max(3, r[0]), ry = Math.max(3, r[1]); r = [rx, ry, Math.min(W - 3, r[0] + r[2]) - rx, Math.min(H - 3, r[1] + r[3]) - ry]; }   // the frame on the screen
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    if (r) {
      ctx.fillRect(0, 0, W, r[1] - 3); ctx.fillRect(0, r[1] + r[3] + 3, W, H - r[1] - r[3] - 3);
      ctx.fillRect(0, r[1] - 3, r[0] - 3, r[3] + 6); ctx.fillRect(r[0] + r[2] + 3, r[1] - 3, W - r[0] - r[2] - 3, r[3] + 6);
      ctx.strokeStyle = '#ffd23c'; ctx.lineWidth = 2; ctx.strokeRect(r[0] - 2, r[1] - 2, r[2] + 4, r[3] + 4);
    } else ctx.fillRect(0, 0, W, H);
    tap(0, 0, W, H, function () {});
    var bh = Math.round(14 * BIG), c = tourPlace(r, s[2], bh), x = c.x, y = c.y, w = c.w, h = c.h;
    G.frame(ctx, x, y, w / 8, h / 8, BOX);
    G.text(ctx, s[1], x + 10, y + 8, C.gold);
    G.textR(ctx, (i + 1) + '/' + list.length, x + w - 10, y + 8, C.lgrey);
    c.lines.forEach(function (l, k) { G.text(ctx, l, x + 10, y + 20 + 10 * k, C.white); });
    var bw = (w - 18) >> 1, by = y + h - 7 - bh, left = i ? 'BACK' : 'SKIP', right = last ? 'DONE' : 'NEXT';
    tourButton(left, x + 7, by, bw, bh, false);
    tourButton(right, x + w - 7 - bw, by, bw, bh, true);
    tap(x + 7, by, bw, bh, function () { step(-1); });
    tap(x + w - 7 - bw, by, bw, bh, function () { step(1); });
    tourCard = { kind: kind, step: i, of: list.length, id: s[0], title: s[1], text: s[2], lines: c.lines, r: r, card: [x, y, w, h], at: c.at,
                 buttons: [[left, x + 7, by, bw, bh], [right, x + w - 7 - bw, by, bw, bh]] };
    return i;
  }
  /* Shantae Link 0.21: the setup screen's tour (Dual Playbook 14: "Link apps get the same two, with their setup or start
   * screen in the launcher's place"; 03 "App tours"). On raIdle, the screen shown while the game can't be read: what the
   * app is, the line that says what it waits for, RetroArch's settings, PICK ROM, and the TOUR button (top right) that shows
   * it again. It starts by itself once that screen has been up for 1.5 s (not in the moment before a running game is
   * first read), until it has been seen to the end or skipped (localStorage sd.setupTour). When the game can be read the
   * Link screen takes over and the tour hides at its step, for the next time the setup screen shows. */
  var setupAt = -1, setupDone = RA && !!load('sd.setupTour', 0), setupSince = 0;
  function setupSteps() {
    var s = N.raStatus ? N.raStatus() : {}, list = [];
    // Words: linkapp/README.md "Setting up". Short enough that on a 256 x 223 page (the Retroid Pocket Duo's lower screen)
    // each card fits above or below its part at every LINK BUTTONS size: RetroArch's settings in two steps for that.
    list.push(['welcome', 'SHANTAE LINK', 'Shantae Link follows Shantae (USA) while RetroArch plays it on this device: a live map, her items and dances, and your progress. It reads the game through RetroArch\'s network commands. Tap to use it: your controller stays with RetroArch.', null, null, '']);
    list.push(['why', 'STATUS', 'These lines say what the link waits for: your ROM, an answer from RetroArch, Shantae (USA) running there, or a core it can read. Then the Link screen takes over.', null, null, 'why']);
    list.push(['network', 'NETWORK', 'Turn on NETWORK COMMANDS in RetroArch\'s SETTINGS, NETWORK, with port 55355. A nightly build keeps it on.', null, null, 'network']);
    list.push(['core', 'THE GAME', 'Then load Shantae (USA) in RetroArch with the Gambatte or mGBA core. The app is tested with those two.', null, null, 'core']);
    list.push(s.rom
      ? ['rom', 'NEW ROM', 'Tap NEW ROM to pick another file: your Shantae (USA) ROM, the one RetroArch plays. The app draws its map, letters, icons and pictures from it, so nothing from the game comes with the app.', null, null, 'rom']
      : ['rom', 'PICK ROM', 'Tap PICK ROM to choose your Shantae (USA) ROM, the one RetroArch plays. The app draws its map, letters, icons and pictures from it, so nothing from the game comes with the app.', null, null, 'rom']);
    list.push(['again', 'TOUR', 'When the game runs, the Link screen has a tour of its own, after a few seconds of play. Tap TOUR to see this one again.', null, null, 'tour']);
    return list;
  }
  function setupStep(d) {
    var n = setupSteps().length;
    if (setupAt + d < 0 || setupAt + d >= n) { setupAt = -1; setupDone = true; save('sd.setupTour', 1); return; }
    setupAt += d;
  }
  /** On each drawing of the setup screen: the first tour starts by itself after 1.5 s of it. */
  function setupTick() {
    if (!RA || setupDone || setupAt >= 0) return;
    if (!setupSince) setupSince = Date.now();
    else if (Date.now() - setupSince >= 1500) setupAt = 0;
  }
  if (RA) {      // tests (tests/tourtest.py): as _linkTour / _linkTourGo / _linkTourReset, for the setup screen's tour
    window._setupTour = function () { return { card: tourCard && tourCard.kind === 'setup' ? tourCard : null, at: setupAt, seen: setupDone, stored: load('sd.setupTour', 0), steps: setupSteps(), box: tourBox, W: W, H: H }; };
    window._setupTourGo = function (n) { setupAt = n; if (n < 0) setupSince = 0; draw(); };
    window._setupTourReset = function () { try { store.removeItem('sd.setupTour'); } catch (e) {} setupAt = -1; setupDone = false; setupSince = 0; draw(); };
  }
  // tests (tests/tourtest.py): _linkTour() is the last draw's card (null when none showed), the step, the steps and where the
  // parts were drawn; _linkTourGo(n) shows step n (starting the tour if it's off; -1 ends it without marking it seen);
  // _linkTourReset() forgets it was seen, so it starts by itself again
  if (TOUR_OK) {
    window._linkTour = function () {
      return { card: tourCard, at: tourAt, seen: tourDone, stored: load('sd.tour', 0), steps: tourSteps(), box: tourBox, tab: tab, view: worldView,
               mapCard: window.ShantaeMap ? ShantaeMap.cardOpen() : '', calm: tourCalmT ? Date.now() - tourCalmT : 0, W: W, H: H, side: !!layout.side, big: BIG };
    };
    window._linkTourGo = function (n) { if (n < 0) tourEnd(false); else { tourStart(); tourAt = n; } draw(); };
    window._linkTourReset = function () { try { store.removeItem('sd.tour'); } catch (e) {} tourEnd(false); tourDone = false; tourCalmT = 0; draw(); };
  }


  // ------------------------------------------------------------------ ending card (credits)
  // While the credits roll (and on THE END after them) the game runs its credits code in bank $1C at $7040 and up:
  // node 0 / 1 script PC there (SHANTAE-RAM.md, "Defeat and ending"). Nothing else uses that part of the bank; the
  // other bank-$1C scenes run below $7000. The card shows the real date and time, play time and collection, and a field
  // to sign with a finger. SAVE keeps the run in localStorage (sd.hall), as Metroid Dual's mission report does, and in
  // Shantae Dual hands it to the app too (sendCards).
  // 0.67 (the user: "Add the new END CARD signing standard (Tap to Sign)"; Dual Playbook 05 "Tap to sign", from Portrait
  // of Ruin Dual 0.57-0.59): the card's field is a button. A tap on it, a stroke begun on it, or SIGN opens the signing
  // field over the whole screen this page is on, as the finger lifts (openPad, drawPad). Where the page has only a part of
  // its screen (SINGLE SCREEN's panel, a split window, the side panel) the app gives it the rest meanwhile (N.panelFull,
  // MainActivity.setPanelFull); the page only lays itself out to the size it gets (resize). SAVE there keeps the card and
  // brings it back, the signature fitted into its field; SIGN AGAIN then signs that same card, not a second one. BACK
  // brings the card back with the ink kept and SAVE on it. The ending running out takes neither the signing field away nor
  // a card with unsaved ink (report.over): it stays until CLOSE.
  var credits = false, report = null, hall = load('sd.hall', []);
  if (!Array.isArray(hall)) hall = [];
  var padOn = false, padBox = null;          // the signing field is up; where it was drawn (page pixels)
  var signing = null, press = null;          // the pointer writing on it; a button that acts as the finger lifts, held down
  var full = false, swapAt = -1000, keepMsg = '';
  /** The card, its signing field or its small box is up: while the credits run, until it's closed; after them, with ink to save. */
  function cardUp() { return !!report && !report.shut && (credits || report.over); }
  /** SINGLE SCREEN: the page is in the panel over the game, where a signed card shrinks to a box. */
  function singlePanel() { return !!(DUAL && !RA && N.panelCompact && N.panelOn && N.panelOn()); }
  function readCredits() {
    var was = credits;
    credits = false;
    if (st && !st.inGame && N && N.mem) {
      var h = N.mem('w3:d002:3,w3:d080:3');
      if (h && h.length >= 12) for (var i = 0; i < 2; i++) {
        var lo = parseInt(h.substr(i * 6, 2), 16), hi = parseInt(h.substr(i * 6 + 2, 2), 16), bank = parseInt(h.substr(i * 6 + 4, 2), 16);
        if (bank === 0x1C && (hi << 8 | lo) >= 0x7040) credits = true;
      }
    }
    if (credits && !was) {
      if (report) report.over = false;       // a card kept past its ending, and the ending back (a state of it loaded): the same card goes on
      else openReport();
    } else if (!credits && was && report) {
      if (!report.shut && (padOn || report.ink.length && !report.saved)) report.over = true;
      else dropCard();
    }
  }
  function openReport() {
    var now = new Date(), cp = completion(st);
    report = { date: now.getFullYear() + '-' + pad(now.getMonth() + 1, 2) + '-' + pad(now.getDate(), 2),
               clock: pad(now.getHours(), 2) + ':' + pad(now.getMinutes(), 2), t: now.getTime(),
               frames: stats.t, percent: cp.percent, rows: cp.rows, gems: st.gems, deaths: stats.deaths,
               monsters: window.ShantaeMonsters ? ShantaeMonsters.count() : 0,
               monstersOf: window.ShantaeMonsters ? ShantaeMonsters.LIST.length : 0,
               dev: !!(N && N.devUsed && N.devUsed()), ink: [], shape: null, saved: false, shut: false, over: false };
    swapped();
    if (statsDirty) { save('sd.stats', stats); statsDirty = false; }
  }
  /** The ending is over (a new game), or a card kept past it has nothing left to save. SINGLE SCREEN's small box goes with
   *  its panel: the app shuts it at once and puts its size back (MainActivity.setPanel). */
  function dropCard() {
    report = null; padOn = false; keepMsg = '';
    swapped();
    if (compact) { compact = false; if (N.panel) N.panel(false); }
  }
  /** The card, the signing field or the small box has just taken the page's place. For 250 ms nothing there answers, neither
   *  the ink nor a button (pointerdown), so a double tap's second tap does nothing, and neither does anything held down. */
  function swapped() { swapAt = performance.now(); signing = null; press = null; drag = null; }   // not Date.now(): a clock put back would hold every tap

  // 0.65, SINGLE SCREEN (Dual Playbook 05 "the end card shrinks after it's signed", Wario Land 2 Dual 0.22's): SAVE shrinks
  // the panel to a box at the screen's right edge (N.panelCompact, MainActivity: 4:3, 30% of the height) with only the time,
  // the date and the signature, so the credits show. A tap on the box brings the whole card back, saved, with CLOSE;
  // CLOSE, or shutting the panel while the box is up (the arrow, LINK PANEL, Back, the pause menu: onPanelShut), shuts the
  // card for the rest of the credits (report.shut: the card shows while they run, so it needs the latch). 0.67: unless the
  // panel is opened again while they run (onPanel): then a card closed by mistake is back.
  var compact = false, cardBox = {};
  function setCompact(on) {
    swapped();
    if (compact === on) return;
    compact = on;
    if (N && N.panelCompact) N.panelCompact(on);
  }
  window.onPanelShut = function () { if (compact) { compact = false; closeCard(); draw(); } };
  /** The app opened or shut SINGLE SCREEN's panel. Either way the signing field is folded, its ink kept. */
  window.onPanel = function (open) {
    if (!report) return;
    swapped(); full = padOn = false;
    if (open) { compact = false; if (credits) report.shut = false; }
    else if (report.over && (report.saved || !report.ink.length)) dropCard();
    draw();
  };
  function closeCard() {
    if (!report) return;
    if (report.over) report = null; else report.shut = true;
    padOn = false; keepMsg = '';
    setCompact(false); setFull(false);
  }

  // ---- the signing field (0.67)
  function setFull(on) {
    swapped();
    if (full === on) return;
    full = on;
    if (DUAL && !RA && N.panelFull) N.panelFull(on);
  }
  function openPad() { if (!cardUp()) return; padOn = true; keepMsg = ''; setFull(true); }
  /** The app folded it (the controller's BACK or PAUSE MENU, the pause menu opening, a display gone): the card, the ink kept. */
  window.onPadShut = function () { swapped(); full = padOn = false; draw(); };
  // A signature is its strokes, each a list of points as shares of the signing field's shorter side, x and y alike (shares of
  // the width made the same handwriting small on the card where the field is wide: Portrait of Ruin Dual 0.57).
  /** Where ink written on a field of one shape (report.shape, in those shares) goes on a field sw x sh: [scale, dx, dy]. The
   *  same place on the same shape; when the page has moved to another screen since, the middle, smaller if it must be. */
  function padMap(r, sw, sh) {
    var a = r.shape;
    if (!a || !r.ink.length || Math.abs(a[0] - sw) < 0.02 && Math.abs(a[1] - sh) < 0.02) return [1, 0, 0];
    var k = Math.min(1, sw / a[0], sh / a[1]);
    return [k, (sw - a[0] * k) / 2, (sh - a[1] * k) / 2];
  }
  function inkLines(strokes, ox, oy, k, pen) {
    ctx.strokeStyle = ctx.fillStyle = C.white; ctx.lineWidth = pen; ctx.lineCap = ctx.lineJoin = 'round';
    strokes.forEach(function (s) {
      ctx.beginPath();
      if (s.length === 1) { ctx.arc(ox + s[0][0] * k, oy + s[0][1] * k, pen / 2, 0, 2 * Math.PI); ctx.fill(); return; }
      s.forEach(function (p, i) { if (i) ctx.lineTo(ox + p[0] * k, oy + p[1] * k); else ctx.moveTo(ox + p[0] * k, oy + p[1] * k); });
      ctx.stroke();
    });
  }
  /** A signature fitted into a box (the card's field, the small box, SIGNED RUNS): as large as fits in its own proportions,
   *  centred, and never over 1.6 times the box's width for each unit, so a dot stays a dot. Gives where the ink went. */
  function drawInk(strokes, x, y, w, h, pen) {
    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    strokes.forEach(function (s) { s.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }); });
    if (x1 < x0) return null;
    var m = Math.max(2, Math.min(4, h * 0.08)), k = Math.min((w - 2 * m) / Math.max(0.004, x1 - x0), (h - 2 * m) / Math.max(0.004, y1 - y0), (w - 2 * m) * 1.6);
    ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    inkLines(strokes, x + w / 2 - (x0 + x1) / 2 * k, y + h / 2 - (y0 + y1) / 2 * k, k, pen || Math.max(1.3, Math.min(2.2, 3 * k / H)));
    ctx.restore();
    var iw = (x1 - x0) * k, ih = (y1 - y0) * k;
    return [x + (w - iw) / 2, y + (h - ih) / 2, iw, ih];
  }
  /** A button of the card or the signing field; the 2 px above and below it take taps too. Off: dim, and takes none. */
  function cardButton(list, label, x, y, w, h, s, on, main, fn, lift) {
    ctx.globalAlpha = on ? 1 : 0.4;
    ctx.fillStyle = main ? C.sel : C.dpurple; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = main ? C.gold : C.dred; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    G.textC(ctx, label, x + w / 2, y + Math.floor((h - 8 * s) / 2) + (s > 1 ? 1 : 0), main ? C.white : C.ink, s);
    ctx.globalAlpha = 1;
    var hh = Math.min(h + 4, H - y + 2);
    list.push([label, x, y - 2, w, hh, !!on]);
    if (on) tap(x, y - 2, w, hh, fn);
    if (on && lift) buttons[buttons.length - 1].lift = true;
  }
  /** The signing field: the whole page to write on, a line to write along, and CLEAR, BACK and SAVE under it. */
  function drawPad() {
    var r = report;
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    // 48 dp tall with the part that takes taps, less only where that would be more than about a sixth of the page
    var bh = Math.max(20, Math.min(Math.ceil(48 * DP) - 4, Math.floor(H * 0.16))), by = H - 3 - bh;
    var b = { x: 4, y: 4, w: W - 8, h: by - 8, u: 0, pen: Math.max(1.5, Math.min(3, 4 * DP)), buttons: [] };
    b.u = Math.min(b.w, b.h);
    ctx.fillStyle = '#100820'; ctx.fillRect(b.x, b.y, b.w, b.h);
    var ry = b.y + Math.floor(b.h * 0.7);
    ctx.fillStyle = '#5a3a7a'; ctx.fillRect(b.x + 14, ry, b.w - 28, 1);
    G.text(ctx, 'X', b.x + 14, ry - 11, '#5a3a7a');
    if (!r.ink.length) {
      var s = W >= 400 ? 2 : 1, ty = b.y + Math.floor(b.h * 0.3);
      G.textC(ctx, 'SIGN YOUR CARD', W / 2, ty - 8 * (s - 1), C.gold, s);
      G.textC(ctx, 'WRITE ANYWHERE IN THE BOX', W / 2, ty + 14, C.lgrey);
    }
    var m = padMap(r, b.w / b.u, b.h / b.u);
    ctx.save(); ctx.beginPath(); ctx.rect(b.x + 1, b.y + 1, b.w - 2, b.h - 2); ctx.clip();
    inkLines(r.ink, b.x + m[1] * b.u, b.y + m[2] * b.u, m[0] * b.u, b.pen);
    ctx.restore();
    ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1);
    var has = r.ink.length > 0, bw = Math.floor((W - 16) / 3), bs = bh >= 22 && bw >= 90 ? 2 : 1;
    [['CLEAR', has, false, function () { r.ink = []; r.shape = null; r.saved = false; }],
     ['BACK', true, false, function () { padOn = false; setFull(false); }],
     ['SAVE', has && !r.saved, true, saveCard]].forEach(function (q, i) { cardButton(b.buttons, q[0], 4 + i * (bw + 4), by, bw, bh, bs, q[1], q[2], q[3]); });
    padBox = b;
  }
  /** Where a pointer is on the signing field, in its shares; kept on the field. */
  function padPoint(e) {
    var q = touchAt(e), b = padBox;
    return [Math.max(0, Math.min(b.w, q[0] - b.x)) / b.u, Math.max(0, Math.min(b.h, q[1] - b.y)) / b.u];
  }
  /** A finger down on the signing field: a stroke, the only one while it lasts (a resting palm is another pointer). */
  function strokeStart(e) {
    var r = report, b = padBox, m = padMap(r, b.w / b.u, b.h / b.u);
    if (m[0] !== 1 || m[1] || m[2]) r.ink = r.ink.map(function (s) { return s.map(function (p) { return [p[0] * m[0] + m[1], p[1] * m[0] + m[2]]; }); });
    r.shape = [b.w / b.u, b.h / b.u];
    signing = e.pointerId; r.saved = false;
    r.ink.push([padPoint(e)]);
    try { cv.setPointerCapture(e.pointerId); } catch (x) {}
  }
  function strokeMove(e) {
    var s = report && report.ink[report.ink.length - 1], all = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
    if (!s || !padBox) return;
    (all.length ? all : [e]).forEach(function (c) {          // every point the screen read since the last frame: a fast stroke stays round
      var p = padPoint(c), l = s[s.length - 1];
      if (Math.abs(p[0] - l[0]) + Math.abs(p[1] - l[1]) >= 0.002) s.push(p);
    });
  }
  /** SAVE: the card kept, the newest last, at most 20; signed again it takes the place of the one kept before. */
  function saveCard() {
    var r = report;
    if (!r || !r.ink.length) return;
    padOn = false;
    var list = hall.filter(function (h) { return h.t !== r.t; });
    list.push({ u: 1, s: r.ink.map(function (s) { return s.map(function (p) { return [+p[0].toFixed(4), +p[1].toFixed(4)]; }); }), date: r.date, clock: r.clock, t: r.t,
                frames: r.frames, percent: r.percent, monsters: r.monsters, deaths: r.deaths, dev: r.dev, rows: cardRows(r) });
    list = list.slice(-20);
    try { store.setItem('sd.hall', JSON.stringify(list)); }
    catch (e) { keepMsg = 'COULD NOT KEEP IT'; setFull(false); return; }
    hall = list; r.saved = true; keepMsg = '';
    sendCards();
    // SINGLE SCREEN, the credits running: straight to the small box, out of their way; the app drops the signing field's size
    // in the same step (MainActivity.setPanelCompact), or the panel would show between the two
    if (credits && singlePanel()) { full = false; setCompact(true); } else setFull(false);
  }

  // ---- the signed cards in the app (0.67): Shantae Dual shows them in its launcher and pause menu (SIGNED CARDS)
  function appCards() { return DUAL && !RA && !!(N.saveCards && N.signedCards); }
  /** A kept card ready to draw, its words and numbers as the card showed them, so the menu's page can't disagree. One kept
   *  before 0.67 has a picture for its ink and four of the numbers. */
  function cardOf(h) {
    var c = { at: h.t || 0, date: h.date || '', clock: h.clock || '', dev: !!h.dev,
              rows: h.rows || [['PLAY TIME', hms(h.frames || 0), 0], ['COMPLETION', (h.percent || 0) + '%', h.percent >= 100 ? 1 : 2],
                               ['MONSTERS MET', String(h.monsters || 0), 0], ['TIMES DOWN', String(h.deaths || 0), 0]] };
    if (h.u) c.s = h.s; else c.png = h.sig || '';
    return c;
  }
  /** This page's cards to the app, at each SAVE and as the page starts (those kept before 0.67 too). The app's that this page
   *  doesn't have stay in the list, so a page whose storage was lost can't empty it. */
  function sendCards() {
    if (!appCards()) return;
    var list = hall.map(cardOf), mine = {}, had = [];
    list.forEach(function (c) { mine[c.at] = 1; });
    try { had = JSON.parse(N.signedCards()); } catch (e) {}
    if (!Array.isArray(had)) had = [];
    list = list.concat(had.filter(function (c) { return c && c.at && !mine[c.at]; })).sort(function (a, b) { return b.at - a.at; }).slice(0, 30);
    try { N.saveCards(JSON.stringify(list)); } catch (e) {}
  }

  // ---- the card
  /** Its rows: [label, value, tone (0 white, 1 green: complete, 2 gold)]. */
  function cardRows(r) {
    function count(k) { var row = r.rows.filter(function (q) { return q[0] === k; })[0]; return row ? [row[2] + '/' + row[3], row[2] >= row[3] ? 1 : 0] : ['-', 0]; }
    return [['PLAY TIME', hms(r.frames), 0], ['COMPLETION', r.percent + '%', r.percent >= 100 ? 1 : 2],
            ['HEART HOLDERS'].concat(count('heart')), ['FIREFLIES'].concat(count('firefly')),
            ['WARP SQUIDS'].concat(count('squid')), ['TALISMANS'].concat(count('talisman')),
            ['FIGHTER GEAR'].concat(count('gear')), ['DANCES'].concat(count('dance')),
            ['MONSTERS MET', r.monsters + '/' + r.monstersOf, r.monsters >= r.monstersOf && r.monstersOf ? 1 : 0],
            ['TIMES DOWN', String(r.deaths), 0]];
  }
  /** The signed card, small: the time as large as fits (up to 6x), the date under it (up to 3x), then the signature. */
  function drawCompact() {
    var r = report;
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    G.frame(ctx, 0, 0, Math.floor(W / 8), Math.floor(H / 8), BOX);
    var ts = Math.max(1, Math.min(6, Math.floor((W - 24) / (r.clock.length * 8))));
    var ds = Math.max(1, Math.min(3, Math.floor((W - 24) / (r.date.length * 8))));
    G.textC(ctx, r.clock, W / 2, 12, C.gold, ts);
    G.textC(ctx, r.date, W / 2, 12 + 8 * ts + 5, C.white, ds);
    var top = 12 + 8 * ts + 5 + 8 * ds + 6, ah = Math.floor(H / 8) * 8 - 12 - top;
    cardBox = { compact: true, clock: [Math.round(W / 2 - r.clock.length * 4 * ts), 12, r.clock.length * 8 * ts, 8 * ts], ts: ts, ds: ds,
                date: [Math.round(W / 2 - r.date.length * 4 * ds), 12 + 8 * ts + 5, r.date.length * 8 * ds, 8 * ds], sig: null };
    if (ah > 4) cardBox.sig = drawInk(r.ink, 12, top, W - 24, ah, Math.max(2, Math.min(4, 1.6 * DP)));   // the box is drawn at about a screen pixel each: a pen that stays whole
    tap(0, 0, W, H, function () { setCompact(false); });
  }
  function endingCard() {
    var r = report, inked = r.ink.length > 0, TONE = [C.white, C.green, C.gold];
    var P = panel(4, 4, W - 8, H - 8, 'QUEST COMPLETE'), y = P.y, rows = cardRows(r);
    var cols = P.w >= 270 ? 2 : 1, gap = 10, colW = Math.floor((P.w - gap * (cols - 1)) / cols), per = Math.ceil(rows.length / cols), rh = 10;
    rows.forEach(function (row, i) {
      var c = Math.floor(i / per), rr = i % per, x0 = P.x + c * (colW + gap), x1 = x0 + colW;
      var lab = row[0].length * 8 + 8 + row[1].length * 8 > colW ? row[0].replace('HEART HOLDERS', 'HEARTS').replace('FIGHTER GEAR', 'GEAR').replace('MONSTERS MET', 'MONSTERS') : row[0];
      G.text(ctx, lab, x0, y + rr * rh, C.lgrey); G.textR(ctx, row[1], x1, y + rr * rh, TONE[row[2]]);
    });
    y += per * rh + 4;
    G.text(ctx, keepMsg || (r.saved ? 'SIGNED' : inked ? 'NOT SAVED YET' : 'SIGN YOUR CARD'), P.x, y, keepMsg ? C.red : r.saved ? C.green : C.ink);
    if (r.dev && !keepMsg) G.textR(ctx, 'DEV CODES USED', P.x + P.w, y, C.red);
    y += 10;
    // the field, a button since 0.67 (nothing is drawn on it, it opens the signing field), with the date and time beside it
    // on the same row (0.65, Dual Playbook 05 "End report") and the buttons under both
    var bt = Math.max(14, Math.min(Math.round(16 * BIG), P.y + P.h - y - 48));       // the buttons' height: LINK BUTTONS' where the field keeps 44 px
    var bx = P.x, bw = P.w - 88, by = y, bh = Math.max(28, P.y + P.h - y - bt - 4);  // 88: the date's 10 letters and a gap
    cardBox = { compact: false, field: [bx, by, bw, bh], date: null, sig: null, buttons: [] };
    ctx.fillStyle = '#100820'; ctx.fillRect(bx, by, bw, bh);
    ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(bx + 0.5, by + 0.5, bw - 1, bh - 1);
    if (inked) cardBox.sig = drawInk(r.ink, bx + 1, by + 1, bw - 2, bh - 2);
    else { var ts = bw >= 192 && bh >= 40 ? 2 : 1; G.textC(ctx, 'TAP TO SIGN', bx + bw / 2, by + Math.floor(bh / 2) - 4 * ts, C.white, ts); }
    tap(bx, by, bw, bh, openPad); buttons[buttons.length - 1].lift = true;
    var dx = bx + bw + 8, mid = by + Math.floor(bh / 2);                             // the date over the time (2x), in the middle of the field's height
    G.text(ctx, r.date, dx, mid - 14, C.white);
    G.textC(ctx, r.clock, dx + 40, mid - 2, C.gold, 2);
    cardBox.date = [dx, mid - 14, 80, 28];
    // CLOSE: in SINGLE SCREEN once it's signed (the card back from its small box), and on a card kept past its ending. Without
    // a panel the card goes with the credits, and one closed there couldn't be had back
    var list = [r.saved ? ['SIGN AGAIN', openPad, true] : inked ? ['SAVE', saveCard, false] : ['SIGN', openPad, true]];
    if (r.over || r.saved && singlePanel()) list.push(['CLOSE', closeCard, false]);
    var lw = Math.floor((P.w - 4 * (list.length - 1)) / list.length);
    list.forEach(function (q, i) { cardButton(cardBox.buttons, q[0], P.x + i * (lw + 4), by + bh + 3, lw, bt, 1, true, i === 0 && !r.saved, q[1], q[2]); });
  }
  // tests/cardsmalltest.py, tests/signtest.py: the card's parts as last drawn (page pixels), what the page shows, its tap targets
  var cardView = '';
  window._linkCard = function () {
    return { credits: credits, report: report ? { saved: report.saved, shut: report.shut, over: report.over, date: report.date, clock: report.clock, t: report.t,
             strokes: report.ink.length, ink: report.ink, shape: report.shape } : null,
             compact: compact, full: full, pad: padOn ? padBox : null, view: cardView, box: cardBox, W: W, H: H, dp: DP, tab: tab, hall: hall.length, msg: keepMsg,
             waiting: performance.now() - swapAt < 250, signing: signing,
             taps: buttons.map(function (b) { return [b.x, b.y, b.w, b.h]; }) };
  };

  // ------------------------------------------------------------------ frame
  var TAB_NAMES = { status: ['SHANTAE', 'HERO'], dances: ['DANCES', 'DANCE'], world: ['MAP', 'MAP'],
                    list: ['PROGRESS', 'PROG'], options: ['OPTIONS', 'OPT'] };
  /** 0.26: the FF button at the bottom right (as Xenogears Dual): toggles the emulator's fast-forward. */
  var FF = ['#...#...', '##..##..', '###.###.', '########', '###.###.', '##..##..', '#...#...'];
  function ffButton(x, y, w, h) {
    var on = !!(N && N.ff && N.ff(-1));
    ctx.fillStyle = on ? C.sel : '#1a0c24'; ctx.fillRect(x + 1, y, w - 2, h); ctx.fillStyle = on ? C.gold : C.dred; ctx.fillRect(x + 1, y, w - 2, 1);
    ctx.fillStyle = on ? C.gold : C.lgrey;
    var s = BIG > 1 ? 2 : 1, gx = x + Math.floor((w - 8 * s) / 2), gy = y + Math.floor((h - 7 * s) / 2);   // LINK BUTTONS: at 2x
    FF.forEach(function (r, j) { for (var i = 0; i < 8; i++) if (r[i] === '#') ctx.fillRect(gx + i * s, gy + j * s, s, s); });
    tap(x, y, w, h, function () { N.ff(2); });
    mark('ff', x, y, w, h);
  }
  function drawTabs() {
    var hasFF = (DUAL || RA) && N && N.ff, cell = Math.round(28 * BIG), ffW = hasFF ? cell : 0;
    var tools = BIG > 1 ? 2 * cell : 0;                   // LINK BUTTONS: the note and the gear are cells here, not at the panel's corner
    var x0 = layout.tabX, y = layout.tabY, w = Math.floor((W - x0 - ffW - tools) / tabs.length);
    if (hasFF) ffButton(W - ffW, y, ffW, H - y);
    if (tools) { noteButton(W - ffW - tools, y, cell, H - y, true); gearButton(W - ffW - cell, y, cell, H - y, true); }
    mark('tabs', x0, y, tabs.length * w, H - y);
    tabs.forEach(function (t, i) {
      var sel = t === tab, x = x0 + i * w, nm = TAB_NAMES[t][0].length * 8 <= w - 4 ? TAB_NAMES[t][0] : TAB_NAMES[t][1];
      ctx.fillStyle = sel ? C.sel : '#1a0c24'; ctx.fillRect(x + 1, y, w - 2, H - y);
      ctx.fillStyle = sel ? C.gold : C.dred; ctx.fillRect(x + 1, y, w - 2, 1);
      G.textC(ctx, nm, x + w / 2, BIG > 1 ? y + Math.floor((H - y - 7) / 2) : y + 5, sel ? C.white : C.lgrey);
      tap(x, y, w, H - y, function () { tab = t; save('sd.tab', t); });
    });
  }
  function idle(msg, sub) {
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    var cy = Math.round(H / 2) - 30;
    G.textC(ctx, 'Shantae', W / 2 + 1, cy + 1, C.dred, 2); G.textC(ctx, 'Shantae', W / 2, cy, C.gold, 2);
    G.textC(ctx, 'LINK', W / 2, cy + 20, C.purple);
    G.textC(ctx, msg, W / 2, cy + 44, C.ink);
    if (sub) G.textC(ctx, sub, W / 2, cy + 56, C.grey);
    for (var i = 0; i < 24; i++) { var sx = (i * 97 + tickN) % W, sy = (i * 53) % H; if ((tickN + i * 7) % 24 < 16) { ctx.fillStyle = [C.gold, C.purple, C.white][i % 3]; ctx.fillRect(sx, sy, 1, 1); } }
  }
  // Shantae Link (RetroArch): what stops the link, and how to set RetroArch up (as Xenogears Link's start screen)
  var RA_WHY = { norom: ['PICK YOUR SHANTAE ROM', 'FOR THE MAP, FONT AND SIGNPOSTS'], badrom: ['THAT ROM IS NOT SHANTAE (USA)', 'PICK THE USA ROM'],
                 noreply: ['NO REPLY FROM RETROARCH', ''], nogame: ['RETROARCH: NO GAME RUNNING', 'LOAD SHANTAE (USA)'],
                 wrong: ['RETROARCH RUNS ANOTHER GAME', 'LOAD SHANTAE (USA)'], nomap: ['THIS CORE HAS NO MEMORY MAP', 'USE GAMBATTE OR MGBA'],
                 '': ['WAITING FOR THE GAME', 'START OR CONTINUE A GAME'] };
  function raIdle() {
    var s = N.raStatus(), why = RA_WHY[s.problem] || RA_WHY[''], y = 10;
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    G.textC(ctx, 'Shantae', W / 2 + 1, y + 1, C.dred, 2); G.textC(ctx, 'Shantae', W / 2, y, C.gold, 2);
    G.textC(ctx, 'LINK FOR RETROARCH', W / 2, y + 20, C.purple); y += 40;
    var wy = y, ww = why[0].length;
    G.textC(ctx, why[0], W / 2, y, s.problem && s.problem !== 'norom' ? C.red : C.ink); y += 11;
    if (window.raRomMsg && /rom/.test(s.problem)) { var rm = window.raRomMsg.substr(0, Math.floor(W / 8)); ww = Math.max(ww, rm.length); G.textC(ctx, rm, W / 2, y, C.red); y += 11; }
    else if (why[1]) { ww = Math.max(ww, why[1].length); G.textC(ctx, why[1], W / 2, y, C.grey); y += 11; }
    mark('why', Math.floor(W / 2 - ww * 4) - 2, wy - 2, ww * 8 + 4, y - wy + 1);              // 0.21: the setup tour's parts
    y += 6;
    var x = Math.max(4, Math.floor((W - 30 * 8) / 2)), sy = y;
    [['USE RETROARCH NIGHTLY', C.teal], ['1 SETTINGS > NETWORK >', C.white], ['  NETWORK COMMANDS: ON', C.white],
     ['2 COMMAND PORT 55355', C.white], ['3 CORE: GAMBATTE OR MGBA', C.white], ['4 LOAD SHANTAE (USA)', C.white]]
      .forEach(function (l) { G.text(ctx, l[0], x, y, l[1]); y += 11; });
    // the first four lines, then the last two: the gold line between them falls in the 3 px gap between two lines
    mark('network', x - 2, sy - 2, 22 * 8 + 4, 4 * 11 - 2);
    mark('core', x - 2, sy + 4 * 11, 24 * 8 + 4, 2 * 11 - 2);
    var bw = Math.min(120, Math.floor((W - 12) / 2)), by = H - 30;   // 0.6: RetroArch is always this device's port 55355
    button(s.rom ? 'NEW ROM' : 'PICK ROM', W / 2 - bw / 2, by, bw, function () { N.pickRom(); });
    mark('rom', Math.round(W / 2 - bw / 2), by, bw, 12);
    if (s.version) G.textC(ctx, ('RETROARCH ' + s.version).substr(0, Math.floor(W / 8)), W / 2, H - 12, C.grey);
    button('TOUR', W - 44, 4, 40, function () { setupAt = 0; });     // 0.21: the setup screen's tour again (top right)
    mark('tour', W - 44, 4, 40, 12);
    setupTick();
  }
  // ------------------------------------------------------------------ the quiet screen (0.65, Dual Playbook 05 "Quiet screen")
  // Shantae Dual, and Shantae Link since 0.21 once it can read the game (until then its setup screen says what's missing;
  // the title and file select were its waiting screen, now quiet as in Dual). When there's nothing to follow here: the game's
  // logo from the ROM (buildLogo) at half opacity, its ink centred both ways on the page's night sky, and only the FF tab to
  // tap, in its corner of the tab bar. In SINGLE SCREEN the app's slide arrow is the other thing to tap; over the game (the
  // overlay) BACK TO GAME is, the overlay's way out as the arrow is the panel's. When (SHANTAE-RAM.md "Quiet screen"):
  //  - no game running; the title and file select (not in play and no hearts yet, as the waiting screen was);
  //  - the opening's intro ($C39D 1);
  //  - talk: $C39D 5 off a town street (the streets are walked in 5);
  //  - in play, a scene holding her ($CB70) or a room change or scripted moment ($C3D5 1, which stops the day's clock: set from
  //    the step that starts an area change to the end of its fade-in; $C3D5 2 stops it all through the Tinkertank's fight);
  //  - on the game's own menus ($C39D 0 with hearts) only for a scene: the inventory sets $C3D5 too, and the page stays;
  //  - the rest of an ending whose card was closed.
  // A held moment goes quiet after two polls (0.2 s) and back after three, so a one-poll blip doesn't flash.
  // Paused (the pause menu over the game) isn't quiet: the last view stays, at 40%, with nothing to tap (draw()).
  var quietOn = false, quietRun = 0, quietOff = 0, quietBox = null;
  function quietHeld() {
    if (st.state === 1) return true;
    var f = N.mem('CB70:1,C3D5:1'), ok = f && f.length >= 4, cut = ok ? parseInt(f.substr(0, 2), 16) : 0, scr = ok && parseInt(f.substr(2, 2), 16) === 1;   // 1 only: the Tinkertank's fight is played with $C3D5 2
    if (st.state === 2) return !!(cut || scr);
    if (st.state === 5) return !!(cut || scr) || !(window.ShantaeMap && ShantaeMap.onStreet && ShantaeMap.onStreet(N));
    return !!cut;
  }
  function quietTick() {
    if (!DUAL && !RA) { quietOn = false; return; }
    if (!st || (credits ? !!(report && report.shut) : !st.inGame && !st.maxHearts)) { quietOn = true; quietRun = quietOff = 0; return; }
    if (!credits && quietHeld()) { quietOff = 0; if (++quietRun >= 2) quietOn = true; return; }
    quietRun = 0;
    if (quietOn && (++quietOff >= 3 || credits)) quietOn = false;   // the end card shows at once
    if (!quietOn) quietOff = 0;
  }
  function drawQuiet() {
    cardView = 'quiet';
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    buildLogo();
    var A = 0.5, barH = H - layout.tabY, lw = logo ? logo.w : 56, lh = logo ? logo.h : 8;   // no logo: the name, 7 letters
    var s = Math.max(1, Math.min(3, Math.floor(Math.min((W - 16) / lw, (H - 2 * barH - 16) / lh))));
    var x = Math.round((W - lw * s) / 2), y = Math.round((H - lh * s) / 2);
    for (var i = 0; i < 24; i++) {                       // the night sky's stars (the waiting screen's, held still), off the logo
      var sx = (i * 97 + 31) % W, sy = (i * 53 + 17) % H;
      if (sx >= x - 3 && sx < x + lw * s + 3 && sy >= y - 3 && sy < y + lh * s + 3) continue;
      if ((Math.floor(tickN / 4) + i * 7) % 24 < 16) { ctx.fillStyle = [C.gold, C.purple, C.white][i % 3]; ctx.fillRect(sx, sy, 1, 1); }
    }
    ctx.save(); ctx.globalAlpha = A; ctx.imageSmoothingEnabled = false;
    if (logo) ctx.drawImage(logo.img, x, y, lw * s, lh * s);
    else G.text(ctx, 'Shantae', x, y, C.gold, s);
    ctx.restore();
    quietBox = { x: x, y: y, w: lw * s, h: lh * s, s: s, rom: !!logo, alpha: A, ink: logo ? logo.ink : 0 };
    var cell = Math.round(28 * BIG);
    quietBox.ff = N && N.ff ? [W - cell, layout.tabY, cell, H - layout.tabY] : null;
    if (quietBox.ff) ffButton(W - cell, layout.tabY, cell, H - layout.tabY);
    if (N.overlay && N.overlay()) button('BACK TO GAME', W / 2 - 50, H - 30, 100, function () { N.close(); });
    danceTick();
  }
  // tests/quiettest.py: what the quiet screen drew (page pixels) and what can be tapped
  window._linkQuiet = function () {
    return { on: quietOn, view: cardView, box: quietBox, W: W, H: H, tab: tab, big: BIG, paused: !!(N && N.paused && N.paused()), boss: boss.length,
             logo: logo ? { w: logo.w, h: logo.h, ink: logo.ink } : null, taps: buttons.map(function (b) { return [b.x, b.y, b.w, b.h]; }) };
  };

  function draw() {
    drawView();
    // SCREEN LOOK (0.70) over all of it, the signing field too. SINGLE SCREEN's small signed card goes without: there's no room
    // for a pattern, and its time has to be read
    if (LOOK) { if (plain) LOOK.hide(); else LOOK.show(cv, W, H); }
  }
  function drawView() {
    drawPage();
    // 0.65: the pause menu is over the game: the last view at 40%, no taps. Shantae Link 0.21: RetroArch paused (its
    // GET_STATUS says PAUSED: ra.js paused()), over a game it can read (its setup screen stays as it is)
    if ((DUAL && !RA || RA && st) && N.paused && N.paused()) {
      ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(0, 0, W, H); buttons = []; padBox = null;
    }
    if (!hangMsg) return;
    ctx.fillStyle = C.dred; ctx.fillRect(0, 0, W, 24);
    G.textC(ctx, 'THE APP FROZE LAST TIME: TAP', W / 2, 3, C.white);
    G.textC(ctx, hangMsg.toUpperCase().substr(0, Math.floor(W / 8)), W / 2, 13, C.gold);
    tap(0, 0, W, 24, function () { hangMsg = ''; });
  }
  function drawPage() {
    buttons = []; plain = false;
    tourBox = {}; tourCard = null;
    var tour = tourLive();                               // Dual 0.62: the tour's step picks the tab before anything is drawn
    if (tour) tourApply();
    // the title screen and file select (0.47 / Link 0.14): no game in memory yet (not in play and no hearts, as the 3DS
    // port), so the waiting screen instead of an empty status. The gear still opens OPTIONS (state slots).
    var waiting = !!st && !st.inGame && !st.maxHearts && !credits;
    if (st) setupSince = 0;                              // Link 0.21: the setup tour waits for 1.5 s of its screen in a row
    if (cardUp()) {                                      // ahead of everything (0.67): a card kept past its ending is drawn from the report alone
      setupSince = 0;
      ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
      cardView = padOn ? 'pad' : compact && report.saved ? 'small' : 'card';
      plain = cardView === 'small';
      if (padOn) drawPad(); else if (cardView === 'small') drawCompact(); else endingCard();
      danceTick();
      return;
    }
    if (tabs.indexOf(tab) < 0 && tab !== 'options') tab = tabs[0];   // 0.67: here and not in resize(), so the card's other sizes keep the tab
    if ((DUAL || RA) && shop && st && !credits) { drawShop(); return; }   // 0.66: a shop's list is up (in its talk: else quiet)
    // 0.65: the quiet screen; Shantae Link 0.21 too, once the game can be read (before that, its setup screen says why not)
    if (DUAL && !RA ? !st || quietOn : RA && !!st && quietOn) { drawQuiet(); return; }
    if (!st || (waiting && tab !== 'options')) {
      ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
      if (RA && !st) {                                   // Shantae Link's setup screen, and its tour over it (0.21)
        raIdle();
        if (setupAt >= 0) setupAt = drawTourCard(setupSteps(), setupAt, setupStep, 'setup');
        return;
      }
      idle(DUAL || RA ? 'WAITING FOR THE GAME' : 'SHANTAE DUAL ONLY', DUAL || RA ? 'START OR CONTINUE A GAME' : '');
      if (waiting && BIG > 1) { var gw = Math.round(28 * BIG); gearButton(W - 4 - gw, 4, gw, Math.round(16 * BIG), true); }   // no tab bar here
      else if (waiting) gearButton(layout.pane.x + Math.floor(layout.pane.w / 8) * 8 - 20, layout.pane.y - 2);
      if (DUAL && N.overlay && N.overlay()) { button('BACK TO GAME', W / 2 - 50, H - 30, 100, function () { N.close(); }); }
      return;
    }
    ctx.fillStyle = '#0c0418'; ctx.fillRect(0, 0, W, H);
    cardView = 'page';
    if (layout.side && !waiting) { var sp = panel(layout.side.x, layout.side.y, layout.side.w, layout.side.h, 'SHANTAE'); drawStatus(sp); }
    var title = { status: 'SHANTAE', items: 'ITEMS', dances: 'DANCES', world: worldView === 'map' ? 'MAP' : 'SIGNPOSTS', list: 'PROGRESS', options: 'OPTIONS' }[tab];
    var extra = null;
    if (tab === 'world' && worldView === 'map' && window.ShantaeMap) {     // the map's panel is named after the place,
      var left = ((st.night ? 0x10000 : 0x8000) - st.time) / 4;            // then the time to dusk / dawn (0.14)
      var tcol = st.night ? C.purple : C.gold, tt = (st.night ? 'DAWN IN ' : 'DUSK IN ') + mmss(left);
      // Dual 0.59: a name that doesn't fit drops the timer's words first (the sun or moon says which), then is cut. The room
      // runs from the title's start to the note (with LINK BUTTONS the gear and note are in the tab bar: to the frame's corner)
      var nm = ShantaeMap.title(), room = Math.floor((Math.floor(layout.pane.w / 8) * 8 - (BIG === 1 ? 54 : 20)) / 8) - 3;
      if (nm && nm.length > room - tt.length) tt = mmss(left);
      extra = [tt, tcol, dayIcon(st.night, st.night ? C.moon : C.sun), function () { ShantaeMap.card('night'); }];   // 0.24: tap the timer: night card
      var mx = room - tt.length;
      if (nm) title = nm.length > mx ? nm.substr(0, Math.max(4, mx - 1)) + '.' : nm;
    }
    var p = panel(layout.pane.x, layout.pane.y, layout.pane.w, layout.pane.h, title, extra);
    var bst = bossStrip();                               // Dual 0.59: the small boss bars' strip, under the view
    if (bst) p = { x: p.x, y: p.y, w: p.w, h: p.h - bst };
    if (BIG === 1) {                                     // LINK BUTTONS: they're in the tab bar instead
      gearButton(layout.pane.x + Math.floor(layout.pane.w / 8) * 8 - 20, layout.pane.y - 2);
      noteButton(layout.pane.x + Math.floor(layout.pane.w / 8) * 8 - 40, layout.pane.y - 2);
    }
    if (tab === 'status') drawStatus(p);
    else if (tab === 'dances') drawDances(p);
    else if (tab === 'world') drawWorld(p);
    else if (tab === 'list') drawProgress(p);
    else if (tab === 'options') drawOptions(p);
    drawBoss(p);
    drawTabs();
    danceTick();
    if (dancePop) drawDancePop();
    if (tour) drawTour();                                // last: over everything, its catch-all and buttons on top
  }

  /** Where a finger is, in page pixels: under the CRT's curved glass (0.70, screen.js) the part of the page that's seen there. */
  function touchAt(e) {
    var r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, u = x / r.width, v = y / r.height, q = LOOK ? LOOK.from(u, v) : [u, v];
    if (q[0] !== u || q[1] !== v) { x = q[0] * r.width; y = q[1] * r.height; }       // flat: the sums are the old ones to the last bit
    return [x * W / r.width, y * H / r.height];
  }
  function logical(e) { var q = touchAt(e); return [Math.floor(q[0]), Math.floor(q[1])]; }
  // A tap acts on pointer down, except on areas that can also be dragged (the map): those act on release if the
  // finger didn't move, and pass the movement on while it does. Those that open the signing field (lift, 0.67) act on
  // release wherever the finger is by then, so the field never comes up under a finger that's down.
  var drag = null;
  cv.addEventListener('pointerdown', function (e) {
    // 0.67: while a finger writes (or holds such a button) another does nothing: a resting palm. Nor does anything for 250 ms
    // after the ending's card, its signing field or its small box came up or went (swapped): the whole press is dropped
    if (signing !== null || press || performance.now() - swapAt < 250) return;
    var q = logical(e), b = null, bi = -1;
    for (var i = buttons.length - 1; i >= 0 && !b; i--) {
      var c = buttons[i];
      if (q[0] >= c.x && q[0] < c.x + c.w && q[1] >= c.y && q[1] < c.y + c.h) { b = c; bi = i; }
    }
    if (!b && padOn) {                                   // the signing field
      var f = padBox;
      if (f && q[0] >= f.x && q[0] < f.x + f.w && q[1] >= f.y && q[1] < f.y + f.h) { strokeStart(e); draw(); }
      return;
    }
    if (BIG > 1 && !(b && small(b))) b = nearSmall(q, bi) || b;   // LINK BUTTONS: a near miss of a small button is a tap on it
    if (b) {
      if (b.lift) { press = { id: e.pointerId, b: b }; try { cv.setPointerCapture(e.pointerId); } catch (x) {} return; }
      if (DUAL && !RA && !b.slot) slotArm = null;                 // save cards: tapping any other button disarms
      if (b.drag) { drag = { b: b, x0: q[0], y0: q[1], x: q[0], y: q[1], moved: false }; try { cv.setPointerCapture(e.pointerId); } catch (x) {} return; }
      b.fn(); draw(); return;
    }
    slotArm = null;
  });
  function small(b) { return b.w < 20 || b.h < 20; }
  /** The small button nearest a tap within 4 * BIG page pixels: for a tap that hit no small button (none at all, or only
   *  a big area such as the map or a pop-up's background). Only buttons drawn over what the tap hit (index above `over`)
   *  count, so a pop-up keeps the page under it out of reach. The topmost wins a tie. */
  function nearSmall(q, over) {
    var best = null, bd = 4 * BIG + 0.5;
    for (var i = buttons.length - 1; i > over; i--) {
      var c = buttons[i]; if (!small(c)) continue;
      var d = Math.max(c.x - q[0], 0, q[0] - (c.x + c.w - 1), c.y - q[1], q[1] - (c.y + c.h - 1));
      if (d < bd) { bd = d; best = c; }
    }
    return best;
  }
  cv.addEventListener('pointermove', function (e) {
    if (signing !== null) { if (e.pointerId === signing) { strokeMove(e); draw(); } return; }
    if (!drag) return;
    var q = logical(e);
    if (!drag.moved && Math.abs(q[0] - drag.x0) + Math.abs(q[1] - drag.y0) > 5) drag.moved = true;
    if (drag.moved) { drag.b.drag(q[0] - drag.x, q[1] - drag.y); drag.x = q[0]; drag.y = q[1]; draw(); }
  });
  var endDrag = function () { if (!drag) return; var d = drag; drag = null; if (!d.moved) d.b.fn(); draw(); };
  cv.addEventListener('pointerup', function (e) {
    if (signing !== null) { if (e.pointerId === signing) { strokeMove(e); signing = null; draw(); } return; }
    if (press) { if (e.pointerId === press.id) { var b = press.b; press = null; b.fn(); draw(); } return; }
    endDrag();
  });
  cv.addEventListener('pointercancel', function (e) {    // the system took the touch away: the stroke so far stays, a button isn't pressed
    if (e.pointerId === signing) signing = null;
    if (press && e.pointerId === press.id) press = null;
    drag = null;
  });

  tab = load('sd.tab', 'status'); if (tab === 'items') tab = 'status';   // 0.9: items live on the SHANTAE tab
  if (tab === 'dances') tab = 'world';                                  // 0.15: dances pop up on Select
  loadRom(); resize();
  sendCards();                                                          // 0.67: the signed cards this page has, to the app's menus
  setInterval(tick, 100);
  // Shantae Link 0.10: between ticks, while she moves on the map, just the marker and camera (as Xenogears Link's light polls)
  if (RA) setInterval(function () {
    var on = tab === 'world' && worldView === 'map';
    N.mapOn(on);
    if (on && st && N.moving() && window.ShantaeMap && ShantaeMap.track(N)) { stage('draw'); draw(); stage('idle'); }
  }, 50);
})();
