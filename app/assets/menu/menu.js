/* menu.js - launcher and pause menu for Shantae Dual. Talks to MainActivity.Host (window.Host).
 * Drawn at Game Boy scale in the game's own font, inside the game's own text-box frames. */
(function () {
  'use strict';
  var G = GbGfx;
  var H0 = window.Host || {   // browser preview stub
    info: function () { return JSON.stringify({ version: 'dev', mode: 'launcher', rom: { present: false }, auto: false, settings: {}, slots: [], screens: {} }); },
    font: function () { return ''; }, binds: function () { return '[]'; }
  };
  var cv = document.getElementById('c'), ctx = cv.getContext('2d');
  var W = 256, H = 240, info = {}, page = 'main', sel = 0, scroll = 0, rows = [], tick = 0, toastMsg = '', toastT = 0;
  var thumbs = {}, binds = [], waiting = -1, confirm = null;
  var arm = null, stMsg = '', stMsgAt = 0, focus = 0, lastCol = 0;     // SAVE STATES (0.60): the armed button, the message, the d-pad's button
  // 0.28: the menus made from the game's own screens (0.2-0.27, gbkit.js) are gone; this is the only look.
  // colours of the game's text box (CGB palette 7 after LCD colour correction) and Shantae's purple / gold
  var C = { white: '#f8f0e0', ink: '#f8e070', red: '#e0584a', dred: '#702830', purple: '#b070e8', dpurple: '#3a1858', night: '#180a28',
            gold: '#f8c048', grey: '#887898', lgrey: '#c8b8d8', green: '#78e098', yellow: '#f8e070', sel: '#5a2a78', teal: '#68d8f0' };
  var BOX = { ink: C.ink, red: C.red, fill: '#000' };

  // launcher music (music.js): only on the launcher, never over the game or the pause menu
  var Mu = window.Music || { play: function () {}, stop: function () {}, resume: function () {} };
  // MENU MUSIC: the game's own title theme (extracted, played by Android) or the 0.1 synth tune, launcher only.
  function music() {
    var s = info.settings || {}, on = info.mode === 'launcher' && s.music !== false && !info.extracting;
    var game = on && s.musicSrc !== 'synth' && H0.titleMusic && H0.titleMusic(true);
    if (!game && H0.titleMusic && !(on && s.musicSrc !== 'synth')) H0.titleMusic(false);
    if (on && !game) Mu.play(); else Mu.stop();
  }
  window.musicStop = function () { Mu.stop(); if (H0.titleMusic) H0.titleMusic(false); };
  window.musicStart = function () { refreshInfo(); music(); };

  function refreshInfo() {
    try { info = JSON.parse(H0.info()); } catch (e) { info = {}; }
    if (!G.hasFont()) { var f = G.b64(H0.font()); if (f.length >= 0x800) G.setFont(f); }
  }
  window.onAssets = function () { refreshInfo(); build(); draw(); music(); };
  window.onExtract = function (p) { info.extractPct = p; draw(); };
  window.refresh = function () { refreshInfo(); if (page === 'ach') loadAch(); if (page === 'cards') loadCards(); build(); draw(); music(); };   // 0.61: the list read again
  window.show = function (mode) { refreshInfo(); page = 'main'; sel = 0; scroll = 0; confirm = null; thumbs = {}; arm = null; stMsg = ''; tourBinds = null; build(); draw(); music(); };
  window.toast = function (m) { toastMsg = m; toastT = tick + 40; draw(); };
  // CONTROLLER BUTTONS (0.65, River King Dual 0.23's): the row changed; -1 cancelled (BACK); -2 refused (a combo's key the
  // same as the COMBO KEY)
  window.onRebind = function (i) {
    waiting = -1; loadBinds(); build();
    if (i === -1) toast('NOT CHANGED'); else if (i === -2) toast('NO: THAT IS THE COMBO KEY');
    draw();
  };

  function resize() {
    var r = innerWidth / Math.max(1, innerHeight);
    if (r >= 1) { H = 240; W = Math.max(256, Math.round(240 * r)); } else { W = 256; H = Math.round(256 / r); }
    cv.width = W; cv.height = H; ctx.imageSmoothingEnabled = false;
    if (pv) { var dpr = window.devicePixelRatio || 1; pv.width = Math.max(1, Math.round(innerWidth * dpr)); pv.height = Math.max(1, Math.round(innerHeight * dpr)); }
    draw();
  }
  addEventListener('resize', resize);
  /** SCREEN LOOK (0.70, ../link/screen.js) over what was just drawn. RetroAchievements' badges and a signed card's ink are on a
   *  canvas of their own (#pics), which isn't bent, so the glass is flat while there are any. */
  function showLook() {
    var L = window.SdScreen, k = (info.settings || {}).screen;
    if (L) { L.set(k === 'crt' && pics.length ? 'crtflat' : k); L.show(cv); }
  }
  /** Where a finger is, in the menu's pixels: under the CRT's curved glass, the part of the menu that's seen there. */
  function touchAt(e) {
    var u = e.clientX / innerWidth, v = e.clientY / innerHeight, q = window.SdScreen ? SdScreen.from(u, v) : [u, v];
    return q[0] === u && q[1] === v ? [e.clientX * W / innerWidth, e.clientY * H / innerHeight] : [q[0] * W, q[1] * H];   // flat: the old sums
  }

  // ------------------------------------------------------------------ pages
  function set(k, v) { H0.set(k, String(v)); info.settings[k] = v; }
  function cycle(k, list, dir) {
    var i = list.indexOf(String(info.settings[k] == null ? list[0] : info.settings[k])); i = (i + (dir || 1) + list.length) % list.length; set(k, list[i]);
  }
  function onoff(v) { return v ? 'ON' : 'OFF'; }

  function build() {
    var s = info.settings || {}, rom = info.rom || {};
    rows = [];
    var opt = function (label, value, fn) { rows.push({ label: label, value: value, fn: fn }); };
    var sub = function (label, p) { rows.push({ label: label, value: '>', fn: function () { go(p); } }); };
    var backRow = function () { rows.push({ label: 'BACK', fn: back }); };
    if (page === 'main') {
      var pause = info.mode === 'pause';
      // The standard rows (0.65, Dual Playbook 05 "Launcher and pause": Portrait of Ruin Dual 0.35's, which the user made the
      // standard on Dec 9; River King Dual 0.23's in this look). In play: RESUME, the Link row, SAVE STATES, ACHIEVEMENTS,
      // SETTINGS, RESET (asks), QUIT TO TITLE. The launcher: CONTINUE (when there's a place to go back to), START GAME (dim
      // until there's a ROM), SAVE STATES (dim while no slot is saved: it can only load here), ACHIEVEMENTS, CHANGE ROM or
      // PICK ROM (the cursor starts there before there's a ROM), SETTINGS, EXIT. 0.60-0.64: NEW GAME or START, LOAD STATE,
      // SELECT ROM.
      if (pause) {
        rows.push({ label: 'RESUME', fn: function () { H0.resume(); } });
        // LINK PANEL where Link slides in over the game (SINGLE SCREEN), LINK SCREEN where it covers it; neither while it shows
        if (!info.linkShown) rows.push({ label: s.layout === 'single' ? 'LINK PANEL' : 'LINK SCREEN', fn: function () { H0.showLink(true); } });
        rows.push({ label: 'SAVE STATES', fn: function () { go('states'); } });     // 0.60: one page, SAVE and LOAD on each card
        if (raSet()) rows.push({ label: 'ACHIEVEMENTS', fn: openAch });                // 0.61: while a set is loaded
        if (hasCards()) rows.push({ label: 'SIGNED CARDS', fn: openCards });           // 0.67: once an ending card is signed
        rows.push({ label: 'SETTINGS', fn: function () { go('settings'); } });
        rows.push({ label: 'RESET', fn: function () { ask('RESET THE GAME?', function () { H0.reset(); }); } });
        rows.push({ label: 'QUIT TO TITLE', fn: function () { H0.quit(); } });
      } else {
        var saved = (info.slots || []).some(function (q) { return q.time; });
        if (rom.present && info.auto) rows.push({ label: 'CONTINUE', fn: function () { H0.start(true); } });
        rows.push({ label: 'START GAME', dim: !rom.present, fn: function () {
          // River King Dual 0.25's words: 'START OVER? CONTINUE DATA STAYS' read as the opposite, and was cut on 256 wide
          if (info.auto) ask('LOSE CONTINUE\'S PLACE?', function () { H0.start(false); }); else H0.start(false);
        } });
        rows.push({ label: 'SAVE STATES', dim: !rom.present || !saved, fn: function () { go('states'); } });   // the pause menu's page, SAVE dim
        if (rom.present && raSet()) rows.push({ label: 'ACHIEVEMENTS', fn: openAch });  // 0.61: the set stays after a game
        rows.push({ label: rom.present ? 'CHANGE ROM' : 'PICK ROM', first: !rom.present, fn: function () { H0.pickRom(); } });
        rows.push({ label: 'SETTINGS', fn: function () { go('settings'); } });
        rows.push({ label: 'EXIT', fn: function () { H0.exit(); } });
      }
    } else if (page === 'states') {
      // drawn and driven by statesPage() / statesPad(): four cards and BACK, no rows
    } else if (page === 'settings') {             // categories
      sub('DISPLAY', 'display');
      sub('SCREENS', 'screens');
      sub('CONTROLS', 'controls');
      sub('SOUND', 'sound');
      sub('GAMEPLAY', 'gameplay');
      if (info.recomp) sub('RECOMP', 'recomp');
      // 0.61: RetroAchievements, softcore, off at first (Dual Playbook 13); the row says whether it's on, and opens its page
      if (info.ra) rows.push({ label: 'RETROACHIEVEMENTS', value: onoff(info.ra.on), nav: true, fn: function () { go('ra'); } });
      // 0.67: the launcher's way to the signed cards (its first page keeps the standard rows); the pause menu has the row there
      if (hasCards() && info.mode !== 'pause') rows.push({ label: 'SIGNED CARDS', value: '>', fn: openCards });
      sub('SYSTEM', 'system');
      backRow();
    } else if (page === 'ra') {
      // RETROACHIEVEMENTS (0.61, Wario Land 2 Dual 0.14's page): LOG IN opens the app's own box for the name and password
      // (the password never comes to this page); only the token RetroAchievements gives back is kept.
      var ra = info.ra || {};
      opt('RETROACHIEVEMENTS', onoff(ra.on), function () { H0.raOn(!ra.on); });
      if (ra.user) rows.push({ label: 'LOG OUT', fn: function () { H0.raLogout(); } });
      else rows.push({ label: ra.state === 'busy' ? 'LOGGING IN...' : 'LOG IN', dim: ra.state === 'busy', fn: function () { if (ra.state !== 'busy') H0.raLogin(); } });
      if (raSet()) rows.push({ label: 'ACHIEVEMENTS', value: '>', fn: openAch });
      backRow();
      raLines().forEach(function (l) { rows.push({ head: l[0], note: true, c: l[1] }); });
    } else if (page === 'ach') {
      // drawn and driven by achPage() / achPad(): the list and BACK, no rows
    } else if (page === 'cards') {
      // drawn and driven by cardsPage() / cardsPad(): a card, NEWER, BACK and OLDER, no rows
    } else if (page === 'recomp') {               // the recomp's changes to the game, on as upstream has them
      [['input_lag', 'LESS INPUT LAG'], ['smooth_moves', 'SMOOTH MOVES'], ['air_speed', 'AIR SPEED B'], ['fast_crawl', 'FAST CRAWL'],
       ['smooth_forms', 'SMOOTH FORMS'], ['easy_dance', 'EASY DANCE'], ['quick_steps', 'QUICK STEPS'], ['safe_transform', 'SAFE TRANSFORM']].forEach(function (o) {
        var k = 'rc_' + o[0];
        opt(o[1], onoff(s[k] !== false), function () { set(k, !(s[k] !== false)); });
      });
      opt('WHIP MOVING', { 0: 'ORIGINAL', 1: 'SLIDE', 2: 'CANCEL' }[s.rc_whip] || 'SLIDE', function (d) { cycle('rc_whip', ['0', '1', '2'], d); });
      opt('TEXT', { 0: 'ORIGINAL', 10: 'INSTANT' }[s.rc_text_speed] || 'INSTANT', function (d) { cycle('rc_text_speed', ['0', '10'], d); });
      backRow();
    } else if (page === 'display') {
      opt('SHAPE', { square: '10:9', stretch: 'STRETCH' }[s.aspect] || '10:9', function (d) { cycle('aspect', ['square', 'stretch'], d); });
      opt('INTEGER SCALE', onoff(s.integer), function () { set('integer', !s.integer); });
      if (!info.recomp) {                               // gambatte's: the recomp draws its own way
        opt('COLORS', { lcd: 'GBC LCD', vivid: 'VIVID' }[s.color] || 'GBC LCD', function (d) { cycle('color', ['lcd', 'vivid'], d); });
        opt('ALL SPRITES', onoff(s.allSprites !== false), function () { set('allSprites', !(s.allSprites !== false)); });
      }
      // SCREEN LOOK (0.70; Dual Playbook 05, the user: "Add the LCD filter, CRT ones"): on the game, the Link screen and these pages at once
      opt('SCREEN LOOK', { lcd: 'LCD GRID', crt: 'CRT CURVED', crtflat: 'CRT FLAT' }[s.screen] || 'OFF', function (d) { cycle('screen', ['off', 'lcd', 'crt', 'crtflat'], d); });
      if (!info.linux) opt('WIDE VIEW', onoff(s.wideView !== false), function () { set('wideView', !(s.wideView !== false)); });
      if (info.recomp) opt('VIEW SIZE', { 144: 'NORMAL', 180: 'LARGER', 216: 'LARGEST' }[s.viewRows] || 'NORMAL', function (d) { cycle('viewRows', ['144', '180', '216'], d); });
      if (!info.linux) opt('16:9 BORDERS', onoff(s.bezels), function () { set('bezels', !s.bezels); });
      opt('SHOW FPS', onoff(s.stats), function () { set('stats', !s.stats); });
      backRow();
    } else if (page === 'screens') {
      if (!info.linux) opt('LAYOUT', { second: 'SECOND SCREEN', single: 'SINGLE SCREEN' }[s.layout] || 'SECOND SCREEN', function (d) { cycle('layout', ['second', 'single'], d); });
      // 0.48: the Link screen's tabs, gear, dance rows and small buttons bigger, for small screens (N.buttons() on the page)
      if (!info.linux) opt('LINK BUTTONS', { 100: 'NORMAL', 150: 'LARGE', 200: 'LARGER' }[s.linkButtons] || 'NORMAL', function (d) { cycle('linkButtons', ['100', '150', '200'], d); });
      if (info.linux || s.layout !== 'single') {        // on one screen the rest don't apply
        if (!info.linux) opt('SPLIT', { auto: 'AUTO', off: 'OFF', lr: 'SIDE BY SIDE', tb: 'TOP + BOTTOM' }[s.split] || 'AUTO', function (d) { cycle('split', ['auto', 'off', 'lr', 'tb'], d); });
        if (!info.linux && (s.split === 'lr' || s.split === 'tb')) opt('HINGE GAP', (s.gap || 0) + 'DP', function (d) { cycle('gap', ['0', '16', '26', '34', '40'], d); });
        opt('SWAP SCREENS', onoff(s.swap), function () { set('swap', !s.swap); });
        if (!info.linux) opt('LINK SIDE PANEL', onoff(s.side), function () { set('side', !s.side); });
        if (!info.linux) opt('SECOND DISPLAY', onoff(s.useExternal), function () { set('useExternal', !s.useExternal); });
      }
      backRow();
    } else if (page === 'controls') {
      if (!info.linux) opt('TOUCH PAD', String(s.touch || 'auto').toUpperCase(), function (d) { cycle('touch', ['auto', 'on', 'off'], d); });
      // which way AUTO went right now (0.65, Dual Playbook 05 "Touch pad"): it follows a controller connecting or leaving
      if (!info.linux && (s.touch || 'auto') === 'auto') rows.push({ head: info.controller ? 'CONTROLLER ON: PAD HIDDEN' : 'NO CONTROLLER: PAD SHOWN', note: true });
      if (!info.linux) opt('PAD OPACITY', (s.padOpacity || 70) + '%', function (d) {
        var v = (s.padOpacity || 70) + 10 * (d || 1); if (v > 100) v = 20; if (v < 20) v = 100; set('padOpacity', v); });
      rows.push({ label: 'CONTROLLER BUTTONS', value: '>', fn: function () { loadBinds(); go('buttons'); } });
      backRow();
    } else if (page === 'sound') {
      opt('GAME SOUND', onoff(s.audio), function () { set('audio', !s.audio); });
      var srcs = ['game', 'synth', 'off'], names = { game: 'TITLE THEME', synth: 'SEQUIN NIGHTS', off: 'OFF' };
      if (!info.assets) { srcs = ['synth', 'off']; }
      var cur = s.music === false ? 'off' : (s.musicSrc === 'synth' || !info.assets ? 'synth' : 'game');
      opt('MENU MUSIC', names[cur], function (d) {
        var i = (srcs.indexOf(cur) + (d || 1) + srcs.length) % srcs.length, v = srcs[i];
        set('music', v !== 'off'); if (v !== 'off') set('musicSrc', v);
        music();
      });
      backRow();
    } else if (page === 'gameplay') {
      opt('NO SLOWDOWN', onoff(s.overclock !== false), function () { set('overclock', !(s.overclock !== false)); });
      opt('GBA MODE', onoff(s.gbaMode !== false), function () {
        set('gbaMode', !(s.gbaMode !== false));
        if (info.mode === 'pause') toast('TAKES EFFECT AFTER RESET');
      });
      rows.push({ head: 'GBA: BRIGHTER + TINKERBAT', note: true });
      // REWIND (0.65, native/rewind.c; on by default, Dual Playbook 05 "Combos"): held by its combo or its own key under
      // CONTROLLER BUTTONS. Not in the recomp alpha (info.rewindOk false there).
      if (info.rewindOk) {
        opt('REWIND', onoff(s.rewind !== false), function () { set('rewind', !(s.rewind !== false)); });
        if (s.rewind !== false) rows.push({ head: rewindKeys(), note: true });       // which keys hold it, as bound now
      }
      if (s.devUnlock) sub('PLAYTEST CODES', 'dev');
      backRow();
    } else if (page === 'system') {
      rows.push({ label: rom.present ? 'CHANGE ROM' : 'PICK ROM', value: '>', fn: function () { H0.pickRom(); } });
      opt('SKIP LAUNCHER', onoff(s.skipLauncher), function () { set('skipLauncher', !s.skipLauncher); });
      if (info.assets || info.extracting) {
        rows.push({ label: 'RECORD TITLE MUSIC', value: 'GO', fn: function () {
          if (info.mode === 'pause') { toast('QUIT TO TITLE FIRST'); return; }
          ask('RECORD IT AGAIN?', function () { H0.extractAgain(); });
        } });
      }
      // 0.65 (Dual Playbook 16, Wario Land 2 Dual 0.20's rows): the game's battery save in and out, RetroArch's .srm and
      // other emulators'. IMPORT from the launcher only, since a running game writes its own save over a new one; the file
      // must hold a game the game's own file check takes (SaveFile.gameFiles). Not in the recomp alpha, which keeps its
      // save its own way.
      if (!info.recomp && H0.importSave) {
        rows.push({ label: 'IMPORT SAVE', value: '>', fn: function () {
          if (info.mode === 'pause') { toast('QUIT TO TITLE FIRST'); return; }
          H0.importSave();
        } });
        rows.push({ label: 'EXPORT SAVE', value: '>', fn: function () { H0.exportSave(); } });
      }
      // the launcher's tour again (0.62), from the launcher only: it is about the launcher's rows
      if (info.mode !== 'pause') rows.push({ label: 'APP TOUR', value: 'GO', fn: function () { stack = []; page = 'main'; sel = 0; scroll = 0; tourAt = 0; tourAsked = true; tourBinds = null; } });
      rows.push({ head: 'SHANTAE DUAL ' + (info.version || ''), note: true });
      // 0.65: the code that isn't ours, and its licence (the texts are in the APK under assets/licenses)
      rows.push({ head: info.recomp ? 'SHANTAE RECOMP (ALPHA)' : 'GAMBATTE (GPL V2)', note: true });
      rows.push({ head: 'RCHEEVOS (MIT)', note: true });
      rows.push({ head: 'WIDE VIEW: POLYFORM NC 1.0', note: true });      // wide.c, ported from the recomp
      rows.push({ head: 'TEXTS: ASSETS/LICENSES', note: true });
      // the phone or handheld and its screen: the launcher's foot until 0.64 (River King Dual's UI review moved it here)
      var sc = info.screens || {};
      if (sc.size) rows.push({ head: (String(sc.model || '').toUpperCase().substr(0, 14) + ' ' + sc.size).trim(), note: true });
      backRow();
    } else if (page === 'dev') {
      rows.push({ head: 'CHEATS FOR TESTING', note: true });
      opt('INFINITE HEARTS', onoff(s.codeHearts), function () { set('codeHearts', !s.codeHearts); });
      opt('INFINITE GEMS', onoff(s.codeGems), function () { set('codeGems', !s.codeGems); });
      var act = function (label, what) { rows.push({ label: label, value: 'GO', fn: function () { toast(H0.dev(what)); } }); };
      act('10 OF EVERY ITEM', 'items');
      act('ALL DANCES + STONES', 'dances');
      act('REFILL HEARTS', 'refill');
      act('ADD A HEART', 'hearts');
      act('ADD 4 WARP SQUIDS', 'squids');
      act('9 LIVES', 'lives');
      sub('ROOM WARP', 'warp');
      if (info.gfxOk) sub('HD-2D EFFECTS', 'gfx');
      rows.push({ head: '3D VIEW (LEVEL ROOMS)', note: true });
      opt('3D VIEW', onoff(s.view3d), function () { set('view3d', !s.view3d); });
      opt('3D CAMERA', CAM_NAMES[s.cam3d] || 'FLAT', function (d) { cycle('cam3d', Object.keys(CAM_NAMES), d); });
      backRow();
    } else if (page === 'gfx') {
      // HD-2D EFFECTS (0.68, native/gfxmap.inc and GfxRenderer.java; Dual Playbook 05): all off at first
      if (info.gfxCant) {
        (/ANDROID/.test(info.gfxCant) ? ['THESE NEED', 'ANDROID 10 OR NEWER'] : ['THESE STOPPED WORKING.', 'RESTART THE APP TO RETRY']).forEach(function (t) { rows.push({ head: t, note: true }); });
      }
      [['gfxRays', 'SUN RAYS'], ['gfxGlow', 'GLOW'], ['gfxBlur', 'DEPTH BLUR'], ['gfxDepth', 'LAYER DEPTH'], ['gfxColor', 'COLOR + VIGNETTE']].forEach(function (o) {
        opt(o[1], onoff(s[o[0]]), function () { set(o[0], !s[o[0]]); });
      });
      if (!info.gfxCant) {
        if (s.view3d) rows.push({ head: 'OFF WHILE 3D VIEW IS ON', note: true });
        rows.push({ head: 'IN LEVELS AND TOWNS ONLY', note: true });
        if (info.mode === 'pause') rows.push({ head: 'RESUME TO SEE A CHANGE', note: true });
      }
      backRow();
    } else if (page === 'warp') {                      // map ids the game starts at (SHANTAE-RAM.md, "Dev room warp")
      WARPS.forEach(function (w) {
        if (typeof w === 'string') { rows.push({ head: w, note: true }); return; }
        rows.push({ label: w[1], value: w[0], fn: function () {
          if (info.mode !== 'pause') { toast('START A GAME FIRST'); return; }
          var m = H0.dev('warp:' + w[0]); toast(m); if (m === 'WARPED') H0.resume();
        } });
      });
      backRow();
    } else if (page === 'buttons') {
      // every function, then COMBOS: the COMBO KEY and each combo as 'L3 & L1' (0.65, River King Dual 0.23's page; Dual
      // Playbook 05 'Remapping', 'Combos'). i is the app's row (Keymap), which the heading doesn't count; wait marks the row
      // waiting for its key. 0.1-0.64 joined a row's keys with a space and showed '-' for none.
      var ck = '';
      binds.forEach(function (b, i) {
        if (b.head) { rows.push({ head: b.head }); ck = (b.keys || [])[0] || ''; }
        var combo = !!ck && !b.head;
        rows.push({ label: b.name, wait: waiting === i, value: waiting === i ? 'PRESS A BUTTON' : (b.keys.length ? b.keys.join(' / ') : 'NONE'), fn: function () {
          waiting = i; H0.rebind(i); build();
          toastT = 0;                         // an earlier row's NOT CHANGED is over
          // a long COMBO KEY name (a keyboard's RIGHT SHIFT) would run the toast off a narrow screen: the row says PRESS A BUTTON anyway
          var m = 'PRESS A BUTTON TO GO WITH ' + ck;
          if (combo) toast(m.length * 8 + 24 <= W ? m : 'PRESS A BUTTON'); else if (b.head) toast('PRESS THE NEW COMBO KEY');
        } });
      });
      rows.push({ label: 'RESET TO DEFAULT', fn: function () { H0.resetBinds(); loadBinds(); build(); toast('DEFAULTS RESTORED'); } });
      backRow();
    }
    // a heading, or a dim row on the main page (START GAME before there's a ROM), is never where the cursor stays
    if (sel < 0 || sel >= rows.length || rows[sel].head || (rows[sel].dim && page === 'main')) sel = firstSelectable();
  }
  function loadBinds() { try { binds = JSON.parse(H0.binds()); } catch (e) { binds = []; } }
  /** Where the cursor starts: a row marked first (PICK ROM before there's a ROM), else the first that can be picked. Headings
   *  and dim rows (START GAME with no ROM) are passed over. */
  function firstSelectable() {
    for (var i = 0; i < rows.length; i++) if (rows[i].first && !rows[i].dim && !rows[i].head) return i;
    for (i = 0; i < rows.length; i++) if (!rows[i].head && !rows[i].dim) return i;
    return 0;
  }
  /** GAMEPLAY's line under REWIND (0.65): the keys that hold it as bound now, its own (none at first) and its combo
   *  ('L3 & X'), in at most 28 letters. */
  function rewindKeys() {
    loadBinds();
    var keys = [], past = false;
    binds.forEach(function (b) { if (b.head) past = true; else if (b.name === 'REWIND') keys = past ? keys.concat(b.keys || []) : (b.keys || []).concat(keys); });
    var fit = function (t) { return t.length <= 28 ? t : ''; };
    if (!keys.length) return 'NO KEY: SEE CONTROLS';
    return fit('HOLD ' + keys.join(' OR ') + ' TO REWIND') || fit('HOLD ' + keys[keys.length - 1] + ' TO REWIND') || 'HOLD ITS KEY TO REWIND';
  }
  var stack = [];
  function go(p) {
    stack.push([page, sel]); page = p; sel = 0; scroll = 0; refreshInfo(); build();
    if (p === 'states') { arm = null; stMsg = ''; focus = firstFocus(); }
  }
  function back() {
    if (waiting >= 0) { waiting = -1; H0.cancelRebind(); build(); toast('NOT CHANGED'); return; }
    if (confirm) { confirmNo(); return; }
    if (page === 'states' && arm) { arm = null; return; }                 // with a button armed, BACK (B or the button) only disarms
    if (page === 'states') stMsg = '';
    if (!stack.length) { if (info.mode === 'pause') H0.resume(); return; }
    var s = stack.pop(); page = s[0]; sel = s[1]; refreshInfo(); build();
  }
  function ask(q, fn, no) { confirm = { q: q, fn: fn, no: no, sel: 1 }; }      // no: what NO, B and BACK do too (0.65)
  // 0.65 (Dual Playbook 16): the picked save holds a game the game takes (MainActivity.importPicked); replacing the
  // player's needs their yes. NO first, as every ask here.
  window.importAsk = function () {
    refreshInfo(); build();
    ask('REPLACE SAVE AND STATES?', function () { H0.importConfirm(); }, function () { H0.importCancel(); });
    draw();
  };
  function confirmNo() { var c = confirm; confirm = null; if (c && c.no) c.no(); }

  // ------------------------------------------------------------------ RetroAchievements (0.61, Dual Playbook 13)
  function raSet() { var r = info.ra; return !!(r && r.on && r.game); }
  function listCols() { return Math.floor(Math.min(W - 16, 232) / 8); }   // the settings list's width in letters
  function wrapWords(s, n) {                                              // lines of at most n letters (a longer word is cut)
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
  function wrapMax(s, n, max) {                                           // at most max lines, the last ending "..." if cut
    var out = wrapWords(s, n);
    if (max && out.length > max) {
      out = out.slice(0, max);
      var last = out[max - 1];
      while (last.length + 3 > n && last.lastIndexOf(' ') > 0) last = last.substr(0, last.lastIndexOf(' '));   // at a word
      if (last.length + 3 > n) last = last.substr(0, Math.max(0, n - 3));
      out[max - 1] = last.replace(/[ ,.:;-]+$/, '') + '...';
    }
    return out;
  }
  /** The RETROACHIEVEMENTS page's lines under its rows, [text, colour]: who's logged in, the set, what's sent. The
   *  playbook's middle dot is " - " here (the game's letters have none). RetroAchievements' own words come in the game's
   *  letters (MainActivity.raJson, Ra.plain). */
  function raLines() {
    var r = info.ra || {}, up = function (s) { return String(s == null ? '' : s).toUpperCase(); }, l = [], n = listCols();
    var add = function (s, c, most) { wrapMax(s, n, most || 6).forEach(function (t) { l.push([t, c || C.lgrey]); }); };
    var said = function (e) { return up(e).replace(/[ .]+$/, ''); };   // RetroAchievements' own words
    l.push(['', C.lgrey]);
    if (r.user) add('LOGGED IN AS ' + up(r.user) + ' - ' + up(r.points) + ' POINTS', C.green, 2);
    else if (r.state === 'busy') add('LOGGING IN' + (r.saved ? ' AS ' + up(r.saved) : '') + '...', C.white, 2);
    else if (r.state === 'failed') add('COULD NOT LOG IN: ' + said(r.err) + '.', C.red, 3);
    else if (r.err) add((/LOG IN AGAIN/.test(up(r.err)) ? '' : 'LOG IN AGAIN: ') + said(r.err) + '.', C.red, 3);   // as Ra.loginDone
    else add('NOT LOGGED IN', C.lgrey);
    if (r.on) {
      if (r.game) add(up(r.game) + ': ' + r.unlocked + ' OF ' + r.total + ' UNLOCKED', C.gold, 2);
      else if (r.loading) add('FETCHING THE ACHIEVEMENTS...', C.white);
      else if (r.noSet) add('RETROACHIEVEMENTS HAS NO SET FOR THIS ROM', C.red);
      else if (r.gameErr) add('NO ACHIEVEMENTS THIS GAME: ' + said(r.gameErr) + '. TRIED AGAIN WHEN YOU GO BACK TO THE GAME.', C.red, 4);
      add('SOFTCORE ONLY - YOUR NAME, UNLOCKS AND THE GAME YOU PLAY GO TO RETROACHIEVEMENTS.ORG', C.lgrey);
    } else add('OFF: NOTHING IS SENT TO RETROACHIEVEMENTS.ORG', C.lgrey);
    return l;
  }
  // Ra.say's line: the page's own lines say the same while it's open, so a toast elsewhere. One that won't fit (RA's own
  // words after it) is shortened to its start: the RETROACHIEVEMENTS page has the rest
  window.say = function (m) {
    m = String(m || '').toUpperCase();
    var n = Math.max(8, Math.floor((W - 24) / 8));
    if (m.length > n) m = /LOG IN AGAIN/.test(m) ? 'RETROACHIEVEMENTS: LOG IN' : m.indexOf(':') > 0 ? m.substr(0, m.indexOf(':')) : m;
    if (m.length > n) m = m.substr(0, n);
    refreshInfo(); build();
    if (page !== 'ra') toast(m); else draw();
  };

  /* ACHIEVEMENTS (0.61, Dual Playbook 13; Wario Land 2 Dual 0.14's page): the loaded set's every achievement (Host.raList,
   * Ra.achievementsJson), grouped as rc_client groups it for a player, in a window that scrolls (pad or finger). From the
   * pause menu, the launcher (the set stays loaded after a game) and SETTINGS > RETROACHIEVEMENTS while a set is loaded.
   * Up and down move a row (BACK after the last), left and right a group, B goes back. Each: RA's badge (dark and grey
   * while locked, a gold edge once won), the title (gold once won) and its points, the description, then when it was
   * unlocked or how far along, its kind, and how many players have it (only once it's unlocked). In the game's own frame,
   * black inside so the gold and the light words read; RA's titles and descriptions keep their own case (the game's
   * letters have lower case), the app's words are capitals. */
  var ach = null, achSel = 0, achTop = 0, achWant = false, achLay = null, achView = null;
  var LH = 10, BADGE = 32;                      // a line's step; a badge's side in game pixels (RA's are 64)
  var BUCKETS = { 6: 'ACTIVE CHALLENGES', 5: 'RECENTLY UNLOCKED', 7: 'ALMOST THERE', 8: 'UNLOCKED, NOT SENT YET',
    1: 'LOCKED', 4: 'UNOFFICIAL', 3: 'NOT CHECKED BY THIS APP', 2: 'UNLOCKED' };
  var CORAL = '#f88870';
  function loadAch() {
    try { ach = H0.raList ? JSON.parse(H0.raList()) : null; } catch (e) { ach = null; }
    if (ach && !Array.isArray(ach.list)) ach = null;
    achLay = null;
  }
  function achN() { return ach ? ach.list.length : 0; }
  function openAch() { loadAch(); go('ach'); achSel = 0; achTop = 0; achWant = true; }
  function achGroups() {                        // the first row of each group
    var g = [];
    if (ach) ach.list.forEach(function (a, i) { if (!i || a.b !== ach.list[i - 1].b) g.push(i); });
    return g;
  }
  function achPad(k) {
    var n = achN(), g = achGroups();
    if (k === 'back') { back(); return; }
    if (k === 'ok') { if (achSel >= n) back(); return; }
    if (k === 'up') achSel = (achSel + n) % (n + 1);
    else if (k === 'down') achSel = (achSel + 1) % (n + 1);
    else if (k === 'right') { var nx = g.filter(function (i) { return i > achSel; })[0]; achSel = nx === undefined ? n : nx; }
    else if (k === 'left') { var pv0 = g.filter(function (i) { return i < achSel; }); achSel = pv0.length ? pv0[pv0.length - 1] : 0; }
    achWant = true;
  }
  /** An achievement's status parts: when it was unlocked or how far along, its kind, and (only once unlocked) how many
   *  players have it. */
  function achStatus(a) {
    var s = [], won = a.time > 0;
    if (won) { var d = new Date(a.time * 1000); s.push('UNLOCKED ' + d.getDate() + ' ' + MON[d.getMonth()] + ' ' + d.getFullYear()); }
    else if (a.b === 3) s.push('THIS APP CAN\'T CHECK IT');
    else if (a.prog) s.push('PROGRESS ' + a.prog);
    else s.push('LOCKED');
    if (a.type === 1) s.push('MISSABLE');
    else if (a.type === 2) s.push('PROGRESSION');
    else if (a.type === 3) s.push('WIN CONDITION');
    if (won && a.rarity > 0) s.push((a.rarity >= 10 ? Math.round(a.rarity) : (+a.rarity).toFixed(1)) + '% OF PLAYERS HAVE IT');
    return s;
  }
  function wrapParts(parts, n, max) {           // a line broken only between the parts where each fits
    var out = [], line = '';
    parts.forEach(function (p, k) {
      var piece = p + (k < parts.length - 1 ? ',' : ''), t = line ? line + ' ' + piece : piece;
      if (!line || t.length <= n) line = t; else { out.push(line); line = piece; }
    });
    if (line) out.push(line);
    return out.some(function (l) { return l.length > n; }) || out.length > max ? wrapMax(parts.join(', '), n, max) : out;
  }
  /** Every row's place in the list (game pixels from its top) for a list iw wide. The points sit at the title's right,
   *  or first on the status line where that would leave the title under 12 letters a line. */
  function achLayout(iw) {
    if (achLay && achLay.iw === iw && achLay.ach === ach) return achLay;
    var rowsA = [], y = 0, count = {}, tx = BADGE + 2 + 6, tw = iw - tx - 4, n = Math.floor(tw / 8);
    if (ach) ach.list.forEach(function (a) { count[a.b] = (count[a.b] || 0) + 1; });
    if (ach) ach.list.forEach(function (a, i) {
      if (!i || a.b !== ach.list[i - 1].b) { rowsA.push({ kind: 'head', i: i, y: y, h: 13, text: (BUCKETS[a.b] || 'OTHER') + ': ' + count[a.b] }); y += 13; }
      var pts = (+a.pts || 0) + (a.pts === 1 ? ' POINT' : ' POINTS'), side = n - pts.length - 1 >= 12;
      var parts = achStatus(a);
      if (!side) parts.unshift(pts);
      var title = wrapMax(String(a.title || ''), side ? n - pts.length - 1 : n, 2);
      var desc = wrapMax(String(a.desc || ''), n, 4), st = wrapParts(parts, n, 3);
      var bar = a.prog && !(a.time > 0) ? 5 : 0;
      var h = Math.max(3 + BADGE + 2 + 3, 4 + LH * (title.length + desc.length + st.length) + bar + 2);
      rowsA.push({ kind: 'ach', i: i, y: y, h: h, title: title, desc: desc, st: st, pts: side ? pts : '', bar: bar, a: a });
      y += h + 2;
    });
    achLay = { iw: iw, ach: ach, rows: rowsA, total: y, tx: tx, tw: tw };
    return achLay;
  }
  /* RA's pictures: the kept files Ra.achievementsJson names (file:// URLs), loaded once each, drawn on #pics over the menu
   * at the screen's full resolution (the menu's canvas is 240 game pixels high, which would make a 64-pixel badge a blur).
   * Each is queued with its place in game pixels and the list's window as its clip; a picture not here yet leaves its dark
   * square. finish() draws them, or clears the old ones, at the end of every page. */
  var pv = document.getElementById('pics'), pctx = pv && pv.getContext ? pv.getContext('2d') : null, pics = [], picCache = {};
  function picImg(u) {
    // only the app's own kept pictures (file:///); on a page the tests serve over HTTP, their made-up /ra-test/ ones
    if (!/^file:\/\/\//.test(u || '') && !(location.protocol === 'http:' && /^\/ra-test\/[\w-]+\.png$/.test(u || ''))) return null;
    var im = picCache[u];
    if (im !== undefined) return im || null;
    picCache[u] = false;
    var img = new Image();
    img.onload = function () { picCache[u] = img; draw(); };
    img.src = u;
    return null;
  }
  /** A picture's square in game pixels: a 1-px edge (gold when won) round a dark well, the picture over it. */
  function pic(u, x, y, s, won, grey, clip) {
    ctx.fillStyle = won ? C.gold : '#5a4a6e'; ctx.fillRect(x, y, s + 2, s + 2);
    ctx.fillStyle = '#0c0614'; ctx.fillRect(x + 1, y + 1, s, s);
    if (u) pics.push({ u: u, x: x + 1, y: y + 1, s: s, grey: !!grey, clip: clip || null, shown: !!picImg(u) });
  }
  function drawPics() {
    if (!pctx) return;
    pctx.setTransform(1, 0, 0, 1, 0, 0);
    pctx.clearRect(0, 0, pv.width, pv.height);
    if (!pics.length || confirm) return;
    var sx = pv.width / W, sy = pv.height / H, tt = Math.ceil((toastMsg.length * 8 + 20) / 8);
    var tb = toastT > tick ? [Math.round(W / 2 - tt * 4), H - 36, tt * 8, 24] : null;   // the toast's frame (finish)
    pctx.imageSmoothingEnabled = true;
    if ('imageSmoothingQuality' in pctx) pctx.imageSmoothingQuality = 'high';
    pics.forEach(function (p) {
      if (p.ink) {                                                   // a signed card's signature (0.67)
        pctx.save(); pctx.scale(sx, sy); drawInk(pctx, p.ink, p.x, p.y, p.w, p.h); pctx.restore();
        if (tb) pctx.clearRect(tb[0] * sx, tb[1] * sy, tb[2] * sx, tb[3] * sy);   // the toast stays over it
        return;
      }
      var im = picImg(p.u);
      if (!im) return;
      if (tb && p.x < tb[0] + tb[2] && p.x + p.s > tb[0] && p.y < tb[1] + tb[3] && p.y + p.s > tb[1]) return;   // under the toast
      pctx.save();
      if (p.clip) { pctx.beginPath(); pctx.rect(p.clip[0] * sx, p.clip[1] * sy, p.clip[2] * sx, p.clip[3] * sy); pctx.clip(); }
      var x = Math.round(p.x * sx), y = Math.round(p.y * sy), w = Math.round((p.x + p.s) * sx) - x, h = Math.round((p.y + p.s) * sy) - y;
      var canFilter = 'filter' in pctx;
      if (p.grey && canFilter) pctx.filter = 'grayscale(1) brightness(0.55)';
      pctx.drawImage(im, x, y, w, h);
      if (p.grey && !canFilter) { pctx.fillStyle = 'rgba(12,6,20,0.55)'; pctx.fillRect(x, y, w, h); }
      pctx.restore();
    });
  }
  /** The summary under the heading: the set's title, its counts and SOFTCORE on one line where it fits; else the title
   *  and SOFTCORE (the title cut to make room), then the counts, shorter where they don't fit (2/8 UNLOCKED - 5/30
   *  POINTS, then the unlocks alone). SOFTCORE always shows. */
  function achSummary() {
    if (!ach) return [];
    var cols = Math.floor((W - 8) / 8), t = String(ach.title || '').toUpperCase();
    var counts = [ach.unlocked + ' OF ' + ach.total + ' UNLOCKED', ach.points + ' OF ' + ach.pointsTotal + ' POINTS'];
    var one = (t ? [t] : []).concat(counts, ['SOFTCORE']).join(' - ');
    if (one.length <= cols) return [one];
    var l1 = t ? wrapMax(t, cols - 11, 1)[0] + ' - SOFTCORE' : 'SOFTCORE', l2 = counts.join(' - ');
    if (l2.length > cols) l2 = ach.unlocked + '/' + ach.total + ' UNLOCKED - ' + ach.points + '/' + ach.pointsTotal + ' POINTS';
    if (l2.length > cols) l2 = counts[0].substr(0, cols);
    return [l1, l2];
  }
  function achPage() {
    var cx = W / 2, n = achN(), icon = ach && ach.icon ? ach.icon : '';
    var head = 'ACHIEVEMENTS', hs = head.length * 16 + (icon ? 30 : 0) <= W - 8 ? 2 : 1, hw = head.length * 8 * hs;
    var hx = Math.round(cx - (hw + (icon ? 30 : 0)) / 2) + (icon ? 30 : 0), hy = hs === 2 ? 6 : 10;
    if (icon) pic(icon, hx - 30, 2, 24, true, false, null);
    G.text(ctx, head, hx + 1, hy + 1, C.dred, hs); G.text(ctx, head, hx, hy, C.gold, hs);
    var sum = achSummary(), sy = 30;
    sum.forEach(function (l, k) {                  // a shadow: on a narrow screen the line crosses the sky's moon
      G.textC(ctx, l, cx + 1, sy + k * 10 + 1, '#000');
      G.textC(ctx, l, cx, sy + k * 10, k || sum.length === 1 ? C.lgrey : C.white);
    });
    var backH = 14, backY = H - 4 - backH;
    var bwT = Math.floor(Math.min(W - 8, 400) / 8), bx = Math.round(cx - bwT * 4), by = sy + Math.max(1, sum.length) * 10 + 4;
    var bhT = Math.max(4, Math.floor((backY - 3 - by) / 8));
    G.frame(ctx, bx, by, bwT, bhT, BOX);
    var vx = bx + 8, vy = by + 8, vw = bwT * 8 - 16, vh = bhT * 8 - 16, iw = vw - 10;
    achView = { x: vx, y: vy, w: vw, h: vh };
    if (!n) {
      wrapWords('NO ACHIEVEMENTS LOADED: START A GAME WITH RETROACHIEVEMENTS ON', Math.floor(vw / 8)).forEach(function (l, k) { G.textC(ctx, l, cx, vy + 6 + LH * k, C.lgrey); });
    } else {
      var lay = achLayout(iw);
      if (achWant && achSel < n) {                                   // the picked row (and its group's heading) in view
        var r0 = null, hd = null;
        lay.rows.forEach(function (r) { if (r.kind === 'ach' && r.i === achSel) r0 = r; if (r.kind === 'head' && r.i === achSel) hd = r; });
        if (r0) {
          var top = (hd || r0).y, bot = r0.y + r0.h;
          if (top < achTop) achTop = top;
          else if (bot > achTop + vh) achTop = Math.min(top, bot - vh);
        }
      }
      achWant = false;
      achTop = Math.max(0, Math.min(achTop, Math.max(0, lay.total - vh)));
      ctx.save(); ctx.beginPath(); ctx.rect(vx, vy, vw, vh); ctx.clip();
      lay.rows.forEach(function (r) {
        var y = vy + r.y - achTop;
        if (y + r.h < vy || y > vy + vh) return;
        if (r.kind === 'head') {
          G.text(ctx, r.text, vx + 2, y + 2, C.gold);
          ctx.fillStyle = C.dred; ctx.fillRect(vx + 2, y + 11, vw - 4, 1);
          return;
        }
        var a = r.a, on = r.i === achSel, won = a.time > 0, dim = a.b === 3, x = vx + 10, x0 = x + lay.tx;
        ctx.fillStyle = on ? 'rgba(90,42,120,0.75)' : 'rgba(58,24,88,0.45)'; ctx.fillRect(vx + 8, y, vw - 8, r.h);
        if (on) { ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(vx + 8.5, y + 0.5, vw - 9, r.h - 1); cursor(vx, y + 4); }
        pic(a.badge, x + 2, y + 3, BADGE, won, !won, [vx, vy, vw, vh]);
        var yy = y + 4, seen = function () { return yy + 8 > vy && yy < vy + vh; };   // only the lines the window shows
        r.title.forEach(function (l, k) {
          if (seen()) {
            G.text(ctx, l, x0, yy, won ? C.gold : dim ? C.grey : C.white);
            if (!k && r.pts) G.textR(ctx, r.pts, x0 + lay.tw, yy, C.purple);
          }
          yy += LH;
        });
        r.desc.forEach(function (l) { if (seen()) G.text(ctx, l, x0, yy, dim ? C.grey : C.lgrey); yy += LH; });
        r.st.forEach(function (l) {
          var m = l.indexOf('MISSABLE'), c = won ? C.teal : '#a898c0';
          if (!seen()) { /* off the window */ }
          else if (m < 0) G.text(ctx, l, x0, yy, c);
          else {                                                       // MISSABLE in coral, the rest round it
            if (m) G.text(ctx, l.substr(0, m), x0, yy, c);
            G.text(ctx, 'MISSABLE', x0 + m * 8, yy, CORAL);
            if (m + 8 < l.length) G.text(ctx, l.substr(m + 8), x0 + (m + 8) * 8, yy, c);
          }
          yy += LH;
        });
        if (r.bar) {
          var pct = Math.max(0, Math.min(100, +a.pct || 0)), bw2 = lay.tw - 2;
          ctx.fillStyle = '#2a1838'; ctx.fillRect(x0, yy, bw2, 3);
          ctx.fillStyle = C.gold; ctx.fillRect(x0, yy, Math.round(bw2 * pct / 100), 3);
        }
        (function (idx, ty, th) {
          var t0 = Math.max(vy, ty), t1 = Math.min(vy + vh, ty + th);
          if (t1 > t0) hit.push({ x: vx, y: t0, w: vw, h: t1 - t0, id: 'ach' + idx, fn: function () { achSel = idx; } });
        })(r.i, y, r.h);
      });
      ctx.restore();
      // more above or below: the font's v (upside down for above; its '^' is a bottle) on the frame's edge, on black
      if (achTop > 0) { ctx.fillStyle = '#000'; ctx.fillRect(Math.round(cx) - 5, by, 10, 9); G.glyph(ctx, 0x76, Math.round(cx) - 4, by, C.gold, null, 1, false, true); }
      if (achTop < lay.total - vh) { ctx.fillStyle = '#000'; ctx.fillRect(Math.round(cx) - 5, by + bhT * 8 - 9, 10, 9); G.glyph(ctx, 0x76, Math.round(cx) - 4, by + bhT * 8 - 9, C.gold); }
    }
    var bw3 = 64, bx3 = Math.round(cx - bw3 / 2), bon = achSel >= n;
    ctx.fillStyle = bon ? C.sel : C.dpurple; ctx.fillRect(bx3, backY, bw3, backH);
    ctx.strokeStyle = bon ? C.gold : C.dred; ctx.lineWidth = 1; ctx.strokeRect(bx3 + 0.5, backY + 0.5, bw3 - 1, backH - 1);
    G.textC(ctx, 'BACK', cx, backY + 3, bon ? C.white : C.ink);
    hit.push({ x: bx3, y: backY, w: bw3, h: backH, id: 'back', fn: function () { achSel = n; back(); } });
  }
  // tests: the ACHIEVEMENTS list as loaded and laid out, the row picked, the scroll, the pictures queued, the RA page's lines
  window._achState = function () {
    return { page: page, n: achN(), sel: achSel, top: achTop, view: achView, ach: ach, W: W, H: H, summary: achSummary(),
             rows: achLay ? achLay.rows.map(function (r) { return { kind: r.kind, i: r.i, y: r.y, h: r.h, text: r.text, title: r.title, desc: r.desc, st: r.st, pts: r.pts }; }) : [],
             pics: pics.map(function (p) { return { u: p.u, x: p.x, y: p.y, s: p.s, grey: p.grey, shown: !!picImg(p.u) }; }),
             raLines: raLines(), rows0: rows.map(function (r) { return r.label || r.head || ''; }),
             values: rows.map(function (r) { return r.value || ''; }), sel0: sel,
             hits: hit.map(function (b) { return [b.id || '', b.x, b.y, b.w, b.h]; }) };
  };

  // ------------------------------------------------------------------ SIGNED CARDS (0.67, Dual Playbook 05 "Signed cards get no tab")
  /* The ending cards signed on the Link screen, one at a time, the newest first: on the pause menu's first page, and in the
   * launcher under SETTINGS, once there is one (info.cards). The Link page hands the app each card ready to draw (link.js
   * sendCards, Host.cards): {at, date, clock, dev, rows: [[label, value, tone]...], s: the signature's strokes, or png: the
   * picture that a card signed before 0.67 has instead}. Left and right, or NEWER and OLDER, go to another; A, B and BACK
   * go back to the row it was opened from. The strokes are drawn on #pics, at the screen's own resolution. */
  var cards = [], cardAt = 0, cardPics = {}, cardDrawn = null;
  function hasCards() { return info.cards > 0 && !!H0.cards; }
  function loadCards() {
    var was = cards[cardAt] ? cards[cardAt].at : 0, k = -1;
    try { cards = JSON.parse(H0.cards()); } catch (e) { cards = []; }
    cards = Array.isArray(cards) ? cards.filter(function (c) { return c && c.at; }) : [];
    cards.forEach(function (c, i) { if (c.at === was) k = i; });          // the one on the screen stays there
    cardAt = k >= 0 ? k : Math.max(0, Math.min(cardAt, cards.length - 1));
  }
  function openCards() { cards = []; cardAt = 0; loadCards(); go('cards'); }
  function cardStep(d) { cardAt = Math.max(0, Math.min(cards.length - 1, cardAt + d)); }
  function cardsPad(k) {
    if (k === 'left') cardStep(-1); else if (k === 'right') cardStep(1);
    else if (k === 'ok' || k === 'back') back();
  }
  /** A signature fitted into a box as the Link page fits it (link.js drawInk): as large as it goes in its own proportions,
   *  centred, and never over 1.6 times the box's width for each unit, so a dot stays a dot. */
  function drawInk(g, strokes, x, y, w, h) {
    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    strokes.forEach(function (s) { s.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }); });
    if (x1 < x0) return null;
    var m = Math.max(2, Math.min(4, h * 0.08)), k = Math.min((w - 2 * m) / Math.max(0.004, x1 - x0), (h - 2 * m) / Math.max(0.004, y1 - y0), (w - 2 * m) * 1.6);
    var ox = x + w / 2 - (x0 + x1) / 2 * k, oy = y + h / 2 - (y0 + y1) / 2 * k, pen = Math.max(1.3, Math.min(2.2, 3 * k / H));
    g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip();
    g.strokeStyle = g.fillStyle = C.white; g.lineWidth = pen; g.lineCap = g.lineJoin = 'round';
    strokes.forEach(function (s) {
      g.beginPath();
      if (s.length === 1) { g.arc(ox + s[0][0] * k, oy + s[0][1] * k, pen / 2, 0, 2 * Math.PI); g.fill(); return; }
      s.forEach(function (p, i) { if (i) g.lineTo(ox + p[0] * k, oy + p[1] * k); else g.moveTo(ox + p[0] * k, oy + p[1] * k); });
      g.stroke();
    });
    g.restore();
    return [ox + x0 * k, oy + y0 * k, (x1 - x0) * k, (y1 - y0) * k];
  }
  /** A signature kept as a picture (a card signed before 0.67: white on clear, the old field's size), cropped to its ink:
   *  null while it loads, false when there's none. */
  function cardPic(c) {
    var key = String(c.at);
    if (cardPics[key] !== undefined) return cardPics[key];
    if (!/^data:image\/png;base64,/.test(c.png || '')) { cardPics[key] = false; return false; }
    cardPics[key] = null;
    var im = new Image();
    im.onload = function () {
      var oc = document.createElement('canvas'); oc.width = im.width; oc.height = im.height;
      var ox = oc.getContext('2d'); ox.drawImage(im, 0, 0);
      var d = ox.getImageData(0, 0, im.width, im.height).data, x0 = im.width, y0 = im.height, x1 = -1, y1 = -1;
      for (var y = 0; y < im.height; y++) for (var x = 0; x < im.width; x++)
        if (d[(y * im.width + x) * 4 + 3]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      cardPics[key] = x1 < 0 ? false : { im: im, x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
      draw();
    };
    im.onerror = function () { cardPics[key] = false; draw(); };
    im.src = c.png;
    return null;
  }
  function cardsPage(y0) {
    var n = cards.length, c = cards[cardAt], cx = W / 2, backH = 14, backY = H - 4 - backH, TONE = [C.white, C.green, C.gold];
    var count = n ? (cardAt + 1) + ' OF ' + n + (n > 1 && !cardAt ? ' - THE NEWEST' : '') : 'NO SIGNED CARDS YET';
    cardDrawn = { count: count, words: [], field: null, sig: null, frame: null };
    G.textC(ctx, count, cx + 1, y0 + 1, '#000'); G.textC(ctx, count, cx, y0, C.lgrey);       // a shadow: on a narrow screen it crosses the sky's moon
    if (c) {
      // the card as the Link screen showed it: its rows in two columns where they fit, the signature with the date and time
      // beside it. As tall as its parts need, in the middle of the room
      var top = y0 + 12, room = backY - 4 - top, wT = Math.floor(Math.min(W - 8, 336) / 8), iw = wT * 8 - 20;
      var list = Array.isArray(c.rows) ? c.rows : [], cols = iw >= 270 ? 2 : 1, colW = Math.floor((iw - 10 * (cols - 1)) / cols), per = Math.ceil(list.length / cols);
      var head = per * 10 + 4 + (c.dev ? 11 : 0), hT = Math.floor(Math.min(room, head + 20 + 110) / 8);
      var x = Math.round(cx - wT * 4), y = top + Math.max(0, (room - hT * 8) >> 1), ix = x + 10, iy = y + 10, end = y + hT * 8 - 10, title = 'QUEST COMPLETE';
      G.frame(ctx, x, y, wT, hT, BOX);
      ctx.fillStyle = '#000'; ctx.fillRect(x + 10, y, title.length * 8 + 4, 8); G.text(ctx, title, x + 12, y, C.gold);
      cardDrawn.frame = [x, y, wT * 8, hT * 8];
      var say = function (t, tx, ty, col, right) { if (right) G.textR(ctx, t, tx, ty, col); else G.text(ctx, t, tx, ty, col); cardDrawn.words.push([t, right ? tx - t.length * 8 : tx, ty, t.length * 8]); };
      list.forEach(function (r, i) {
        var lab = String(r[0]), v = String(r[1]), rx = ix + Math.floor(i / per) * (colW + 10), ry = iy + (i % per) * 10;
        if ((lab.length + v.length + 1) * 8 > colW) lab = lab.replace('HEART HOLDERS', 'HEARTS').replace('FIGHTER GEAR', 'GEAR').replace('MONSTERS MET', 'MONSTERS');   // as the Link screen's
        say(lab, rx, ry, C.lgrey); say(v, rx + colW, ry, TONE[r[2]] || C.white, true);
      });
      if (c.dev) say('DEV CODES USED', ix, iy + per * 10 + 2, C.red);
      var fy = iy + head, fw = iw - 88, fh = end - fy, mid = fy + Math.floor(fh / 2), dx = ix + fw + 8;       // 88: the date's 10 letters and a gap
      ctx.fillStyle = '#100820'; ctx.fillRect(ix, fy, fw, fh);
      ctx.strokeStyle = C.gold; ctx.lineWidth = 1; ctx.strokeRect(ix + 0.5, fy + 0.5, fw - 1, fh - 1);
      cardDrawn.field = [ix, fy, fw, fh];
      var b = { ink: c.s, x: ix + 1, y: fy + 1, w: fw - 2, h: fh - 2 }, im = null;
      if (Array.isArray(c.s) && c.s.length) {
        if (pctx) pics.push(b); else drawInk(ctx, b.ink, b.x, b.y, b.w, b.h);
        cardDrawn.sig = 'ink';
      } else if ((im = cardPic(c))) {
        var sc = Math.min(1, (b.w - 6) / im.w, (b.h - 6) / im.h), dw = Math.max(1, Math.round(im.w * sc)), dh = Math.max(1, Math.round(im.h * sc));
        ctx.imageSmoothingEnabled = sc < 1;
        ctx.drawImage(im.im, im.x, im.y, im.w, im.h, b.x + Math.round((b.w - dw) / 2), b.y + Math.round((b.h - dh) / 2), dw, dh);
        ctx.imageSmoothingEnabled = false;
        cardDrawn.sig = 'picture';
      } else if (im === false) { G.textC(ctx, 'NO SIGNATURE', ix + fw / 2, mid - 4, C.grey); cardDrawn.sig = 'none'; }
      say(String(c.date || ''), dx, mid - 14, C.white);
      G.textC(ctx, String(c.clock || ''), dx + 40, mid - 2, C.gold, 2);
      cardDrawn.clock = String(c.clock || '');
    }
    var bw = 72, bx = Math.round(cx - bw / 2);
    cardBtn('BACK', 'back', bx, backY, bw, backH, true, true, back);       // where the controller's A is
    if (n > 1) {
      cardBtn('NEWER', 'newer', bx - bw - 6, backY, bw, backH, false, cardAt > 0, function () { cardStep(-1); }, -1);
      cardBtn('OLDER', 'older', bx + bw + 6, backY, bw, backH, false, cardAt < n - 1, function () { cardStep(1); }, 1);
    }
  }
  /** arrow: -1 one to the left of the words, 1 to the right. The game's font has an arrow for ">" only: the left one is it, mirrored. */
  function cardBtn(label, id, x, y, w, h, on, live, fn, arrow) {
    ctx.fillStyle = on ? C.sel : live ? C.dpurple : '#140a1e'; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = on ? C.gold : live ? C.dred : '#2a1838'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    var col = on ? C.white : live ? C.ink : '#4a3a5e', tw = label.length * 8 + (arrow ? 16 : 0), tx = Math.round(x + (w - tw) / 2);
    G.text(ctx, label, tx + (arrow < 0 ? 16 : 0), y + 3, col);
    if (arrow > 0) G.text(ctx, '>', tx + tw - 8, y + 3, col);
    else if (arrow < 0) { ctx.save(); ctx.translate(tx + 8, 0); ctx.scale(-1, 1); G.text(ctx, '>', 0, y + 3, col); ctx.restore(); }
    hit.push({ x: x, y: y - 3, w: w, h: h + 7, id: id, fn: live ? function () { fn(); } : function () {} });       // to the screen's edge
  }
  // tests/signtest.py: the cards as loaded, the one shown, what was drawn and where
  window._cardsState = function () {
    return { page: page, n: cards.length, at: cardAt, card: cards[cardAt] || null, drawn: cardDrawn, W: W, H: H, sel: sel,
             ink: pics.filter(function (p) { return p.ink; }).map(function (p) { return [p.x, p.y, p.w, p.h]; }), rows: rows.map(function (r) { return r.label || r.head || ''; }),
             buttons: hit.filter(function (b) { return b.id; }).map(function (b) { return [b.id, b.x, b.y, b.w, b.h]; }) };
  };

  // ------------------------------------------------------------------ input
  // Konami code on the launcher's main screen (up up down down left right left right B A) shows or hides the playtest
  // codes. Hidden, they are also switched off.
  // Dev room warp destinations: map id (hex) -> where the game starts. Checked in the desktop driver: the playable ones
  // load the room and Shantae can walk; SCENES are story scenes the game starts the same way.
  var WARPS = ['TOWNS', ['04', 'SCUTTLE TOWN'], ['30', 'WATER TOWN'], ['34', 'OASIS TOWN'], ['31', 'ZOMBIE CARAVAN'], ['35', 'BANDIT TOWN'],
    'OVERWORLD', ['05', 'SCUTTLE DOCKS (OPENING)'], ['17', 'SCUTTLE TOWN GATES'], ['02', 'SCARECROW FIELD'], ['06', 'SPIDERWOOD FOREST'],
    ['16', 'DRIBBLE FOUNTAIN ENT.'], ['09', 'WATERFALL LAKE'], ['18', 'WATER TOWN GATES'], ['0D', 'RAIN STORM RIVER'],
    ['1F', 'SNAIL WASTELAND'], ['36', 'ZOMBIE SWAMP'], ['14', 'GHOST FOREST'], ['1D', 'ZOMBIE CARAVAN GATES'], ['15', 'ARCHER FOREST'],
    ['0E', 'MOUNT POINTY'], ['20', 'EAGLE WASTELAND'], ['2F', 'BANDIT TOWN GATES'], ['0B', 'MUD BOG'], ['1C', 'OASIS TOWN GATES'],
    ['1A', 'LADIES DESERT'], ['19', 'MENS DESERT'], ['1E', 'NAGA WASTELAND'], ['0F', 'GOBLIN FOREST'], ['1B', 'HIDDEN WATERFALL'],
    ['10', 'FOREST SIDE AREA'], ['08', 'GECKO MATCH'], ['40', 'SPIDERWOOD (ALT)'], ['41', 'MENS DESERT (ALT)'],
    ['42', 'ZOMBIE SWAMP (ALT)'], ['43', 'MOUNT POINTY (ALT)'],
    'LABYRINTHS', ['01', 'DRIBBLE FOUNTAIN'], ['07', 'GOLEM MINE'], ['0A', 'CACKLE MOUND'], ['3A', 'TWINKLE PALACE'],
    ['3E', "RISKY'S HIDEOUT"], ['39', 'SHIP INTERIOR'],
    'CAVES', ['24', 'CAVE 1'], ['25', 'CAVE 2'], ['26', 'CAVE 3'], ['27', 'CAVE 4'], ['28', 'CAVE 5'], ['29', 'CAVE 6'], ['2A', 'CAVE 7'],
    ['2B', 'CAVE 8'], ['2C', 'CAVE 9'], ['2D', 'CAVE 11'], ['2E', 'CAVE 12'],
    'SCENES', ['00', 'INTRO: LIGHTHOUSE'], ['03', "RISKY'S SHIP"], ['0C', 'SCUTTLE TOWN: MAYOR'], ['11', 'SCUTTLE TOWN ROOM'],
    ['22', 'ARENA'], ['23', 'DRIBBLE STONE ROOM'], ['37', 'GOLEM STONE ROOM'], ['3B', 'TWINKLE STONE ROOM'],
    ['3C', "RISKY'S ISLAND"], ['3D', "RISKY'S HIDEOUT ROOM"], ['33', "MIMIC'S STORY"], ['32', 'SOUND TEST'], ['38', 'ENDING'],
    ['3F', 'CREDITS']];
  var CAM_NAMES = { FLAT: 'FLAT', TILT: 'TILT', LOW: 'LOW', SIDE: 'SIDE', HIGH: 'HIGH ANGLE', CLOSE: 'CLOSE', CYCLE: 'CYCLE ALL' };
  var KONAMI = ['up', 'up', 'down', 'down', 'left', 'right', 'left', 'right', 'back', 'ok'], kon = 0;
  function konami(k) {
    if (page !== 'main' || info.mode === 'pause' || confirm) { kon = 0; return false; }
    if (k === KONAMI[kon]) kon++; else kon = k === 'up' ? (kon === 2 ? 2 : 1) : 0;
    if (kon < KONAMI.length) return false;
    kon = 0;
    var on = !(info.settings || {}).devUnlock;
    set('devUnlock', on);
    if (!on) { set('codeHearts', false); set('codeGems', false); set('view3d', false); ['gfxRays', 'gfxGlow', 'gfxBlur', 'gfxDepth', 'gfxColor'].forEach(function (k) { set(k, false); }); }
    toast(on ? 'PLAYTEST CODES UNLOCKED' : 'PLAYTEST CODES HIDDEN');
    return true;
  }
  window.pad = function (k) {
    Mu.resume();
    if (info.extracting) { refreshInfo(); draw(); return; }
    if (tourOn() && !confirm) {                                      // the tour (0.62): A or right NEXT, B BACK (SKIP on the first), left BACK
      if (k === 'ok' || k === 'right') tourStep(1);
      else if (k === 'back' || (k === 'left' && tourAt > 0)) tourStep(-1);
      refreshInfo(); build(); draw(); return;
    }
    if (konami(k)) { refreshInfo(); build(); draw(); return; }      // the final A doesn't also pick a menu item
    if (confirm) {
      if (k === 'left' || k === 'right' || k === 'up' || k === 'down') confirm.sel ^= 1;
      else if (k === 'ok') { if (confirm.sel === 0) { var c = confirm; confirm = null; c.fn(); } else confirmNo(); }
      else if (k === 'back') confirmNo();
      draw(); return;
    }
    if (waiting >= 0) { if (k === 'back') back(); draw(); return; }
    if (page === 'states') { statesPad(k); refreshInfo(); build(); draw(); return; }
    if (page === 'ach') { achPad(k); draw(); return; }                // 0.61: a pad move only moves the mark
    if (page === 'cards') { cardsPad(k); draw(); return; }
    if (k === 'up' || k === 'down') {
      var d = k === 'up' ? -1 : 1, i = sel;
      // 0.65: past the main page's dim rows too (START GAME before a ROM); RETROACHIEVEMENTS' LOGGING IN... can still be reached
      do { i = (i + d + rows.length) % rows.length; } while ((rows[i].head || (rows[i].dim && page === 'main')) && i !== sel);
      sel = i;
    } else if (k === 'ok') { var r = rows[sel]; if (r && r.fn && !r.dim) r.fn(1); }
    else if (k === 'left' || k === 'right') { var r2 = rows[sel]; if (r2 && r2.value && r2.value !== '>' && r2.value !== 'GO' && !r2.nav && r2.fn && page !== 'main') r2.fn(k === 'left' ? -1 : 1); }
    else if (k === 'back') back();
    refreshInfo(); build(); draw();
  };

  var hit = [];
  cv.addEventListener('pointerdown', function (e) {
    Mu.resume();
    if (info.extracting) return;
    var q = touchAt(e), x = q[0], y = q[1];
    for (var i = hit.length - 1; i >= 0; i--) {
      var b = hit[i];
      if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) { b.fn(x - b.x < b.w / 3 ? -1 : 1); refreshInfo(); build(); draw(); return; }
    }
    if (page === 'states' && arm) { arm = null; draw(); }                 // a tap on nothing clears the arm
  });
  var startY = null;
  cv.addEventListener('touchstart', function (e) { startY = e.touches[0].clientY; }, { passive: true });
  cv.addEventListener('touchmove', function (e) {
    if (startY == null || tourOn() || page === 'cards') return;       // the tour's frame stays on its row; a signed card has no list
    var dy = (e.touches[0].clientY - startY) * H / innerHeight;
    if (page === 'ach') { if (Math.abs(dy) >= 1) { achTop = Math.max(0, achTop - Math.round(dy)); startY = e.touches[0].clientY; draw(); } return; }   // by the pixel
    if (Math.abs(dy) > 12) { scroll = Math.max(0, scroll - Math.sign(dy)); startY = e.touches[0].clientY; draw(); }
  }, { passive: true });

  // ------------------------------------------------------------------ drawing
  // Night over Sequin Land: twinkling sparkles, a crescent moon and a skyline of domes (drawn here, not from the game).
  var stars = [];
  for (var s = 0; s < 70; s++) stars.push([Math.random(), Math.random() * 0.7, Math.floor(Math.random() * 4), Math.floor(Math.random() * 48)]);
  var sky = null, skyW = 0, skyH = 0;
  function skyline() {
    if (sky && skyW === W && skyH === H) return sky;
    sky = document.createElement('canvas'); sky.width = W; sky.height = H; skyW = W; skyH = H;
    var x = sky.getContext('2d');
    for (var yy = 0; yy < H; yy++) {               // banded gradient, 8 steps, GB style
      var t = Math.floor(yy / H * 8) / 7;
      x.fillStyle = 'rgb(' + Math.round(24 + 40 * t) + ',' + Math.round(10 + 14 * t) + ',' + Math.round(40 + 50 * t) + ')';
      x.fillRect(0, yy, W, 1);
    }
    // moon
    var mx = W - 36, my = H > W ? 64 : 30;
    x.fillStyle = '#f8e8b0'; circle(x, mx, my, 12);
    x.fillStyle = 'rgb(28,12,46)'; circle(x, mx - 6, my - 3, 11);
    // skyline: domes, towers, a lighthouse at the right edge
    var base = H - 18, rnd = 7;
    function r() { rnd = (rnd * 1103515245 + 12345) & 0x7fffffff; return rnd / 0x7fffffff; }
    x.fillStyle = '#0c0418';
    for (var bx = -8; bx < W; ) {
      var bw = 14 + Math.floor(r() * 22), bh = 10 + Math.floor(r() * 26);
      x.fillRect(bx, base - bh, bw, bh + 18);
      if (r() < 0.55) {                                                            // dome, sometimes with a spire
        circle(x, bx + bw / 2, base - bh, bw / 2 - 1);
        if (r() < 0.5) x.fillRect(Math.round(bx + bw / 2) - 1, base - bh - bw / 2 - 6, 2, 8);
      }
      if (r() < 0.25) { var tx = bx + bw - 3; x.fillRect(tx, base - bh - 18, 5, bh + 18); x.fillRect(tx - 1, base - bh - 20, 7, 3); } // tower
      bx += bw - 2;
    }
    // windows
    for (var k = 0; k < W / 10; k++) { x.fillStyle = r() < 0.5 ? '#f8c048' : '#e07838'; x.fillRect(Math.floor(r() * W), base - 2 - Math.floor(r() * 18), 1, 2); }
    return sky;
  }
  function circle(x, cx, cy, rad) { for (var dy = -rad; dy <= rad; dy++) { var w = Math.round(Math.sqrt(rad * rad - dy * dy)); x.fillRect(Math.round(cx - w), Math.round(cy + dy), 2 * w, 1); } }

  function cursor(x, y) {                          // a beating heart from the game's own HUD icons
    var beat = (tick >> 2) % 4 === 0;
    G.glyph(ctx, G.ICON.HEART, x, y, C.red, '#f8a0a8', 1);
    if (beat) G.glyph(ctx, G.ICON.HEART, x, y - 1, C.red, '#f8a0a8', 1);
  }

  var cutRows = [], listBox = null;                    // rows whose value was cut short in the last draw, the list's frame (tests/keymap/buttonstest.py)
  function draw() { drawMenu(); showLook(); }
  function drawMenu() {
    hit = []; pics = []; cutRows = []; listBox = null;
    if (info.extracting) { drawExtract(); drawPics(); return; }
    ctx.drawImage(skyline(), 0, 0);
    stars.forEach(function (st) {
      var ph = (tick + st[3]) % 48;
      if (ph < 36) {
        ctx.fillStyle = [C.gold, C.white, C.purple, '#f898c8'][st[2]];
        var sx = Math.floor(st[0] * W), sy = Math.floor(st[1] * H);
        ctx.fillRect(sx, sy, 1, 1);
        if (ph > 14 && ph < 22) { ctx.fillRect(sx - 1, sy, 3, 1); ctx.fillRect(sx, sy - 1, 1, 3); }
      }
    });
    if (page === 'ach') { achPage(); finish(); return; }              // 0.61: its own heading
    var cx = W / 2, y = page === 'states' || page === 'cards' ? 6 : 12;
    if (page === 'main' && info.mode !== 'pause') {
      G.textC(ctx, 'Shantae', cx + 2, y + 6, C.dred, 3);
      G.textC(ctx, 'Shantae', cx, y + 4, C.gold, 3);
      G.textC(ctx, 'DUAL', cx, y + 32, C.purple, 2);
      y += 54;
      var rom = info.rom || {};
      var romLine = !rom.present ? 'NO ROM SELECTED' : rom.ok ? 'SHANTAE (USA) - OK' : 'UNKNOWN ROM ' + (rom.crc || '').toUpperCase();
      G.textC(ctx, romLine, cx, y, !rom.present ? C.red : rom.ok ? C.green : C.yellow);
      tourBox = { rom: [Math.round(cx - romLine.length * 4) - 6, y - 3, romLine.length * 8 + 12, 13], rows: {}, how: null };   // the tour's frames (0.62)
      y += 14;
    } else {
      var title = { main: 'PAUSE', states: 'SAVE STATES', settings: 'SETTINGS', display: 'DISPLAY', screens: 'SCREENS',
                    controls: 'CONTROLS', buttons: 'CONTROLLER', sound: 'SOUND', gameplay: 'GAMEPLAY', system: 'SYSTEM',
                    dev: 'PLAYTEST CODES', warp: 'ROOM WARP', gfx: 'HD-2D EFFECTS', ra: 'RETROACHIEVEMENTS', cards: 'SIGNED CARDS' }[page] || '';
      var ts = title.length * 16 <= W - 8 ? 2 : 1;                 // RETROACHIEVEMENTS is too wide at 2 on 256
      G.textC(ctx, title, cx + 1, y + 1 + (ts === 1 ? 4 : 0), C.dred, ts);
      G.textC(ctx, title, cx, y + (ts === 1 ? 4 : 0), C.gold, ts);
      y += 24;
    }
    if (page === 'states') { statesPage(y); finish(); return; }
    if (page === 'cards') { cardsPage(y); finish(); return; }        // 0.67
    if (page === 'main') tourCursor();                               // the row a tour step is about gets the cursor (0.62)
    var centered = page === 'main', rowH = centered ? 16 : 12;
    if (page === 'settings') rowH = 14;
    var foot = page === 'main' && info.mode !== 'pause' ? footLines().length * 10 + 6 : 8;
    var maxRows = Math.max(1, Math.floor((H - y - foot - 16) / rowH));
    var visible = Math.min(rows.length, maxRows);
    // CONTROLLER BUTTONS is wider where it fits (0.65, as River King Dual 0.23): 'SELECT' and 'SELECT / RIGHT SHIFT' on one
    // row, its frame (the list and 20) still in whole tiles on the screen
    var listW = centered ? Math.min(W - 32, 15 * 8 + 32) : page === 'buttons' ? Math.min(296, Math.floor(W / 8) * 8 - 20) : Math.min(W - 16, 232);
    // frame around the list, in whole tiles
    var fw = Math.ceil((listW + 20) / 8), fh = Math.ceil((visible * rowH + 14) / 8);
    var fx = Math.round(cx - fw * 4), fy = Math.round(y + Math.max(0, (H - foot - y - fh * 8) / 2));
    G.frame(ctx, fx, fy, fw, fh, BOX);
    listBox = { x: fx, w: fw * 8, listW: listW, W: W };
    y = fy + 8 + Math.floor((fh * 8 - 14 - visible * rowH) / 2);
    if (sel < scroll) scroll = sel;
    if (sel >= scroll + visible) scroll = sel - visible + 1;
    scroll = Math.max(0, Math.min(scroll, Math.max(0, rows.length - visible)));
    var x0 = Math.round(cx - listW / 2);
    for (var i = scroll; i < rows.length && i < scroll + visible; i++) {
      var r = rows[i], yy = y + (i - scroll) * rowH, on = i === sel;
      if (r.note) { G.textC(ctx, r.head, cx, yy + 2, r.c || C.grey); continue; }
      if (r.head) { G.text(ctx, r.head, x0, yy + 2, C.purple); continue; }
      if (centered) {
        if (on) { var bw = r.label.length * 8 + 36; ctx.fillStyle = C.sel; ctx.fillRect(Math.round(cx - bw / 2), yy - 2, bw, rowH - 3); }
        G.textC(ctx, r.label, cx, yy + 2, on ? C.white : r.dim ? C.grey : C.ink);        // dim: START GAME before there's a ROM
        if (on) cursor(Math.round(cx - r.label.length * 4) - 14, yy + 2);
        if (info.mode !== 'pause') tourBox.rows[r.label] = [Math.round(cx - (r.label.length * 8 + 36) / 2), yy - 2, r.label.length * 8 + 36, rowH - 3];   // the cursor's band
      } else {
        if (on) { ctx.fillStyle = C.sel; ctx.fillRect(x0 - 2, yy, listW + 4, rowH - 1); }
        G.text(ctx, r.label, x0 + 10, yy + 2, r.dim ? (on ? C.lgrey : C.grey) : on ? C.white : C.ink);
        if (on) cursor(x0, yy + 2);
        if (r.value) {
          var v = r.value, maxc = Math.floor((listW - r.label.length * 8 - 26) / 8);
          if (v.length > maxc) { v = v.substr(0, Math.max(1, maxc)); cutRows.push(r.label); }
          G.textR(ctx, v, x0 + listW, yy + 2, r.wait ? ((tick >> 3) % 2 ? C.gold : C.white) : C.teal);
        }
      }
      (function (idx, rr) { hit.push({ x: x0 - 4, y: yy, w: listW + 8, h: rowH, fn: function (d) { if (rr.dim && page === 'main') return; sel = idx; if (rr.fn) rr.fn(d); } }); })(i, r);
    }
    if (scroll > 0) G.textC(ctx, '^', cx, fy - 9, C.gold);
    if (scroll + visible < rows.length) G.glyph(ctx, 0x76, cx - 4, fy + fh * 8 + 1, C.gold);
    finish();
  }
  /** The launcher's foot (0.65, Dual Playbook 05 "Launcher and pause", as Portrait of Ruin Dual 0.35's): the version, the
   *  core and its licence, and how the screens are used, on one line where it fits, else two. 0.1-0.64: the version on the
   *  left, the screens on the right with the device and its size over them (that line is under SETTINGS > SYSTEM now). */
  function footLines() {
    var sc = info.screens || {};
    var how = { hinge: 'DUAL SCREEN', split: 'SPLIT', external: '2ND DISPLAY', side: 'SIDE PANEL', single: 'ONE SCREEN', panel: 'SINGLE SCREEN' }[sc.how] || '';
    var a = 'v' + (info.version || '') + ' - ' + (info.recomp ? 'SHANTAE RECOMP' : 'GAMBATTE (GPL V2)');
    var b = how ? how + (sc.source ? ' (' + String(sc.source).toUpperCase() + ')' : '') : '';
    if (!b) return [a];
    return (a + ' - ' + b).length * 8 <= W - 8 ? [a + ' - ' + b] : [a, b];
  }
  function finish() {
    var cx = W / 2;
    if (page === 'main' && info.mode !== 'pause') {
      var fl = footLines(), fy0 = H - 10 * fl.length, fwid = 0;
      fl.forEach(function (l, k) { G.textC(ctx, l, cx, fy0 + 10 * k, k ? C.grey : C.lgrey); fwid = Math.max(fwid, l.length * 8); });
      if (tourBox.rows) tourBox.how = [Math.round(cx - fwid / 2) - 3, fy0 - 2, fwid + 6, 10 * fl.length + 1];   // the tour's frame (0.62) round the foot
      if (tourAt < 0 && !tourAsked && !tourSeen() && !confirm) { tourAsked = true; tourAt = 0; }   // the tour starts once, by itself
    }
    tourCard = null;
    if (tourOn() && !confirm) drawTour();
    if (confirm) drawConfirm();
    if (toastT > tick) {
      var tw = Math.ceil((toastMsg.length * 8 + 20) / 8);
      var tx = Math.round(cx - tw * 4);
      G.frame(ctx, tx, H - 36, tw, 3, BOX);
      G.textC(ctx, toastMsg, cx, H - 28, C.ink);
    }
    drawPics();                                                  // RA's pictures over it all, sharp (0.61), or none
  }

  // ------------------------------------------------------------------ SAVE STATES (0.60, Dual Playbook 12-save-states.md)
  // One page, from the pause menu's SAVE STATES and the launcher's LOAD STATE: four cards (the picture, SLOT n, the date, SAVE
  // and LOAD) and BACK. SAVE on an empty slot saves at once; SAVE on a used slot and LOAD arm first (the button turns red and
  // reads SURE?), and a second tap on the same button acts. Any other button disarms and acts as its own first tap; BACK, a
  // tap on nothing or 3 s disarm. LOAD on an empty slot is dim, and so is every SAVE on the launcher (no game running; a load
  // there starts the game from that slot). A save stays on the page (SAVED TO SLOT n); a load closes the menu and the game
  // shows LOADED SLOT n (MainActivity). The d-pad moves between the eight buttons and BACK, A taps, B is BACK. The same
  // slot files as the Link page's cards: slot1-4.st and their .png pictures.
  var MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  function when(t) {                     // [day, time] in local time: TODAY, YESTERDAY or NOV 3, and 9:05
    var d = new Date(t), now = new Date(), day0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    var day = t >= day0 ? 'TODAY' : t >= day0 - 864e5 ? 'YESTERDAY' : MON[d.getMonth()] + ' ' + d.getDate();
    return [day, d.getHours() + ':' + (d.getMinutes() < 10 ? '0' : '') + d.getMinutes()];
  }
  function slotInfo(n) { var s = (info.slots || []).filter(function (q) { return q.n === n; })[0]; return { n: n, time: s && s.time ? s.time : 0 }; }
  function stCols() { return W > 3 * H ? 4 : H > W * 1.3 ? 1 : 2; }       // one row on a very wide pane, one column on a tall one
  function stLive(n, what) { return what === 'save' ? info.mode === 'pause' : !!slotInfo(n).time; }
  function firstFocus() {
    if (info.mode === 'pause') return 0;
    for (var n = 1; n <= 4; n++) if (slotInfo(n).time) return 2 * n - 1;      // the launcher: the first LOAD that can load
    return 8;
  }
  function stSay(m) { stMsg = m; stMsgAt = Date.now(); }
  function stTap(n, what) {
    if (!stLive(n, what)) { arm = null; return; }
    var used = !!slotInfo(n).time;
    if ((what === 'load' || used) && !(arm && arm.n === n && arm.what === what)) { arm = { n: n, what: what, t: Date.now() }; stMsg = ''; return; }
    arm = null;
    if (what === 'save') { var ok = H0.save(n); delete thumbs[n]; refreshInfo(); stSay(ok ? 'SAVED TO SLOT ' + n : 'SAVE FAILED'); }
    else if (!H0.load(n)) stSay('LOAD FAILED');
  }
  function statesPad(k) {                // buttons: card i's SAVE is 2i and its LOAD 2i+1 (reading order); BACK is 8
    var cols = stCols(), per = 2 * cols, rowsN = 4 / cols;
    if (k === 'ok') { if (focus === 8) back(); else stTap((focus >> 1) + 1, focus & 1 ? 'load' : 'save'); return; }
    if (k === 'back') { back(); return; }
    if (focus === 8) {
      if (k === 'up') focus = (rowsN - 1) * per + lastCol; else if (k === 'down') focus = lastCol;
      return;
    }
    var row = Math.floor(focus / per), col = focus % per;
    if (k === 'left') col = (col + per - 1) % per;
    else if (k === 'right') col = (col + 1) % per;
    else if (k === 'up' || k === 'down') {
      var nr = row + (k === 'up' ? -1 : 1);
      if (nr < 0 || nr >= rowsN) { lastCol = col; focus = 8; return; }
      row = nr;
    }
    focus = row * per + col;
  }
  function statesPage(y0) {
    var cols = stCols(), rowsN = 4 / cols, gap = 4, backH = 14, hintH = 22;
    var gw = Math.min(W - 8, cols === 1 ? 336 : cols === 2 ? 480 : 960);
    var cw = Math.floor((gw - gap * (cols - 1)) / cols / 8) * 8;
    var ch = Math.floor((H - y0 - hintH - backH - 8 - gap * (rowsN - 1)) / rowsN / 8) * 8;
    ch = Math.max(56, Math.min(ch, cols === 1 ? 96 : 120));
    var x0 = Math.round((W - (cw * cols + gap * (cols - 1))) / 2);
    for (var i = 0; i < 4; i++) stCard(slotInfo(i + 1), x0 + (i % cols) * (cw + gap), y0 + Math.floor(i / cols) * (ch + gap), cw, ch);
    // the line under the cards: what the second tap will do, or what the last one did
    var hy = y0 + rowsN * (ch + gap) + 1, lines = [], col = C.green;
    if (arm) {
      col = C.red;
      lines = arm.what === 'save' ? ['TAP AGAIN TO SAVE OVER SLOT ' + arm.n + '.']
                                  : ['TAP AGAIN TO LOAD SLOT ' + arm.n + '.'].concat(info.mode === 'pause' ? ['PLAY SINCE THEN IS LOST.'] : []);
      if (lines.length > 1 && lines.join(' ').length * 8 <= W - 8) lines = [lines.join(' ')];
    } else if (stMsg && Date.now() - stMsgAt < 3000) { lines = [stMsg]; if (/FAILED/.test(stMsg)) col = C.red; }
    lines.forEach(function (l, k) { G.textC(ctx, l, W / 2, hy + k * 10, col); });
    var bw = 64, bx = Math.round(W / 2 - bw / 2), by = H - backH - 4, on = focus === 8;
    ctx.fillStyle = on ? C.sel : C.dpurple; ctx.fillRect(bx, by, bw, backH);
    ctx.strokeStyle = on ? C.gold : C.dred; ctx.lineWidth = 1; ctx.strokeRect(bx + 0.5, by + 0.5, bw - 1, backH - 1);
    G.textC(ctx, 'BACK', W / 2, by + 3, on ? C.white : C.ink);
    hit.push({ x: bx, y: by, w: bw, h: backH, id: 'back', fn: function () { focus = 8; back(); } });
  }
  function stCard(sl, x, y, w, h) {
    G.frame(ctx, x, y, w / 8, h / 8, BOX);
    var ix = x + 7, iy = y + 7, iw = w - 14, ih = h - 14, bh = 12;
    var ph = ih - bh - 3, side = iw - 76 >= 40;                       // the picture beside the words (72 px of them) if there's room
    var pw = side ? Math.min(Math.round(ph * 1.8), iw - 76) : iw;
    if (!side) ph -= 20;                                               // else the words go under it
    stPic(sl, ix, iy, pw, ph);
    var d = sl.time ? when(sl.time) : null, tx = side ? ix + pw + 4 : ix, ty = side ? iy + 1 : iy + ph + 2, tw = side ? iw - pw - 4 : iw;
    G.text(ctx, 'SLOT ' + sl.n, tx, ty, C.ink);
    if (!d) G.text(ctx, 'EMPTY', tx, ty + 10, C.grey);
    else if ((d[0].length + 1 + d[1].length) * 8 <= tw) G.text(ctx, d[0] + ' ' + d[1], tx, ty + 10, C.teal);
    else if (side) { G.text(ctx, d[0], tx, ty + 10, C.teal); G.text(ctx, d[1], tx, ty + 20, C.teal); }
    else { G.textR(ctx, d[1], tx + tw, ty, C.teal); G.text(ctx, d[0], tx, ty + 10, C.teal); }
    var by = iy + ih - bh, bw = Math.floor((iw - 4) / 2);
    stButton(sl.n, 'save', ix, by, bw, bh);
    stButton(sl.n, 'load', ix + bw + 4, by, iw - bw - 4, bh);
  }
  function stPic(sl, x, y, w, h) {
    if (!sl.time) {                                                    // an empty slot: a dim frame with EMPTY
      ctx.fillStyle = '#0c0614'; ctx.fillRect(x, y, w, h);
      ctx.strokeStyle = '#3a2a4e'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
      G.textC(ctx, 'EMPTY', x + w / 2, y + Math.floor(h / 2) - 4, '#5a4a6e');
      return;
    }
    var im = thumbs[sl.n];
    if (im === undefined) {
      thumbs[sl.n] = null;                                             // asked for; false once it's known there is none
      var url = H0.thumb ? H0.thumb(sl.n) : '';
      if (!url) thumbs[sl.n] = false;
      else (function (k) { var img = new Image(); img.onload = function () { thumbs[k] = img; draw(); };
                           img.onerror = function () { thumbs[k] = false; draw(); }; img.src = url; })(sl.n);
      im = thumbs[sl.n];
    }
    ctx.fillStyle = '#000'; ctx.fillRect(x, y, w, h);
    if (im) {                                                          // the whole picture in its own shape (16:9 with WIDE VIEW)
      var s = Math.min(w / im.width, h / im.height), dw = Math.max(1, Math.round(im.width * s)), dh = Math.max(1, Math.round(im.height * s));
      ctx.drawImage(im, x + Math.round((w - dw) / 2), y + Math.round((h - dh) / 2), dw, dh);
    } else if (im === false) G.textC(ctx, w >= 60 ? 'Shantae' : 'S', x + w / 2, y + Math.floor(h / 2) - 4, '#5a3a6a');   // no picture: the logo, dimmed
  }
  function stButton(n, what, x, y, w, h) {
    var idx = 2 * (n - 1) + (what === 'load' ? 1 : 0), live = stLive(n, what), armed = !!(arm && arm.n === n && arm.what === what), on = focus === idx;
    ctx.fillStyle = armed ? C.red : !live ? '#140a1e' : on ? C.sel : C.dpurple; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = on ? C.gold : armed ? C.red : live ? C.dred : '#2a1838'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    G.textC(ctx, armed ? 'SURE?' : what === 'save' ? 'SAVE' : 'LOAD', x + w / 2, y + Math.floor((h - 8) / 2), armed ? C.night : !live ? '#4a3a5e' : on ? C.white : C.ink);
    hit.push({ x: x, y: y, w: w, h: h, id: what + n, fn: function () { focus = idx; stTap(n, what); } });
  }
  // tests/savestatetest.py: what the page shows and where its buttons are
  window._menuState = function () {
    return { page: page, mode: info.mode, focus: focus, arm: arm, msg: stMsg && Date.now() - stMsgAt < 3000 ? stMsg : '', W: W, H: H,
             buttons: hit.filter(function (b) { return b.id; }).map(function (b) { return [b.id, b.x, b.y, b.w, b.h]; }) };
  };

  function drawConfirm() {
    hit.push({ x: 0, y: 0, w: W, h: H, fn: function () {} });
    var wT = Math.ceil(Math.min(W - 16, Math.max(confirm.q.length * 8 + 24, 128)) / 8), w = wT * 8, h = 48;
    var x = Math.round((W - w) / 2), y = Math.round((H - h) / 2);
    ctx.fillStyle = 'rgba(0,0,0,0.5)'; ctx.fillRect(0, 0, W, H);
    G.frame(ctx, x, y, wT, 6, BOX);
    var q = confirm.q; if (q.length * 8 > w - 16) q = q.substr(0, Math.floor((w - 16) / 8));
    G.textC(ctx, q, W / 2, y + 12, C.white);
    var yes = confirm.sel === 0;
    if (yes) cursor(x + w / 2 - 56, y + 28); else cursor(x + w / 2 + 8, y + 28);
    G.text(ctx, 'YES', x + w / 2 - 44, y + 28, yes ? C.gold : C.ink);
    G.text(ctx, 'NO', x + w / 2 + 20, y + 28, !yes ? C.gold : C.ink);
    hit.push({ x: x, y: y + 20, w: w / 2, h: 24, fn: function () { var c = confirm; confirm = null; c.fn(); } });
    hit.push({ x: x + w / 2, y: y + 20, w: w / 2, h: 24, fn: function () { confirmNo(); } });
  }

  // ------------------------------------------------------------------ the launcher's tour (0.62)
  /* The user (Dec 4): "Let's add an app tour to both the in game link screen and the launcher. Make sure it shows where to
   * tap, what a screen does etc." The Dual Playbook's tour (Xenogears, Secret of Mana Dual 0.30): a card with SKIP (BACK
   * after the first) and NEXT (DONE on the last), and a gold frame (#ffd23c) round the part it talks about, the rest dimmed;
   * the card goes in the bigger room above or below the frame, and the cursor moves to the row a step is about. Pad: A or
   * right NEXT, B BACK (SKIP on the first), left BACK. It shows once, the first time the launcher does (localStorage
   * sd.menuTour: the menu shares the Link page's file:// origin), and APP TOUR under SETTINGS > SYSTEM shows it again. The
   * steps follow the launcher's rows: with no ROM the ROM's step says the app needs it, and PICK ROM's that START GAME can
   * be used once it's picked (a dim row is framed, not picked). The Link screen has its own tour (link.js). Words: whole
   * sentences, in the game's letters (it has lower case), the app's buttons and rows in capitals as they read on the screen. */
  var tourAt = -1, tourAsked = false, tourBox = {}, tourCard = null, tourN = 0, tourBinds = null, TOUR_KEY = 'sd.menuTour';
  function tourSeen() { try { return localStorage.getItem(TOUR_KEY) === '1'; } catch (e) { return false; } }
  function tourOn() { return tourAt >= 0 && page === 'main' && info.mode !== 'pause' && !info.extracting; }
  function tourEnd() { tourAt = -1; try { localStorage.setItem(TOUR_KEY, '1'); } catch (e) {} sel = firstSelectable(); }
  function tourStep(d) {
    if (tourAt + d < 0 || tourAt + d >= tourN) { tourEnd(); return; }
    tourAt += d;
  }
  /** The keys CONTROLLER BUTTONS gives a row ('PAUSE MENU' with after false; the COMBO KEY and the combos, from the COMBOS
   *  heading on, with after true), or null. A combo's 'L3 & L1' gives 'L1'. Read once a tour (0.65, River King Dual's). */
  function tourKeys(name, after) {
    if (!tourBinds) { try { tourBinds = JSON.parse(H0.binds()); } catch (e) { tourBinds = []; } }
    var past = false;
    for (var i = 0; i < tourBinds.length; i++) {
      var b = tourBinds[i];
      if (b.head) past = true;
      if (b.name === name && past === !!after) return (b.keys || []).map(function (k) { var j = k.indexOf(' & '); return j >= 0 ? k.substr(j + 3) : k; });
    }
    return null;
  }
  function tourKey(name, after, dflt) { var k = tourKeys(name, after); return k && k.length ? k[0] : dflt; }
  /** [title, words, the framed part or null]. A row's step is there when the row is (build()), its frame once drawn. The
   *  steps follow the standard rows (0.65): CONTINUE, START GAME, SAVE STATES, ACHIEVEMENTS, PICK ROM or CHANGE ROM, SETTINGS,
   *  EXIT; 0.62-0.64's spoke of NEW GAME, START, LOAD STATE and SELECT ROM. */
  function tourSteps() {
    var b = tourBox, rw = b.rows || {}, rom = info.rom || {}, s = info.settings || {}, list = [], has = {}, dim = {};
    rows.forEach(function (r) { if (r.label) { has[r.label] = true; dim[r.label] = !!r.dim; } });
    list.push(['WELCOME', 'Shantae Dual runs the game alongside the Link screen, which shows your items, a map, your progress and more. This tour shows you around the main menu.', null]);
    if (!rom.present) list.push(['NEEDS YOUR ROM', 'To play, the app needs your own copy of the Shantae (USA) ROM for the Game Boy Color. Nothing from the game comes with the app.', b.rom || null]);
    // another game is refused when it's picked (MainActivity.isThisGame), so this is Shantae with another checksum
    else if (!rom.ok) list.push(['UNKNOWN ROM', 'This copy of Shantae is not the USA release this app was made for, so the game or the Link screen may not work right. To pick another, use CHANGE ROM in this menu.', b.rom || null]);
    else list.push(['YOUR ROM', 'Your Shantae (USA) ROM is ready. The menus and the Link screen use its font and pictures.', b.rom || null]);
    if (has.CONTINUE) list.push(['CONTINUE', 'This takes you back to where you left off. The app saves your place whenever you leave the game.', rw.CONTINUE || null]);
    // CONTINUE's place is auto.st, written over whenever a game is left
    if (has['START GAME']) list.push(['START GAME', (rom.present ? 'This starts' : 'Once you have picked your ROM, this starts') +
      ' the game at its title screen, where you can load a saved game or begin a new one.' +
      (has.CONTINUE ? ' Your saves are kept, but CONTINUE\'s place is replaced when you leave.' : ''), rw['START GAME'] || null]);
    // the row is dim until a slot holds a state, or with no ROM (build()); the launcher's page has SAVE dim, so saving is in
    // play. Short: on a square screen the card has 6 or 7 lines of 27 letters above the row
    if (has['SAVE STATES']) list.push(['SAVE STATES', !dim['SAVE STATES']
      ? 'This opens your four save state slots. Load one to play from that moment. Save in play, from the pause menu or the Link screen\'s OPTIONS.' +
        (has.CONTINUE ? ' CONTINUE\'s place is replaced when you leave.' : '')
      : 'This opens your four save state slots. The row stays dim until a state is saved: save in play, from the pause menu or the Link screen\'s OPTIONS.',
      rw['SAVE STATES'] || null]);
    if (has.ACHIEVEMENTS) list.push(['ACHIEVEMENTS', 'This lists the game\'s RetroAchievements and shows which ones you have unlocked.', rw.ACHIEVEMENTS || null]);
    // a pick that isn't Shantae is refused and the ROM there stays (MainActivity.isThisGame, 0.65)
    if (has['PICK ROM']) list.push(['PICK ROM', 'Pick your ROM file here. The app keeps a copy, so you only do this once. It then records the title music from the ROM, which takes a moment. After that, START GAME can be used.', rw['PICK ROM'] || null]);
    if (has['CHANGE ROM']) list.push(['CHANGE ROM', 'This picks another copy of the ROM file. If it is not Shantae, it is refused and the one you have stays.', rw['CHANGE ROM'] || null]);
    list.push(['SETTINGS', 'This opens the options for the display, screens, controls, sound and gameplay' + (info.ra ? ', and for RetroAchievements' : '') + '.' +
      (hasCards() ? ' SIGNED CARDS shows the ending cards you have signed.' : '') + ' APP TOUR, under SYSTEM, shows this tour again.', rw.SETTINGS || null]);
    if (b.how) list.push(['THE FOOT', 'The line at the bottom gives the app\'s version, the emulator it runs on with its licence, and how the app is using your screens. To change that, go to SCREENS in SETTINGS.', b.how]);
    // Back, SELECT and START held together (the frame loop), the PAUSE MENU key, named by where it's set, and the touch pad's
    // three-bar button (TouchPadView) go one step a press since 0.67 (MainActivity.stepBack): Link over the game, or its
    // slid-in panel, goes first. So does the ending card's signing field, which isn't worth a word here
    list.push(['IN PLAY', 'To open the pause menu during play, press Back, or SELECT and START together, or the button set as PAUSE MENU in CONTROLLER BUTTONS. The three-bar button on the touch pad opens it too. If Link is showing over the game, the first press closes Link instead. In menus, the d-pad moves the cursor, A selects and B goes back.', null]);
    // the combos only count with the COMBO KEY already held (MainActivity.comboKey), so the words give the order. FAST FORWARD
    // has a key of its own too (R1 by default, before the COMBOS heading), which the words say when it's the combo's.
    var ck = tourKey('COMBO KEY', true, 'L3'), ff = tourKey('FAST FORWARD', true, 'R1'), fk = tourKeys('FAST FORWARD', false) || [];
    var stick = ck === 'L3' ? ' (press the left stick in)' : ck === 'R3' ? ' (press the right stick in)' : '';
    list.push(['COMBOS', 'On a controller, hold ' + ck + stick + ', then press ' + tourKey('SAVE SLOT 1', true, 'L1') +
      ' to save over slot 1 at once, or ' + tourKey('LOAD SLOT 1', true, 'L2') + ' to load it.' +
      (info.rewindOk && s.rewind !== false ? ' To rewind, hold ' + ck + ' and then ' + tourKey('REWIND', true, 'X') + '.' : '') +
      ' With ' + ck + ' held, ' + ff + ' switches fast forward on or off' + (fk.indexOf(ff) >= 0 ? ', as ' + ff + ' does alone.' : '.') +
      ' These keys are set in CONTROLLER BUTTONS, under CONTROLS in SETTINGS.', null]);
    list.push(['THE LINK SCREEN', 'The Link screen has its own tour. It starts by itself the first time you play. To see it again, tap the gear on the Link screen, then APP TOUR.', null]);
    return list;
  }
  /** The row the step is about gets the cursor (before the rows are drawn); a dim row is framed, not picked. */
  function tourCursor() {
    if (!tourOn()) return;
    var list = tourSteps(), st = list[Math.min(tourAt, list.length - 1)];
    for (var i = 0; i < rows.length; i++) if (rows[i].label === st[0] && !rows[i].dim) { sel = i; return; }
  }
  function tourButton(label, x, y, w, h, main) {
    ctx.fillStyle = main ? C.sel : C.dpurple; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = main ? C.gold : C.dred; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    G.textC(ctx, label, x + w / 2, y + Math.floor((h - 8) / 2), main ? C.white : C.ink);
  }
  /** The card over the launcher: everything dimmed but the framed part, which gets the gold frame. Its full-screen catch-all
   *  goes in before its buttons (the porting log: added after, SKIP and NEXT never answered). In the game's frame, in
   *  whole tiles: the title 8 down, lines every 10, the buttons 7 off the bottom (as the save cards' contents). */
  function drawTour() {
    var list = tourSteps(), i = Math.min(tourAt, list.length - 1), st = list[i], r = st[2], last = i === list.length - 1;
    tourN = list.length; tourAt = i;
    if (r) { var rx = Math.max(3, r[0]), ry = Math.max(3, r[1]); r = [rx, ry, Math.min(W - 3, r[0] + r[2]) - rx, Math.min(H - 3, r[1] + r[3]) - ry]; }   // the frame on the screen
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    if (r) {
      ctx.fillRect(0, 0, W, r[1] - 3); ctx.fillRect(0, r[1] + r[3] + 3, W, H - r[1] - r[3] - 3);
      ctx.fillRect(0, r[1] - 3, r[0] - 3, r[3] + 6); ctx.fillRect(r[0] + r[2] + 3, r[1] - 3, W - r[0] - r[2] - 3, r[3] + 6);
      ctx.strokeStyle = '#ffd23c'; ctx.lineWidth = 2; ctx.strokeRect(r[0] - 2, r[1] - 2, r[2] + 4, r[3] + 4);
    } else ctx.fillRect(0, 0, W, H);
    hit.push({ x: 0, y: 0, w: W, h: H, fn: function () {} });
    var wT = Math.floor(Math.min(W - 16, 320) / 8), w = wT * 8, x = Math.round((W - w) / 2);
    var body = wrapWords(st[1], Math.floor((w - 20) / 8)), hT = Math.ceil((42 + 10 * body.length) / 8), h = hT * 8, y;
    if (!r) y = Math.round((H - h) / 2);
    else {                    // the bigger room, above the frame or below it (2 px from the screen's edge, 1 clear of the frame), the card in its middle
      var a0 = 2, a1 = r[1] - 4, b0 = r[1] + r[3] + 4, b1 = H - 2;
      y = a1 - a0 >= b1 - b0 ? a0 + Math.max(0, (a1 - a0 - h) >> 1) : b0 + Math.max(0, (b1 - b0 - h) >> 1);
    }
    G.frame(ctx, x, y, wT, hT, BOX);
    var n = (i + 1) + '/' + list.length;
    G.text(ctx, st[0], x + 10, y + 8, C.gold);
    G.textR(ctx, n, x + w - 10, y + 8, C.lgrey);
    body.forEach(function (l, k) { G.text(ctx, l, x + 10, y + 20 + 10 * k, C.white); });
    var bh = 14, bw = (w - 18) >> 1, by = y + h - 7 - bh, left = i ? 'BACK' : 'SKIP', right = last ? 'DONE' : 'NEXT';
    tourButton(left, x + 7, by, bw, bh, false);
    tourButton(right, x + w - 7 - bw, by, bw, bh, true);
    hit.push({ x: x + 7, y: by, w: bw, h: bh, id: 'tour' + left, fn: function () { tourStep(-1); } });
    hit.push({ x: x + w - 7 - bw, y: by, w: bw, h: bh, id: 'tour' + right, fn: function () { tourStep(1); } });
    tourCard = { step: i, of: list.length, title: st[0], text: st[1], lines: body, r: r, card: [x, y, w, h],
      buttons: [[left, x + 7, by, bw, bh], [right, x + w - 7 - bw, by, bw, bh]] };
  }
  // tests: the launcher's tour. _menuTour() is the last draw's card (null when none showed) and its steps; _menuTourGo(n) shows
  // step n (-1 none, without marking it seen); _menuTourReset() forgets it was seen, so it starts again by itself
  window._menuTour = function () {
    return { card: tourCard, at: tourAt, seen: tourSeen(), steps: tourSteps(), box: tourBox, sel: sel, W: W, H: H,
             label: rows[sel] ? rows[sel].label : '' };
  };
  window._menuTourGo = function (n) { tourAt = n; tourAsked = true; tourBinds = null; draw(); };
  window._menuTourReset = function () { try { localStorage.removeItem(TOUR_KEY); } catch (e) {} tourAt = -1; tourAsked = false; tourBinds = null; draw(); };

  /** For tests/keymap/buttonstest.py (0.65, River King Dual's hook): the page, its rows' labels (null for a heading), their
   *  values ('#' and the heading's words for one), the pick, the toast, the rows cut short, the list's frame. */
  window.__menu = {
    page: function () { return page; }, sel: function () { return sel; },
    rows: function () { return rows.map(function (r) { return r.head ? null : r.label; }); },
    values: function () { return rows.map(function (r) { return r.head ? '#' + r.head : (r.value || ''); }); },
    dims: function () { return rows.map(function (r) { return !!r.dim; }); },
    toast: function () { return toastT > tick ? toastMsg : ''; },
    cut: function () { draw(); return cutRows.slice(); }, box: function () { draw(); return listBox; },
    foot: function () { return footLines(); }, confirm: function () { return confirm ? confirm.q : ''; },
    W: function () { return W; }, H: function () { return H; }
  };


  // ------------------------------------------------------------------ first start: reading the ROM
  function drawExtract() {
    ctx.drawImage(skyline(), 0, 0);
    var cx = W / 2, y = Math.round(H / 2 - 40), p = Math.max(0, Math.min(100, info.extractPct | 0));
    G.textC(ctx, 'Shantae', cx + 2, y - 30, C.dred, 3);
    G.textC(ctx, 'Shantae', cx, y - 32, C.gold, 3);
    var fw = 26, fx = Math.round(cx - fw * 4);
    G.frame(ctx, fx, y, fw, 9, BOX);
    G.textC(ctx, 'RECORDING THE TITLE', cx, y + 12, C.white);
    G.textC(ctx, 'THEME FROM YOUR ROM...', cx, y + 24, C.ink);
    for (var i = 0; i < 10; i++) {                       // ten HUD hearts fill up
      var full = p >= (i + 1) * 10, half = !full && p > i * 10;
      var hx = Math.round(cx - 40 + i * 8), hy = y + 42;
      G.glyph(ctx, full || (half && (tick >> 2) % 2) ? G.ICON.HEART : G.ICON.HEART0, hx, hy, C.red, '#f8a0a8');
    }
  }

  refreshInfo(); build(); resize(); music();
  setInterval(function () {
    tick++;
    if (arm && Date.now() - arm.t >= 3000) { arm = null; draw(); }       // SURE? clears after 3 s
    if (tick % 4 === 0 || toastT >= tick) draw();
  }, 50);
})();
