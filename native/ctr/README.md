# Shantae Dual 3DS (0.28-alpha)

0.28-alpha (Dec 17 2026): **the Link screen features Android's Dual gained since 0.60, and its FF button** (the user:
"Bring LINK up to date, and the New 3ds port as well"): the quiet screen (Dual 0.65, the Dual Playbook's 05), the shop
card (Dual 0.66), the end card's date beside the signature field (Dual 0.65), the app tour of the Link screen (Dual 0.62,
the Playbook's 14) and an FF button in the tab bar (Android's since Dual 0.26; the 3DS had only R held). All in
linkscr.c, ported from link.js's Dual mode; main.c and linkhost.c only pass FF through. Not done (out of scope for this port): RetroAchievements, REWIND, the L3 combos and CONTROLLER BUTTONS, crash
reports, IMPORT / EXPORT SAVE.
- **Quiet screen** (link.js `quietTick`, `quietHeld`, `drawQuiet`, `buildLogo`): while the game shows its own screens the
  Link screen shows only Shantae's logo, rebuilt from the ROM's title screen (SHANTAE-RAM.md "Title screen": 119 x 40, 1887
  px of ink), at 2x and half opacity, centred within a pixel (41, 80), on the night sky with the page's 24 twinkling stars,
  and FF in its corner. Quiet: no hearts and not in play (the title, file select: at once), `$C39D` 1 (the intro), a scene
  (`$CB70`), `$C3D5` 1 (an area change, a fade, the respawn; 2 is the Tinkertank's fight, which is played), talk (`$C39D`
  5 off a town's street, world.js's room kind through `worldRoom`). Polled 10 times a second from `link_work` (`linkPoll`):
  two polls start it, three end it; the end card wins at once. It replaces 0.1-0.27's "SHANTAE DUAL 3DS / START OR CONTINUE
  A GAME" title screen. There's no gear on it, so a tap anywhere but FF opens the menu (PAUSED).
- **Shop card** (link.js `shopTick`, `shopEntry`, `drawShop`, SHANTAE-RAM.md "Shops"): while a shop's list is up (the
  script 1A:6C91-735F in a node: slot 9 in Scuttle Town, else 7; the table from `$CC8F`-`$CC92`, bank `$1F`, the cursor from
  `$CC96`), in place of the quiet screen: the town's name and SHOP with the gem count on the frame's edge; the entry's icon at
  3x in a box (red edge when it isn't worth buying), its name at 2x, the price ("5 FOR" and the gem sign), YOU HAVE n or YOU
  HAVE IT ALREADY / YOU DON'T HAVE IT for gear (red when she has it), and in red NEED n MORE GEM(S), NO MORE WILL FIT or
  ONLY n MORE WILL FIT; the game's whole description from the ROM, 37 letters a line; the shop's entries along the bottom,
  the cursor's framed in gold, those not worth buying faint (35%). Icons: the inventory's from the ROM, gear pieces cut from
  Shantae's figure (8-connected pieces; the boot keeps its biggest), Exit an arrow. Thanks! keeps the card (the node on the
  game's text code, bank `$01`), Exit's "Come again!" doesn't. Taps as on the quiet screen.
- **End card**: the signature field is 216 x 109 now (304 x 94 in 0.27, with the date on a line of its own above the rows),
  and the date (white) and the clock (2x, gold) sit beside it at x 232, level with its middle, always in view. The saved
  card ("SDH2") records the field's size, as before.
- **App tour**: nine cards, each with a gold frame round the part it's about and the rest dimmed to 40%, the card in the
  bigger room above or below the frame (link.js `tourPlace`; else beside it, else the middle): the tabs, SHANTAE's items,
  the map's zoom (X1, X2, ALL) and drag, the map's side buttons and cards, the title bar's time and the night card,
  PROGRESS's four views, the dance note, FF, the gear's menu. SKIP / BACK and NEXT / DONE; only they answer a tap while it
  shows. It starts by itself after 3 s of play with nothing else up (the game's frame counter moving), once per install:
  DONE or SKIP sets the seen mark, a byte in the settings file's padding (the file stays 68 bytes; older files read 0, so
  an updated install shows it once). A boss fight, the dance list, the quiet screen, a shop or the end card hide it; it
  comes back on the same step. Each step opens its page; the player's page and map card come back at the end. The menu's
  PAUSED page has APP TOUR before QUIT (rows 40 px apart: RESUME, SAVE STATES, SETTINGS, APP TOUR, QUIT), which closes the
  menu and starts it. STATS > RESET keeps the mark. The words are whole sentences, checked one by one against the code; FF's
  names the button SETTINGS gives fast-forward (R).
- **FF**: the tab bar's tabs are 80 px wide now (were 92), then the music note (246) and an FF cell (284) with the page's
  glyph: a tap keeps fast-forward on (3x, no sound) until the next tap; it's lit (gold glyph on the selected colour) while
  it's on or the fast-forward button is held. `link_ff()` is the latch; main.c ORs it into its R. Not saved. The end card
  has no FF cell (SAVE is in that corner); R works there.
- **Shared files**: built against Android 0.65's `native/gbcore.c/.h` (Dec 16): its REWIND hooks are empty here (no
  `SD_REWIND`, no rewind.c), and a saved state's four fields an MBC5 cartridge never reads are written as zeros, so two
  saves of one moment are byte-identical; older states load as before (states3ds.py). gbcore.o and wide.o are the only
  shared objects rebuilt.
- **linkhost** (tests): `INFO drew=... view=page|quiet|shop|card ff= page= tour= ...` after each drawing with `TEXT=1`
  (`link_info`: the logo's box, the shop's entry and strip, the tour's step, frame, card and buttons), each tap's result,
  a tap that asks for the menu opens it, `f:N` / `F:N` / `o:N` steps (FF latch, FF held, the tour), `TOUR=1` to let the
  tour start by itself (without it, never: the older tests run long enough for it), `STANDIN=1` on the page too.
- **Tested** (linkhost, against the Android page's rules and strings):
  - `test/quiet3ds.py` 58 of 58: tests/quiettest.py's moments as driver states (title, file select, intro, scene, talk,
    area change quiet; a street, the inventory, play the page), the credits' end card, all 8 boss fights the page (the
    Tinkertank's with `$C3D5` 2), the debounce poll by poll, `$C3D5` 1 and 2, talk off a street; the logo (119 x 40, 1887
    px, 7548 pixels at 2x, its box 41-278 x 80-159, the brightest channel at half), nothing else but stars and FF; FF the
    only tap; a quick save's note; the tab bar's cells, FF on and off, lit while held; every tab tap including 0.27's
    places; the end card's date and clock beside the field, rows, nothing over the field, SAVE.
  - `test/shop3ds.py` 97 of 97: the five tables from the ROM; every entry of every shop (48) at shoptest.py's list states;
    shoptest's CASES on Water Town's list (17 cards) and its two per-town cases (10): name, price, HAVE, warnings and their
    colours, the whole description in 37-letter lines, the strip's cursor and not-worth-buying flags, everything inside the
    frame and nothing over anything; the gold frame and the faint icon in the picture; taps; Thanks!, Come again!, the list
    gone, a wrong bank or count; the counter (the page while she walks, quiet when she talks).
  - `test/tour3ds.py` 44 of 44: when it starts (not before 3 s, not paused, not over a shop or a boss fight, never in
    linkhost without TOUR=1), every step's page, frame, card (on the screen, clear of the frame, words whole and fitting,
    count, buttons), the dimming, SKIP, BACK, DONE, other taps doing nothing, the night card back after it, hidden by the
    quiet screen, a boss fight, the dance list and a shop and back after, the seen mark (one byte, 68-byte file, 0.27's
    file reading 0, a bad value reading 0, RESET keeping it), the menu's rows, APP TOUR by tap and D-pad, QUIT a row lower.
  - The old tests on the new linkhost: `states3ds.py` 39 of 39, `boss3ds.py` 37 of 37, `caravan3ds.py` 18 of 18. None of
    their states shows the quiet screen or a shop (their views are play, boss fights and the caravan's areas).
  - Every driver state in `/home/claude/work/st` (314) on SHANTAE, MAP and PROGRESS after 30 frames, 0.27's linkhost
    against 0.28's, above the tab bar (942 views): 783 byte-identical; the other 159 are the quiet screen (150: 50 states:
    20 in talk, the intro, scenes, an area change, the title, and 18 door states whose RAM reads like the title's, `$C39D`
    `$39` with no hearts, which 0.27 showed as its "START OR CONTINUE A GAME" screen) and the end card (9, its new
    layout). No page view changed.
  - Azahar (New 3DS mode, `test/azahar_shot.sh`; each shot's bottom screen against linkhost's picture of the same view,
    1:1 at (265, 239), as the share of pixels within 40 a channel): the release boots to the title's quiet screen (100%).
    Test builds: from Water Town's list (`TEST_STATE`), the shop card with FF tapped on, its cell lit (99.8%), then a tap
    at 233,144 opens PAUSED (99.5%); from d4.st, the tour starts by itself (card 1, 99.6%), a tap on FF does nothing while
    it shows, and NEXT gives card 2 (99.8%); a new game on build_test.sh's default script: the quiet screen through the
    title and file select, then the tour's first card by itself once she plays (its card and framed tab bar pixel for
    pixel). The script's FF tap (frame 1200) came before the first shot, so the unlit card wasn't caught; without the FF
    cell the shot matches it at 99.0%. A first run put the test state in `sdmc:/3ds/shantae-dual` (0.1-0.4's folder; the
    app reads `sdmc:/3ds`), so it played from the title: a tap on its quiet screen opened PAUSED too (99.3%). Azahar's
    "Update Available" box covered the bottom screen's lower right in every shot (0.27's too): azahar_shot.sh now moves it
    off, unanswered. The card's files were put back as they were, except that the new-game run added its play time to
    the settings file's STATS (`sdmc:/3ds/shantae-link.cfg`; no copy from before it).
- **Not tested:** anything on a real 3DS (not on the SD card either). The shop card's and the tour's timing on the device.
- **Where Android differs:** Android's pause menu has its own way in, so its quiet screen and shop card answer FF only; the
  3DS's have no gear, so a tap anywhere else opens PAUSED. The 3DS's notes (QUICK SAVED, LOADED SLOT n) show on its quiet
  screen's top line; Android shows its notes on the game screen. Android dims the Link screen under its pause menu; the
  3DS's menu replaces it, as before. Android 0.65's FAST FORWARD key toggles; the 3DS's R is still held, and the FF cell is
  the toggle. The tour's steps are the 3DS's own (no OPTIONS tab; the gear's PAUSED menu; the hold button by name). The
  shop card has the 3DS frame (its title on the edge) and one layout for 320 x 240; Android's fits any pane. Known limits
  shared with Android: talk on a town's street isn't quiet (`$C39D` 5 there is walking too), and a transformation shows
  the logo for about a second.

0.27-alpha (Nov 30 2026): **EMPTY on an empty slot's date line too** (the user: "Yes, build 0.27"). 12-save-states.md's card
shows "the date and time ..., or EMPTY" as well as "a dim frame with EMPTY", and Android's Dual 0.60 shows both; 0.26 had
EMPTY in the frame only. linkscr.c `slotCard` draws it in grey where the date goes; nothing else changed.
- **Tested:** `test/states3ds.py` 39 of 39 (a new check: all four empty cards show EMPTY in the frame and on the date
  line; 0.25's upgrade now counts two for its empty slot 4). `boss3ds.py` and `caravan3ds.py` pass. The menu's strings with
  slots 1 and 2 saved, against 0.26's linkhost: the same but for the two new EMPTY lines. In Azahar (New 3DS mode), a
  scripted test build: slot 1 saved by a tap, slot 4 by the D-pad (right, right, down) and A, 0.25's slot 3 loaded, L+X
  wrote shantae.stq; the page shows the empty slot 2 with EMPTY in its (wide) frame and on its date line. The release
  boots and writes its settings file. Only linkscr.o differs from 0.26's object files (`.3dsx` +12 bytes, `.cia` the
  same size).

0.26-alpha (Nov 30 2026): **the save state menu of the Dual Playbook** (`DUAL PLAYBOOK\12-save-states.md`, agreed with the
user Nov 30; the save state audit asked every Dual to follow it). 0.1-0.25 had three slots side by side on the gear's first
page, saving and loading at a tap, no date, and L+X / L+Y wrote slot 1.
- **Menu (linkscr.c):** the gear opens PAUSED: RESUME, SAVE STATES, SETTINGS, QUIT. SAVE STATES is four cards, 2 x 2:
  - each card: the game's picture when it was saved, or a dim frame with EMPTY; SLOT n on the frame; when it was saved, on
    the console's clock (TODAY 14:05, YESTERDAY 9:12, NOV 3 14:05, another year NOV 3 2025); the place (shortened to 18
    characters); SAVE and LOAD.
  - SAVE on an empty slot saves at once. SAVE on a used slot and LOAD arm: the button turns red and reads SURE?, and the
    line under the cards says what a second press will do ("TAP AGAIN TO SAVE OVER SLOT 2." or "TAP AGAIN TO LOAD SLOT 2."
    / "PLAY SINCE THEN IS LOST."). LOAD on an empty slot is dim. One armed button at a time; another button, BACK, B or 3 s
    without a press disarm it. No other questions or pop-ups.
  - after a save the page stays (the new picture, SAVED TO SLOT n); after a load the game goes on and the Link screen's
    title bar reads LOADED SLOT n for about 2 s; SAVE FAILED / LOAD FAILED.
  - the D-pad (and the Circle Pad, with CIRCLE PAD on) moves between the eight buttons, A presses, B is BACK; on PAUSED it
    moves up and down the rows. A white edge shows where it is. Buttons still held as the menu closes don't reach the game.
- **Pictures (slots.c, new):** taken as the menu opens, from the game's last frame (the menu is on the bottom screen and the
  game waits, so it never shows the menu): the whole frame in its own shape, 160 x 144 or WIDE VIEW's 268 x 144, at a third
  (each pixel the average of 3 x 3) = 53 x 48 or 89 x 48. Was every other pixel of the real 160 x 144 only (WIDE VIEW's
  sides cut off). A slot with a state but no picture shows Shantae from the SHANTAE page, dimmed (the Playbook's dimmed logo).
- **Files:** `shantae.st1`-`st4` (st1-st3 are 0.25's, unchanged), each with `shantae.th1`-`th4`: now "SDT2" with the time
  saved (int64), the picture's width and height, the place and the picture (slots.c says how); 0.11-0.25's "SDT1" pictures
  still show (80 x 72 shown at 53 x 48), dated by the state file's time on the SD card (`archive_getmtime`; Azahar has no
  file times, so none shows there). A state is written as `.tmp` and renamed over the old one, so a failed write leaves the
  slot as it was; the old picture file is removed before the new one is written.
- **L+X / L+Y:** their own hidden state, `shantae.stq`, never a slot, and they never ask; the Link screen's title bar says
  QUICK SAVED, QUICK LOADED or NO QUICK SAVE YET. A player's old L+X save stays in SLOT 1.
- **Test builds:** a TEST_SCRIPT entry's ninth field is 3DS buttons (held for its frames, pressed on its first), for the
  menu's D-pad and A and L+X / L+Y.
- **Tested:** `test/states3ds.py` (new, linkhost runs the menu over slots.c's files as main.c does): 38 of 38 checks. Every
  arming case (an empty slot's SAVE, arm and second press for SAVE and LOAD, a dim LOAD, one at a time, B, BACK, still
  armed at 2.999 s and not at 3 s, a press after 3 s arming again), the D-pad through all eight buttons and A, the pictures
  pixel for pixel against the frame as the menu opened (53 x 48, and 89 x 48 with WIDE VIEW), Shantae when there's no
  picture, the dates, the places, 0.25's three SDT1 slots and an EMPTY slot 4, every string inside the screen, and L+X /
  L+Y leaving slots 1-4 byte-identical. `boss3ds.py` and `caravan3ds.py` still pass. The Link screen's pages (SHANTAE, MAP
  x1 / x2 / ALL, PROGRESS) from 40 driver states and the hideout against 0.25's linkhost: 205 of 205 byte-identical.
  In Azahar (New 3DS mode), a test build from d4.st with the 3DS buttons scripted: L+X wrote `shantae.stq`; the gear,
  SAVE STATES; slot 1 saved by a tap and slot 2 by the D-pad and A (pictures 89 x 48, WIDE VIEW's shape, dated by the 3DS
  clock); slot 3 (0.25's files, an SDT1 picture) loaded by two taps and left as it was; the page again shows the pictures,
  TODAY 10:47 and the places, and slot 3 with no date: Azahar has no file times, and its zero first showed as JAN 1 2000
  (now taken as not known). The release boots and writes its settings file. Only main.o and linkscr.o differ from 0.25's
  object files, and slots.o is new (`.3dsx` +38,068 bytes, `.cia` +28,160).
- **Not tested:** on the device: the Circle Pad on the menu, the real SD card's file times for 0.25's slots, how the
  pictures look on the screen.
- **Where Android's (Dual 0.60, the same day) differs:** the words match (SURE?, the lines under the cards, SAVED TO SLOT n
  / LOADED SLOT n / SAVE FAILED / LOAD FAILED, TODAY / YESTERDAY / NOV 3 with H:MM, BACK and B disarming, 3 s), but:
  - Android has no place line; the 3DS has one (the guide makes it optional).
  - On an empty slot, Android shows EMPTY in the frame and on the date line, as the guide's card list reads; the 3DS
    showed it in the frame only (0.27 shows both).
  - For another year, Android shows NOV 3 14:05; the 3DS shows NOV 3 2025.
  - Android's quick keys (quick.st) are silent; the 3DS's show QUICK SAVED / QUICK LOADED.
  - With no picture, Android shows the word Shantae, dimmed; the 3DS shows her figure.
  - Android shows LOADED SLOT n on the game screen for 1.5 s; the 3DS shows it in the Link screen's title bar for about 2 s.
  Matching either way is for the user to decide. The EMPTY date line was the one difference from the guide's own words
  (the user had it matched in 0.27).

0.25-alpha (Nov 26 2026): **the map in open areas, two boss names and the boss counts** (Shantae Link 0.18 and 0.19's page;
the user: "Forget VC link completely. Add to 3ds"):
- **Map (linkmap.c):** in the labyrinths and Risky's Hideout (rooms whose camera range is a whole region) the window is now
  7 x 7 screens around Shantae (was 9 x 9, `clampRoom` plus or minus 3, the "still none" fallback +6), small enough for
  startPic to draw at full detail (1792 x 1792 is under its 4M-pixel limit; 9 x 9 was drawn at half detail). x1 there shows
  about 2 screens around her (`min(w/400, h/288)`: 0.67 on the 3DS pane, was 0.14, about 1/7), x2 twice that, and ALL x1's
  scale, staying where it's dragged, as map.js (at fit scale the window's walls broke up into a checkered noise again).
  Every other room draws as before. The user's report on Android (Dual 0.53, Risky's Hideout): "the map is messed up",
  the stone walls a grey checkered blur; the 3DS had the same (read-only check, Nov 26).
- **Names (the user's):** PILLAR MASK is DRAGON RIDER; the Tinkertank's LAMPS LEFT is STONES LEFT.
- **Counts:** a boss beaten below zero takes one more hit after 0, so those are shown one more: the eye 9, the Golem 40, the
  Horned Knight 30, the Dragon Rider 12, the Tinkertank's core 40, and the last hit shows 1 (link.js readBoss / readTank,
  Link 0.19). The Tinker Ship and Risky Boots, beaten at 0, are unchanged.
- **Tested:** `test/boss3ds.py` with bosstest.py's new strings: all 37 checks pass (the new names, 40 / 40, 9 / 9, 30 / 30,
  12 / 12, 1 / 9, 1 / 40 and so on). `test/caravan3ds.py` still passes. The MAP tab (x1, x2, ALL) from driver states against
  0.24's map code (a scratch copy with the three changes taken out): every normal room byte-identical (177 views from 59
  states: lk*, ow_*, door_*, d4, night_walk, after_end); only the four open-area states' 12 views differ. Before
  and after pictures of the user's hideout state and the three labyrinths (`/home/claude/work/ctr/mapcheck`, game art): the
  hideout's walls are bricks again. In Azahar (New 3DS mode): the release boots and its worker writes the settings file
  (68 bytes); a test build from the user's hideout state with the MAP tab open draws the bricks at x1 on the ARM build, as
  linkhost does. Only linkscr.o and linkmap.o differ from 0.24's object files (`.3dsx` +228 bytes, `.cia` the same size).
- **VC Link is dropped** (the user, Nov 26): no plugin build or comparison for this or later versions; its files stay.
- **Not tested:** on the device.

0.24-alpha (Nov 24 2026): **the WIDE VIEW border flash** (Dual 0.52's `native/wide.c`, the user's "Yes, build it"): between
areas the core gives a few black frames that can't be wide yet, and the picture went to 160 wide and back, so with BORDERS
on (the default) the area's borders showed at the sides for a moment. Measured in Azahar (New 3DS mode) with test builds of
the same main.c and Dual 0.51's wide.c (what 0.23 shipped with) against 0.52's, walking from Spiderwood Forest to Scarecrow
Field, 600 frames logged:
- **0.51's wide.c (0.23):** the picture is 268 wide, then 160 for 4 frames of one colour (a 67 ms flash), with the borders
  drawn (top-screen time 3.75 and 3.03 ms on the first two, 0.86 ms on the wide frames), then 268 again. **So the 3DS did
  show it.**
- **0.52's wide.c:** 268 wide on all 600 frames.
- **The border picture, kept ready (main.c):** the picture now goes to 160 only on the first frame that isn't one colour
  (a one-screen room, a menu, a talk), and that frame drew the borders: the 400x240 picture rotated into each of the top
  screen's buffers (96,000 pixels, 2.5 ms a copy in Azahar) and, when the area changed, redrawn (0.9 ms). Top-screen time
  on that first visible frame in Azahar: 3.9 ms at Scarecrow Field's gate and a Waterfall Lake gate, 3.6 at the inventory
  (0.5 before 0.52). It missed extra refreshes there: 2 at the lake gate, 1 at the inventory, none at the first gate. Now
  the picture is kept in the top screen's own rotated layout (`borderFb`, rotated in 16 x 16 blocks by `rotateBorder()`),
  and showing it is a memcpy per buffer. It's remade (link_border is 0 when nothing changed) on the first one-colour frame
  between areas and every 10th after it, where a missed refresh isn't seen; where the borders show, it waits (at most 30
  frames) for a frame with time left. First visible frame after: 1.1 ms; the extra misses at the lake gate and the menu
  are gone (0.52-level and 0.23-level runs of the same length: 155 vs 145 and 101 vs 97 misses; with the fix 149 and 98).
- **Only main.c and wide.c changed since 0.23**: every other object file is byte-identical to 0.23's (`.3dsx` +1,256 bytes,
  `.cia` +512). Only test builds print the new timing columns (`timing.csv`: `w`, the picture's width, and `one`, one colour).
- **Checked in Azahar:** the forest walk stays 268 wide; a gate room's borders (place name, "IN THIS ROOM", the theme's
  tiles) and Scarecrow Field with WIDE VIEW off and borders on draw the right way round; the release boots (settings file
  written) and boots with borders off.
- **Not tested:** on the device (Azahar's timing isn't the 3DS's: it counts instructions, not memory time, so the first
  visible frame could still differ there); labyrinth doors walked into and cave ladders (not reached by the core's
  flashtest.py either). `native/ctr` main.c's timing log has `w` and `one` columns in test builds.

0.23-alpha (Nov 23 2026): **the boss panel** (Shantae Link 0.17's page, brought over at the user's "Yes, 3DS too"). In a
boss fight the MAP page shows the boss's health instead of the map and its cards: its name, a bar (red at a quarter or
less) and the numbers, one box per entry (the Tinkertank also counts its cogs and lamps left). The other pages keep the
small bar. linkscr.c `readBoss()` and `drawBossPanel()` follow link.js's `scanBosses`, `readBoss`, `readTank` and
`drawBossPanel`.
- **Found by its script, not by slot or map id:** all 32 object nodes (WRAM bank 3, $D000 + i*$7E) are looked at for the
  one whose script bank (+4) and PC (+2/+3) lie in the boss's window and whose state isn't $FF (`BOSS[]`; the numbers and
  how they were found are in SHANTAE-RAM.md "Object nodes and bosses"). The old bars of 0.10 needed the map id $CBFD to be
  $03, which only a warp or a reload sets, so the ship's bar never showed in a game played from the start, and their
  "RISKY BOOTS" ($D15F = 64) was a screen-fade value, not health. Both are gone. Bosses: Tinker Ship, Giant Eye, Golem,
  Horned Knight, Pillar Mask, Tinkertank (cogs, lamps and core) and Risky Boots in her hideout.
- **Beaten:** the 8-bit health and the hits counter at 0; the 16-bit ones when they end below zero, so 0 of them is still
  alive. Only in play (state 2).
- **Taps on the panel** do nothing and dragging doesn't pan (there is no map to zoom); the tabs still work.
- **Text tests:** `link_text_hook` now also gives each string's colour index and size, linkhost's `TEXT=1` prints a `DRAW`
  line before each drawing (an unchanged page draws nothing, so what's on screen is the last block with strings), and the
  new step `S:A,B` swaps object nodes A and B (`P:` pokes a byte).
- **Tested:** new `test/boss3ds.py LINKHOST` makes a driver state of every fight as tests/bosstest.py's dumps are, and
  checks the MAP page's strings against that test's expected ones for every case it has: each boss found, with map id 0,
  moved to another slot, low, with one hit left, beaten (the map is back), the Tinkertank's parts and core, low health
  red, the small bars on the other pages (and the panel gone there), a tap on the panel, every string inside the 320 x
  240 screen: 37 of 37 checks. test/caravan3ds.py still passes (18 of 18), and no boss is found on any of 340 driver states
  (the sweeps, the debug game, the caravan states) except the Tinkertank's own arena. In Azahar (New 3DS mode), a test
  build loading the Golem and the Tinker Ship fights shows their panels on the MAP tab: the place name, the boss's name
  at twice the size, a full bar and 39 / 39 and 10 / 10 under it (an Azahar "Update" pop-up hides the right edge of both
  shots). The release boots there and its save worker wrote the settings file. VC Link test 0.10 has the same change
  (vcplugin/README.md).
- **Not tested:** on the device. No boss was hit for real: the health addresses were found with forced hits by the Link
  session.

0.22-alpha (Nov 23 2026): **the Zombie Caravan** (Shantae Link 0.15's page, brought over at the user's "Yes, 3DS too").
The MAP tab's night card says where the caravan's gates are tonight, or lists the spots it can move to while that isn't
known, and the WAYS card's NIGHT rows and the gates room's two edges follow it. linkscr.c `caravanOf()` reads it as
world.js `W.caravan()` does (RAM: SHANTAE-RAM.md "Zombie Caravan"): the spot is $CAB9 (1-4, anything else counts as 4,
the first spot), the moves have started once $CA9D is 6 (Rottytops' step), $C3FD is set while a move is due, and night is
$C3EA bit 7. The spot is known unless the moves have started and a move is due or it's day (nightfall only sets $C3FD;
the next walk through any of the caravan's edges picks the new spot).
- **Night card:** ZOMBIE CARAVAN TONIGHT (AT NIGHT by day), then BETWEEN / AND the spot's two places, or IT MOVES: ONE
  OF THESE and the three other spots' short names. The old "THE ZOMBIE CARAVAN ONLY / APPEARS AT NIGHT" is gone.
- **WAYS card:** the places on each side of the known spot get NIGHT> or NIGHT< CARAVAN GATES; while it moves, the places
  of every spot but the old one get NIGHT> / NIGHT< MAYBE CARAVAN. The gates room's `<` and `>` are its spot's two places
  (`CARAVAN`), no longer always Ghost Forest and Archer Forest, and Ghost Forest's fixed NIGHT row is gone.
- The 3DS card is always 320 px wide, so the rows are the page's full ones (the page shortens them on narrow cards).
- **Tested:** linkhost has a new env `TEXT=1` that prints each string the Link screen draws and where (`link_text_hook`
  in linkscr.c, unset in the app). `test/caravan3ds.py LINKHOST` reads the night and WAYS cards that way on Shantae Link
  0.15's own test states (tests/caravantest.py makes them) and checks them against that test's expected rows: all 18
  cases pass (14 placed cases; a walk off Ghost Forest's edge while a move is due, after which the game picked spot 3;
  nightfall; before and after both), with none of the rows that mustn't be there. In Azahar (New 3DS mode), a test build
  from the Rain Storm River state shows ZOMBIE CARAVAN TONIGHT / BETWEEN RAIN STORM RIVER / AND SNAIL WASTELAND on the
  night card. The release boots there and its save worker wrote the settings file. VC Link test 0.9 is built from the
  same change (vcplugin/README.md).
- **Not tested:** on the device.

0.21-alpha (Nov 19 2026): **PLAY TIME went negative and counted down** (the user's report, on the device). `hms()` turned
frames into seconds as `frames * 10000 / 597275` in a `long`, which is 32 bits on the 3DS, so past 214,748 frames
(about an hour of play) the product overflowed: negative, and climbing back toward zero as play went on. It's done in 64
bits now. The count itself (`prefs.t`) was always right, so the real total shows again. The same function gives the
ending card's play time. Desktop builds never showed it (64-bit `long`).
- **Tested in Azahar** with a test build that loads a settings file holding 3 hours on STATS (`pt.cfg`): 0.20 showed
  `0:-59:-20`, 0.21 shows `3:00:21`. The release boots there and its save worker wrote the settings file.
- The VC plugin compiles the same linkscr.c, so plugin 0.7 has this bug too (fixed in VC Link test 0.8, Nov 19).
- **Not tested:** on the device.

0.20-alpha (Nov 18 2026): **two fixes from Shantae Link 0.14's playthrough** (its `Renders\Link playthrough 0.13\findings.md`),
ported from the shared page:
- **Risky's Hideout map** (linkmap.c `clampRoom`, as map.js): there $CB43/$CB45 stay at 56,25 while the camera pans near
  screen 15,14, and the 9 x 9-screen window around her saved position was the wrong part of the region (the region's
  corner, in the hideout's tiles, with no camera box). The window now goes around the camera when her saved position is
  more than a screen from the camera's middle, falls back to the first filled screens if it would still hold none (on
  the page it came out with a negative size), and a region with no level data is capped at 8192.
- **Risky Boots in MONSTERS:** type 220 only (her fight in the hideout). Type 31 is her in the Dribble Fountain scenes,
  which lit her up long before any fight. A saved list keeps its order.
- Not ported, not needed here: talisman 2's hint (the 3DS has only the STORY hint) and Tinkerbat in GBC mode (the 3DS
  always runs in GBA mode, so 100% was reachable).
- **Tested** (linkhost against 0.19's): the MAP tab from 20 states (lk, sw, ow, the debug game, the night walk, the 6 warp
  places) is byte-identical, and only the 4 hideout states change, now drawn around the camera with its box. A made-up
  object put on screen between frames (linkhost's new `P:ADDR,VAL` poke and `W:N` work-without-a-frame steps, in Ghost
  Forest): type 220 lights RISKY BOOTS, type 31 doesn't, nothing planted lights only the ghost. The release boots in Azahar
  and its save worker wrote the settings file; the plugin compiles with this linkscr.c/linkmap.c. **Not tested:** on the
  device.

0.19-alpha (Nov 18 2026): **smoother, a little faster, and CIRCLE PAD.** Measured in Azahar (New 3DS mode, WIDE VIEW on)
from five busy places made with the driver (`warp` 14 Ghost Forest, 04 Scuttle Town, 30 Water Town, 06 Spiderwood, 05
the docks), walking right with the MAP tab open, 900 frames each, with the test build's per-frame log (below). In
that order, 0.18 -> 0.19, ms:

| | Ghost Forest | Scuttle Town | Water Town | Spiderwood | Docks |
|---|---|---|---|---|---|
| Game Boy frame | 17.7 -> 16.4 | 17.6 -> 16.4 | 17.5 -> 16.4 | 15.0 -> 14.4 | 16.5 -> 15.5 |
| Whole loop, average | 19.7 -> 18.0 | 19.2 -> 17.9 | 19.1 -> 17.9 | 16.9 -> 16.1 | 18.2 -> 17.0 |
| Slowest loop | 192 -> 31 | 75 -> 27 | 75 -> 28 | 126 -> 24 | 126 -> 24 |
| Azahar fps | 39.0 -> 40.5 | 37.3 -> 37.4 | 37.3 -> 39.7 | 40.4 -> 51.9 | 36.0 -> 37.9 |

Azahar is over 16.7 ms in these places either way (its clock counts instructions, not the device's); the device read
0.15's GB part at about 0.55 of Azahar's, so these busy places should be around 9 ms there. An estimate, not measured.
- **No pause every 10 seconds:** the battery save, the monsters met and the settings were written on the game's thread
  every 10 s, and Azahar (which models the SD card's delay) held the game 60-190 ms there, 4 to 10 frames. `main.c` now
  copies what changed and a worker thread (one priority lower, same core: it runs while the main one waits for the
  screen) writes it. Only the worker writes these three files until it's stopped at quit; the quit writes are as before.
  That's the slowest-loop row above.
- **The Link screen waits for a light frame:** with NO SLOWDOWN a Game Boy frame costs about 14 or 23 ms in Azahar
  (the game's own busy frames run more instructions), and the 6 Hz redraw (5.6 ms on MAP) fell on any of them. A redraw
  now goes on a frame only if the time used so far, plus its running average, plus 1 ms fits the refresh; else it
  waits, up to 4 frames. Drags, Select and fast-forward redraw at once as before.
- **The top border:** not worked out while WIDE VIEW covers it (it was redrawn every second outdoors for its clock, 7.5
  ms in Azahar), worked out once when the real picture is alone again, and its darkened tile is made once (256 pixels)
  instead of per screen pixel (96,000). Same pixels: every colour checked in a scratch test.
- **Sound (gambatte-dual.patch: blipper.c):** each change in the sound adds the resampler's 32-tap filter step to the
  channel that changed, in a loop with a runtime count: 6 instructions a tap. `blipper_push_delta_32` does the core's 32
  taps unrolled, and on 32-bit ARM a delta that fits in 16 bits (nearly all) uses SMLABB/SMLATB, two taps per 32-bit
  filter load: 192 -> 113 instructions a step. The scan for unchanged samples takes four at a time. Same integers, same
  sound: the 3DS's own output in Azahar was byte-identical in all five places (900 frames each, `audio.raw`), and so were
  24 driver clips (6 places still, walking and with NO SLOWDOWN, the night walk, the credits, the title) and a unit test
  (1.6M output samples, 12,844 deltas past 16 bits; the ARM path run on x86 with the two instructions written in C).
  That's the Game Boy row above, about 1.1 ms. Android gets it at its next build (arm64: the unrolled C), same output.
- **CIRCLE PAD (AS D-PAD):** a sixth row in SETTINGS > BUTTONS, on by default: the Circle Pad's directions
  (`KEY_CPAD_*`) move like the D-pad. Kept as `nocpad` in the settings struct's padding, so the file stays 68 bytes and an
  0.18 file reads as on. DEFAULTS turns it on again. The SETTINGS rows are 14 px high, 15 apart, to fit.
- **Fix:** PROGRESS > STATS > RESET also cleared OLD 3DS SPEED and FRAME SKIP; it keeps them now (and CIRCLE PAD).
- **Test builds** (`CTR_TEST`): `TEST_STATE "name"` loads a state next to the ROM at start; `TEST_LOG_AT`/`TEST_LOG_N`
  write `timing.csv` (each loop's parts in ticks: gb, work, top, link, flush, and the period since the last loop) and
  `audio.raw` (the sound of those frames) next to the ROM. Azahar's GDB stub can't sample PCs (it stops at its own safe
  points: the samples bunch on an SVC and one PPU loop).
- **Tested:** Azahar as above; linkhost (`m:X,Y` now toggles CIRCLE PAD): the page, each row's taps, an 0.18 file read
  and written back; the plugin still compiles with this linkscr.c. **Not tested:** on the device; the Circle Pad itself
  (Azahar's buttons can't be driven headless).

0.18-alpha (Nov 17 2026): **faster, same picture and sound.** Azahar, New 3DS mode, the bridge, GB + TOP + LINK ms:
WIDE VIEW on 15.5 + 1.9 + 0.6 = 18.0 -> 14.0 + 0.9 + 0.7 = 15.6 (now under 16.7 there); off 12.9 + 1.2 + 0.7 -> 11.4 + 0.6 + 0.7.
The device read 11.0 with it on in 0.15; at Azahar's ratio this should be about 9.5. That's an estimate, not measured.
- **Sound:** callgrind put the libretro core's band-limited resampler (blipper) at 22% of all instructions. Each frame it scanned
  ~35,000 samples twice, once per channel. `blipper_push_frames` (gambatte-dual.patch: blipper.c/.h, libretro.cpp) walks
  the stereo buffer once as 32-bit frames, skipping runs where neither channel changed. The deltas and clock counts are the
  same: 26 recordings across 6 warp places, a night walk and the credits were byte-identical before and after.
- **Top screen:** `drawTop` writes each three lines from two source lines with no table (the old loop read `rowOff` per pixel).
  `flushScreens` flushes only the top framebuffer each frame, and the bottom one only after it was drawn, at 6 Hz;
  `gfxFlushBuffers` flushed both. The old and new loops gave identical framebuffers at widths 160 and 268 on a random picture (scratch test).
- The desktop driver is about 9% faster with WIDE VIEW on. Android gets the sound change at its next build, with the same output.
- **Not tested:** on the device.

0.17-alpha (Nov 9 2026): **Dribble Fountain's enemies in MONSTERS** (from Shantae Dual 0.46): EYE BUBBLE, MERMAN, WATER SPIRIT, SEA URCHIN
(types 26-29), at the end of `MON` in linkscr.c, 50 entries. A saved list from 0.16 or earlier (46 entries, "SDM1") now loads into the
longer one with the new four unmet; before, a size mismatch threw the file away. Tested: the page's copy of the list (tests/monstertest.py); the
3DS build compiles. Not run in Azahar or on the device.

0.16-alpha (Nov 9 2026): **Shantae Dual 0.45's WIDE VIEW fix** (native/wide.c, shared): the spawn window is capped at 256 pixels
(`SPAWN_MAX` 48). The 3DS's 268-wide view asked for 62 per side, which could skip an object list column, so Water Town Gates had no
way out or into the town (and 10 more places lost objects). Enemies now appear 40 pixels past the real screen.
- Tested on the driver: `tests/spawntest.py 268` (all 68 places, nothing lost) and `widetest` pass. Not run in Azahar or on the
  device; the picture code is unchanged since 0.15.

0.15-alpha (Nov 6 2026), **WIDE VIEW** from Shantae Dual 0.44 (native/wide.c, the same file as Android):
- **What it does:** in level rooms the level continues beside the real picture across the whole top screen: 268 Game Boy
  pixels wide at the app's 1.5x, cropped by a pixel each side to the 400. The real 160 x 144 stays exact in the middle.
  Rooms that fit the screen, the inventory and menus show the real picture alone. The game's spawn window widens to match, as
  on Android, so objects act a little earlier.
- **Setting:** SETTINGS > SYSTEM > WIDE VIEW, on by default. New 3DS speed only: an old 3DS shows NEW 3DS ONLY, and OLD 3DS SPEED
  turns it off while it's on. The file's byte is `narrow`, because 0.14's file holds 0 there.
- **Borders:** WIDE VIEW covers the side panels (IN THIS ROOM, the place, the clock), and the 12 lines above and below it are
  black. The theme and panels come back whenever the real picture is alone. State thumbnails are from the real picture (`gb_native`).
- **Core:** the CPU's hook check is no longer compiled out on the 3DS. `gbx_hook_on` is read once per `CPU::process`, like `gbxOc`.
- **The first port cost too much on ARM** (Azahar, same place on the bridge, GB + TOP ms: 13.2 + 1.5 off, 19.2 + 2.4 on), against
  about 20% of a frame on the desktop. Callgrind's list, with the fixes (`wide.c`, `main.c`):
  - Nothing is worked out under the real picture: level spans, map cells, sprites.
  - The top lines' fade correction only runs when the palettes really moved since line 0.
  - `gbx_color` runs `powf` on each channel, 128 calls a frame: a table on the 3DS (Android has COLORS, so it still asks).
  - No 64-bit pixel shifting: two bytes shifted a bit at a time, flipped tiles through a table.
  - `drawTop` copies every third column instead of working it out.
  - One picture per loop: fast-forward and FRAME SKIP's unseen frames don't build it (`gb_wide_skip`).
  - Result: 15.6 + 1.9 on, 13.2 + 1.2 off. **Azahar still shows 30 FPS with it on**, as 18.1 ms is over 16.7, but Azahar's clock isn't the device's. At old
    3DS speed the device ran 2.1x Azahar's times, so 3x the clock suggests about 13 ms on a New 3DS: an estimate, not measured.
- **Tested:**
  - Driver: 504 shots through 9 warps with walking and arrival fades, 415 of them wide, at widths 268 and 256: byte-identical before and after the speed work.
    `widetest` passes at SIDE 48 and 54. `view 268` then `160` leaves the same RAM after 1200 frames as never turning it on.
  - Azahar (New 3DS mode): the picture on the bridge, ON/OFF from SETTINGS (the taps, the new layout, off brings the borders back), the
    inventory and back, fast-forward, saving slot 1 (thumbnail of the real picture). In Azahar's old 3DS mode, with a `.cfg` from 0.14, it stays off. Turning OLD 3DS SPEED on while WIDE VIEW is on wasn't run.
  - **On the user's New 3DS (Nov 6, WIDE VIEW on):** 60 FPS, GB 8.6 TOP 1.6 LINK 0.8 MAX 17.8 ms, so 11.0 of the 16.7 ms. One reading, room not recorded. The estimate above was 13.
  - **Not tested:** towns, boss arenas and dialogue on the 3DS build; the busiest rooms' timing.

0.14-alpha (Nov 6 2026), from the Android app (link.js, monsters.js):
- **Icons from the ROM:** the 22 item, stone, talisman, squid and firefly icons are built at start (the inventory's LZSS
  tilesets and BG palettes), so they're there from the first boot, unowned ones faint. The capture from the inventory
  screen and `shantae-icons.bin` are gone (the app deletes an old file).
- **Shantae on the SHANTAE tab:** the inventory's left panel and her sprite cels from the ROM, each Fighter's Gear piece
  faint until bought. The page follows link.js drawStatusFigure: items in framed slots, stones, talismans, squids,
  fireflies, gear, the equipped item, and below her what each piece she has lets her do. Tap DANCES for the list.
- **Auto dance:** tap a learned dance in the list and the app dances it, on the game's own frames (`link_dance_pad`, once
  per frame run, so fast-forward and frame skip keep the beat). The list opens with Select, with the note at the right of
  the tab bar, or from DANCES on the SHANTAE tab, and shows arrows now.
  - **After the player's own Select** the beat is already running and it doesn't stop by itself; a second Select does
    nothing, so inputs on the app's own count missed the beat (Monkey failed at every wait from 5 to 600 frames). A dance
    can start on any later beat (frame 20 + 64n from the press, about +-10), so the app now joins the running beat.
- **PROGRESS > MONSTERS:** 46 enemies, each lit up the first time it's on screen (object script PC -> type, as
  monsters.js), the picture a sprite cel from the ROM in the area's colours saved when met. 3 pages; tap one for its name
  and where. Kept in `shantae-monsters.bin`. MONSTERS MET is on the ending card, and a signed card's record is now `SDH2`
  (with the count; `SDH1` records stay as they are).
- **FPS:** off the bottom bar and the title screen; it's in the menu's title bar, on the slots and SETTINGS pages. (Test
  builds still print their frame count in the tab bar.)
- **Tested:**
  - `linkhost` (new: prints the cel bank, hearts, place and monsters; env `MONS=file`): all 11 dances from the note and
    after Select + 37 frames (transforms by cel bank, Healing by hearts, the 5 warps by place), Monkey after Select at 18
    waits from 0 to 600 frames; all 46 pictures forced on; 7 monsters met in a state sweep.
  - Azahar: a new game (faint gear and icons), the MONSTERS tab, the list by the note, a 0.13 `.cfg` loading, FPS on SETTINGS.
  - Not tested: any of it on a 3DS; auto dance in Azahar (a new game has no dances); a monster lighting up in Azahar.

0.13-alpha (Nov 2 2026), after the device's timing line at OLD 3DS SPEED read GB 24.0 TOP 3.6 LINK 4.8 MAX 52.1 ms:
- The Game Boy frame alone is over 16.7 ms at 268 MHz without the L2 cache, so FRAME SKIP can only get ~41 game fps
  (the "40ish" seen) and the music stays slow; the core itself has to get faster.
- **Core:** `gambatte-dual.patch`'s NO SLOWDOWN macro `GBX_M` read the global `gbx_overclock` and both DMA states on
  every emulated memory access, even with the overclock off. `CPU::process` now reads it once (`gbxOc`) and the DMA
  check only runs with the overclock on. Same RAM as before after 1200 frames with `oc 0` and `oc 1` (driver). The
  Android build gets it too (same patch).
- **The core at -O3** (`CORE_OPT` in the Makefile; the rest stays -O2).
- Azahar GB ms per frame (counts instructions, not the device's cache stalls): 11.3 before, 10.9 -O3, 10.4 the macro,
  **9.7** both. The sinc vs cc audio resampler made no difference (11.3 / 11.6).
- **Target: the New 3DS** (the user's call). The old 3DS is best-effort: playable with FRAME SKIP, below full speed.
  Not pursued: the Link screen and drawing on the second core (~8 ms, still not enough), profiling gambatte on the
  device, a faster GBC core.

0.12-alpha (Nov 2 2026):
- **Why OLD 3DS SPEED showed exactly 30:** the loop runs a Game Boy frame, draws, then waits for the screen's next
  refresh. A loop a little over 16.7 ms misses the refresh and waits for the one after, so every frame takes two: the
  game (not just the picture) runs at half speed.
- **Timing** on the SETTINGS page's bottom line (from the second before the menu opened): `GB` a Game Boy frame,
  `TOP` the top screen (picture, borders, cache flush), `LINK` the Link screen's work and drawing, both per shown
  frame, and `MAX` the slowest loop (includes the 10-second file writes). Gold when GB + TOP + LINK is over 16.7 ms.
  The title bar shows "60 FPS, 30 SHOWN" when fewer pictures are shown than frames run.
- **FRAME SKIP** (SETTINGS > SYSTEM; acts only at the old 3DS's speed, OLD 3DS SPEED or a real old 3DS): each loop
  runs the fewest N Game Boy frames that fit in N refreshes, from running averages of the costs (1 ms spare, up to 4),
  and shows the last, so the game and music keep their speed. Off by default.
  - First try (paying back the frames owed since the last loop) locked in at 20 shown after the menu in Azahar:
    3 frames take 3 refreshes, which owes 3 again. The rule was simulated (a 59.83 Hz screen, +-15% cost noise) before the rewrite:
    13 + 4.5 ms is 30 game fps without skip, 56 with it (29 shown); 15 + 4 ms 30 -> 55 (16 shown).
- **Tested:** `linkhost` (env `MS=drawn,gb,top,link,max` fakes the timing line): the three SYSTEM rows, the button
  rows, a 0.11 file (frame skip off). Azahar in New 3DS mode with both on: 55 shown as without it, timing line
  GB 11.3 TOP 1.5 LINK 0.5 MAX 18.6 (Azahar's numbers, not the device's). The 0.11 setting carried over.

0.11-alpha (Nov 2 2026):
- **OLD 3DS SPEED** (gear menu > SETTINGS, the SYSTEM box under BORDERS): on a New 3DS, runs the CPU as an old 3DS
  does, for checking that the app keeps up there: `osSetSpeedupEnable(false)` (268 MHz, no L2 cache) and NO SLOWDOWN
  off. It takes effect at once and is kept in `shantae-link.cfg` (0.10's file still loads, with it off). The New 3DS's
  124 MB memory mode and its extra buttons stay. An old 3DS shows "NEW 3DS ONLY".
- **Tested:** `linkhost` (env `PREFS=file` loads and saves a settings file, `O3DS=1` draws the menu as on an old 3DS):
  the toggle, saving it, loading a 0.10-size file, BORDERS and the button rows on the re-laid-out page. Azahar in old
  3DS mode ("NEW 3DS ONLY", tap ignored) and in New 3DS mode (the toggle turns ON). Azahar doesn't emulate the clock
  change, so the slowdown itself is only seen on the device.

0.10-alpha (Nov 2 2026), from the Android app (map.js cards, link.js boss bars):
- **Map cards:** buttons down the MAP's left edge with an icon and a count; tap one for its card over the map, tap the
  card or the button again to close it.
  - **WAYS:** where the room leads (left/right edges, caves, doors, a labyrinth's EXIT, a Guardian Genie). The world.js
    tables are in `linkscr.c` (`worldRoom`, `worldLinks`).
  - **DOORS** (town streets and buildings): the town's doors with their names from the ROM's label tables; the door she
    stands at ($CBD6) is lit, the gates are teal.
  - **ITEMS:** heart holders, fireflies, squids and talismans here, left / all got, with the night-only note.
  - **ROOMS:** all the rooms of the region (caves, Eagle/Naga/Snail Wasteland ...) drawn from the level data with the
    tiles in VRAM a slice a frame once the room she's in is checked, hers bright and the rest dimmed.
  - **SIGNS:** the signposts read from the ROM ("Welcome to ...", $A5F00), chained east, dragged to scroll.
  - **NIGHT:** tap the dusk/dawn timer in the title bar: time to night or dawn, double health at night, fireflies here.
  - On the map: town door numbers, cave numbers, EXIT and G tags (the game's font has other symbols at `<`, `>` and `=`,
    so arrows are drawn).
- **Boss bars:** the Tinker ship and Risky Boots in the ship fight (map $03), on every page above the tabs.
- **Settings page** (gear menu > SETTINGS, which replaces the BORDERS button): BORDERS ON/OFF, and the buttons for Game
  Boy A, B, Start, Select and fast-forward. Tap a row, press the new 3DS button (A B X Y L R ZL ZR START SELECT); a
  button already in use swaps over. DEFAULTS puts them back. Kept in `shantae-link.cfg` (0.9's file still loads). The
  D-pad, L+X / L+Y and Start+Select (quit) stay as they are; while L is held, X and Y don't reach the game.
- **Tested:**
  - `linkhost` (new steps `m:X,Y` menu tap, `k:N` button press; env `MENUTAPS`): every card on Scarecrow Field, Scuttle
    and Water Town, a cave, Eagle Wasteland and the Golem Mine; sign scrolling; boss bars from a ship-fight state made
    with the driver (`warp 03`); binding and swapping, DEFAULTS, BORDERS.
  - Azahar: the MAP tab and a card, the menu's SETTINGS page waiting for a button, and a 0.9 `.cfg` loading.
  - Not tested: the new buttons on hardware (an emulator's buttons can't be driven headless), boss bars in Azahar.

0.9-alpha (Nov 1 2026), from the Android app's Link page:
- **PROGRESS > ITEMS / STORY / STATS** (link.js drawProgress):
  - **ITEMS:** the completion checklist.
  - **STORY:** the stones and the step of 9, and a hint for the next step, hidden until tapped.
  - **STATS:** play time, gems earned and spent, items used, hearts lost, times down, dances and nights. They're counted
    as on Android, from the game's frame counter `$C377` (a jump over 600 frames is a load and isn't counted). RESET
    asks "SURE?" first, and the date counting started is shown.
- **Borders setting:** BORDERS ON/OFF in the gear menu. Off leaves the sides of the top screen black.
- **Ending card** while the credits roll (node 0/1 in bank `$1C` at `$7040`+): the date and time, play time, completion,
  the checklist and times down. Sign it with the stylus; SAVE appends it (date, numbers, the signature as bits) to
  `shantae-endings.bin`. CLEAR wipes the signature.
- **Files** next to the ROM: `shantae-link.cfg` (the setting, the PROGRESS view, the stats; written every ~10 s, on
  opening the menu and on quit), `shantae-endings.bin`.
- **Tested:**
  - `linkhost`: each view, RESET's confirm, and the ending card from `after_end.st` signed with pen strokes (`w:`
    steps) and saved.
  - Azahar: BORDERS OFF from the menu, STATS counting in play (time, hearts, a dance), and the saved `.cfg`.
  - Not tested: the ending card in the real frontend (it needs the credits).

0.8-alpha (Nov 1 2026):
- **Menu (gear, top right of the touch screen):** pauses the game and shows three state slots side by side, each with a
  picture of the game when it was saved and the place, SAVE and LOAD (greyed when empty), and RESUME and QUIT. B, Start
  or the gear also resume. The slots are `shantae.st1`-`st3`, each with a `shantae.th1`-`th3` (picture and place), next
  to the ROM. Slot 1 is the old single state, and L+X / L+Y still save and load it. The FPS shows in the menu's title bar.
- **Borders hold still:** the theme is picked once per map section (region, map and day or night), about 1 s after
  arriving so it isn't caught mid-fade, and kept until the section changes. Before, it followed the most common tile on
  screen and changed as the game scrolled.
- **Tested:**
  - `linkhost`: the menu taps, and the border unchanged across 700 frames of walking in three sections.
  - Azahar (`test/build_test.sh DIR SCRIPT`, a script of taps): open, save slot 2, resume, walk, reopen, load; she's
    back where she was saved.

0.7-alpha (Nov 1 2026):
- **CIA crash fix:** the installed CIA died on a real 3DS with a data abort (translation fault). `cia/shantaedual.rsf`
  had no `IORegisterMapping`/`MemoryMapping`, so the DSP memory NDSP writes to (`1ff00000-1ff7ffff`) wasn't mapped.
  The .3dsx never hit it because it runs inside a host title that has those mappings, and Azahar doesn't enforce them,
  so it's only checkable on hardware.
- **Banner:** silent, and only thick 3D pixel text, "SHANTAE / 3DS MOD", with a transparent background. The HOME
  Menu icon is unchanged.
- **Borders:** place names are kept to lines of 8 letters (up to 3), so they stay off the game's frame. Long words
  are split ("SCARE-" / "CROW", "LIGHT-" / "HOUSE", "WATER-" / "FALL", "WASTE-" / "LAND"). On the left, the
  9-letter labels became "ALL / FOUND" and "FLIES / AT NIGHT".

0.6-alpha (Nov 1 2026): **a .cia as well as the .3dsx.**
- **Build:** `bash native/ctr/cia/build_cia.sh`, after the `make`. It needs makerom 0.19.0 (3DSGuy/Project_CTR) and
  bannertool 1.2.3 (carstene1ns/3ds-bannertool), unpacked in `/home/claude/work/ctr/tools` (the `makerom-bin` and
  `bannertool-bin` links).
- **Title:** `000400000F5D3100` (homebrew range), spec in `cia/shantaedual.rsf`: SD card access, New 3DS 804 MHz +
  L2 cache, and the 124 MB mode on a New 3DS.
- **HOME Menu icon and banner** (`banner/make_art.py`): an original pixel wordmark ("SHANTAE" / "DUAL", gold to
  orange with a purple outline and shadow) on a night sky with sparkles, a crescent moon and a gold flourish. It's
  drawn letter by letter, with no game logo, font or art.
- **Banner sound** (`banner/render_jingle.py`): the first 2.9 s of "Sequin Nights", the Android launcher's original
  tune (`assets/menu/music.js`), rendered offline in headless Chromium and faded out.
- **ROM location:** an installed CIA has no folder of its own, so it looks in `sdmc:/3ds/` (shantae.gbc, or any .gbc
  that is Shantae (USA)) and then `sdmc:/3ds/shantae-dual/`.
- **Tested in Azahar:** `azahar -i` installed it; booting the installed title found the ROM in `sdmc:/3ds` and
  reached the title screen with the Link screen.
- **Not checked:** the HOME Menu icon, banner and sound (Azahar boots the title without a HOME Menu), and
  installing it with FBI on a real 3DS.

0.5-alpha (Nov 1 2026):
- **Where the ROM goes:** the same folder as the .3dsx (`argv[0]` from the Homebrew Launcher). The app looks for
  `shantae.gbc` there, else any `.gbc` there that is Shantae (USA) by CRC32 (so `Shantae (USA).gbc` works as it is),
  then the old `sdmc:/3ds/shantae-dual/`. Without a path in `argv[0]` (some loaders, Azahar) it looks in `sdmc:/3ds`.
- `shantae.srm`, `shantae.st1` and `shantae-icons.bin` are written next to the ROM it found. An `icons.bin` from
  0.2-0.4 isn't read: the icons are captured again the next time the inventory is open.
- **Tested in Azahar:** with no ROM it names the folder it looked in; `Shantae (USA).gbc` in that folder, with the
  old folder moved away, was found by its CRC and booted.

0.4-alpha (Nov 1 2026):
- **Left border:** shows what's still to find in this room: heart holders, fireflies, squids and talismans as
  found/there (from the map's object lists and the game's collected flags), with the game's icons once captured and
  drawn shapes before. It reads NOTHING TO FIND or ALL FOUND, and FIREFLIES AT NIGHT by day.
- Hearts, gems and lives came off the border (0.3): the game's own status bar shows them.

0.3-alpha (Nov 1 2026):
- **Map zoom and drag:**
  - Tap the map to cycle x1, x2, ALL; the level shows in the map's corner.
  - Drag with the stylus; x1/x2 drift back to the camera ~4 s after letting go, and ALL stays where it's left.
  - Taps act on release without movement, so a drag never switches a tab or equips an item.
- **Top-screen borders:** a port of BezelTheme.java.
  - The 80 px each side is the most common textured background tile on screen, darkened, so it follows the area and
    day/night.
  - The game is framed in that palette's darkest and brightest colours.
  - The right border shows the place (two lines of 10) and the time to dusk or dawn.
  - The borders are redrawn only when the area, the time of day or what they show changes.
- **Tested:**
  - `linkhost`: zoom levels, drag and drift back; borders for the lighthouse, a cave, Scarecrow Field at night,
    Golem Mine and Water Town; the left border's counts in Scarecrow Field (1 heart holder, 1 firefly, 1 talisman)
    and Golem Mine (2 squids).
  - Azahar (`TOP=` output, test script with taps and a drag): the borders and every zoom level in play.

## 0.2-alpha

0.2-alpha (Nov 1 2026):
- **Inventory icons:** copied from VRAM the first time the in-game inventory is open (same screen fingerprint and
  2x2 blocks as link.js), kept on the SD card in `icons.bin`, and shown on the SHANTAE page (items, stones,
  talismans) and on the map close up.
- **MAP tab** (`linkmap.c`, a C port of map.js steps 1-2):
  - the room you're in, drawn from the level data in the ROM with live VRAM tiles and the game's colours
  - the box for what the game screen shows, Shantae's blinking dot, and the position bar
  - heart holders, fireflies (dim by day), squids and talismans, grey once collected; Guardian Genies
  - a new room is drawn about 600 metatiles a frame, so entering one doesn't stall the game
  - pictures are kept as palette bytes (fades and day/night recolour for free); the last 6 rooms stay in memory
  - Android's checks before keeping a picture, ported: BG map vs level data, settled colours, tiles not blank and
    the same a moment later
- **Fix:** in the game's menus (inventory, Dance Menu) the map keeps the room's own colours instead of taking the
  menu's palettes.
- **Tested:** `linkhost` on driver states. The collectibles match the table in SHANTAE-RAM.md (Scarecrow Field:
  talisman 4, firefly 1, heart holder 2; Golem Mine: squids 7 and 10), and the map is pixel-identical after a trip
  through the menus. Azahar ran the MAP tab in play.
- **Not yet:** map cards (ways out, doors, signposts, all rooms, night card), zoom and drag, rooms remembered on the
  SD card across restarts.

## 0.1-alpha

A native Nintendo 3DS homebrew app (`.3dsx`, Homebrew Launcher):
- **Top screen:** Shantae (USA) on the same patched gambatte core as the Android app (`../gbcore.c` +
  `gambatte-dual.patch`).
- **Bottom touch screen:** a Link screen in C (`linkscr.c`).

No game data ships. The player puts the ROM at `sdmc:/3ds/shantae-dual/shantae.gbc`, and the battery save
(`shantae.srm`) and the state (`shantae.st1`) are written next to it.

Status (Nov 1 2026):
- **Tested on the desktop:** the Link screen, in the real core with driver states (`linkhost`, below).
- **0.1-alpha built:** `Shantae Dual 3DS 0.1-alpha.3dsx`, devkitARM GCC 16.1 + libctru. It's clean at `-Wall
  -Wextra`; the 1.5x scaler uses lookup tables because the ARM11 has no divide instruction.
- **Runs in Azahar 2126.2** (headless: `test/azahar_shot.sh` + `test/build_test.sh`). It boots, loads the ROM from
  the SD card and plays from the title into the lighthouse opening and the docks. The Link screen follows live
  (place, dusk timer, hearts, items). The PROGRESS and SHANTAE taps switch pages, Select in play pops up the dance
  list, and fast-forward runs. Sheet: `Renders/3DS 0.1-alpha Azahar test (scripted play).png` (game art, desktop only).
- Azahar's keyboard input can't be driven headless (X keys never reach it, even with a window manager). The test
  build (`CTR_TEST`) plays buttons, taps and fast-forward from a compiled-in script, so the 3DS button-to-Game-Boy
  mapping in `main.c` is the one part only real hardware checks.
- **Checked on a New 3DS (0.9-alpha, Nov 2 2026):** the CIA installs and runs (the 0.7 DSP/VRAM mapping fix holds),
  the silent 3D-text banner, the gear menu (3 slots, BORDERS ON/OFF), borders locked per area, PROGRESS
  ITEMS/STORY/STATS. All as intended. The user ran the whole build except the ending card.
- **Not checked:** the ending card on hardware, and anything on an Old 3DS.
- **devkitPro in WSL** came from devkitPro's official Docker image (`devkitpro/devkitarm`, pulled with skopeo).
  devkitpro.org and its package server answer 403 to this machine.
- Why a 3DS and not a DS: a DS runs Shantae at about 55-65% speed in GameYob (`nds/README.md`). The 3DS's ARM11
  (268 MHz, or 804 MHz on a New 3DS) and 128 MB of RAM run the full gambatte core.

## Files
| File | What it is |
|---|---|
| `main.c` | libctru frontend (see the table below) |
| `linkscr.c/.h` | The Link screen in C: SHANTAE page, PROGRESS page, dance list on Select, tabs |
| `slots.c/.h` | The save state files (0.26): slots 1-4 with their pictures and times, the quick state (no 3DS code) |
| `linkhost.c` | Desktop test: loads the ROM + a driver state in the desktop core and writes the Link screen as a PPM |
| `test/*.py` | linkhost tests: `states3ds`, `boss3ds`, `caravan3ds`; 0.28: `quiet3ds`, `shop3ds`, `tour3ds` (with `lhkit.py`, reading linkhost's strings and INFO lines) |
| `Makefile` | devkitARM build -> `out/ctr/Shantae Dual 3DS.3dsx` (icon from the Android launcher icon) |

`main.c` in detail:
| Part | Detail |
|---|---|
| Top screen | The game at 1.5x (240x216), centred |
| Bottom screen | Link screen, redrawn 6 times a second |
| Sound | NDSP, silent if the DSP firmware dump is missing |
| Battery save | Written every ~10 s when it changed (by a worker thread since 0.19) and on exit |
| Fast-forward | R held, 3x, no sound (R, A, B, Start, Select: changeable in the menu's SETTINGS); 0.28: or the Link screen's FF cell, on until tapped again |
| Moving | D-pad, and the Circle Pad unless SETTINGS > CIRCLE PAD is off (0.19) |
| States | The gear's SAVE STATES page: slots 1-4 with pictures, SAVE and LOAD asking by a second press (0.26). L+X / L+Y: the quick state, `shantae.stq` (slot 1 before 0.26) |
| Quit | Start+Select saves and quits |
| NO SLOWDOWN | On for the New 3DS only (off while OLD 3DS SPEED is on) |

The Link screen, in detail:
| Page | Shows |
|---|---|
| SHANTAE | Area name, time to dusk or dawn, hearts by quarters, gems, 12 items with counts (tap one to equip it), stones, talismans, Fighter's Gear, dances, squids to hand in |
| PROGRESS | Completion % and counts, the same numbers as the Dual app |
| MAP | The map with its cards (0.10). In a boss fight, the boss's health instead (0.23) |
| Dance list | Pops up on Select in play for ~5 s, closes on a tap |
| Quiet screen (0.28) | The logo from the ROM while the game shows its own screens (title, file select, intro, scenes, talk, area changes); a tap anywhere but FF opens the menu |
| Shop card (0.28) | While a shop's list is up: the cursor's entry (icon, name, price, how many she has, warnings, the game's description) and the shop's entries |
| App tour (0.28) | Nine cards over the page, once by itself after 3 s of play, again from the menu's APP TOUR |
| Tab bar | SHANTAE, MAP, PROGRESS (80 px each), the music note (the dance list), FF (0.28: fast-forward on and off) |

## Build and test
```
dkp-pacman -S 3ds-dev                                   # once (devkitPro pacman: apt.devkitpro.org)
make -C native/ctr GAMBATTE=$HOME/src/gambatte          # -> out/ctr/Shantae Dual 3DS.3dsx
```
Desktop check of the Link screen (in `/home/claude/work/ctr`; the pictures use the ROM's font, so keep them out of
chat): build `linkhost.c` + `linkscr.c` + `linkmap.c` + `slots.c` + `../gbcore.c` + `../wide.c` + `../extract.c` with
`out/host/libgambatte.a` (the flags of `native/Makefile`'s host target, but without its `-DSD_*` defines: the 3DS build
has no rewind, RetroAchievements or HD-2D effects, and since Dual 0.68 the host target turns on `SD_GFX` and
`SD_GFX_CHECK`; Dec 24 2026, the three 3DS tests pass on a linkhost built that way), then run
`linkhost ROM STATE OUT.ppm [frames] ["x,y;..." taps] [select]`. With `TEXT=1` it also prints every string drawn in
the last frame as `T x y |text|`, for tests that check words without pictures (`test/caravan3ds.py`, `test/boss3ds.py`,
`test/states3ds.py`: the menu's steps are in linkhost.c's header). `STANDIN=1` draws the menu with gradient pictures and
bars for words, nothing from the ROM: those pictures can be shared.

0.28 adds, with `TEXT=1`, an `INFO drew=0|1 view=page|quiet|shop|card ...` line after each drawing (`link_info()`: the
quiet logo's box, the shop's entry, lines and strip, the tour's step, frame, card and buttons, the seen mark); an
unchanged screen isn't drawn again, so a test reads the last drawing with `drew=1`. Steps `f:N` (the FF latch:
link_ff(N)), `F:N` (FF's button held, 0 or 1), `o:N` (link_tour(N): 0 ends, 1 starts); a tap prints `tap X,Y -> R` and
opens the menu when the Link screen asks for it (the quiet screen and the shop card). The tour never starts by itself in
linkhost unless `TOUR=1` (the older tests run long enough for it). `PREFS=file` loads a settings file and writes it back.
`STANDIN=1` puts the bars over the page's words too, but the page keeps the ROM's icons, logo and map: crop to the app's
own parts before sharing. `test/lhkit.py` runs linkhost and parses its output for `test/quiet3ds.py`, `test/shop3ds.py`
and `test/tour3ds.py`:
```
python3 native/ctr/test/quiet3ds.py /home/claude/work/ctr/w28/linkhost      # 58 checks; makes its states on the driver
python3 native/ctr/test/shop3ds.py  /home/claude/work/ctr/w28/linkhost      # 97; tests/shoptest.py's list states
python3 native/ctr/test/tour3ds.py  /home/claude/work/ctr/w28/linkhost      # 44; needs 0.27's linkhost for its old file
```
Azahar (`test/azahar_shot.sh`): the app reads its files, and a test build's `TEST_STATE`, from the ROM's folder, which on
Azahar's card is `sdmc:/3ds` (the copy in `sdmc:/3ds/shantae-dual` is 0.1-0.4's place, read only when `sdmc:/3ds` has
no ROM). The bottom screen is at (265, 239) in the shots, 1:1.

## Compared with the Android app (alpha)
- **Same:** the emulation core, NO SLOWDOWN (New 3DS), battery save, fast-forward (held, and since 0.28 the Link
  screen's FF toggle), save states (the Dual Playbook's menu, 0.26), equipping by touch, the dance list, completion
  counts, and since 0.28 the quiet screen, the shop card, the end card's date beside the field and the Link screen's app
  tour (with the differences in the 0.28-alpha notes above).
- **Not yet:**
  - rooms remembered across restarts (the map, zoom, drag and map cards are in)
  - a launcher with the title music, turbo buttons, playtest codes and the room warp, the 3D view, the display and GBA
    MODE settings (story, stats, the ending card, a borders setting and 3 state slots came in 0.9-alpha; map cards, boss
    bars and key rebinding in 0.10; ROM icons, Shantae, auto dance and monsters in 0.14)
  - Android 0.61-0.65's RetroAchievements, REWIND, CONTROLLER BUTTONS' L3 combos, crash reports and IMPORT / EXPORT SAVE
- **Not at all:** Android screen modes (split, hinge, overlay), the touch-pad overlay, the WebView menus.
