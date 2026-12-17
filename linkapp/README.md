# Shantae Link 0.21 (RetroArch)

0.21 (Dec 17; the user: "Bring LINK up to date"): Shantae Dual 0.62-0.66's page features, in RetroArch mode too.
- The shop card (Dual 0.66): while a shop's list is up, the Link screen shows the entry under the cursor: its name and
  icon, the price, how many she has, the game's own description, and what stops a buy (too few gems, no more will fit,
  gear she has already). ra.js now asks for `$CC00`'s block with the hot ones, so the card keeps up with the cursor; a hot
  block is only read while the page asks for it, so it costs nothing elsewhere.
- The quiet screen (Dual 0.65, Dual Playbook 05): the logo from your ROM at half opacity, FF the only thing to tap, at the
  title and file select, the opening's intro, scenes, talk and room changes. Until the game can be read, the setup
  screen still says what's missing.
- RetroArch paused (`GET_STATUS` says PAUSED): the last view stays, at 40%, with nothing to tap, as Dual's under its pause
  menu. The setup screen is never dimmed.
- The app tours (Dual 0.62, Dual Playbook 14). The Link screen's tour, in RetroArch's words where they differ (its state
  slots and RETROARCH MENU, its fast-forward, the dance list without auto dance): it starts by itself after 3 s of play the
  first time, and APP TOUR in OPTIONS shows it again (beside RETROARCH MENU, which keeps the room its name needs). And a
  tour of the setup screen, new here, with a TOUR button at its top right: what the app is, the status lines, RetroArch's
  settings, PICK ROM, and TOUR. It starts by itself the first time the setup screen has been up for 1.5 s (not in the
  moment before a running game is first read). The two are marked seen apart (`sd.tour`, `sd.setupTour`).
- The end card: the date and time beside the signature field, as Dual's since 0.65 (they were over the rows).
- Known limits: the title has no gear to OPTIONS any more (it's the quiet screen, as in Dual since 0.65; RetroArch's own
  menu has the state slots). Whether RetroArch says PAUSED while only its menu is open isn't checked: if it says PLAYING
  there, the page isn't dimmed. Still Dual only: SINGLE SCREEN's small end card and auto dance. The state-slot rows are
  as before: the Dual Playbook's rules for Link apps wait on the user's decision 7.
- Tested in headless Chromium, not on a device. `tests/ramock.py` (new) is a fake RetroArch whose status, ROM and frame
  counter the tests change. tourtest's RetroArch part, 7,634 checks: the Link screen's tour at six shapes and three
  sizes, when it starts and hides, APP TOUR; the setup tour in all six setup cases. quiettest 730, shoptest 896 (262 in
  RetroArch mode) and cardsmalltest 293, each with a RetroArch section. bosstest has a new check: OPTIONS under the
  Tinkertank's boss strip at four shapes and three button sizes, both modes, with LOADED n up. caravantest, buttonstest,
  openmaptest, linkstatetest and ratest pass, and linktest in both modes and the five setup states. rapagetest against
  0.20's page: every view is the same pixel for pixel except OPTIONS (APP TOUR beside RETROARCH MENU). The playthrough
  (a new game to THE END) passes, with the quiet screen at file select.

0.20: Shantae Dual 0.59's page: the fixes from the Nov 30 smoke test (`Renders\Link smoke test 2026-11-30` in the Shantae
folder). In a boss fight the small bars on the other tabs sit in a strip at the bottom instead of over the page; the
signposts' west and east names share their row; the map title drops "DUSK IN" / "DAWN IN" before cutting the place name; a
picked monster's place stops before its page button; the side panel frames each item count; cut text ends in "."; door
labels on the map move clear of its side buttons. Checked in RetroArch mode on top of Dual's own tests: ratest, linktest
(the night walk, the device's Risky's Hideout state, 854x480), bosstest in both modes, openmaptest.
0.19: boss names and numbers from the user's play (Nov 26). Twinkle Palace's boss is DRAGON RIDER (was PILLAR MASK); the
Tinkertank's second count is STONES LEFT (was LAMPS LEFT: they are stones). And "bosses take one more hit after health is at
0": where the game counts a boss below zero (the giant eye, the Golem, the Horned Knight, the Dragon Rider, the Tinkertank's
core) the panel shows one more, so the last hit is at 1 and 0 is beaten (Dragon Rider 12 / 12, Horned Knight 30 / 30, Golem
and Tinkertank 40 / 40, giant eye 9 / 9). The Tinker Ship and Risky were already beaten at 0. Shared page.
0.18: the map in open areas (the four labyrinths and Risky's Hideout) at a size you can read. The user (Nov 26, on Dual 0.53, in
Risky's Hideout): "the map is messed up": the stone walls were a grey checkered blur. The tiles were right; the map was too
small. Those areas are whole regions, shown as a window of screens around Shantae, and the x1 view fitted the square
9 x 9 screen window to the pane's width (about 1/8 size), from a picture stored at half detail, so fine patterns broke up.
Now x1 shows about 2.5 screens around her (x2 closer, ALL the same size and draggable, as in other places), from a 7 x 7
screen window drawn at full detail. Other places look as before. Shared page, so Shantae Dual's next build gets it too.
0.17: the health of every boss (the user, Nov 23: "Yes, all of them"). Shared page, so Shantae Dual's next build gets it too.
- New: GIANT EYE (Dribble Fountain, 8, 2 off a hit), HORNED KNIGHT (Cackle Mound, 29), PILLAR MASK (Twinkle Palace, 11,
  the whip works while it is down), TINKERTANK (39, with COGS LEFT and LAMPS LEFT out of 4 under it) and RISKY BOOTS (her
  hideout fight, 25 hits; the last boss). The TINKER SHIP and GOLEM were there. All checked in the emulator, hit to death
  (SHANTAE-RAM.md "Object nodes and bosses"). The names of the eye, knight and mask are descriptions: the game's own
  names for them aren't known.
- A boss is found by the script it runs, in any of the 32 object slots, and the map id isn't used any more. In 0.16 the
  ship's bar needed map id 3, which only a warp gives: in a normal game it never showed.
- The ship's "RISKY BOOTS 64" is gone: that byte is a screen fade, she can't be hit there.
- Test: `tests/bosstest.py` (every fight, both modes; Cackle Mound's from a patched copy of the ROM, since it has no warp).
0.16: in a boss fight the MAP tab shows the boss's health instead of the map (the user asked, Nov 23; boss bars used to
exist only in Risky's ship fight, and there only after a warp, see 0.17). Shared page, so Shantae Dual's next build gets it too. Health known
so far: Risky's ship fight (TINKER SHIP, and RISKY BOOTS once she is hurt) and the Golem Mine boss (GOLEM, TASVideos'
$364C: 39 at the start). The other tabs keep the small bar. Dribble Fountain's, Cackle Mound's, Twinkle Palace's and the
Hideout's bosses had no known health address yet (0.17 has them): the map stayed there. Test: `tests/bosstest.py`.
0.15: the Zombie Caravan (the user asked, Nov 23; SHANTAE-RAM.md "Zombie Caravan"). Its gates sit at night on one of four
area edges, $CAB9: Mens Desert / Naga Wasteland, Eagle Wasteland / Mud Bog, Rain Storm River / Snail Wasteland, Ghost
Forest / Archer Forest (a new game's spot). Once Rottytops' step $CA9D is 6 it moves: each nightfall sets $C3FD, and the
first caravan edge walked after it picks another spot. Shared page, so Shantae Dual's next build gets it too.
- The map's night card (tap the DUSK / DAWN timer) says where it is tonight: BETWEEN one area AND the other. While a
  move is due (or by day, once it moves), it lists the three spots it can move to.
- The ways card (THIS PLACE LEADS TO) has NIGHT> / NIGHT< CARAVAN GATES on tonight's two edges, or MAYBE CARAVAN on
  the edges it can move to. The gates' own edges follow the spot. Before, Ghost Forest always had the caravan, and the
  gates always led to Ghost and Archer Forest, which was wrong once it moved.
- One more byte read each tick ($C3FD), in the C300 block RetroArch mode already reads.
- The night card's long rows ran past its edge on narrow cards (16:9 beside the status column, 256-wide pages). They
  are shorter there now; a 4:3 page keeps its rows.
- Test: `tests/caravantest.py` (driver dumps of every case, both modes, four screen shapes, three button sizes).
0.14: fixes from the Nov 18 headless playthrough (`tests/playthrough.py`; report in the Shantae folder,
`Renders\Link playthrough 0.13\findings.md`). Shared page, so Shantae Dual's next build gets them too.
- Risky's Hideout: the map threw on every update, and the MAP tab stopped redrawing there. On arrival
  $CB43/$CB45 stay at 56,25 while the camera pans near screen 15,14, and `clampRoom()`'s window around them came out
  with a negative size. The window now follows the camera when Shantae's saved position is off screen. Every
  `render()` caller also refuses an empty rectangle.
- The title screen and file select show WAITING FOR THE GAME (not in play, and no hearts yet) instead of an empty
  game. The gear still opens OPTIONS.
- PROGRESS > STATS > SIGNED RUNS: the runs the ending card saved, newest first, with date, play time, completion,
  monsters, times down and the signature.
- 100% on a GBC: Tinkerbat (GBA only) counts toward DANCES only in GBA mode or once learned, as on the dance list.
  A GBC game used to top out at 98%.
- Talisman 2's hint: "Cave between Waterfall Lake and the hidden waterfall" (cave 7), not "the wasteland and the lake".
- Risky Boots is met only in her hideout fight (type 220). Type 31 is her in the Dribble Fountain scenes, where she
  lit up long before any fight.
Story step 1 ("...to Water Town, then into the Dribble Fountain") was left as is: on a new game the fountain's door
didn't open from anywhere tried.
0.13: the page from Shantae Dual 0.46. The bestiary has Dribble Fountain's four enemies (EYE BUBBLE, MERMAN, WATER
SPIRIT, SEA URCHIN; 50 entries, pictures from the ROM), and taps map through the canvas's own rectangle (Dual 0.42).
SINGLE SCREEN's panel sizing and auto dance stay Dual-only (`DUAL` is false here, and the panel calls check `N.panelOn`).
Tested in headless Chromium in both modes (Gambatte and mGBA memory maps) and with `ratest.py`; not on a device.
0.12: its own launcher icon (the user's Pixel Icon Lab export, in linkapp/res): adaptive, round and themed versions.
0.11: after 0.10 a friend still saw "isn't responding" about 1 time in 10. A cold start at CPU / 6 in headless Chromium has
no stall over 170 ms (`linktest.py --stalls 6`), so page load isn't the likely cause. So the card now also shows Android's
own reason when the last run ended with Close on that dialog (Android 11+): "ANDROID: NO FOCUSED WINDOW" would confirm the
FLAG_NOT_FOCUSABLE theory below. Not yet run on a device.

0.10: map polling as Xenogears Link's. Position, camera, state and HRAM ("hot" blocks: C300, C900, CB00, FF80) are read
often, everything else (VRAM above all) less often: map on screen and moving, hot every 50 ms and full every 250 ms; map
on screen and still, 100 / 200 ms; other tabs, 100 / 300 ms (hot stays at 100 ms or faster because the Select byte is in
HRAM). Between the page's 100 ms ticks, while she moves on the map, `ShantaeMap.track()` moves the marker and camera without
touching VRAM. Against the mock with the page's blocks: position rounds 12.6 -> 20 a second, reads 604 -> 255 a second.
Tested in headless Chromium and against the mock (`tests/ra/RaPace.java`); not measured on a live RetroArch (on Nov 3 the
Windows RetroArch stopped opening its command port, cause unknown) or a device.

0.9: freeze report, as Xenogears Link 2.0.0.18, for a friend's "isn't responding" dialog while the app worked fine. The
page tells the app which stage it is in (rom, read, monsters, icons, map, draw, idle); a thread also checks Android's
main thread. If either stops for 4 s while the app is on screen, the next start shows "THE APP FROZE LAST TIME" and what
it was doing (tap to close). **The dialog with no report afterwards means nothing stalled**: then the likely cause is
FLAG_NOT_FOCUSABLE: when Link is the focused app (just opened, or just tapped) and a button is pressed, Android holds the
key for a window that can never take it and reports the app after about 5 s. Not confirmed on a device. The real fix for
that would be an overlay window instead of an activity ("Display over other apps"); Xenogears Link has the same flag and
the same open question. Also from Xenogears: a guard on the map's room size when RAM is read mid-load (the 500-reply limit
on draining old replies was already here).

0.8: the page from Shantae Dual 0.34, so the Link screen matches Dual's, except auto dance (Dual 0.33-0.34: tap a dance
in the DANCES pop-up and the app performs it). That needs the emulator to press buttons, so in Shantae Link the pop-up
stays the list it was ("SELECT, THEN ON THE BEAT:"); the page only offers auto dance when `DUAL && N.input`. Also
Dual-only, as before: BACK TO GAME (Dual's Link overlay) and state thumbnails.

0.7: works with the mGBA core too. Its HRAM descriptor is $7F bytes (FF80-FFFE; IE at FFFF is its own), and RetroArch
1.22 stops a read at a descriptor's end, so ra.js's 128-byte HRAM read came back short and was dropped: the map (which
reads $FFDF) never drew, and Select and GBA mode weren't seen. ra.js now reads FF80-FFFE, right for both cores. Tested
against tests/mock_ra.py with mGBA's map (`--core mgba`): maps and icons pixel-identical to Shantae Dual's. Then on a
live RetroArch 1.22.2 with the buildbot mGBA core (Windows): every read reached what the mock predicts (128-byte HRAM
read: 127 bytes; banks 4-5 reachable), and the page rendered from live memory drew the map and the SHANTAE tab with
every icon; `$FF8B` read 04 with Select held. mGBA reports the system as `game_boy_advance` in GET_STATUS (not checked).
0.6: Shantae on the SHANTAE tab again (from the ROM, as Shantae Dual 0.32); the RetroArch address setting is gone (always this device, port 55355).
0.5: the page from Shantae Dual 0.31: every icon is built from your ROM (PICK ROM), no need to open the game's inventory.
0.4: the page from Shantae Dual 0.30: PROGRESS > MONSTERS (46 enemies, pictures decoded from your ROM in the colours
of the area where you met them; the palette copy at $C400 and the object nodes in WRAM bank 3 are both reachable), and
0.29's icon fix (icons copied only once the inventory has settled). Tested against the mock in headless Chromium.
0.3: the item, stone, talisman, squid and firefly icons work: open the game's inventory once, as in Shantae Dual's
plain look. Checked against Shantae Dual's icons in headless Chromium and on a live RetroArch: pixel-identical.
0.2: tested against a real RetroArch (1.22.2 nightly, Nov 2025, Windows, buildbot Gambatte): every read reached what
the mock predicted, the Java transport read the same bytes as direct requests, and the page rendered from live memory
drew the same maps as Shantae Dual in the three rooms tried (incl. Golem Mine and the heaviest bank-1 room). That
RetroArch has no `SAVE_STATE_SLOT`, so SAVE now steps the slot (see below). Not yet run on the device.
0.1: first version, tested against tests/mock_ra.py only.

The Shantae Dual Link screen on its own: an Android app for the second screen that reads Shantae (USA) running in
RetroArch, the way Xenogears Link and Metroid Link do. Same page as Shantae Dual (`app/assets/link`), plus `ra.js`,
which builds the page's `window.Native` from RetroArch's network commands. No native code and nothing from the game:
the player picks their own ROM (for the map, the font and the signposts).

## Setting up
1. **RetroArch Nightly** (Stable works, but on one test device its Network Commands setting didn't stick after a restart).
2. Settings > Network > **Network Commands: ON**, **Network Command Port: 55355**.
3. Core: **Gambatte** or **mGBA**. Load Shantae (USA) (CRC32 `E994B59B`). GBA mode (core option "Emulated Hardware: GBA") works too.
4. Start Shantae Link (on the second screen), tap **PICK ROM** and pick the same ROM file.
5. RetroArch must run on the same device: the app always talks to 127.0.0.1:55355 (0.6 dropped the ADDRESS setting).

The app never takes input focus, so the controller stays with RetroArch.

## How it reads the game
- `linkapp/src/.../RetroArch.java`: UDP to RetroArch. A thread sends `READ_CORE_MEMORY` for every block the page asked
  for in the last 2.5 s (256-byte pages clipped to the core's memory regions), all at once, then collects the replies
  (RetroArch answers every queued command in one frame). `GET_STATUS` and `VERSION` once a second. `read()` answers
  from the cache and never waits.
- `linkapp/ra.js`: Shantae Dual's `Native` calls on top of that. What the Gambatte core lets `READ_CORE_MEMORY` reach,
  and what stands in for the rest, is in SHANTAE-RAM.md ("RetroArch"):
  - WRAM bank 3 (object nodes) is at `0x11000`, bank 1 at `D000` whatever SVBK says, banks 2/6/7 at `0x10000`/`0x14000`/`0x15000`.
  - Palettes come from the game's own copies at `$C400` (OBJ) and `$C440` (BG).
  - VRAM bank 1 tiles are rebuilt: the font/HUD tileset from the ROM, then the room's bank-1 tileset (the room's
    bank-0 tileset is found by matching live VRAM, and the load right after it is unpacked, LZSS), then tiles
    $000-$04F from the sprite stream buffer at `$C4C0`.
  - GBA mode from `$FFFE`, the Select press (dance list) from `$FF8B`.

## What doesn't work (or works differently) with RetroArch
| Shantae Dual feature | In Shantae Link |
|---|---|
| Menu art from the first-start extraction (title, file select, Dance Menu bars, panels, inventory icons) | Not available: there is no emulator in the app to play the opening. The page uses its plain (0.1) look. |
| Shantae drawn in her Fighter's Gear on the SHANTAE tab | Needs the extracted inventory screen: not shown (the plain layout: hearts, gems, timer, items, stones, talismans, gear names, squids). |
| Item icons | Work (0.5): built from the ROM picked with PICK ROM, like the map and bestiary. Before 0.5 (0.3-0.4): copied from the in-game inventory once open. The inventory loads its tilesets through the same `$0803` routine (bank 0 `7A:6515`, bank 1 `7A:7113`) and the game's WRAM 1 copy of the BG map holds its attributes, so ra.js stands both in; icons are only copied from a snapshot where both were (`Native.videoComplete()`). |
| Save states with thumbnails (OPTIONS) | Slots 1-4 are RetroArch's own state slots. LOAD uses `LOAD_STATE_SLOT`. SAVE: RetroArch 1.22.2 has no `SAVE_STATE_SLOT` and can't report its current slot, so the app steps the slot down to -1 and up to the slot (`STATE_SLOT_MINUS`/`PLUS`, 50 ms apart: presses in the same frame count once), then `SAVE_STATE`. It takes about 1.3 s and leaves RetroArch's own slot on that number. No thumbnails, and the app can't see which slots hold a state, so LOAD is always offered. |
| Pause menu | RETROARCH MENU opens RetroArch's menu (`MENU_TOGGLE`). Since 0.21 the page dims to 40% while RetroArch says PAUSED (`GET_STATUS`), as Dual's does under its pause menu. |
| Shop card, quiet screen, app tours | Work (0.21). The quiet screen needs the game read: before that, the setup screen (with its own tour). |
| FF button | Works (`FAST_FORWARD`: the game's frame counter went from 60 to ~1250 a second and back), but RetroArch only has a toggle and won't report it (`GET_CONFIG_PARAM fast_forward` is unsupported): if fast-forward is switched in RetroArch itself, the button shows the opposite until tapped again. Speed is RetroArch's fast-forward ratio (unlimited by default), not Dual's 3x. |
| Dance list pops up on Select | Works from the game's button byte, polled ~10 times a second: a very quick Select tap (under ~100 ms) can be missed. |
| GBA mode (Tinkerbat in the dance list) | Read from the game (`$FFFE`), so it follows RetroArch's core option. |
| Map colours | From the game's palette copies: these hold the colours a fade is heading to, so the map doesn't darken during fades (Dual waits it out), and the 4 colours some rooms animate (water) stay still. RetroArch's colour correction setting isn't known: colours are the raw GBC ones. |
| Map tiles | VRAM bank 1 rebuilt (font/HUD tileset, the room's bank-1 load, the sprite stream from `$C4C0`): the map came out pixel-identical to Shantae Dual's in all 9 rooms compared (overworld, night, town street, labyrinth, the heaviest bank-1 room). Tiles the game animates after loading can differ. The first map after a start waits up to 2.5 s while the ROM is scanned (kept afterwards). |
| Map, PROGRESS, STATS, boss bars, ending card, night card, signposts, towns, labyrinths | Work (same RAM, read through RetroArch). |
| Equip an item by tapping it | Works (`WRITE_CORE_MEMORY` to `$CA84`). |
| Playtest codes, room warp, 3D view, NO SLOWDOWN, ALL SPRITES, borders, touch pad | Dual app only (they live in the emulator). |
| Other GB cores | Gambatte and mGBA (0.7) work. Others (SameBoy, Gearboy, TGB Dual...) aren't tested: their memory maps may put WRAM banks or HRAM elsewhere. |
| WRAM banks 4-5, OAM past `$FE1F` | Out of reach in Gambatte's memory map (mGBA reaches banks 4-5); nothing in the page needs them. |
| Stats (play time, gems, deaths...) | Counted by the Link page as in Dual, but only while Shantae Link is running. |

## Build and test
```
bash tools/build_link_apk.sh                         # -> out/Shantae Link <VERSION>.apk (VERSION in linkapp MainActivity.java)
python3 tests/ratest.py DUMP                         # RetroArch.java on the desktop JVM against tests/mock_ra.py
python3 tests/linktest.py DUMP out --ra [--ra-state norom|badrom|noreply|nogame|wrong]   # the page in RetroArch mode
python3 tests/mock_ra.py DUMP_OR_DIR --port 55355    # a stand-in RetroArch for the app itself
python3 tests/playthrough.py OUTDIR                  # ~10 min: one game run, new game to THE END, with one page in RetroArch mode
python3 tests/caravantest.py [OUT]                   # ~4 min: the Zombie Caravan's night card and ways rows, both modes
```
The Nov 18 playthrough of 0.13 (findings and renders): `Renders\Link playthrough 0.13\findings.md` in the Shantae folder.
Against a real RetroArch (from WSL its address is the Windows side, `ip route` default, e.g. 172.21.144.1):
```
python3 tests/ra_state.py TEMPLATE.state DRIVER.st "/mnt/c/RetroArch-Win64/states/Gambatte/Shantae (USA).state9"
#   then LOAD_STATE_SLOT 9 (TEMPLATE: any state RetroArch's Gambatte saved; the stock core has 2 more state fields)
python3 tests/ra_snapshot.py live.json HOST                                   # every block ra.js reads, game paused
python3 tests/linktest.py DUMP out --ra --ra-blocks live.json --wait 6000     # the page on that live memory
RA_HOST=HOST java -cp out/ratest RaCheck 55355 c000:256,11000:256             # the Java transport, read only
```
To get a live game into play without save states (mGBA can't load the driver's): start RetroArch with
`--appendconfig` holding `network_remote_enable = "true"`, `network_remote_enable_user_p1 = "true"`,
`config_save_on_exit = "false"` (nothing is written to retroarch.cfg), then send the network RetroPad UDP 55400:
`struct.pack('<iiiiHxx', 0, 1, 0, button_id, 1 or 0)` (B 0, SELECT 2, START 3, UP 4, DOWN 5, LEFT 6, RIGHT 7, A 8), e.g.
the title's debug-game code as native/extract.c enters it.

`tests/mock_ra.py` (`--core gambatte|mgba`; `linktest.py --ra-core`, `ratest.py --core`) answers with that core's memory
map run through a port of RetroArch's descriptor code
(`mmap_preprocess_descriptors`, `command_memory_get_descriptor`), so the tests reach exactly what RetroArch reaches.
Keystore: `tools/shantaelink.keystore`, alias `shantaelink`, password in `tools/shantaelink.keystore.pass` (neither is in git; keep both: updates must use the same key).
