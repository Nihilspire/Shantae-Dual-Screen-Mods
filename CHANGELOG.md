# Shantae Dual 0.71

One APK: Shantae (USA) for Game Boy Color on one screen, a Shantae-styled Link screen on the other.
Built from Metroid Dual 0.45; the NES core is swapped for Game Boy Color and the rest keeps the same structure.

- **Emulator:** libretro-gambatte (GPLv2, github.com/libretro/gambatte-libretro @ 77f2567) with `native/gambatte-dual.patch`
  (side-effect-free peek/poke, CGB palette access, the NO SLOWDOWN overclock, a host-only write/opcode tracer,
  no iostream includes). Statically linked into `libshantaedual.so` with a small frontend (`native/gbcore.c`),
  glue (`native/gbglue.cpp`, which compiles the core's libretro.cpp), the JNI layer (`native/gbjni.c`) and
  `native/cxxrt.c` (operator new/delete etc.), so the .so needs only libc/libm/libdl/liblog. libc++ is used headers-only.
- **Host:** `app/src` (Java, no AndroidX). Game view (160x144, 10:9) with game-themed 16:9 borders, touch pad,
  controller + rebinding, 4 save slots with screenshots + quick save/load + auto state, launcher/pause menu
  (`assets/menu`), Link page (`assets/link`).
- **Nothing from the game ships in the APK.** You choose your ROM on first launch (CRC32 `E994B59B` expected).
  The font, text-box frames and signposts come from that ROM; the border tiles from the running game's VRAM; the Link
  page's item/stone/talisman icons are copied from VRAM the first time you open the in-game inventory.
- **0.2 (removed in 0.28): menus made from the game itself.** On first start (and after changing ROM, GBA MODE or COLORS) the app plays
  the game's opening once with no one watching (`native/extract.c`, a few seconds, hearts fill up on screen) and keeps
  five screen snapshots plus the title theme in the app's private storage (`files/gameassets`):

  | Snapshot | Used for |
  |---|---|
  | Title screen | Launcher art; its "Press Start" banner, cut into caps and a filler, frames the chosen item |
  | File Select | The blue swirl background |
  | Dance Menu | The `<B` header bar (tap = back), the framed black rows, the dance icons on the pause menu |
  | Inventory | Item, stone, talisman, squid and firefly icons (the Link page no longer needs the in-game menu opened) |
  | Status bar | Kept for later (not drawn yet) |
  | Title music (WAV) | SOUND > MENU MUSIC: TITLE THEME (launcher only, 2 s gap between plays), or the 0.1 synth tune |

  The route (power on, wait out the intro, the title's debug code, "Start Debug Game", open the inventory and the
  Dance Menu) is checked at each step by RAM/VRAM fingerprints; if anything doesn't match, the menus keep the 0.1 look.
  It never touches your save. Menus are drawn at Game Boy scale (144 lines landscape, 160 columns portrait) in the
  game's own colours (GBA mode and colour correction included). SYSTEM > MENU STYLE switches back to the 0.1 look;
  REBUILD MENU ART runs the extraction again.
- **0.2: battery saves persist.** The game's own save (SRAM) is loaded from `files/shantae.srm` at start and written
  when it changes (checked every 10 s), on pause, quit and exit. 0.1 kept only save states.

## Screens
| Setup | What happens |
|---|---|
| Surface Duo, app spanned | Game on one screen, Link on the other, split at the hinge. |
| Device with a second display | Link goes to the second display as a Presentation. |
| One screen | Game with borders themed from the area's own tiles (per area and day/night). Hearts, gems, lives and the day/night clock in the borders. Link via Pause > LINK SCREEN or Settings > LINK SIDE PANEL. |
| Anything else | Settings > SCREENS > SPLIT: SIDE BY SIDE / TOP + BOTTOM (+ HINGE GAP), SWAP SCREENS. |

## Controls
Touch pad (AUTO: shown while no controller is connected, ON, OFF; opacity), controllers with rebinding (Settings >
CONTROLS > CONTROLLER BUTTONS: every function, and since 0.65 the L3 combos). **SELECT+START** or Back opens the pause
menu. Default keys: R1 fast forward (a toggle), L1 Link panel, L2 / R2 quick save / load, Y / X (the left and top face
buttons) turbo B / A; with L3 held, L1 / L2 save / load slot 1, R1 fast forward, X (held) rewind.

## Settings
DISPLAY (shape, integer scale, colours GBC LCD / VIVID, all sprites, SCREEN LOOK, WIDE VIEW, borders, FPS), SCREENS, CONTROLS, SOUND,
GAMEPLAY (NO SLOWDOWN, GBA MODE, REWIND), SYSTEM (change ROM, skip launcher, record the title music, IMPORT SAVE,
EXPORT SAVE, app tour, version and licences). The Konami code on the launcher shows
or hides PLAYTEST CODES (infinite hearts/gems, all items, all dances, +heart, squids, lives, and 0.10's ROOM WARP: pick
any of the 68 places the game itself can start at, grouped as towns, overworld, labyrinths, caves and story scenes;
the game loads it like resuming a save there, your save and items untouched; and 0.11's 3D VIEW: level rooms drawn in
3D on the main screen, solid ground as blocks, crates and ledges as boxes, scenery on a back wall, sprites on a plane in
front and the status bar flat at the bottom. 3D CAMERA picks FLAT, TILT, LOW, SIDE, HIGH ANGLE, CLOSE (follows Shantae)
or CYCLE ALL; tapping the picture also steps through them when the touch pad is hidden. Anything that isn't a level
room (menus, maps, the title, fades) shows the normal 2D picture).

- **NO SLOWDOWN** (on by default): memory accesses cost 2 cycles instead of 4, so the CPU runs twice as fast relative
  to video, sound and timers. OAM DMA keeps normal speed (games time it with a cycle-counted wait loop in HRAM).
  0.18: HBlank DMA keeps normal speed too. Shantae streams next frame's sprite tiles with an HBlank DMA (FF55 bit 7,
  ~80 lines) started in vblank; at double speed the main loop reached its next DMA before that one finished, so half-
  written tiles showed as white/garbled patches (file select, cutscenes, big sprites). No dropped VRAM or palette
  writes were involved (`drive`: `drops` prints both counters). Still about twice as many frames with input in the
  heaviest spot tested (317 vs 160 of 600).
- **ALL SPRITES** (0.17, on by default): the GBC draws at most 10 sprites per line (the first 10 in OAM order).
  Busy scenes in Shantae (the Risky Boots fights: cannonballs, Tinkerbats, Risky) put up to 15 on a line, so pieces
  vanish on alternate frames. With this on, gambatte-dual.patch records every line's sprites when mode 3 starts and
  `gbx_draw_overflow()` draws the ones past the 10th into the finished frame (under the line's own sprites, with CGB
  BG priority). PPU timing is untouched, so the game runs identically either way (checked in
  the driver: same frames, only the extra sprite pixels differ). `drive`: `opt dual_sprite_limit off|on`.
- **GBA MODE** (on by default, applies after RESET or a new start): Gambatte's GBA hardware mode, the game's own
  "GBA ENHANCED" mode: brighter colours and the Tinkerbat transformation.

## Screen look: even lines, even light (0.71)
Two faults of the shader the Duals share, found and mended first in Koudelka Dual 0.14 (Dec 24).
- **LCD GRID:** the shader asked whether the middle of a screen pixel lay in a dark line, so at sizes that aren't whole numbers some lines
  came out faint or weren't there at all: on the Link screen and in the menus on a 1920 x 1080 screen (4.5 screen pixels to one of the
  page's), in the game on the Konkr (4.44). Now a screen pixel takes the share of the line that lies in it. The weakest line has 98% of the
  strongest's strength or more, on the Konkr's pages (2.67) too, where some weren't there at all before. The lines are a little softer for it.
- **CRT CURVED and CRT FLAT:** a scanline is wider where the picture is bright, and carried more light for it: patches of one color came out
  at 0.80 to 1.18 of their light, dark ones low and pale ones high. Now they're at 0.96 to 1.02, and near-white ones at 0.87
  or more (no lit part of a pattern can be brighter than the screen).
- **OFF** is 0.70's picture to the bit.
- **Checked on the PC:** `tests/look/screen_look.py even` is new (435 checks; 0.70's shader fails 145), and the look's other parts pass. Also
  seen on a Retroid Pocket Duo.

## Screen look, and HD-2D benched (0.70)
The user, Dec 24: "Let's bench the HD-2D. I don't see the screen look options. Add the LCD filter, CRT ones then we can publish".
- **SCREEN LOOK**, SETTINGS > DISPLAY: OFF, LCD GRID, CRT CURVED or CRT FLAT, the Dual Playbook's standard (05 "Screen look"). It's
  on the game, the Link screen, the launcher and the pause menu at once, so each look shows as it's picked. It's off at first, and
  off is the picture as it was.
- **LCD GRID** draws red, green and blue stripes in each game pixel and a dark line round it. **CRT FLAT** draws scanlines that
  swell where the picture is bright, a fine color mask and a slight softness sideways. **CRT CURVED** adds bent glass with black
  corners. All three keep the picture about as bright as it was. On a small picture the pattern fades: whole from 3 screen pixels
  to a game pixel, gone at 1.5.
- **What stays plain:** the 16:9 borders, RetroAchievements' cards, messages and SHOW FPS, sharp and straight over the look.
- **On curved glass a tap goes to what's seen under the finger**, on the Link screen and in the menus, and so does the pen on the
  signing field. The menus are flat while RetroAchievements' badges or a signed card's ink are up: those lie on a layer above.
- **A phone that can't draw a look** gets the plain picture back by itself.
- **HD-2D effects are benched.** Their row is gone from PLAYTEST CODES, a switch left on by 0.68 or 0.69 does nothing, and the
  library is built without their map, so it's 0.67's byte for byte. Their code is parked (`MainActivity.HD2D` says how to take it up
  again), and the desktop driver and `tests/gfx` still have it.
- **Code:** `ScreenLook.java` (the shader; no Android but GLES20), `LookView.java` (its GL surface, under `GameView`, there only
  while a look is on), `MainActivity.applyLook`, and `assets/link/screen.js` for the pages, with the same shader text. From Wario Land
  2 Dual 0.24, which has it from River King Dual.
- **Shantae Link and the 3DS** don't change. Link's page carries screen.js at its next build but never turns it on: RetroArch
  draws the game there.
- **Checked on the PC** (see Test); first seen on a device with 0.71.

## Picking a ROM works again (0.69)
0.65 to 0.68 refused every ROM with NOT SHANTAE (USA), the right one too: the check read the header's 0x150 bytes, then asked for
more than 0x150. A ROM picked before 0.65 stayed in use, so only new installs and CHANGE ROM were hit. `Gb.isThisGame` is the
check now, and `tests/rom/run.sh` runs it on real files.

## HD-2D effects (0.68; benched in 0.70)
Five effects for the game's picture, from Secret of Mana Dual 0.59, made again for a game seen from the side. They are in
SETTINGS > GAMEPLAY > PLAYTEST CODES > HD-2D EFFECTS, all off at first, and need Android 10.
- **SUN RAYS:** soft shafts of light from the upper left, outdoors only, thinner under trees and ledges; cooler and weaker at night.
- **GLOW:** gems, fire, magic and lamps shine a little. By day outdoors the scenery shines less.
- **DEPTH BLUR:** the sky and the scenery far behind go soft. Shantae, enemies, the ground and platforms stay sharp, and so do
  town streets and the town gates.
- **LAYER DEPTH:** figures, trees and ledges throw a soft shade on the wall behind them, and ledges are lit along the top.
- **COLOR + VIGNETTE:** richer colors and darker corners.

They work in levels and towns. The status bar, talk boxes, menus, the title and the ending are drawn as before, and with every
effect off the app draws exactly as 0.67 did. They are off while the codes are hidden or 3D VIEW is on. SHOW FPS adds GFX, the
time a picture takes them. Not made: shadows under feet, cloud shade and weather, which Secret of Mana has for its view from above.
- How: `native/gfxmap.inc` works out what each pixel is (sky, wall behind, sharp scenery, near things, a sprite, left alone)
  from the level data, the tile map and the sprites, reading only. `GfxRenderer.java` draws from that in OpenGL ES 2, on
  `Gfx.java`'s own thread. If that fails the plain picture comes back and the menu page says so.
- Also in 0.68: a force stop with the app in front no longer shows THE LAST RUN's crash report at the next start (the exit
  record of Android's WebView helper was read as the app's; fixed Dec 23, from Symphony of the Night Dual 0.20).

## Tap to sign (0.67)
The user, Dec 19: "Add the new END CARD signing standard (Tap t Sign)", the Dual Playbook's "Tap to sign: the field fills
the screen" (05, from Portrait of Ruin Dual). The signature field on the ending card was cramped to write in, so now it's a
button:
- **TAP TO SIGN.** A tap on the card's field, a stroke begun on it, or SIGN under it opens a signing field over the whole
  screen Link is on, as the finger lifts. CLEAR, BACK and SAVE are under it, 48 dp tall (less only where that would take
  more than about a sixth of the page). CLEAR and SAVE are dim until there's ink. The credits run on underneath.
- **In every layout.** On a second display the page has that screen already. SINGLE SCREEN's panel, the Link side panel and
  a SPLIT with no HINGE GAP grow to the whole window while the field is open. Across a hinge or a HINGE GAP the field keeps
  Link's own half.
- **SAVE** keeps the card and brings it back with the signature fitted into its field, in the shape it was written (0.65 and
  0.66 stretched a drawing when the screen changed shape). The button then says SIGN AGAIN, which replaces that card and
  doesn't add a second one. In SINGLE SCREEN, SAVE goes straight to 0.65's small box, and a tap on the box brings the whole
  card back.
- **BACK** brings the card back with the ink on it, marked NOT SAVED YET, with SAVE under it. The controller's Back and
  PAUSE MENU go a step a press: the field folds (the ink stays), the panel shuts, the pause menu opens. Held down, they take
  one step. In the menus a held A or B counts once too.
- **The ending running out** doesn't take away an open field or a card with unsaved ink: that card stays, with CLOSE. In
  SINGLE SCREEN a card closed by mistake is back when the panel is opened again while that ending still runs.
- **Writing.** The first finger down writes; a resting palm draws nothing and presses nothing. For 250 ms after the card, the
  field or the small box comes up, nothing on it answers, so the second half of a double tap does nothing.
- **SIGNED CARDS**, a new row in the pause menu (under ACHIEVEMENTS) and in the launcher's SETTINGS (above SYSTEM), there
  once a card is signed: the signed cards one at a time, the newest first, left and right for another. Cards signed before
  0.67 are there too, with the four numbers kept at the time. It takes the place of SIGNED RUNS under STATS in Shantae Dual.
- **Shantae Link** gets the same card at its next build, with the signing field over its whole page, and keeps SIGNED RUNS.
- **Code:** `link.js` (`openPad`, `drawPad`, `saveCard`, `drawInk`, `sendCards`; a signature is kept as its strokes, in
  shares of the signing field's shorter side), `MainActivity` (`setPanelFull`, `dropFull`, `stepBack`, and `keepCards`, which
  writes `files/cards.json`), `DualLayout` and `menu.js` (`cardsPage`). The library is 0.66's byte for byte.
- **Checked** on the desktop driver and in headless Chromium, not yet on a device: `tests/signtest.py` (new, 1,091 checks)
  and `tests/cardsmalltest.py` (rewritten, 298) sign with real touches, at each device's real density, with the app's side
  played by `tests/signcard.py`. The playthrough signs its card the new way (a new game to THE END, 71 checks). The other
  page suites pass as with 0.66: the launcher and pause menu (84), the app tours (15,553, Shantae Link's with them), the
  quiet screen (732), the shop helper (900), the boss panel (154), the caravan (187), the open-area map (54), save states (85
  and 66), RetroAchievements' menus (840), CONTROLLER BUTTONS (75), LINK BUTTONS (NORMAL pixel for pixel as 0.64 in play),
  SINGLE SCREEN's panel, auto dance, the bestiary, icons, and linktest in both modes. Outside the ending, Shantae Link's view
  in RetroArch mode is as Link 0.21's (230).

## Shop helper (0.66)
The user, Dec 17: "We need a shop helper, that shows the item description, icon and description when in a shop". While a
shop's list is up in the game (any of the five: Scuttle Town, Water Town, Oasis Town, the Zombie Caravan, Bandit Town),
the Link screen shows the entry under the game's cursor instead of the quiet screen:
- the title: the town's shop (WATER TOWN SHOP) and her gems;
- the entry's icon (the inventory's, built from the ROM; for the boot, sash, cuff and tiara, the piece as her figure on
  the SHANTAE tab wears it, one boot of the two), its name, its price (5 FOR 20 where one purchase brings more than one),
  and how many she has, or whether she has that gear piece;
- the game's own description, the words the shop types out two lines at a time, all at once (read from the ROM);
- in red, what's wrong with buying it now: NEED n MORE GEMS (the game says so and sells nothing), NO MORE WILL FIT or
  ONLY n MORE WILL FIT (counts stop at 99 and the game still takes the whole price), YOU HAVE IT ALREADY (the game sells
  her a gear piece again, whether or not its list says OUT);
- the shop's entries along the bottom, the cursor's framed in gold and those not worth buying now faint.

It follows the cursor through Buy it?, Thanks!, too few gems and Exit's Yes/No, and goes at Come again! (the quiet
screen, as in the greeting, then the page when she walks). Nothing to tap but FF, and BACK TO GAME when the Link screen
covers the game; paused, it dims like every other view. The list is found by the script the game runs it with, in the
shopkeeper's object (SHANTAE-RAM.md "Shops"), never by the list's workspace, which the game doesn't clear.
- Shantae Dual only (`DUAL && !RA`): in RetroArch mode the shared page draws and acts as before, so Shantae Link would
  need a build of its own to get it. Shantae Link 0.21 (Dec 17) has it (`linkapp/README.md`).
- **Code:** `link.js` (`shopTick`, `shopTable`, `drawShop`, `shopEntry`, `gearPic`; the app tour waits while a shop is
  up). The Java is 0.65's but for the version, and the library is 0.65's byte for byte.
- **Found on the way**, on the driver: with too few gems the game never asks Buy it?; a B on Exit within about 16 frames
  of the last Down is dropped; after Exit's No the game moves its cursor up to the entry above Exit (the card follows).
- **Checked** on the desktop driver and in headless Chromium, not yet on a device: `tests/shoptest.py` (new, 634
  checks). The other page suites pass as with 0.65: the quiet screen (471), the end card (241), the app tours (6,984),
  Shantae Link's view in RetroArch mode unchanged (230), LINK BUTTONS (NORMAL pixel for pixel as 0.64's page), the boss
  panel, the caravan, the open-area map, the save cards, SINGLE SCREEN's panel, the launcher, auto dance, the bestiary,
  and linktest in both modes.

## The Dual Playbook's standard features (0.65)
The user's Dec 16 question, "Is shantae up to date with features standard in playbook?", found 13 of the Dual Playbook's
standard features missing here or done another way. The answer to building them was "Everything but 13", so 0.65 has the
first 12 (not the encounter table). All of it is Shantae Dual's: in RetroArch mode the shared Link page draws and acts as
before.
- **Crash reports** (Playbook 15; Wario Land 2 Dual 0.17's `CrashReport`, `CrashCollect` and `native/crashlog.c`). While
  the app runs it keeps a trail of the steps that matter: the start, the ROM, the sound, the first picture, the menu, the
  background, and errors on the Link page and the menu. A Java error on any thread writes its own file, and so does a
  native crash, whose handler then hands the crash back to Android. The handler follows frame pointers for the call chain,
  so the library now builds with `-fno-omit-frame-pointer`. When a run ended badly (a crash, or the app gone while it was
  on screen), the next start puts it all in one report, with Android's own record of how the app ended (Android 11 and
  up), the device and its displays, a fixed list of settings (never the RetroAchievements name or token), the ROM and the
  app's log lines. It's saved in `Android/data/com.jack.shantaedual/files/reports`, and the newest 10 are kept. A box says
  what happened and offers **Save next to ROM**: the folder picked there (the picker opens at the ROM's) gets later
  reports by itself.
- **IMPORT SAVE and EXPORT SAVE** under SETTINGS > SYSTEM (Playbook 16; Wario Land 2 Dual 0.20's `SaveFile`): the game's
  battery save in and out as an `.srm` file, RetroArch's or another emulator's. A file is taken only if it holds a game
  Shantae itself would take. Each of its three files is the save block and then its sum, inverted, which the file screen
  checks (`04:4CA2`); `tests/save/verdict.py` holds the app's check against the file screen's own answers on the driver.
  RetroArch's compressed files (RZIP) are opened; for a zstd one the app says TURN OFF SAVE COMPRESSION. IMPORT asks
  REPLACE SAVE AND STATES?, then sets the old save and every save state aside together in `files/save-backups` (the newest
  3 are kept), because a state carries the save RAM and would bring the old save back. IMPORT works from the launcher
  only, as a running game would write its own save over the new one. EXPORT writes the save as it is now (a running
  game's first), and only when it holds a game.
- **The end card in SINGLE SCREEN** (Playbook 05; Wario Land 2 Dual 0.22's): SAVE shrinks the panel to a box at the
  screen's right edge, 4:3 and 30% of the screen's height, with the time, the date and the signature, so the credits
  show. A tap on the box brings the whole card back, signed, with CLOSE. CLOSE, or shutting the panel while the box is up
  (the arrow, LINK PANEL, Back, the pause menu), shuts the card for the rest of the credits.
- **The date and time beside the signature field** (Playbook 05 "End report"), on every Dual screen: the date over the
  time, on the field's row, and DEV CODES USED on the SIGN row, so the field keeps its size. A signature drawn before the
  screen changed shape is stretched to the new field (Super Mario Advance Dual 0.32's way); 0.22-0.64 started a blank one.
  Shantae Link's card kept the date and time over the rows until Link 0.21 (Dec 17), which has them beside the field too.
- **CONTROLLER BUTTONS** (SETTINGS > CONTROLS; Playbook 05 "Remapping" and "Combos", River King Dual 0.23's `Keymap` and
  page): every function takes any key. A key already in use swaps with the one it replaces, pad and keyboard keys are kept
  apart, and BACK is never bound. MENU, FAST, SAVE and LOAD are named in full, and REWIND is new (held; no key at first).
  Then COMBOS: hold the COMBO KEY (L3) and press L1 to save slot 1, L2 to load slot 1, R1 for fast forward, or hold X (the
  top face button) to rewind. The combo key and each combo's key can be changed too, and RESET TO DEFAULT puts all of them
  back. A 0.64 setup keeps its keys.
- **REWIND** (SETTINGS > GAMEPLAY, on by default; `native/rewind.c`, River King Dual 0.23's): the core keeps a state after
  every frame, each older one as what turns the next one back into it, in about 16 MB. While its key or combo is held the
  game steps back a frame at a time with no buttons and no sound, and says REWIND; play goes on from there when it's let
  go. The game's own battery save is never undone. Loading a state, CONTINUE, a reset, a new game or REWIND OFF clears the
  history. The line under the setting says which keys hold it. In the driver a minute of play took 2.2 MB of history, and
  3,600 frames ran in 1.03 s with it on against 0.97 s off.
- **FAST FORWARD is a toggle** (Playbook 05): the FAST FORWARD key (R1) and its combo turn it on or off, with FAST FORWARD
  or NORMAL SPEED on the game screen, as the Link screen's FF button already did; 0.26-0.64 ran fast only while the key was
  held. A new game starts at normal speed. QUICK SAVE and QUICK LOAD now say what they did too.
- **L2 and R2 sent as axes** count as the L2 and R2 keys: QUICK SAVE and QUICK LOAD by default, and with L3 held, LOAD SLOT
  1. 0.1-0.64 read only the keys, so pads that send their triggers as axes had neither.
- **TOUCH PAD AUTO follows the controllers** (Playbook 05 "Touch pad"): shown while none is connected, hidden as soon as one
  connects and back when it goes. A handheld's own buttons count as one. 0.1-0.64 hid the pad at the first press on a
  controller and never brought it back. CONTROLS says which way AUTO went (CONTROLLER ON: PAD HIDDEN, or NO CONTROLLER: PAD
  SHOWN). An install from before 0.65 moves to AUTO unless its pad was set to OFF.
- **The quiet screen** (Playbook 05): when the Link screen has nothing useful to tap (scenes, talk that takes away
  movement, area changes and their fades, the title, file select and the intro, and while no game runs), it shows the
  game's logo, at half strength and centred, on the night sky, with only the FF button (and BACK TO GAME when the Link
  screen covers the game; SINGLE SCREEN's arrow stays). The logo is put together from the ROM's title screen when the page
  starts (its tiles and the 18 sprites that finish it), so nothing from the game ships. Two polls in a row start it and
  three end it, so a one-frame flicker doesn't flash it. While the pause menu is over the game, the page keeps its last
  view, dimmed to 40%, and takes no taps. In Dual it replaces the waiting screen and its gear (0.47-0.64). Known limits:
  talk on a town's street isn't told apart from walking there (the game's state is 5 for both), and a transformation
  shows the logo for about a second.
- **Launcher and pause menu** (Playbook 05 "Launcher and pause", Portrait of Ruin Dual 0.35's): the pause menu reads
  RESUME, LINK SCREEN or LINK PANEL, SAVE STATES, ACHIEVEMENTS (while a set is loaded), SETTINGS, RESET (asks), QUIT TO
  TITLE. The launcher reads CONTINUE (when there's a place to go back to), START GAME (dim until there's a ROM; it asks
  LOSE CONTINUE'S PLACE? when there is one), SAVE STATES (dim while no slot is saved, since it can only load here),
  ACHIEVEMENTS, PICK ROM or CHANGE ROM (the cursor starts on PICK ROM), SETTINGS, EXIT. The cursor passes over dim rows.
  The foot gives the version, the core and its licence, and how the screens are used, on one line where it fits; the
  device and screen size moved to SETTINGS > SYSTEM. 0.60-0.64 had NEW GAME or START, LOAD STATE and SELECT ROM.
- **A wrong ROM never replaces a good one** (Playbook 02, after Mario 2 Dual): a picked file whose header doesn't name
  Shantae is refused with NOT SHANTAE (USA), and the ROM in use stays. 0.1-0.64 took it, and the launcher said UNKNOWN ROM.
  A Shantae ROM with another CRC is still taken (UNKNOWN ROM, as before).
- **Licences:** gambatte's GPL v2 text now ships in the APK under `assets/licenses`, beside rcheevos' MIT text (there
  since 0.61) and WIDE VIEW's, and SETTINGS > SYSTEM names all three and where the texts are.
- **Code:** Java (`MainActivity`, new `Keymap`, `CrashReport`, `CrashCollect` and `SaveFile`, `PanelGeom`, `DualLayout`,
  `Gb`), the pages (`link.js`, `map.js`, `menu.js`) and native (new `rewind.c` and `crashlog.c`; `gbjni.c`, `gbcore.c`,
  `drive.c`, the Makefile's `SD_REWIND` and `SD_CRASH`). ASSET_VERSION stays 3.
- **Checked** on the desktop driver and in headless Chromium (the tests are under Test), not yet on a device:
  - New: rewind (every step back rebuilds the state played at that frame, WIDE VIEW's sides as in play, the battery save
    kept, 3,600 states in 2,199 KB of the 16 MB), CONTROLLER BUTTONS (74), crash reports (32 native, 27 Java), IMPORT and
    EXPORT SAVE (the game's own verdict on 38 files, 35 more checks), the quiet screen (471), the end card (241), the
    launcher and pause menu (66).
  - As before: the app tours (6,984), the boss panel in both modes (106), save states (85 and 66), the caravan (187),
    the open-area map (54), Shantae Link's view in RetroArch mode unchanged (230), the playthrough to THE END (68),
    RetroAchievements (112, 840 and 209; its cards 4,372,691), LINK BUTTONS (NORMAL pixel for pixel as 0.64 in play),
    WIDE VIEW, area-change flashes (44 changes, 25,148 frames), the spawn window (68 places), SINGLE SCREEN, the
    bestiary, auto dance and its beat, FrameQueue, icons, menus and linktest in both modes.
  - Found on the way: the first build took any `$C3D5` as quiet. It is 2 all through the Tinkertank's fight, which is
    played, so the Link screen would have shown the logo instead of the boss panel there. Only 1 counts now, and the
    quiet test loads every boss fight.

## RetroAchievements cards: the whole heading (0.64)
The cards over the game (0.61) gave their heading one line, cut with "..." past it. Beside RA's picture a 16:9 screen
has room for 23 letters, so on the Retroid Pocket Duo "ACHIEVEMENT UNLOCKED: 5 POINTS" showed as "ACHIEVEMENT
UNLOCKED..." and "RETROACHIEVEMENTS: SOFTCORE" as "RETROACHIEVEMENTS:..."; without a picture (28 letters) an unlock's
points were still cut. Found while filming the sizzle reel, not on a device.
- **The whole heading, always:** it breaks only between words, and first after its colon (ACHIEVEMENT UNLOCKED: over
  5 POINTS). Beside the picture it takes up to 2 lines, which holds every heading on 16:10 screens and wider (the Duo's
  16:9 too). Where that isn't enough (an unlock on 3:2 and narrower, the set's card on 4:3 and narrower) the heading
  goes across the top of the card with the picture under it: 2 lines from 4:3 up, 3 on narrower views (10:9:
  ACHIEVEMENT / UNLOCKED: / 5 POINTS). A word longer than the card's inside (RETROACHIEVEMENTS: on a 10:9 view) widens the card into
  its margins. The title keeps its 2 lines and the description its 3, as before.
- **STRETCH:** the cards' letters are as tall as the picture's rows. With STRETCH on a screen taller than 10:9 the
  picture is squeezed sideways, so the letters came out too big for the width: on an upright 1080 x 2400 phone the view
  was 65 game pixels wide and every heading showed as 5 letters ("RETRO...", "ACHIE..."). There the cards now take the
  narrower of the picture's two scales, so every view is at least 160 game pixels wide.
- **Still cut, as in 0.63:** on a 10:9 view a few of the app's own descriptions run past their 3 lines (not logged in,
  offline, a set finished, with its picture).
- **Code:** `CardLayout.java` (new, plain Java) lays the card out and `GameView.drawCard` draws it. Only the Java
  changed: the .so and the pages are 0.63's byte for byte. Shantae Link shows no cards (RetroArch does its own): no build.
- **Test:** `tests/cardtest.py`, under Test.

## RetroAchievements glue rewritten (0.63)
0.61's glue came down from SeedlessDS's `ra_client.c` (through Portrait of Ruin Dual, Secret of Mana Dual and Wario
Land 2 Dual 0.14). That file is GPL-3.0-or-later, and code under that licence can't share `libshantaedual.so` with
gambatte (GPL-2.0-only).
- **New code:** `native/ra.h`, `native/ra.c` and `native/rajni.c` are written afresh from rcheevos' own API
  (`native/rcheevos/include/rc_client.h`, MIT) and what this app needs. Like the rest of the app's own code they are
  GPL-2.0-or-later. rcheevos, `Ra.java`, `Native.java` and `gbjni.c` are unchanged, and so are the calls they make and
  the text `Ra.java` reads.
- **Nothing changes in play:** the same memory map, requests, cards, ACHIEVEMENTS list and state files (`slot1.st.ra`
  and so on). Your login and the progress kept beside your states carry over.
- **Checked against 0.62's glue:** `tests/cheevos/jvm` (the app's JNI calls over a mock RetroAchievements server, with
  `-Xcheck:jni`) passes 121 of 121 on both. Both send the same 38 requests (two swap places, from thread timing) and
  give the same ACHIEVEMENTS list apart from file paths and unlock times. The 15 other files the test writes are byte
  for byte the same, and there are no JNI warnings. `tests/cheevos/ramap.sh`: 209 of 209 on the real core over 19
  driver states.

## App tours (0.62)
Two tours, after the Dual Playbook's (Xenogears, Secret of Mana Dual): a card with a title, a few sentences, SKIP (BACK
after the first step) and NEXT (DONE on the last), and a gold frame round the part of the screen it talks about, with the
rest dimmed. The card sits in the bigger space above or below that part, or beside a tall one.
- **The launcher's** shows once, the first time the launcher does, and again from SETTINGS > SYSTEM > APP TOUR (on the
  launcher only). Its steps follow what the launcher shows: your ROM (or that it needs one, or that the file isn't the
  USA ROM), CONTINUE, NEW GAME or START, LOAD STATE, SELECT ROM, ACHIEVEMENTS, SETTINGS and the screens line, then the
  pause menu's keys and the Link screen's own tour. The cursor moves to the row a step is about. The d-pad works it
  too: A or right for NEXT, B or left for BACK (B on the first step skips).
- **The Link screen's** starts by itself once a game has been running for 3 seconds with nothing else up (not paused, no
  boss fight, dance list or ending), and again from APP TOUR in OPTIONS, beside PAUSE GAME. It shows each part on the tab
  it lives on: the tabs, Shantae's items (tap to equip), the map (x1, x2, ALL, drag), the map's buttons, the time to
  dusk or dawn and its night card, PROGRESS's views, the dance list, FF and the gear. The game keeps running. A boss
  fight, the dance list or the ending hides it until they're over, and your tab, map view and map card come back at the
  end. Touch only, like the rest of the Link screen; LINK BUTTONS makes its buttons bigger.
- Each tour is marked seen once you finish or skip it (`sd.menuTour`, `sd.tour` in the pages' storage).
- **The words** had a second pass, each sentence read against the code: besides awkward phrasing it fixed five that were
  wrong (the signposts button opens a list, not a card; ALL isn't a zoom; NEW GAME loses CONTINUE's place; an empty slot
  has no picture; MONSTERS lists every enemy, lit once met).
- **Shantae Link:** no build. Dual 0.62's page: no Link build, the tour is `DUAL && !RA` (its recorder stores nothing in
  RetroArch mode, and APP TOUR only takes room in Dual's OPTIONS), rapagetest 230 checks. map.js is 0.61's.

## RetroAchievements (0.61, softcore only)
Shantae (USA) has a RetroAchievements set, and Shantae Dual now earns it in softcore, as the Dual Playbook's
`13-retroachievements.md` lays out. Hardcore is never switched on (the app has save states, fast forward and warps).
- **Off until you switch it on.** SETTINGS > RETROACHIEVEMENTS (above SYSTEM) opens its page: RETROACHIEVEMENTS
  ON / OFF, LOG IN (the app's box asks for your RetroAchievements.org name and password; the password goes to RA once and
  isn't kept, the app keeps the login token), LOG OUT, and ACHIEVEMENTS while a set is loaded. Its lines say who is
  logged in, the set and how many are unlocked, or what went wrong. While it's off nothing is sent.
- **In play:** starting a game asks RA for the set that matches the ROM. Cards over the game say the set has loaded
  (RETROACHIEVEMENTS: SOFTCORE, n of m unlocked), each unlock (badge, title, description, points), a finished set,
  offline and back online, and a ROM with no set. Unlocks made offline are kept and sent when the connection is back.
- **ACHIEVEMENTS** (in the pause menu under SAVE STATES, on the launcher, and on the RETROACHIEVEMENTS page, while a set
  is loaded): the whole set in rc_client's groups (recently unlocked, almost there, locked, not checked by this app,
  unlocked and so on). Each has RA's badge (grey while locked, a gold edge once won), its title and points, its
  description, when it was unlocked or how far along it is (with a bar), MISSABLE / PROGRESSION / WIN CONDITION, and how
  many players have it. The summary under the heading says SOFTCORE. The d-pad moves a row (left and right a group), or
  drag the list with a finger. RA's own warning entry ("Warning: ...", 0 points) is left out of the list and the counts.
- **Save states keep their progress:** each state gets the achievements' counters beside it (`slot1.st.ra` and so on,
  `auto.st.ra` for CONTINUE), and loading the state brings them back, as RetroArch does.
- **Memory as RetroArch's gambatte maps it:** RA's sets are made on RetroArch, so the achievements read the Game Boy's
  memory as its gambatte core lays it out, not through the CPU's banks of the moment: $0000-$7FFF the ROM's banks 0 and
  1, $A000 the battery RAM, $D000 always WRAM bank 1, WRAM banks 2-7 from $10000 (Shantae's objects, bank 3, at
  $11000). Checked against the real core over 19 driver states (`tests/cheevos/ramap.sh`): at the end of 18 of them the
  CPU had bank 3 at $D000, and every one had another ROM bank than 1 at $4000.
- **Pictures:** RA's badges and the game's icon are downloaded on the device the first time a set loads and kept in the
  app's files (`ra-badges`); none ship in the APK.
- **Code:** rcheevos 12.3.0 (MIT, unmodified, `native/rcheevos`; its licence in `assets/licenses`), the glue in
  `native/ra.c` and `native/rajni.c` (0.61's after Portrait of Ruin Dual's and Wario Land 2 Dual 0.14's; new code in
  0.63, above), `Ra.java` for
  requests, pictures, cards and the menu's view. Requests say `ShantaeDual/0.61 (Android n) rcheevos/12.3`. The recomp
  alpha has none of it (its library has no RA calls, so the rows don't show).

## Link screen (from RAM, see SHANTAE-RAM.md)
- 0.60: save states follow the standard every Dual now shares (Dual Playbook `12-save-states.md`, Nov 30). The pause menu's SAVE STATE and LOAD STATE are one SAVE STATES page: four cards, each with the slot's picture (now the whole frame, 16:9 with WIDE VIEW on, no longer cropped to the middle), SLOT n, the date ("TODAY 14:05", "YESTERDAY 9:12", "NOV 3 14:05") or EMPTY, and its own SAVE and LOAD. SAVE on an empty slot saves at once. Saving over a slot and loading ask first: the button turns red and says SURE?, and a line under the cards says what a second tap will do; tapping another button or waiting 3 seconds clears it, and so does BACK (the next BACK leaves the page). The Yes/No box is gone, and the d-pad moves between the buttons. The launcher's LOAD STATE opens the same page (SAVE dimmed) and starts the game from that slot. A load closes the menu, and the game says LOADED SLOT n. The Link screen's OPTIONS has the same cards and rules, and a load there closes SINGLE SCREEN's panel (Shantae Link's RetroArch rows are unchanged). The same four files as before (`slot1.st` to `slot4.st` and their pictures), so your saves stay; a save whose picture can't be made shows the logo, dimmed, instead of an older picture.
- 0.59: fixes from the Link screen's smoke test (Nov 30). In a boss fight the small health bars sit in a strip of their own at the bottom of the screen, one row each (name, bar, numbers), so they no longer cover SIGNPOSTS's MAP button, STATS's RESET, the hint and monster page buttons or SHANTAE's gear lines. SIGNPOSTS gives the west and east names the room each needs (SPIDERWOOD FOREST in full on the Duo), and a name that must be cut on a narrow screen ends with "." as the map title does. On 16:9 and near-square screens the map title keeps the whole place name and shortens the timer to the sun or moon and the time. A picked monster's place stops before the page button. In landscape, SHANTAE's item counts each get a frame (a row read "10101010"). Map door labels come out from under the side buttons. A picked unmet monster's "?" stays visible. Cut gear lines and item notes end with ".". Only `link.js` and `map.js` changed; the app's code and native code are 0.58's.
- 0.58: boss panel names and counts as you asked, from Shantae Link 0.19 (the shared page): Twinkle Palace's boss is DRAGON RIDER, and the Tinkertank's second box says STONES LEFT (the coloured stones it guards, not lamps). Bosses whose health ends below zero (the giant eye, the Golem, the Horned Knight, the Dragon Rider and the Tinkertank's core) show one more, so the last hit reads 1 and 0 is beaten: 12 / 12, 30 / 30, 40 / 40, 9 / 9 when full. The ship and Risky Boots were already beaten at 0. Only `link.js` changed; the app's code and native code are 0.57's.
- 0.57: the MAP tab in open areas (the labyrinths and Risky's Hideout) at a size you can read, from Shantae Link 0.18 (the shared page). On the Retroid Pocket Duo the hideout's walls showed as a grey checkered blur: the map fitted a square window of 9 x 9 screens to the pane, about an eighth of the size, from a picture at half detail. Now the window is 7 x 7 screens, drawn at full detail, and x1 shows about two and a half screens around Shantae. Everywhere else the map is as before, pixel for pixel. Only `map.js` changed; the app's code and native code are 0.56's.
- 0.56: auto dance lands after your own Select. Select in play starts the game's dance beat (and pops the dance list up), and while that beat runs another Select does nothing. The app's dance began with a Select of its own and timed its steps from it, so after yours every step missed the beat. Now, while your beat runs and Shantae is dancing to it, the dance skips its Select and waits for the beat's next start, as the 3DS app has done since 0.14-alpha (`DanceBeat.java`). A Select as an animal only turns her back: a dance after that keeps its own Select, and your next Select as herself starts a new beat. Opening the list with the note button, without Select, works as before. On the desktop driver, after your Select: Monkey, Elephant, Spider, Harpy, Healing and Warp 1 at 15 waits from 8 to 600 frames, every one missed before and lands now; after the Monkey turns back, a dance still lands, with or without another Select of yours first (`tests/dancebeattest.py`). Native code and the Link page are 0.53's.
- 0.55: replaced by 0.56 the same day, before it reached a device: after an animal's Select back, it timed the beat of your next Select from the first one.
- 0.54: replaced by 0.55 the same day, before it reached a device: it also joined a dance to the Select that turns an animal back, and that dance then missed.
- 0.53: no more thin green line round the top screen (seen on a Retroid Pocket Duo). It was Android's own focus frame, not the game or the app: the app's theme has a green one, which Android 8 and up draws round a view that gets key focus while the screen isn't in touch mode, and keeps until the focus moves on. The game keeps the focus for good, so the line stayed until the app was restarted. The app's views no longer have that frame (`noFocusFrame` in MainActivity). Native code and the Link page are 0.52's.
- 0.52: with WIDE VIEW on, the side borders no longer flash for a tenth of a second as areas change. In the black between two areas the new room's tile map and map pointers aren't in step for 2 to 7 frames, so those frames couldn't be drawn wide and the app put its borders beside the real 160-wide picture. While the real picture is one colour, a wide picture now stays wide in that colour (`cannot_be_wide` in `native/wide.c`): the width only changes on a frame with something in it, so a room of one screen, a menu or the credits still gets the borders, from its first frame that isn't black. Checked on the desktop driver, frame by frame over 540 plays (area edges, doors, towns, caves, labyrinths, gates, room warps, menus, dances, dusk and dawn, deaths, talks, the opening, the ending and walks; 310,950 frames) against 0.51: 238 flashes before, none after, none the other way; every frame that was wide is identical, and RAM, video memory, the save and sound are too. `tests/flashtest.py`.
- 0.51: every boss's health on the MAP tab, from Shantae Link 0.17 (the shared page; addresses and method in SHANTAE-RAM.md "Object nodes and bosses"): TINKER SHIP, GIANT EYE (Dribble Fountain), GOLEM, HORNED KNIGHT (Cackle Mound), PILLAR MASK (Twinkle Palace), TINKERTANK (with COGS LEFT and LAMPS LEFT) and RISKY BOOTS in her hideout. The eye's, knight's and mask's names are descriptions. A boss is found by the script it runs in any of the 32 object slots, not by the map id ($CBFD): that only changes on warps and save reloads (it stays 00 through a new game's opening), so 0.50's ship panel could not show in a normal game, and what it took for Risky's health on the ship was a screen fade. The Golem's bar starts from 39. Checked: no boss is detected outside its own arena in 3,112 dumps (every warp arrival, the headless playthrough, the saved driver states). `tests/bosstest.py`.
- 0.50: boss health on the MAP tab, from Shantae Link 0.16 (the shared page). While a fight is on, the MAP tab shows the boss's name, health bar and numbers instead of the map; the other tabs keep the small bar. It worked for the Golem; the Tinker ship's panel only after a warp or a save reload into the scene (fixed in 0.51, with the rest of the bosses).
- 0.49: the Zombie Caravan, from Shantae Link 0.15 (the shared page; SHANTAE-RAM.md "Zombie Caravan"). Its gates stand at night on one of four area edges ($CAB9): Mens Desert / Naga Wasteland, Eagle Wasteland / Mud Bog, Rain Storm River / Snail Wasteland, or Ghost Forest / Archer Forest (a new game's). Once Rottytops' step ($CA9D) is 6 it moves: each nightfall sets $C3FD, and the first caravan edge walked after that picks another spot. The MAP tab's night card says where the gates are tonight, or lists where they can go while a move is due; the ways card's NIGHT rows and the gates' own exits follow the spot (they were fixed at Ghost Forest). The night card's long rows are shorter on narrow cards. `tests/caravantest.py`.
- 0.48: LINK BUTTONS (Settings > SCREENS: NORMAL, LARGE, LARGER), for small screens where the Link screen's tabs and the dance list are hard to hit. LARGE and LARGER make the tab bar 1.5 or 2 times as tall, with the dance note, the gear and FF as cells in it instead of small buttons at the panel's corner; the dance list opens over the whole Link screen with rows 1.5 or 2 times as tall, and a drag scrolls it where they don't all fit (MORE BELOW); PROGRESS's ITEMS / MONSTERS / STORY / STATS are taller; a tap a few pixels off a small button (SAVE, LOAD, PAUSE GAME, an item) still reaches it; the title's waiting screen has a bigger gear. NORMAL draws as 0.47, pixel for pixel. The page reads the setting from the app (`N.buttons()`), else its own `sd.buttons`, so Shantae Link stays NORMAL. `tests/buttonstest.py`.
- 0.47: the Link page fixes from Shantae Link 0.14's headless playthrough (`tests/playthrough.py`). MAP: in Risky's Hideout the tab stopped redrawing. Its room window is built around Shantae's saved position ($CB43/$CB45), which stays put there while the camera pans, so the window came out negative; it now follows the camera when she is more than a screen from its centre, and an empty window is never drawn. The title screen and file select (and the title after THE END) show WAITING FOR THE GAME instead of an empty status; the gear still opens OPTIONS. COMPLETION counts Tinkerbat only in GBA mode or once learned, so a GBC game reaches 100% (the dance hint says why). PROGRESS > STATS lists SIGNED RUNS, the runs the ending card saved: newest first, with date, play time, completion, monsters, times down and the signature. Talisman 2's hint names the right cave (between Waterfall Lake and the hidden waterfall). RISKY BOOTS is met at her hideout fight, not in the Dribble Fountain scenes. Sound: the 3DS port's resampler speed-ups (one pass over both channels, a fixed 32-tap step) in `gambatte-dual.patch`, with byte-identical output.
- 0.46: the bestiary had none of Dribble Fountain's enemies (the sweeps that built it started from each place's warp, and Dribble Fountain's warp lands in the opening talk). Added from the labyrinth's object lists: EYE BUBBLE (type 26), MERMAN (27), WATER SPIRIT (28), SEA URCHIN (29), now 50 entries, at the end so what you've met stays met. Their scripts call the drop routine at 0E:5717 / 0E:5723 as every other enemy's does; a small cyan critter (25) and a red crawler (20) there don't, so they're left out. `tests/monstertest.py`.
- 0.45: with WIDE VIEW on, Water Town Gates had no way out and no way into the town (also Oasis, Zombie Caravan and Bandit Town gates, Dribble Fountain and one more room lost objects). The wider spawn window is now capped at 256 pixels: the game only reads the object lists of the screen columns the window's edges fall in, and wider than one column it could skip the one in between. Enemies now appear 40 pixels past the normal screen. `tests/spawntest.py` checks every place.
- 0.44: FRAME BLEND removed: every frame the game draws is complete, so blending only ever added ghosting, and it broke up big sprites at WIDE VIEW's join.
- 0.43: WIDE VIEW is now one picture, drawn the way the Shantae recomp draws its wide view: from the game's own sprite list as it builds it, the scroll as the game really committed it, and objects drawn into the background (rocks, blocks, gates), which used to appear only once on screen. Rooms stop at their real edges and towns wrap. The drawing is adapted from github.com/vibecodekun/shantaerecomp, PolyForm Noncommercial 1.0.0 (`app/assets/licenses/wide-view-LICENSE.txt`): this app stays noncommercial.
- 0.42: SINGLE SCREEN layout (Settings > SCREENS > LAYOUT): the game fills the screen, and an arrow on its right edge, or the new LINK PANEL button (L1), slides the Link page in over it. Even with a second screen connected.
- 0.41: the vertical line through big sprites at WIDE VIEW's join while scrolling: sprites in the strips were 2 frames ahead of the real picture and now match it.
- 0.40: even steps while scrolling: pictures reach the screen one per refresh, oldest first (FrameQueue), instead of only the latest, which gave a double step then a hold.
- 0.39: WIDE VIEW's strips now follow FRAME BLEND. With it on, the middle doubled as it scrolled while the strips stayed sharp and half a frame ahead, which broke the join.
- 0.38: tearing with WIDE VIEW while scrolling: the emulation thread no longer writes the bitmaps the screen draws from. It hands over finished pixels and the UI thread copies them just before drawing.
- 0.37: WIDE VIEW (Settings > DISPLAY, on by default): on a screen wider than 10:9 the level continues beside the real picture, up to 64 Game Boy pixels each side (48 on 16:9), and enemies show up there before they reach the normal screen. The game runs as usual: the strips come from the level data in the ROM with the live tiles and colours, and from each object's sprite cels (`native/wide.c`). The one change to the game is its spawn window, widened to match by two bytes in the emulator's copy of the ROM, so objects start acting a little earlier; turning WIDE VIEW off puts it back. Past a room's end the borders show as before. `tests/widetest.py`.
- 0.36: new launcher icon (the user's Pixel Icon Lab export): adaptive, round and themed (monochrome) versions.
- 0.35: the 3D VIEW's level engine reworked after a sweep of all 68 places. Collision codes are now read for what they are: real ramps for 45 degree and shallow slopes and slanted ceilings instead of cubes; climbable trunks and pillars as shallow boxes; cactus and icicles as cut-out cards; invisible walls no longer stand up as tall slabs; a tree's branches stay part of the leaves, not stacked boxes. Top faces are one colour along a run (no zebra stripes), side faces one flat colour (no black streaks). Towns get a floor. Tiles the game draws into the BG map itself show on the sprite plane. `tests/view3dsweep.py` (all places, every camera) and `tests/view3dsamples.py`.
- 0.34: the DANCES pop-up says "TAP TO AUTOMATICALLY PERFORM:" (two lines where it doesn't fit).
- 0.33: auto dance: tap a learned dance in the DANCES pop-up (Select or the note button) and the app dances it: Select, then each input on the beat (frame 18 + 64k after Select, played on the game's own frames through N.input, so fast-forward keeps time). Shantae Dual only; tests/dancetest.py taps every row and plays the result on the driver.
- 0.32: Shantae is back on the SHANTAE tab (gone since 0.28), built from the ROM: the inventory's left panel (BG map 7A:7C72) and her sprite cels in bank 7B (body, face, hair, and each Fighter's Gear piece, faint until bought; OBJ palettes 7B:427A).
- 0.31: the item, stone, talisman, squid and firefly icons are built from your ROM at start (the inventory screen's LZSS tilesets 7A:6515 / 7A:7113 and its BG palettes at 7A:7C30), so they are all there from the first boot, unowned ones faded. No more opening the game menu once for icons; OPTIONS > FORGET ICONS is gone.
- 0.30: PROGRESS > MONSTERS is back: 46 enemies (names checked by the user), each lit up the first time it's on
  screen. Pictures are decoded on the page from your ROM (one sprite cel per enemy), in the colours of the area where
  you met it (the game's palette copy at $C400, saved when met; a night copy is replaced by a day one later). Unmet
  entries show where to find them. MONSTERS MET is back on the ending card. Nothing is captured on first start, so the
  extraction is unchanged. Works in Shantae Link (RetroArch) too, once rebuilt.
- 0.29: item icons on the SHANTAE tab are only copied from the inventory screen once its colours have settled
  (bright, and the same as at the page's last look). 0.28 could copy them while the screen faded in and keep them
  black. Icons are kept under a new key, so they're copied once more the next time the inventory is opened.
  `tests/icontest.py` plays the fade and checks every stored icon is a real frame of the open inventory.
- 0.28: the game-styled menus are gone. The launcher, pause menu and Link page all use the plain look (as Shantae
  Link does); SYSTEM > MENU STYLE and Shantae drawn in her gear on the SHANTAE tab went with them. First start only
  records the title theme now (about half the time; SYSTEM > RECORD TITLE MUSIC redoes it); updating re-records it once
  and deletes the old menu snapshots. Item icons still come from the in-game inventory screen the first time it's open.
- 0.27: the bestiary is gone (PROGRESS > MONSTERS, its first-start capture, "monsters met" on the ending card): too
  many monsters were missing or badly pictured in playtesting. First start is quicker (the extraction stops after the
  menus); an existing beasts.bin and the stored pictures (localStorage `sd.mon1`) are deleted. The research stays in
  SHANTAE-RAM.md ("Monsters", "Bestiary capture") and the code in git history (0.26).
- PROGRESS (0.20, was 100%): ITEMS (the old checklist), STORY (the next step from the stones and transformation dances
  she has, hidden until tapped), STATS (play time from the game's frame counter $C377 in play, gems earned/spent, items
  used, hearts lost, times down, dances, nights; counted on this device, a counter jump = a load and isn't counted;
  RESET with a second tap).
- Boss bars (0.20): Risky's ship fight (map $03): Tinker ship HP = node $D276 +$64 ($D2DA, 10 by day), Risky = node
  $D0FC +$63 ($D15F, shown once it drops below 64). Shown only while the node runs the boss's script (bank $1A).
- Night notes (0.20): a moon button on the map opens a card: time to dusk/dawn, double enemy health at night,
  fireflies here (dim on the map by day), the Zombie Caravan only at night.
- 0.26: FF button at the bottom right of the Link screen's tab bar (as in Xenogears Dual): tap toggles the emulator's
  fast-forward (about 3x, sound off), gold while on. The FAST key still works while held. `LinkBridge.ff(mode)`:
  -1 reads, 0 off, 1 on, 2 toggles. Hand-off notes for continuing in Claude Code: CLAUDE.md.
- 0.25: adaptive launcher icon (res/mipmap-anydpi-v26: night-purple background with sparkles to the edges, the two
  screens as the foreground inside the safe zone; made from the pixel-art icon by tools/icon/adaptive.py, older
  Android keeps ic_launcher.png). The map's TO COLLECT HERE card says fireflies are night only (out now / in m:ss).
  The signpost list scrolls by dragging (pixel offset, position bar) instead of paging on a tap.
- 0.24: the night card opens from the map title's timer ("DUSK IN 1:59" / "DAWN IN …" after a sun or moon); the moon
  side button is gone. Monster names: Clump and Scarecrow were swapped, and so were Spider and Bat.
- Bestiary pictures (0.24, removed in 0.27): first-start extraction (native/extract.c, GBX_BEASTS → beasts.bin) captures every monster
  once in daylight: from one saved moment of the debug game, warp to the area (day time poked first), put Shantae at a
  planned spot, remove every other object (some enemies keep them: drawn by a helper object), watch 75 x 4 frames and
  keep the frame where the enemy shows the most sprites. The table (map id, Shantae x/y, the enemy type's script range)
  is native/beasts.h, made by tools/re/beast_plan.py with the driver's `beast` command (the same C code) from the
  extraction's own state (`exbase`). monsters.js cuts the picture by tools/re/beastcut.py's rule. 32 of 35 entries are
  captured; Snake, Giant Snail and one Cackle Mound creature never show in a capture and still get a live picture
  when met. ASSET_VERSION 2 re-runs the extraction once. tools/re/beast_sheet.py draws the pictures with their names.
- Map fix (0.23): a new game starts at Shantae's lighthouse (map $00), whose region (51:4F) also holds Risky's ship fight
  and the credits. The map used the lighthouse's 3072x1008 room header as a "bigger room" and drew the other scenes'
  level data with the lighthouse's tiles under it (a second lighthouse, blank blocks). Regions listed in world.js
  `ALONE` now show only the room she's in, and the lighthouse and the ship are named. The dance list counts 11 dances
  once Tinkerbat is learned outside GBA mode (was "11 OF 10").
- Ending card (0.22, as Metroid Dual's mission report): while the credits roll and on THE END after them (node 0/1
  script PC in bank $1C at $7040 or above; the ending's talk before them runs in bank $16) the whole Link screen shows
  QUEST COMPLETE: the real date and time, play time (the Link's own count, see STATS), completion %, the six
  collection counts, times down, DEV CODES USED if any were, and a signature field you draw your name in
  with a finger (CLEAR / SAVE). SAVE keeps the run with the signature as a small PNG in localStorage `sd.hall` (last 20;
  nothing shows the list yet). The game itself saves nothing at the end (SHANTAE-RAM.md, "Defeat and ending").
- SHANTAE (0.9: STATUS and ITEMS in one tab; the left panel in wide landscape): quarter-accurate hearts and gems,
  time to dusk/dawn, the 12 items as icons with counts (tap one to equip it; the equipped one is named with what it
  does), stones and talismans in one row, Fighter's Gear, and squids still to hand in. Lives, the equipped-item block
  and the collectible counts (all on the 100% tab) were dropped. 0.16: once the game's menu has been opened (the
  icon kit), the tab draws Shantae as the inventory screen does (BG region cols 1-9, rows 1-17 plus her sprites), with
  each Fighter's Gear piece drawn on her where it goes (the inventory sprites after the first 9 non-skin ones, sorted
  by position: tiara top, boots bottom, cuff left, sash middle) and missing pieces faint; items, stones, talismans,
  squids and fireflies use the game's own icons beside her. Without the kit it falls back to the plain layout.
- DANCES (0.15: no longer a tab): pressing Select in play (which starts a dance) pops the list up over the pane: every
  dance with its inputs, learned ones lit (Tinkerbat shown in GBA mode). It closes when Shantae moves (the dance ended,
  she transformed or warped), after 20 s, or on a tap; the note button beside the gear opens it by hand.
- MAP (0.3): the whole room you're in, drawn from the game's level data in your ROM with the tiles and colours in
  VRAM (so day/night and GBA colours match), unexplored parts included. Long rooms show as one strip that follows the
  game camera, with a gold bar under it for where you are in the room (0.8; 0.3-0.7 folded them into rows).
  A blinking dot is Shantae, a box is what the game screen shows. In places made of several rooms (labyrinths) ALL
  ROOMS HERE shows every room of the region on its grid with the current one lit. SIGNPOSTS switches to the 0.1 list
  (the game's own signposts: every area with its West and East neighbours). Before drawing, the map checks the level
  data against the BG map under the camera, so it waits rather than drawing with the wrong tiles. Format: SHANTAE-RAM.md.
  0.4: heart holders, fireflies, baby squids and talismans in the room are marked (grey once collected, from the
  game's own flags) and counted under the map. 0.5: the area's name, where its edges, doors and caves lead (cave
  mouths and ladders are numbered on the map), from `assets/link/world.js` (SHANTAE-RAM.md, "Areas and links").
  0.6: towns. On a town street the map is the whole street (it wraps) with each door numbered, the door Shantae is
  standing at lit, and a DOORS list with every door's name (read from your ROM) and the gates in teal. Inside a
  building the title is the town and building, and the same list shows which door you came through
  (SHANTAE-RAM.md, "Towns").
  0.7: labyrinths. The map marks where you came in (EXIT, with where it leads under the map) and the Guardian Genie
  (G); Dribble Fountain is drawn from its own region (0.5 had mixed it up with Risky's island hideout), so its five baby
  squids now show too. 100%: squids are counted from the game's own pick-up flags, per labyrinth
  (SHANTAE-RAM.md, "Labyrinths").
  0.8: the map polls every tick (was every other), draws a big room's screens around the camera first and the rest on
  the next poll, copies whole metatiles instead of single pixels, only redraws for day/night when the colours really
  changed, keeps itself up to date on the other tabs, and does the one-time ROM scan in small steps instead of before
  the first map. The opening stage is named (Scuttle Town). `tests/linktest.py --time` prints update and render times.
  0.9: tap the map to zoom x2, x4 and back (it keeps following the camera; a tag shows the zoom). Zoomed in, heart
  holders, fireflies, squids and talismans are drawn with the game's own inventory icons (16 px, faded once
  collected). The zoom level is remembered.
  0.14: the map's title is followed by the time to dusk/dawn; ALL ROOMS HERE draws only the rooms (the space between
  them stays black). OPTIONS moved off the tab bar to a gear at the top right of the panel (tap it again to go back).
  0.13: a picture is only drawn and kept once VRAM really holds the room's graphics: each picture records a hash of
  every 8x8 tile it used; it's drawn from settled colours (not a fade, not the all-white flash of a respawn), kept when
  those tiles are the same in the next poll and not blank, and redrawn when most of them stop matching. 0.12 could draw
  and store a room while it was loading (a flat-coloured map after respawning, garbage around cutscenes). Old pictures
  are discarded. Zoom: x1, x2 and ALL (x4 removed); ALL is at the x1 scale and stays wherever you drag it; x1 and x2 can
  be dragged too and drift back to the camera after a few seconds. The side buttons are bigger (34 px, 2x icons).
  0.12: maps are kept. Each room is drawn once into palette bytes and coloured from them, so fades, day/night and
  GBA colours are a quick recolour (0.11 only rechecked colours every 4 s, so a new room sat dark for seconds). The
  bytes are stored per room (gzipped in IndexedDB, or localStorage where the WebView has no IndexedDB): a room you've
  been in appears the moment you enter it, in the colours it had last time, even after a restart; entering a region
  also draws its other rooms in the background. The snapshot the map reads is now 6 times a second (was 3), and the
  VRAM check uses the snapshot's own scroll, so it no longer fails while walking. Layout: the map fills the pane (named
  after the place); tap cycles the zoom (0.13: x1, x2, ALL). Details moved to pop-up cards from buttons down the map's left edge
  (as in Xenogears Link): where the place leads, the town's doors, what's here to collect, all rooms of a labyrinth,
  and signposts. Tap a card to close it. `tests/maptime.py dir` replays a run of dumps the way the app feeds the map
  and prints what it shows each tick (`--passes 2` = again after a reload, `--no-idb` = the localStorage path).
  0.11: the blinking dot is on Shantae (it sat about 26 px left of and 40 px above her: $CB43/$CB45 aren't her
  sprite's middle; SHANTAE-RAM.md, "Level data").
- 100%: completion and per-category counts with location hints, paged.
- OPTIONS (0.14: the gear at the panel's top right): save slots (shared with the pause menu), pause (and forget icons, 0.1 look only).
- With the extracted pieces the Link page uses the Dance Menu's bars and framed panels on the blue swirl.

## Shantae Dual Recomp (alpha)
A second APK, "Shantae Dual Recomp X.Y.apk" (package com.jack.shantaedual.recomp, version `ALPHA` in MainActivity.java): the
same app on the static recompilation at github.com/vibecodekun/shantaerecomp instead of gambatte. Details, license and
how to build: `native/recomp/README.md`. The picture is the world itself as wide as the screen, not side strips.
Noncommercial license, and the library is the game's code translated by machine: for private testing, not public downloads.

## Build
```
bash tools/setup_toolchain.sh      # bionic headers + stub libs + compiler-rt + libc++ headers; clones gambatte, applies the patch
ANDROID_JAR=... bash tools/build_apk.sh   # -> out/Shantae Dual <ver>.apk
```
apt: clang lld llvm aapt zipalign apksigner dalvik-exchange openjdk-17-jdk-headless. android.jar API 33
(github.com/Sable/android-platforms, android-33). Keystore: `tools/shantaedual.keystore`, its password in `tools/shantaedual.keystore.pass` (neither is in git; a build without them makes a new key, which can't update an APK signed with the old one).
`out/libcxx/include` holds the two generated libc++ config headers (`__config_site`, `__assertion_handler`).

## Test
- `make -C native TARGET=host GAMBATTE=... host` -> `out/host/drive rom script` (run/tap/shot/dump/save/load/peek/poke,
  `oc 0|1`, `opt key value`, `trace lo hi max file` (writes with PC, bank, HL, stack), `pctrace file max` (every opcode),
  `trace` lines end with `svbk=` (the WRAM bank at the time of the write),
  `extract dir` (the first-start extraction; `GBHW=GBA|GBC` env picks the hardware mode), `sramsave/sramload path`).
- `tests/menutest.py`, `tests/linktest.py`: render the pages in headless Chromium with a mock Host/Native fed from dumps
  (`linktest.py --kit DIR` adds extracted snapshots, `--ls key=json` presets a stored setting). `tests/menukit.py [GBA|GBC] [outdir]`: the menus with the
  snapshots from `drive extract` (renders contain game art: for checking only). `linktest.py --standin` draws the
  MAP tab with placeholder tiles and no ROM font, for sharing. `tests/preview.py`: the same layouts
  with `tests/standin_kit.js` placeholder pieces and a system font, safe to share.
- `tests/view3dtest.py out dump...`: the 3D view in headless Chromium (SwiftShader WebGL) fed from driver dumps, one
  screenshot per dump (`--cam NAME|CYCLE`, `--rep N` feeds each dump N times, `--stats` prints on/off, the slice and
  per-frame times). Renders contain game art: for checking only.
- RetroAchievements (0.61), never against RA's real server: `tests/cheevos/jvm/jvm.sh` runs `Ra.java` and the native
  client on a desktop JVM (`-Xcheck:jni`) against `mockserver.py` serving a made-up set (`tests/cheevos/mock`, "MOCK SET
  (not RA's)", with a made-up bonus set): login by password and by token, an expired token, the set's load, unlocks
  from poked memory (WRAM bank 3 at $11000 too), progress, offline and back, the warning entries hidden, state files,
  another ROM, failed fetches and pictures, logout, every request it sends (108 checks). It saves the menu's lists for
  `tests/cheevos/menutest.py [OUT] [--standin]`: the RETROACHIEVEMENTS page in every login state, the pause menu's and
  launcher's rows and the ACHIEVEMENTS page at six screen shapes (fit, the game's letters, groups, statuses, cuts at a
  word, badges grey while locked, d-pad and touch; 840 checks; `--standin` draws no ROM font, for sharing).
  `tests/cheevos/ramap.sh` checks `ra.c`'s memory map against the real core over 19 driver states (209 checks).
- RetroAchievements' cards over the game (0.64): `tests/cardtest.py [OUT]` runs `CardLayout.java` and `Ra.java` on a
  desktop JVM (`tests/CardLayoutTest.java`, with stand-ins for the core, the store and the screen). It takes the cards
  Ra.java itself makes (all 11 of its `ui.card(...)` calls, which the test counts in the source: 113 cards, every event,
  unlocks of 0 to 100 points, a long title and description) and lays each out at every view width from 160 to 300 game
  pixels in eighths, with and without its picture, and on 18 screens through GameView's own sums (the Duo with WIDE
  VIEW on and off and INTEGER, 21:9 to 10:9, the Link side panel, square, an upright phone, STRETCH). Checks: the
  heading whole, its lines (2 beside the picture, 3 across the top), the card inside the view and the game's 144 rows,
  every line and the picture inside the card and clear of each other; 4,372,691 checks. Each screen's headings print
  beside 0.63's. OUT: before-and-after sheets for five screens, in a stand-in font with a grey checker for the picture
  (nothing from the game: safe to share).
- App tours (0.62): `tests/tourtest.py [OUT]` (`TOURPART=launcher|link`, `TOURLINK=fit|flow|previews`). The launcher's in
  eight launcher cases at five screen shapes; the Link screen's over driver dumps (a town street, a labyrinth, a field,
  the Tinkertank's fight) at six shapes, three LINK BUTTONS sizes and SINGLE SCREEN's panel. Every step: its tab, the card
  on the screen and clear of the gold frame, the frame round the right part, every line inside the card and drawn. Then
  taps, the d-pad, when the Link tour starts and hides, the player's tab and map card back, the seen mark, APP TOUR.
  `OUT/previews`: the Link tour with nothing from the ROM, safe to share; the other shots have the ROM's font and maps.
  Since 0.65 the title's Link screen is the quiet screen, and the test expects it there.
- The shop helper (0.66): `tests/shoptest.py [OUT] [RENDERDIR]` makes its own driver states from d4.st (all five shops'
  lists, and the counter before the talk, in `/home/claude/work/shop_t`), checks the list's workspace and `$C000` against
  the ROM's tables (decoded in the test, apart from link.js), plays the game's rules the card warns about (too few gems,
  a count at 99, a buy that only partly fits, gear she has), and records the moments round the list every 6 frames (the
  greeting, Buy it? with Yes and with No, too few gems, Exit with No and with Yes). The page fed those dumps: up exactly
  while the list is (the node rule worked out in the test too), the quiet screen in the greeting and at Come again!, every
  entry of every shop with its words and warnings, nine screen shapes with LINK BUTTONS and SINGLE SCREEN (everything
  inside the panel, nothing overlapping), only FF to tap, paused, over the game, no ROM, Shantae Link's RetroArch mode.
  It also runs the node rule over every stored driver dump outside the shop folders (none may trip it). OUT: previews in
  the page's fallback font with stand-in words and no icons (safe to share); RENDERDIR: the real thing (game art).
- Tap to sign (0.67): `tests/signtest.py [OUT] [--only=words in a layout's name]` signs the ending card in 14 layouts at
  their real size and density: the Retroid Pocket Duo's two screens in every SCREENS layout, the Konkr, the AYANEO Pocket S
  (upright too), the AYN Thor, a spanned Surface Duo, a SPLIT with a HINGE GAP, and Shantae Link. In each: the field opens on
  the lift and fills its screen, the same 200 x 45 dp handwriting lands under the finger and keeps its shape on the card, in
  the small box and in what's kept, double taps, a palm, a touch the system takes away, BACK a step a press, the pause menu,
  the panel shut and opened, the ending running out. Then the lists handed to the app (broken ones too), storage that's
  full, changes of screen, LINK BUTTONS, and the menus' SIGNED CARDS at eight shapes. OUT has the ROM's font.
  `tests/signcard.py` is its kit, used by `cardsmalltest.py` and `playthrough.py` too: real touches, and `App`, which does
  what `MainActivity` and `DualLayout` do with the page's calls. Its rules are copied by hand, so a change to those two
  belongs there as well (the panel's sizes come from `PanelGeom` itself, on a desktop JVM).
- SCREEN LOOK (0.70): `tests/look/screen_look.py MODE`, each about a minute or less.
  - `top`: the app's own `ScreenLook.java` on the PC's OpenGL ES 2 (`gles/`, Mesa) over the game's pictures: the same shader text as
    the pages', the light with a look on 0.8 to 1.15 of the light without, a line for each of the game's rows, no pattern at 1.5
    screen pixels to one, the curved CRT's corners dark and the flat one's not, the same after a new GL context (134 checks).
  - `view [shapes|overlays|running|system|threads]`: the app's own `GameView`, `LookView` and `applyLook` on a desktop JVM, over
    stand-ins for Android's classes (`view/`), with the same OpenGL: every screen shape, a look picked in a paused game, off again,
    borders, cards, messages and FPS as without a look, the screens swapped, sleep and wake, a GPU that refuses, looks switched at
    full speed (241 checks). It needs a build's `out/apk/gen`. `SHOTS=folder` keeps its screens, which hold nothing from the game.
  - `link [duo|thor|konkr|pocket|small|upright|panel|larger]`, `sign`, `menu`: the pages in headless Chromium: the light, the lines,
    taps and the pen where a thing is seen on curved glass, a lost context and no WebGL (323, 65 and 250 checks).
  - `even` (0.71): a card of flat patches and flat grey, made up in `look_even.py`, at every size the game and the pages are drawn at:
    each patch as bright as without the look, each dark line as strong as the next (435 checks).
  - `same OLDASSETS [link|menu]`: with the look off, every page to the bit as an older version's `app/assets` draws it (158 pages
    against 0.69's).
  - `pics OUTDIR`: pictures to look at (game art).
- Picking a ROM (0.69): `bash tests/rom/run.sh` runs the app's own check on the ROM, on its first bytes and on other files.
- HD-2D effects (0.68): `tests/gfx/maptest.py [OLD_DRIVE]` holds RAM, VRAM, sound and picture with the effects' map on, off and on an
  older driver byte for byte, and makes the picture again from what the map was read from. `tests/gfx/fxtest.py OUT [ID ...]` runs
  the app's own GfxRenderer in Chromium's WebGL in the warp places: off is the plain picture, the status bar is never touched, the
  light's limits, no flicker over 24 frames, no rays indoors. OUT has game art. `launchertest.py` has the menu page.
- The Dual Playbook's standard features (0.65):
  - `bash tests/rewind/rewind.sh`: REWIND on the driver (`rw`, `back`, `step1`, `rwinfo`): every step back held against
    the state played at that frame, the pictures while rewinding against the pictures in play (WIDE VIEW's sides too), the
    battery save kept, what clears the history, and the cost.
  - `bash tests/keymap/keymap.sh`: `Keymap` on a desktop JVM (`KeymapTest.java`: defaults, swaps, the combos, a 0.64
    setup's keys) and the CONTROLLER BUTTONS page in headless Chromium.
  - `bash tests/crash/run.sh`: `crashlog.c` on real crashes in child processes, and `CrashReport` on a desktop JVM.
  - `bash tests/save/run.sh`: `SaveFile`'s check against the file screen's own answers on the driver (`verdict.py`:
    the game's new-game save, the debug game's in each file, damaged, blank and random files), RZIP, the set-aside
    folder and its pruning.
  - `tests/quiettest.py [OUT] [RENDERDIR]`: the quiet screen from driver dumps of the title, file select, intro, a scene,
    talk, an area change, a street, the inventory, play, the credits and every boss fight (bosstest.py's dumps): when it
    comes and goes, the logo from the ROM (119 x 40, 1887 pixels of ink) at half strength and centred within a pixel, FF
    the only tap, the paused view at 40%, seven screen shapes. OUT has previews with nothing from the ROM; RENDERDIR has
    the real logo (game art).
  - `tests/cardsmalltest.py [OUT]`: the end card in SINGLE SCREEN (PanelGeom on a desktop JVM, the page at the box's
    size), the tap back to the card with SIGN AGAIN and CLOSE, shutting the panel and opening it again, the date beside the
    field and a signature kept at every shape. OUT has the ROM's font, but for its `preview` pictures (nothing from the ROM:
    safe to share).
  - `tests/launchertest.py`: the launcher's and pause menu's rows and foot (SIGNED CARDS with and without cards since 0.67),
    SETTINGS > SYSTEM's rows and licence lines, IMPORT SAVE's question.
  - `tests/buttonstest.py [OUT] [--old=ZIP]`: LINK BUTTONS' NORMAL against 0.64's page by default (its source zip beside
    the repo; the 0.47 zip it used is gone), then LARGE and LARGER. The title and Risky's talk at Dribble Fountain (its
    "game" dump) now give the quiet screen; that dump's tabs are compared with the game state set to play.
