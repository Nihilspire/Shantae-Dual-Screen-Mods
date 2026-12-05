# Shantae Dual — notes for Claude Code

This file is the hand-off. It was written when the project moved from claude.ai to Claude Code at 0.26. Read it
first. Then read `CHANGELOG.md` for features and history (`README.md` is the public GitHub page), and `SHANTAE-RAM.md` for everything known about the game's RAM,
ROM, objects and script VM.

## What this is
One Android APK for a 3DS-style dual-screen handheld:
- **Top screen:** Shantae (USA, GBC, ROM CRC32 `E994B59B`) running on a patched libretro-gambatte.
- **Bottom screen:** the "Link" companion page. It's 4:3, with a 320x240 logical canvas at 2x.
  It reads the game's RAM live and shows the map, inventory, dances, progress and options.

The project was built from Metroid Dual 0.45 (NES). Its sibling projects are Xenogears Dual, Mario 2 Dual and SMA Dual.
The cross-project lessons are in `docs/porting-a-dual-app.md`. That file is a copy of the claude.ai project doc
"porting-a-dual-app.md"; keep both in step if you can.

**No game data ships in the APK.** The user picks the ROM on first launch. A one-time, headless "extraction" then plays
the game's title screen to record the title music into private
storage.

## Layout
```
app/
  src/com/jack/shantaedual/
    MainActivity.java   Frame loop, input, save slots, the two screens, and the WebView bridges.
                        LinkBridge holds the @JavascriptInterface methods the Link page calls as N.*
    Native.java         JNI declarations
    Gb.java, GameView.java, FrameQueue.java, PanelArrow.java, PanelGeom.java, TouchPadView.java, DualLayout.java, BezelTheme.java, RomGfx.java, AudioOut.java, VSync.java
  assets/link/          Link page (plain JS, canvas):
    link.js             Tabs, panels, ending card, FF button
    map.js              Map and map cards
    world.js            Place names and links
    monsters.js         Bestiary (0.30: pictures decoded from the ROM)
                        (link.js ICON_MAP: the inventory icons, built from the ROM since 0.31; FIG: Shantae on
                        the SHANTAE tab, from the ROM since 0.32)
    shantae.js, gbgfx.js
  assets/menu/          Launcher and pause menu
  assets/view3d/        Experimental 3D view
  res/                  Icons: the user's Pixel Icon Lab export (0.36) as ic_launcher*, adaptive + round + monochrome.
                        Shantae Link's are in linkapp/res, copied over these by its build.
                        tools/icon/adaptive.py made the old ones: running it would overwrite the new layers
  AndroidManifest.xml   versionCode and versionName
native/
  gbcore.c/.h           Frontend over gambatte: peek/poke, snapshots, states
  ra.c/.h, rajni.c      RetroAchievements (0.61): rc_client glue (memory map, request queue, events, state files) and its JNI
  rcheevos/             rcheevos 12.3.0, unmodified (MIT)
  gbjni.c               JNI
  extract.c             First-start extraction (the title music)
  wide.c                WIDE VIEW: the world around the real picture, ported from the recomp (license in app/assets/licenses), and the spawn window
  drive.c               Desktop test driver (out/host/drive)
  recomp/               gbcore.h on the Shantae recomp instead of gambatte: the "Shantae Dual Recomp" alpha. See its README.md
  gbglue.cpp, cxxrt.c, jni.map, Makefile
  gambatte-dual.patch   Applied to libretro-gambatte @ 77f2567
tools/
  setup_toolchain.sh, build_apk.sh, mkstubs.py, stubs/, include/   Build
  shantaedual.keystore  Signing key (not in git; password in shantaedual.keystore.pass). Keep both: updates need the same key
  icon/adaptive.py
  re/                   Reverse-engineering scripts (see tools/re/README.md); re/extra has two older helpers
  fixpaths.py           Rewrites the absolute paths in the scripts (see "Paths")
tests/
  linktest.py, menutest.py, preview.py, maptime.py, view3dtest.py, showreel.py, showreel_clips.py, standin.png
docs/porting-a-dual-app.md
out/                    Build output
  libcxx/include/       The two generated libc++ config headers; keep them
  android/libshantaedual.so
  Shantae Dual X.Y.apk
```

## Toolchain (Linux or WSL on Windows)
The build doesn't use the NDK or Gradle. It cross-compiles with clang against a stub bionic sysroot, then packages with
aapt v1, javac, dx, zipalign and apksigner.
```
sudo apt install clang lld llvm aapt zipalign apksigner dalvik-exchange openjdk-17-jdk-headless git python3-pil
pip install playwright && playwright install chromium     # for tests/*.py (headless Chromium)
# android.jar API 33: https://github.com/Sable/android-platforms (android-33/android.jar)
#   Put it at ~/src/platforms/android-33/android.jar, or set ANDROID_JAR
bash tools/setup_toolchain.sh   # clones bionic, compiler-rt, libc++ 18.1.8 headers and gambatte@77f2567 (+ patch) into ~/src
```
`setup_toolchain.sh` builds `out/sysroot` and `out/builtins`. The sysroot is not in the zip; regenerate it with the
script.

For the RE tools you also need mgbdis (https://github.com/mattcurrie/mgbdis), cloned into ~/src/mgbdis, for full-bank
disassembly. `tools/re/gbdis.py` is the small built-in disassembler.

## Build
```
bash tools/build_apk.sh        # -> out/Shantae Dual <VERSION>.apk  (rebuilds the .so if native/ changed)
make -C native TARGET=host GAMBATTE=$HOME/src/gambatte host     # -> out/host/drive (desktop driver)
```
**Bump the version on every build.** Change all three:
- `VERSION` in MainActivity.java
- `android:versionCode` in AndroidManifest.xml (build_apk.sh syncs versionName)
- the title line of CHANGELOG.md (README.md is the public GitHub page: it has no version)

Bump `ASSET_VERSION` in MainActivity.java only when the extraction output changes; that forces a re-extract on the
device.

Run build_apk.sh through `/home/claude/shantae-dual`, not the real path: its javac file list (line 18) isn't quoted,
so the folder's spaces (since the Nov 2026 move) would split it. The source zip (0.46, 0.47) holds the files of
`git ls-files -co --exclude-standard` without `native/ctr/ nds/ vcplugin/ tools/re/vc/ docs/vc-plugin* tests/ra/`,
under `shantae-dual/`. To check a shared-core change, build the last release's driver from its source zip against a
fresh clone of gambatte with that zip's patch, and compare `wav` and `dump` output byte for byte (done for 0.47).

## Paths
The tests and RE scripts were written with absolute paths:
- `/home/claude/shantae-dual`: this repo
- `/home/claude/work`: the work folder, holding `shantae.gbc` (the ROM, not in the repo) and `st/` (driver save states)

On a new machine, either create those paths (symlinks are fine), or run:
```
python3 tools/fixpaths.py <repo dir> <work dir>
```
The save states are in the separate zip "Shantae Dual test states.zip". Unzip it so the `.st` files land in
`<work dir>/st/`. Some scripts also read or write `/tmp/...` scratch files; that's harmless. The RE scripts read
`SHANTAE_ROM` where noted.

Useful states:
- `d4.st`: the debug game, used as the base for warps
- `after_end.st`: the credits
- `night_walk.st`
- `sw*.st`: room sweeps
- `lk*.st`: Link screen checks
- `door_*` and `ow_*`: door and overworld tests


**This machine (Windows + WSL Ubuntu, set up Nov 1 2026 for 0.26):**
- Repo: `%USERPROFILE%\Desktop\Claude\DUAL LINK Projects\GBC\Shantae\shantae-dual`, linked as `/home/claude/shantae-dual` (no fixpaths
  needed). Work folder `/home/claude/work` is a real WSL folder: `shantae.gbc`, `st/` (313 states), `lzss.py` (symlink to
  tools/re/lzss.py; the tests import it from there), `smoke/` (scratch dumps and renders).
- `out/` is marked case-sensitive (`fsutil file setCaseSensitiveInfo`), because the bionic kernel headers have names
  that differ only by case (xt_connmark.h / xt_CONNMARK.h). If `out/` is ever deleted, recreate it empty, set the flag,
  then run setup_toolchain.sh.
- `/tmp` in WSL is tmpfs and is wiped when WSL idles out between commands. Keep anything that must survive (extractions,
  dumps) under `/home/claude/work`, or do it all in one script run.
- Run scripts as `wsl.exe -d Ubuntu -e bash /mnt/c/.../script.sh` rather than inline `bash -c` (PowerShell quoting).
- Toolchain: system clang 21 (the .so it builds is about 4 KB smaller than 0.26's), android.jar at
  `~/src/platforms/android-33`, sources in `~/src` (bionic, llvm, libcxx, gambatte @ 77f2567 + patch). No ffmpeg on
  PATH (Playwright has one at `~/.cache/ms-playwright/ffmpeg-1013`) and no mgbdis yet.
- Recomp checkout: `/home/claude/work/recomp/shantaerecomp` (pin d870bd2, with generated/ and roms/). Build with `RECOMP=` that path. Its driver states are in `/home/claude/work/rc` (made by tests/recomptest.py).
- `linktest.py --standin` still draws the map from real level tiles with the ROM font: check before posting any render.

## Desktop driver (out/host/drive)
```
out/host/drive shantae.gbc script.txt      # or "-" to read the script from stdin
```
Commands:

| Command | What it does |
|---|---|
| `run N [keys]` | Run N frames with keys held. Keys: `U D L R A B`, `T` (Start), `E` (Select) |
| `tap K` | Press key K once |
| `shot f.ppm` | Screenshot |
| `dump f.bin` | Full RAM/VRAM dump, the format the Link tests read |
| `save f.st` / `load f.st` | Save state |
| `peek ADDR [n]` / `poke ADDR V` | Read or write memory. `w3:` style WRAM banks as in link.js |
| `warp code` | Dev-room warp, see SHANTAE-RAM.md "Dev room warp" |
| `trace lo hi max file` / `untrace` / `pctrace file max` | Write tracer and opcode tracer (host build only) |
| `extract dir` | The first-start extraction. Env `GBHW=GBA` or `GBHW=GBC` picks the hardware |
| `wav f.wav` | Audio capture |
| `sramsave` / `sramload` | Battery save |
| `oc 0\|1` | The overclock |
| `opt key value` | Core option |
| `view W` | WIDE VIEW's width (160 off); `shot` then saves the whole picture |
| `wideinfo` | Prints `wide width left top bgout`: the picture's width, where the real picture sits in it, BG object tiles off the real screen |
| `reset` | Reset |
| `drops` | Item drops |
| `echo` | Print text |

Gotchas:
- Dialogue advances with **B**, not A.
- Pressing Start after THE END starts a new game, which writes SRAM.

## Tests (headless Chromium via Playwright, fed from driver dumps)
- `tests/linktest.py dump.bin out.png --size 640x480 --tabs world`: renders the Link page with a mock `Native`.
  - `--standin`: placeholder art.
  - `--tap x,y`, `--drag x0,y0,x1,y1`, `--card ways|doors|items|rooms|night` (a map card), `--ls key=json`: interactions and settings.
  - `--time`: timings.
  - `--anim dir`: one shot per dump.
  - The mock must offer every `N.*` method the page calls. Add new bridge methods to the mock string, as `ff` was.
- `tests/recomptest.py [WORK]`: the recomp backend on out/recomp/host/drive: picture sizes, state repeats, warps, every warp id, reload, sound rate, extraction, menu rows. `DANCE_RECOMP='' tests/dancetest.py`: auto dance on it (`'opt recomp_easy_dance 0;...'` for its options).
- `tests/widetest.py [OUT]`: WIDE VIEW: what was beside the picture against the real screen after scrolling, the seam, a sprite at the join, BG-drawn objects, spawn window, on/off, cost.
- `tests/spawntest.py [VIEW]`: every warp place, WIDE VIEW off and on: no object placed by the level may be missing with it on (the spawn window cap).
- `tools/re/mapdump.py OUT`: every area's whole map as a PNG with its treasure (heart holders, fireflies, baby squids, talismans, numbered as the game's tables) and `treasure.txt`, from the warp places' dumps (each part of a map in the tiles of the place whose room holds it). Output in `Renders\Level maps` (game art).
- `tests/flashtest.py [DRIVE]`: area changes of every kind, one frame at a time: the picture's width (WIDE VIEW or the real 160) may change but never come back within 90 frames (a flash of the app's borders, 0.43-0.51), and levels end wide, one-screen rooms, menus and the title on the real picture.
- `tests/monstertest.py`: the bestiary: every picture decodes, the types exist, the new entries light from a live object, the order old saves rely on.
- `tests/paneltest.py [OUT]`: SINGLE SCREEN: panel sizes on a desktop JVM, the Link page at the panel's size (whole pixels, taps, a dance closes the panel), the menu row. The slide and the arrow are Android views, not covered.
- `tests/bosstest.py [OUT]`: the boss panel (Link 0.16, all bosses 0.17): driver dumps of every fight (Cackle Mound's from a copy of the ROM with one dispatcher entry patched, since it has no warp), low and dead HP, a boss in another slot, map id 0, the Tinkertank's counters, the small bar on the other tabs, four screen shapes and three LINK BUTTONS sizes; both modes. About 5 minutes. OUT has game art.
- `tests/openmaptest.py [OUT] [--old=APK_OR_DIR]`: the map in open areas (Link 0.18): the labyrinths (and Risky's Hideout when the driver gets there) at about 2.5 screens from a window of at most 7 x 7 screens, x2 and ALL; other places pixel for pixel as the 0.17 page (from its APK beside the repo). OUT has game art.
- `tests/rapagetest.py [OUT] [--old=APK_OR_DIR]`: Shantae Link's view after a change to the shared page meant for Dual only: the page in RetroArch mode against the newest Shantae Link APK's page (or `--old`), on a stepped clock. Every view at 640x480 from four dumps, OPTIONS at five shapes and sd.buttons 150 and 200, pixel for pixel and string for string; the RetroArch state-slot rows tapped in the same order in both (what goes to RetroArch, what they show). A change meant for Link fails it on purpose. About 5 minutes. OUT has game art.
- `tests/caravantest.py [OUT]`: the Zombie Caravan on the night and ways cards (Link 0.15): driver dumps of each caravan area with $CAB9 / $CA9D / $C3FD set, a walk that makes the game pick a new spot, and nightfall; both modes; the longest cards at four screen shapes and three LINK BUTTONS sizes. OUT has game art.
- `native/ctr/test/caravan3ds.py LINKHOST` and `native/ctr/test/boss3ds.py LINKHOST`: the 3DS Link screen's night and WAYS cards and its boss panel against the page tests' expected strings (linkhost `TEXT=1` prints each string drawn with its place, colour and size; `P:`, `W:` and `S:` steps poke memory, run the page's work and swap object nodes). caravan3ds.py needs caravantest.py's states; boss3ds.py makes its own.
- `native/ctr/test/states3ds.py LINKHOST`: the 3DS menu's SAVE STATES page (0.26) against 12-save-states.md's "Test it": empty slots' EMPTYs (0.27), every arming case and the 3 s, the D-pad, pictures pixel for pixel against the frame (WIDE VIEW's shape too), dates, places, 0.25's slots, fit, and L+X / L+Y leaving slots 1-4 alone. linkhost runs the menu over slots.c's files (`g:`, `m:`, `K:`, `b:`, `C:`, `q:` steps); `STANDIN=1` draws it with nothing from the ROM.
- `tests/buttonstest.py [OUT] [--old=ZIP]`: LINK BUTTONS: NORMAL against the 0.47 page pixel for pixel (from its source zip; on a stepped clock since 0.52, as it failed in different places when the PC was busy), then LARGE and LARGER at four screen shapes: taps on every tab cell, the gear, note and FF, dance rows (and the last one after a drag), STATS, a near miss of PAUSE GAME, the waiting screen's gear; the menu row. Reads the page's text through playthrough.py's hook. OUT: previews with nothing from the ROM (safe to share).
- `tests/framequeuetest.py`: FrameQueue on a desktop JVM: double steps and holds when the emulator and UI thread swap order.
- `tests/dancetest.py`: auto dance: taps each row of the DANCES pop-up, plays the page's N.input string on the driver.
- `tests/dancebeattest.py`: auto dance after the player's own Select (0.56): DanceBeat.java on a desktop JVM (tests/DanceBeatTest.java) with her cel bank read off the driver, its steps played on the driver after a Select, six dances at 15 waits, the old string beside it; she stays put during the beat; no change without a running beat or out of the dance pose; a dance after the Monkey's Select back, and after a Select of her own following it.
- `tests/icontest.py [--page DIR]`: the 22 icons the page builds from the ROM against the live inventory screen.
- `tests/menutest.py`: launcher and pause menu. `tests/preview.py`: the menus with a system font, safe to share.
- `tests/savestatetest.py [OUT]`: the pause menu's and launcher's SAVE STATES page (0.60) against the Dual Playbook's `12-save-states.md` "Test it", on a mock Host: fit at five screen shapes (4:3, 16:9, portrait, very wide, square) with every button reached by the d-pad, every arming case (SURE? and the line under the cards, another button, a tap on nothing, 3 s, BACK and B with a button armed), SAVED / SAVE FAILED / LOAD FAILED, the launcher (SAVE dim, LOAD starts the game), pictures (whole frame in its shape, EMPTY, the dimmed logo). Reads the page through `window._menuState()`. OUT: system-font screenshots.
- `tests/linkstatetest.py [OUT]`: the Link page's save cards in OPTIONS (0.60, Dual mode) at nine shapes, three of them in the Tinkertank fight (its boss strip under the pane; bosstest.py's dump): fit, every arming case with real taps (PAUSE GAME as the other button), a load closing SINGLE SCREEN's panel and the overlay, pictures (2:1 and 10:9 kept, the dimmed logo). `LINKPAGE=dir` tests a copy of the page. OUT has the ROM font and the dump's map: keep it out of chat.
- `tests/maptime.py`: map feed timing.
- `tests/view3dtest.py`: the 3D view. `tests/view3dsweep.py OUT [--ids 05,14] [--cams ...]`: every warp place in every camera beside
  the 2D game, contact sheets, codes and overlay per place. `tests/view3dsamples.py OUT`: full-size stills and walking clips.
- `tests/preview.py`: layouts with stand-in art.
- `tests/showreel.py OUTDIR [clip...]` and `tests/showreel_clips.py`: the 5-second feature clips and stills (ffmpeg).
- `tests/showreel_gifs.py OUTDIR [run town compare rocks layout dance]`: the 10-second GIFs of what's new since 0.34 (`Renders/Showreel 0.44`). layout and dance use real game and page frames, with the screen switch, slide and arrow drawn from the Android code's numbers.
- `tests/duo/`: the sizzle reel (Retroid Duo format, the playbook's `11-showcase-reel.md`; `Renders\Sizzle reel renders 2026-11-23`, whose README says how to make more): the core as a library (duo_core.c, build_core.sh), the filming rig, the clips and the encoder.
- `tests/showreel_buttons.py OUTDIR [sizes tabs dances]`: 5-second GIFs of LINK BUTTONS in SINGLE SCREEN on showreel_gifs.py's machinery (`Renders/Showreel 0.48`): the three sizes, LARGE tabs and gear, the LARGER dance list (note cell, drag, SPIDER danced). Every tap is checked against the page, and the spider's cel bank on the driver. Give OUTDIR through a script file: an inline `bash -c` from PowerShell drops the quotes, and the spaced path splits.

## Standing rules from the user
- Bump the version on every build.
- Deliver the APK and a source zip to `%USERPROFILE%\Desktop\Claude\DUAL LINK Projects\GBC\Shantae\`. Name them "Shantae Dual X.Y.apk" and
  "Shantae Dual X.Y source.zip"; the zip has the top folder `shantae-dual/` and includes out/libcxx and
  out/android/libshantaedual.so.
- Test every change on the desktop driver and in headless Chromium before delivering.
- Game art:
  - **Preview images posted in chat must not contain game art.** Crop to our own UI, or use stand-in graphics.
  - Images and renders that use in-game graphics go in the desktop folder; renders go in `...\Shantae\Renders`.
- Update `docs/porting-a-dual-app.md` (and the claude.ai project doc, when available) with lessons worth carrying to
  other Dual apps.
- The user tests on the device and reports back with photos. Changes still waiting for the device check are listed
  under "Open issues".

## Architecture notes worth knowing before editing
**Frame loop and fast-forward**
- The frame loop is in MainActivity (search for `boolean fast =`).
- Fast-forward runs 3x frames with sound off. It is on when the FAST key is held (`specialBits` bit 3) or when `ffOn`
  is set (the 0.26 FF button, `LinkBridge.ff(mode)`: -1 read, 0 off, 1 on, 2 toggle).

**Link page**
- The Link page polls `N.mem("w3:D000:7E,C3E9:2,...")` style specs; the result is hex.
- Redrawing goes through `draw()`, which uses panel/tab/tap helpers in link.js. `tap(x,y,w,h,fn,dragFn)` registers hit
  boxes each frame.
- The tab bar is `drawTabs()`. The FF button takes the right 28 px when `DUAL && N.ff`.

**Objects and the script VM**
- Object nodes live in WRAM bank 3 at `$D000 + i*$7E`.
- Fields: `+0` state, `+2..4` script PC, `+$34` x, `+$37` y.
- The type table is at `0A:4000`.
- Opcode handlers are at `$0600 + op`. See SHANTAE-RAM.md.

**Defeat and ending**
- No flag is saved for either.
- Enemy deaths go through the drop routine at `0E:50C5` (entries `50B3`, `50B9`, `50BF`).
- The credits are node 0/1 running bank `$1C` at a PC of `$7040` or higher. The ending card triggers off that.

**Map and day/night**
- Region `51:4F` holds three scenes: the lighthouse, Risky's ship and the credits. `world.js ALONE` keeps the map from
  joining them.
- Day/night is the timer at `$C3E9/$C3EA`.

**Bestiary (0.20-0.26 by screenshots, removed in 0.27, back in 0.30 from the ROM)**
- `assets/link/monsters.js`: LIST of 46 enemies `[types, name, where, cel]`, names checked by the user. An entry lights
  up when a node of that type is on screen (type = the 0A:4000 type whose script starts last at or before the node's
  PC); the page saves the 64-byte OBJ palette copy at `$C400` with it (localStorage `sd.mon2`). The picture is the cel
  decoded from the ROM through `N.rom` (format: SHANTAE-RAM.md "Sprite cels in the ROM"). No extraction involved.
- The list comes from `tools/re/beast_rom.py` (BEASTS, plus the review sheet with areas and day/night) and
  `tools/re/sprites.py` (cel decoder). Keep the two lists in step. The 0.24 capture (beasts.bin, extract.c) stays gone;
  the app still deletes an old beasts.bin and link.js an old `sd.mon1`.

## Game-styled menus (removed in 0.28)
0.2-0.27 cut menu art from the game's own screens on first start (title, file select, status bar, inventory and
Dance Menu snapshots; app/assets/*/gbkit.js) and drew the launcher, pause menu and Link page with it, plus Shantae in
her gear on the SHANTAE tab. The user asked for it to go: both apps now use the one plain look (night sky, the game's
font and text-box frames). The extraction only records the title theme (ASSET_VERSION 3). The code is in git at
`ea87695` (0.27) if it's ever wanted back.

## Shantae Link (RetroArch companion, linkapp/)
A second APK, "Shantae Link X.Y.apk" (package com.jack.shantaelink, own version in linkapp MainActivity `VERSION`):
the same Link page reading Shantae (USA) in RetroArch's Gambatte core over network commands. Details, setup and the
list of what doesn't work with RetroArch: `linkapp/README.md`. RAM facts: SHANTAE-RAM.md "RetroArch".
- Always 127.0.0.1:55355 (0.6 removed the address setting).
- `linkapp/src/.../RetroArch.java`: UDP transport (Xenogears Link style: all reads out, then replies; cached blocks).
- `linkapp/ra.js`: builds `window.Native` from `window.RA`; the build inserts it as the page's first script. Shared
  page code checks `RA = !!(N && N.ra)` (setup screen `raIdle()`, RetroArch state slots, menu, address, PICK ROM, FF).
- Build: `bash tools/build_link_apk.sh` (keystore tools/shantaelink.keystore + .pass, not in git). Bump its `VERSION`
  and `android:versionCode` in linkapp/AndroidManifest.xml on every build.
- Tests: `tests/ratest.py DUMP` (transport vs `tests/mock_ra.py`), `tests/linktest.py DUMP out --ra [--ra-state ...]`.
  When the shared page changes, run linktest in both modes. `tests/playthrough.py OUTDIR` (~10 min) plays one run from a
  new game to THE END in the driver with one RetroArch-mode page following it, and checks hints, bestiary and the ending
  card's signing by tapping what the page draws. Nov 18 findings: `Renders\Link playthrough 0.13\findings.md` (the Shantae
  folder). Link 0.14 fixed them in the shared page (Dual 0.47 gets them): the Risky's Hideout map error (`clampRoom()` now
  follows the camera when $CB43/$CB45 are off screen; `render()` never gets an empty rectangle), the title / file select
  waiting screen (not in play and max hearts 0), STATS > SIGNED RUNS (`sd.hall`), Tinkerbat counted only in GBA mode or
  once learned, talisman 2's hint, RISKY BOOTS = type 220 only. Second run: `Renders\Link playthrough 0.14\findings.md`.
- Link 0.15 (Nov 23, shared page, Dual's next build gets it): the Zombie Caravan. The night card says where its gates
  are tonight, or lists the spots it can move to while a move is due; the ways card's NIGHT rows and the gates' edges
  follow $CAB9 (world.js `CARAVAN`, `W.caravan(st.caravan)`; shantae.js reads $C3FD too). RAM: SHANTAE-RAM.md "Zombie
  Caravan". The night card's long rows are shorter on narrow cards (fewer than 26 characters a row). Test:
  `tests/caravantest.py [OUT]` (driver dumps of every case, both modes, four screen shapes, three button sizes).
- Link 0.16 (Nov 23, shared page, Dual's next build gets it): in a boss fight the MAP tab shows the boss's health instead
  of the map (link.js `BOSSES`, `readBoss`, `drawBossPanel`; the other tabs keep the small bar). Entries were Risky's ship
  fight and the Golem. Test: `tests/bosstest.py [OUT]`.
- Link 0.17 (Nov 23, shared page, Dual's next build gets it): the user said "Yes, all of them" to the other bosses' health. All
  seven fights found by forcing hits in the driver to the death (SHANTAE-RAM.md "Object nodes and bosses" has the addresses and the
  method): TINKER SHIP, GIANT EYE, GOLEM, HORNED KNIGHT (Cackle Mound), PILLAR MASK (Twinkle Palace), TINKERTANK (with COGS
  LEFT and LAMPS LEFT) and RISKY BOOTS (her hideout, the last boss). The eye's, knight's and mask's names are descriptions. A
  boss is found by the script it runs in any of the 32 object slots (`scanBosses`), never by map id: $CBFD only changes on
  warps and reloads, so 0.16's ship bar (map 3) never showed in a normal game. The ship's "Risky 64" was a fade value.
- Link 0.18 (Nov 26, shared page, Dual's next build gets it): the map in open areas (the labyrinths and Risky's Hideout, whole
  regions shown as a window around Shantae) at a readable size. The user saw the hideout's walls as a grey blur on Dual 0.53:
  x1 fitted the square 9 x 9 screen window to the pane's width (about 1/8 size) from a half-detail picture. map.js: the window
  is 7 x 7 screens (full detail under render()'s size limit), and viewport() shows about 2.5 screens at x1 (`open` areas only;
  other places are pixel-identical to 0.17). Test: `tests/openmaptest.py [OUT]`.
- Link 0.19 (Nov 26, shared page): the user's boss names, DRAGON RIDER (Twinkle Palace, was PILLAR MASK) and STONES LEFT
  (the Tinkertank's, was LAMPS LEFT), and one more point shown where the game counts a boss below zero (eye, Golem, knight,
  Dragon Rider, the tank's core): the last hit shows 1, as the user asked ("bosses take one more hit after health is at 0").
- Link 0.20 (Nov 30): Dual 0.59's page (the Nov 30 smoke test's fixes: boss bars in their own strip, cut-off text, door
  labels clear of the map's side buttons). openmaptest's reference page is now 0.17 with those fixes on top
  (`/home/claude/work/openmap_t/page017_059`, made by the smoke test's `fixes.py`), so it still isolates the open-area change.
- Dual 0.60's page (Nov 30): no Link build. Its save cards are Dual only (`DUAL && !RA`; ra.js has no `dual`, so DUAL is false), and
  in RetroArch mode it draws and acts as Link 0.20's page: `tests/rapagetest.py` (new, 230 checks), ratest, linktest --ra (the
  five setup states too). Link's RetroArch rows don't follow the Dual Playbook's Link-app rules yet (`12-save-states.md` "Link
  apps: text only": SAVE always asks, since the app can't see which of RetroArch's slots hold a state, while here a slot not
  saved from Link saves at once; SURE? clears after 3 s; SAVED TO SLOT n, LOADED SLOT n). The playbook leaves the Link apps out
  until the user finishes its decision 7. It also says `LOAD_STATE_SLOT` does nothing in RetroArch 1.22 (from MGS Link's notes),
  but Link's LOAD uses it, and the Nov 2025 Windows nightly loaded driver states with it (linkapp/README.md): check which build
  and core before changing LOAD.
- Live test: RetroArch 1.22.2 nightly at `C:\RetroArch-Win64` (network commands on, port 55355, now with the buildbot
  gambatte_libretro.dll). From WSL it answers on the Windows side's address (`ip route` default), not 127.0.0.1.
  Driver states load there after `tests/ra_state.py` (the stock core has 2 extra state fields). That build has no
  `SAVE_STATE_SLOT` and no `GET_CONFIG_PARAM state_slot`/`fast_forward`; hotkey commands give no reply and presses in
  one frame count once. Recipes in linkapp/README.md.

## Open issues / next steps
- **0.60 is on the Retroid Pocket Duo (Nov 30, over 0.59, saves kept), not checked there yet: save states to the Dual Playbook's standard** (`12-save-states.md`; asked by the "DUAL save state menu audit" session, Nov 30, for the user's "DO an audit of all DUAL, making sure the save state menu follows the DUAL playbook standard. If not, send a message to that project to implement it"; Shantae Link OK'd the page edit, and the 3DS's 0.26-alpha uses the same words).
  - Pause menu (menu.js): one SAVE STATES row instead of SAVE STATE and LOAD STATE, and the launcher's LOAD STATE opens the same page with SAVE dim (a load starts the game from that slot). Four cards in reading order (2 x 2; one row on a pane over 3:1, one column on a tall portrait one), each with the slot's picture (a dim EMPTY frame; the logo, dimmed, for a used slot with none), SLOT n, the date (`when()`: TODAY / YESTERDAY / NOV 3, then H:MM) or EMPTY, and SAVE and LOAD. SAVE on an empty slot saves at once; SAVE on a used one and LOAD arm (`arm`: the button red with SURE?, and the line under the cards says what a second tap does); another button acts as a first tap; a tap on nothing or 3 s disarm; BACK (B or the button) with a button armed only disarms, and the next leaves. SAVED TO SLOT n, SAVE FAILED and LOAD FAILED under the cards. The d-pad moves between the 8 buttons and BACK (`statesPad`); `window._menuState()` is the tests' hook. The Yes/No `ask()` stays for RESET, NEW GAME and RECORD.
  - Link page (link.js OPTIONS, Dual only: `DUAL && !RA`): the same cards and rules (`drawStates`, `stateCard`, `statePic`, `stateButton`), laid out with the picture beside the words, above them, or words only, whichever gives the bigger picture; where two lines of words don't fit (the Tinkertank's boss strip on a near-square screen) the version line goes. Any other button disarms (`b.slot` in pointerdown). A load closes SINGLE SCREEN's panel (`N.panel(false)`) or the overlay (`N.close()`). Touch only, as before. Shantae Link's RetroArch rows are unchanged.
  - Java (MainActivity): a slot's picture is the whole frame (`Emu.lastFrame()` no longer cuts out the middle 160 x 144, so WIDE VIEW saves are 16:9); a save that gets no picture deletes the old `slotN.png`; a load says LOADED SLOT n on the game screen (`showOsd`) from the menu, the launcher and the Link page, and the launcher's failed load LOAD FAILED. Same files: `slot1.st` to `slot4.st` and their `.png`, `quick.st` for the hotkeys, `auto.st` for CONTINUE. The .so is 0.59's byte for byte.
  - Checked: `tests/savestatetest.py` 85 checks and `tests/linkstatetest.py` 66, all pass. The smoke harness over the same 10,324 views as 0.59 finds nothing, and every view's text against 0.59's page changed only in OPTIONS (445 views) and the usual clock and map camera (188). buttonstest's NORMAL views against 0.59's page differ only in OPTIONS; against 0.47 they differ in 0.59's 13 views plus the 8 OPTIONS views, and LARGE and LARGER pass. bosstest, caravantest, openmaptest, paneltest, menutest, monstertest, dancetest and linktest in both modes pass. Both pages read the same files through the same Java (`Host.info` and `LinkBridge.slots`, one `saveSlot`), by reading the code.
  - To check on the device: SAVE STATES from the pause menu and the launcher, SURE? and its 3 s, B, a save's picture with WIDE VIEW on, LOADED SLOT n on the game screen, and the Link page's cards (a save there shows in the pause menu, and the other way).
- **0.59 was on the Retroid Pocket Duo (Nov 30, now 0.60, which carries it), not checked there yet: the Link screen's smoke test fixes** (the user, Nov 30: "Do a smoke test of LINK function and Rendering, checking for mistakes. Also examine the overall UI design and report of potential changes to match industry standards", then "Yes, fix them" to fixing the boss bar and the cut-off text; the report, results and harness are in `Renders\Link smoke test 2026-11-30` in the Shantae folder; Shantae Link and the 3DS session OK'd the page edit). link.js:
  - In a boss fight the small bars (every view but the MAP tab's boss panel) sit in a strip of their own at the bottom of the pane, a 12 px row each (`bossStrip()`, `drawBoss(p)`), and the view gets the box above it. They used to cover SIGNPOSTS' MAP button, STATS' RESET, and the hint and monster pages.
  - SIGNPOSTS' west and east names share the row by length.
  - The map title measures its room (from its start to the note, or to the frame's corner with LINK BUTTONS) and drops DUSK IN / DAWN IN before cutting the name.
  - A picked monster's place stops before the page button.
  - Landscape's narrow item columns frame each count.
  - `fit()` marks a cut with "."
  - A picked unmet monster's "?" is drawn in light grey.

  map.js: door, town-door and G / EXIT labels move right of the side buttons (`sideList`, `sideRect`). The Java and the .so are 0.58's (only VERSION changed). Checked:
  - The smoke harness on 0.59's page over 158 driver states x every view x 8 screen setups (10,324 views): no overlapping, hidden, cut or off-screen text.
  - Every view's text against 0.58's page: 3,337 views changed, and every changed string is one of these fixes (or the ending card's clock, or the map camera's drift).
  - 155 tap checks.
  - bosstest, paneltest, menutest, monstertest, dancetest, linktest and caravantest pass, and buttonstest's LARGE and LARGER parts pass.
  - Two pixel comparisons now differ by design. buttonstest's NORMAL-against-0.47 differs in 12 views (16:9's count frames, narrow screens' titles, the portrait gear lines' "."); each was checked against the 0.58 page, with no other change. openmaptest's normal places against 0.17 differ in 5 (two titles that now fit, a cave's door label). openmaptest passes in full against the 0.17 page with these fixes on top (`--old=/home/claude/work/openmap_t/page017_059`).

  To check on the device: a boss fight's strip on SHANTAE, SIGNPOSTS, PROGRESS and OPTIONS (MAP and RESET visible), SIGNPOSTS' names, and that the MAP tab's boss panel is unchanged.
- **0.58 not yet on the device: Shantae Link 0.19's boss panel names and counts, now in Dual** (the user, Nov 26, in the Shantae Link session: "The boss 'Pillar Mask' should be renamed Dragon Rider. Lamps in tinkerbot fight are actually stones so should say 'Stones Left'", then "Also bosses take one more hit after health is at 0 so maybe we can increase it by one so it matches"; see the Link 0.19 bullet in the Shantae Link section). Only link.js changed on the page since 0.57; the Java and the .so are 0.57's. Checked in Dual mode: bosstest all passed (both modes, with the new names and counts), buttonstest (NORMAL still pixel-identical to 0.47), paneltest, menutest, monstertest, dancetest, linktest and caravantest. To check on the device: the Dragon Rider's name and the Tinkertank's STONES LEFT, and a boss's count ending at 1 on its last hit.
- **0.57 not yet on the device: Shantae Link 0.18's open-area map, now in Dual** (the user, Nov 26, in the Shantae Link session: "Im currently in Risky's hideout and the map is messed up. Check the device on adb and see", then "Yes, fix it"; see the Link 0.18 bullet in the Shantae Link section). Only map.js changed on the page since 0.56; the Java and the .so are 0.56's. Checked in Dual mode: openmaptest all passed (the open areas' window at most 7 x 7 screens and about 2.5 screens at x1; the other places pixel-identical to the 0.17 page at x1 and x2), buttonstest (NORMAL still pixel-identical to 0.47), paneltest, menutest, monstertest, dancetest, linktest, bosstest and caravantest. To check on the device: the MAP tab in Risky's Hideout and a labyrinth (walls drawn, about 2.5 screens across at x1), and a normal area's map as before.
- **0.56 not yet on the device: auto dance after the player's own Select** (the user, Nov 26: "Auto dance timing is off on adnroid, but works fine on 3ds"). Select in play starts the beat (and MainActivity's frame loop pops the dance list up through `onSelect`); while it runs a second Select does nothing, and link.js `danceFor` starts with `4:2,0:18` (its own Select, then 18 frames), so after the player's Select every input missed. The 3DS has joined the running beat since 0.14-alpha (linkscr.c `danceFor`, `beat`). 0.54 does it in Java: `DanceBeat` (plain Java) starts on the frame of the player's own Select in play (`selPress`, not during Select+Start), ends on any other button (turbo too) or when map, x or y ($CBFD, $CB43, $CB45) change, checked every frame; `Emu.queueInput` now parses the page's string and queues it on the emulation thread (`call`), where `beat.join` turns a leading Select and wait into a wait for frame 20 + 64n after the player's press (6 frames or more ahead; the 3DS's formula), and drops a dance while one is still playing. It joins only while she's in her dance pose: node 0's cel bank (w3:D02E) 42 or 43, all the beat shows from the first frames after the press. A Select as an animal turns her back (cel 46 and 77, then 45) and starts no beat; 0.54 joined to it anyway, and the next dance missed (Elephant after the Monkey turned back, driver), so 0.54 was replaced by 0.55 the same day before reaching a device. And a Select starts a new beat unless she's already dancing (the game ignores that one): 0.55 kept the animal's Select as the start, so the beat of the next, real Select was timed from it, and 0.56 replaced it the same day. The 3DS's `beat` has neither check (linkscr.c: the first Select stays the start until she moves or another button goes in). link.js is unchanged. Driver (tests/dancebeattest.py, DanceBeat on a desktop JVM): after the player's 6-frame Select, Monkey, Elephant, Spider, Harpy, Healing (from 2 hearts) and Warp 1 at 15 waits from 8 to 600 frames: the old string missed all 90, the joined one landed all 90; she doesn't move during the beat; without the player's Select, after she moved, or out of her dance pose, the string is unchanged (dancetest.py still passes all 11); after the Monkey and her Select back, Elephant tapped 130, 200 and 300 frames later lands, with its own Select (12 to 110 frames later it's pressed during the change back and misses, as in 0.53); after the Monkey, her Select back and her own Select 150 frames later, Elephant tapped 8 to 250 frames after that lands, joined. Known, on the page: STATS counts the dance twice when it joins (`onSelect` and `danceFor` both count), and `autoDance.until` (the DANCING state) can end up to 49 frames before a joined dance does; a tap in that gap is dropped by the app. Only Java changed (MainActivity.java, new DanceBeat.java); the .so is 0.53's byte for byte. To check on the device: Select in play, then tap a dance in the list that pops up, at once and after a few seconds; and after an animal's Select back, a dance once she's herself.
- **0.53, checked on the Retroid Pocket Duo (Nov 24): Android's green focus frame round the game screen, switched off** (the user, Nov 24, on the Retroid Pocket Duo with 0.52: "There's a green outline aroudn teh whole game screen now", gone after restarting the app; asked what it looked like: "Thin, all four edges"). Theme.Black's `selectableItemBackground` is item_background, whose focused state is list_selector_background_focused: a thin #99CC00 line, clear inside. Android 8+ draws it as the default focus highlight round a view that gets key focus while its window isn't in touch mode (`View.onFocusChanged` -> `switchDefaultFocusHighlight`, its only caller in the Duo's own framework.jar), and it stays when touch mode comes back. GameView gets the focus once and keeps it, so the line stayed until a restart. Fix: `MainActivity.noFocusFrame()` (`setDefaultFocusHighlightEnabled(false)`, API 26+) on GameView, the WebViews and PanelArrow. What brings it on: the top screen leaving touch mode while the app's own menu is up and nothing has the focus (`leaveTouchMode` then gives GameView the default focus, frame on). On the Duo, with the line showing on 0.52 when the check began: 0.52 started in touch mode, no line; 0.52 with an unused navigation key on its menu (`adb shell input keyevent 122`) and then CONTINUE, the line, which a tap doesn't remove; 0.53 with the same steps, twice, GameView focused with touch mode off and no line; none after sleep and wake. With the game running, leaving touch mode drew nothing. A button the app doesn't bind (L3, R3) comes back as DPAD_CENTER, which leaves touch mode too; the D-pad and sticks arrive as joystick motion, which the app consumes. Touch mode is per display there: touching the Link screen doesn't bring the top screen's back. Only MainActivity.java changed: the .so is 0.52's byte for byte, the page too.
- **0.52 is on the Retroid Pocket Duo (Nov 24), not confirmed there: the WIDE VIEW border flash at area changes, fixed** (found while filming the sizzle reel; the user, Nov 24, in the Shantae Link session: "Work on fixing the flash"). Cause: in the black between two areas `gb_wide_frame` returned 0 for 2-7 frames (`map_agrees()` fails while the new tile map loads, or `world_tile()` has no map pointers yet), so GameView put its borders beside the real picture for a tenth of a second. Fix: `cannot_be_wide()` in native/wide.c: while the core's picture is one colour and the last picture was wide, it stays wide in that colour; `last_wide` clears on a state load, a reset and with WIDE VIEW off. Measured, 0.51's core against the new one on every frame of 540 plays (310,950 frames): 238 flashes, all in pure black, to 0, and none the other way (a wide blip between borders, none before either); 204,423 wide frames byte-identical; RAM, VRAM, the save and the sound identical; 2,947 frames held, all black. The 93 changes to a room of one screen, a menu or a talk still go to the real picture and the borders, on the first frame that isn't one colour (6 to 63 frames later than before, all black). 0.51's wide.c rebuilds to 0.51's .so byte for byte, so wide.c is the only native difference; the page is 0.51's. tests/flashtest.py (24 flashes on 0.51's driver), widetest, spawntest and the page suites pass. The 3DS has it since 0.24-alpha (its bullet below). To check on the device: no flash at area changes and doors; borders still there at town gates, menus, the title and the credits.
- **0.51 not yet on the device: Shantae Link 0.17's boss health for every boss, now in Dual** (the user, Nov 23, in the Shantae Link session: "The boss health bars don't see to display. For boss rooms, let's remove the map and have it display the boss health instead.", then "Yes, all of them"; see the Shantae Link section and SHANTAE-RAM.md "Object nodes and bosses"). Only link.js changed on the page since 0.50; native identical. Checked: tests/bosstest.py and caravantest all passed (both modes, four screen shapes, three LINK BUTTONS sizes), buttonstest (NORMAL still pixel-identical to 0.47), paneltest, menutest, monstertest, dancetest, linktest both modes. Beyond those: Dual's `mem` takes the page's 32-range request (gbjni.c: no limit on the request, 32 KB for the answer); no boss detected outside its own arena over 3,112 dumps (68 warp arrivals, the 2,730 of the playthrough, 314 driver states; 1,805 in play); the ship dump at map id 3 and at 00, the value a normal game leaves there: 0.50's page shows no boss at 00, 0.51's does. To check on the device: each boss fight on the MAP tab and the map back after it, the opening's ship fight in a normal game most of all.
- **0.50 was replaced by 0.51 the same day**: its ship panel needed map id 3, which only warps and save reloads write, so in a normal game it could not show (the Golem's did), and its Golem took the first health it saw as the maximum.
- **0.49 not yet on the device: Shantae Link 0.15's Zombie Caravan, now in Dual** (the user approved it for Dual, Nov 23; see the Shantae Link section and SHANTAE-RAM.md "Zombie Caravan"). Only the page changed (link.js one line in tick(), map.js, world.js, shantae.js); native identical to 0.48. Checked: tests/caravantest.py all passed (both modes, four screen shapes, three LINK BUTTONS sizes), buttonstest (NORMAL still pixel-identical to 0.47), paneltest, menutest, monstertest, dancetest, linktest both modes. To check on the device: the night card's caravan line against where the caravan really is, after a move in a game past Rottytops' step 6.
- **0.48 LINK BUTTONS not yet on the device** (the user, Nov 19: "on smaller handhelds its hard to touch the options to switch between shantae and map tab, and select the dance"; SETTINGS > SCREENS, pref `linkButtons` 100/150/200, LinkBridge `buttons()`; link.js `BIG`). LARGE/LARGER: tab bar 16*BIG tall with the note, gear and FF as 28*BIG cells (the corner gear and note go), the dance list over the whole page with 11*BIG rows and drag scrolling (`danceScroll`, MORE BELOW), PROGRESS's views 12*BIG, and `nearSmall()`: a tap within 4*BIG px of a button under 20 px goes to it when it hit no small button (only buttons drawn over what it hit, so a pop-up keeps the page under it out of reach). NORMAL is pixel-identical to 0.47 (tests/buttonstest.py, every tab, the pop-up, four screen shapes). Shantae Link reads `sd.buttons` (no control yet: its call). To check on the device: the bar's cells, the dance list (a drag on a short screen), that NORMAL is unchanged.
- **0.47 not yet on the device: Shantae Link 0.14's page fixes, now in Dual** (Risky's Hideout map: clampRoom follows the camera when Shantae's saved position is more than a screen away; the waiting screen at the title and file select; Tinkerbat counted only in GBA mode or once learned; SIGNED RUNS; talisman 2's hint; RISKY BOOTS is type 220 only) and the 3DS port's blipper speed-ups. Checked in Dual mode in headless Chromium: the waiting screen's text and OPTIONS from its gear (playthrough.py's text hook in a copy of linktest.py), no page errors over the playthrough's 56 Risky's Hideout dumps (the 0.46 page threw 38), monstertest, paneltest, menutest, dancetest, widetest. Sound and RAM: 18 recordings and their dumps byte-identical to a 0.46 driver built from its source zip (title, credits, night walk, d4, warps 05 12 21 2C 3E; NO SLOWDOWN on and off). To check on the device: the waiting screen, SIGNED RUNS after an ending, the MAP tab in Risky's Hideout, sound.
- **0.46 bestiary: Dribble Fountain's four enemies to check on the device** (names confirmed by the user, Nov 9) (EYE BUBBLE 26, MERMAN 27, WATER SPIRIT 28, SEA URCHIN 29; monsters.js, linkscr.c MON, beast_rom.py). Found from the object lists of map 50:4A, not seen live: the driver can't easily get there (the warp is the opening talk, and moving Shantae across rooms leaves the camera behind). Type 28 is placed once (screen 8,8). Types 20 and 25 there have no drop call; if the user says they're enemies, add them too. The 3DS reads a 46-entry save (SDM1) into the longer list.
- **0.45 to check on the device: Water Town Gates' exits and town door with WIDE VIEW on** (the user's report, Nov 8). Cause: the scanner 00:0FA9 is only run for the screen columns (256 px) the spawn window's edges are in; the 0.37-0.44 window (side + 8 each way, 290 wide on 16:9) could lie across three columns and skip the middle one, so one-screen rooms lost their placed objects. wide.c caps the margin at 48 (SPAWN_MAX, window 256). spawntest.py: 11 places lost objects before, none after. Trade-off: objects wake 40 px past the real screen, not at a 57 px strip's edge.
- **0.43 WIDE VIEW's new renderer: the user reports "Looks right" on the device (Nov 6).** That was the overall verdict, not an item-by-item check of rocks and blocks, towns, a boss arena locking or dialogue. The user's choice was the recomp's wide rendering only, on gambatte (no translated code ships, so "nothing from the game ships" holds). It replaces the strips of 0.37-0.42. Not ported: the recomp's taller views, room zoom, 157 object slots and object activation; a crowded room can still run out of the game's 32 slots. Width limit 288 (GB_WIDE_MAX).
- **0.42 SINGLE SCREEN not yet on the device** (MainActivity setPanel/syncPanel, DualLayout's first branch, PanelArrow, PanelGeom; after Xenogears Dual 0.24-0.25's panel, without its 16:9 bars as WIDE VIEW fills the sides). To check: the slide and arrow, the page's whole-pixel size, touches beside the panel reaching the game and touch pad, a controller staying on the game while the panel is touched, the second screen when the layout changes while the game runs. Choices made: the game keeps running under the panel; Select doesn't open it (a dance list is waiting when it's opened by hand); tapping a dance closes it; a spanned Duo is treated as one screen.
- **Recomp alpha 0.1 (Shantae Dual Recomp, native/recomp) has never run on Android.** Tested on the desktop driver only (tests/recomptest.py, dancetest with DANCE_RECOMP): the library's symbols were checked against the stubs, but the first device run is the real test of loading, speed, GameView's changing picture size. Known limits: the Link map's camera box is still 160 wide; Link only reads the first 32 of the 157 object slots; colours are the recomp's, without the COLORS setting; picture size changes when a dialogue opens (upstream's ui_fit). Not for public release: noncommercial license, and the library is the game's code translated by machine.
- **The "tear" is fixed: confirmed on the user's device on 0.41 (Nov 6).** It was a vertical line through the barrel while scrolling, at the join: sprites in the strips ran 2 frames ahead of the middle (wide.c gb_wide_track; widetest 1b2, a statue in room 41). The barrel's room wasn't among the warp rooms' arrival stills, so the driver test uses the statue. 0.38 (hand-off through the UI thread), 0.39 (strips follow FRAME BLEND) and 0.40 (FrameQueue) stay in but didn't address this report. On 0.43's new renderer the user saw the line again only with FRAME BLEND on, so 0.44 removed FRAME BLEND (the cause wasn't looked into). The barrel is in the opening stage, map 4B:72 (warp 05), around world x 3300-3640, found on the level data only; poking CB43-46 doesn't move Shantae. **WIDE VIEW** otherwise to check: lining up with
  the real picture, bosses and ambushes with the wider spawn window. Known limits: rocks and blocks drawn as BG are missing from the
  strips until on screen; in the 3DS app since 0.15-alpha; not in Shantae Link (can't change RetroArch's picture).
- **0.36 / Shantae Link 0.12 icons not yet on the device.** native/ctr/Makefile takes the 3DS icon from app/res/mipmap-xhdpi/ic_launcher.png,
  so the next 3DS build picks up the new Dual icon too.
- **0.35 3D view rework not yet on the device** (repaint cost especially: about 3 ms on desktop in rooms with animated colours, repainted
  often). Known leftovers: a top row of 2E over a climbable recess is scenery, so a notch shows in the ledge above (room 09); room 3E's
  dotted fill makes big grey walls.
- **0.33 auto dance not yet on the device** (Dual only): tap a dance in the DANCES pop-up. All 11 pass on the driver
  (tests/dancetest.py); not checked with a player holding buttons at the same time.
- **0.32 / Shantae Link 0.6 not yet on the device**: Shantae back on the SHANTAE tab (from the ROM); Link 0.6 has no
  address setting (always 127.0.0.1:55355).
- **3DS 0.27-alpha (0.26's save state menu, with EMPTY on an empty slot's date line too) not yet on the device** (Nov 30; the user: "Yes, build 0.27"). 0.26 had EMPTY in the dim frame only; the guide's card and Android's Dual 0.60 show it on the date line as well, and now the 3DS does (linkscr.c `slotCard`; only linkscr.o differs from 0.26's objects). states3ds.py 39 of 39 (a new check for it); boss3ds.py and caravan3ds.py pass; Azahar: a scripted test build shows the empty slot's two EMPTYs and saves slot 4 by D-pad + A; the release boots. Not on the SD card. Android 0.60 still differs in five small choices (no place line, no year for another year's date, silent quick keys, the word Shantae for a missing picture, LOADED SLOT n on the game screen): native/ctr/README.md 0.26.
- **3DS 0.26-alpha (the Dual Playbook's save state menu, `DUAL PLAYBOOK\12-save-states.md`) not yet on the device** (Nov 30, asked by the "DUAL save state menu audit" session; the user had told it "DO an audit of all DUAL, making sure the save state menu follows the DUAL playbook standard. If not, send a message to that project to implement it"). The gear opens PAUSED (RESUME, SAVE STATES, SETTINGS, QUIT); SAVE STATES is four cards, 2 x 2, each with the game's picture when it was saved (or a dim EMPTY frame), SLOT n, when (TODAY 14:05, YESTERDAY 9:12, NOV 3 14:05, on the console's clock), the place (18 characters), SAVE and LOAD. SAVE on an empty slot saves at once; SAVE on a used one and LOAD arm (red, SURE?), and the line under the cards says what a second press does; LOAD on an empty slot is dim; one armed at a time, and another button, BACK, B or 3 s disarm. SAVED TO SLOT n on the page, LOADED SLOT n on the Link screen's title bar as the game resumes. The D-pad, A and B work it; buttons held as the menu closes don't reach the game. Pictures (new `native/ctr/slots.c`): the game's whole frame as the menu opened, in its shape, at a third (53 x 48, 89 x 48 with WIDE VIEW); `.thN` is now "SDT2" with the time, 0.25's "SDT1" still shows (dated by the state file's time on the SD card; Azahar has none); a state without a picture shows Shantae, dimmed. L+X / L+Y: a hidden `shantae.stq`, never a slot (0.25 wrote slot 1, which keeps that save). Test builds take 3DS buttons as a TEST_SCRIPT entry's ninth field. Tested: `native/ctr/test/states3ds.py` 38 of 38 (every arming case, the 3 s, the D-pad, pictures pixel for pixel against the frame, dates, 0.25's slots, fit, the quick state leaving slots 1-4 byte-identical); boss3ds.py and caravan3ds.py pass; the Link screen's pages 205 of 205 byte-identical to 0.25's; Azahar: a scripted test build saves by tap and by D-pad + A, loads 0.25's slot 3, writes shantae.stq; the release boots. Only main.o and linkscr.o differ from 0.25's object files, slots.o is new. Not on the SD card. To check on the device: SAVE and LOAD with SURE?, the pictures and dates, L+X / L+Y leaving the slots alone, the Circle Pad on the menu, 0.25's slots' dates.
- **3DS 0.25-alpha (Shantae Link 0.18 and 0.19's page changes in linkmap.c and linkscr.c) not yet on the device** (the user, Nov 26, in the Shantae Link session: "Forget VC link completely. Add to 3ds"). The MAP page in open areas (camera range a whole region: the labyrinths and Risky's Hideout) had the page's grey checkered blur too (read-only check first). There `clampRoom` now windows 7 x 7 screens (plus or minus 3, the fallback + 6), which startPic draws at full detail (1792 x 1792, under its 4M-pixel limit); x1 is `min(w/400, h/288)` (0.67 in the hideout, was 0.14), x2 twice that, ALL x1's scale, as map.js; other rooms draw as before (`Pic.open`). Boss panel: DRAGON RIDER (was PILLAR MASK), STONES LEFT (was LAMPS LEFT), and where the game counts a boss below zero (eye, Golem, Horned Knight, Dragon Rider, the tank's core) its health and full shown one more, so the last hit shows 1 (`readBoss`, `readTank`). Tested: boss3ds.py with bosstest.py's new strings, 37 of 37 checks; caravan3ds.py; linkhost's MAP tab at x1, x2 and ALL from 59 driver states byte-identical to 0.24's map code, only the four open-area states' views differ; before and after renders of the user's hideout state and the three labyrinths (`/home/claude/work/ctr/mapcheck`, game art). Azahar (New 3DS mode): the release boots (settings file written); a test build on the hideout state draws its bricks at x1. Only linkscr.o and linkmap.o differ from 0.24's object files. **VC Link is dropped** (the user, Nov 26): no more plugin builds, comparisons or device checks; 0.10 is the last (vcplugin/README.md). Not on the SD card (it has 0.21 and VC 0.7). To check on the device: the MAP page in Risky's Hideout and a labyrinth (walls drawn, about 2 screens across at x1), a normal room's map as before, the Dragon Rider's name, STONES LEFT, and a boss's count ending at 1 on its last hit.
- **3DS 0.24-alpha (Dual 0.52's wide.c, and the border picture kept ready) not yet on the device** (the user, Nov 24, in the Shantae Link session: "Yes, build it"). The 3DS had Android's flash, with BORDERS on (the default): in Azahar (New 3DS mode), test builds with 0.51's wide.c (what 0.23 shipped) give 4 one-colour frames at 160 wide with the borders drawn, walking from Spiderwood Forest to Scarecrow Field; with 0.52's the picture stays wide. With 0.52's wide.c alone, the first visible frame of a one-screen room or the inventory cost 3.6 to 3.9 ms of top-screen time (0.5 before) and missed extra refreshes in Azahar (2 at a lake gate, 1 in the inventory). main.c now keeps the border picture in the top screen's rotated layout (`borderFb`, `rotateBorder()`, a memcpy per buffer), remakes it in the one-colour frames between areas (the first, then every 10th; `oneColour()` samples the picture) and, while it shows, on a frame with time left (at most 30 frames late): 1.1 ms, the extra misses gone. Object files against 0.23's: only main.o and wide.o differ. Checked in Azahar: the release boots (settings file written) and with borders off; a gate room's borders and Scarecrow Field's with WIDE VIEW off draw the right way round. Azahar counts instructions, not memory time, so the first visible frame could still differ on the device. To check on the device: no side-border flash at area changes and doors, no stutter entering a one-screen room or the menu, borders there in gates and menus. Not reached by any driver play: labyrinth doors walked into, cave ladders.
- **3DS 0.23-alpha and VC Link test 0.10 (Shantae Link 0.17's boss panel in linkscr.c) not yet on the device** (the user, Nov 23: "Yes, 3DS too"). In a boss fight the MAP page shows the boss's health instead of the map and its cards; the other pages keep the small bar. `readBoss()` and `drawBossPanel()` follow link.js: a boss is the object node (any of the 32 slots) whose script bank and PC lie in its window (`BOSS[]`; SHANTAE-RAM.md "Object nodes and bosses"), not a slot number or the map id. The old 0.10 bars needed map id 3, which only warps and reloads write, so the ship's bar never showed in a normal game, and its "RISKY BOOTS" ($D15F = 64) was a screen fade. Tested: `native/ctr/test/boss3ds.py` (linkhost `TEXT=1` on states made as bosstest.py's dumps are; its `P:` pokes and new `S:` node swaps): 37 of 37 checks against that test's expected strings (map id 0, another slot, low, one hit left, beaten, the Tinkertank's parts, red at low health, the small bars, every string on the screen); no boss in any of 340 driver states except the Tinkertank's own arena; Azahar test builds show the Golem's and the ship's panels. vcmaphost: VC 0.10 matches the app in 118 of 122 views, every boss view among them; the plugin reads all 32 nodes (the VC's whole 32 KB WRAM block). Not on the SD card (it has 0.21 and VC 0.7). To check on the device: each boss fight on the MAP tab and the map back after it (the opening's ship fight in a normal game most of all), in the app.
- **3DS 0.22-alpha and VC Link test 0.9 (Shantae Link 0.15's Zombie Caravan in linkscr.c) not yet on the device** (the user, Nov 23: "Yes, 3DS too"). The MAP tab's night card says where the caravan's gates are tonight, or lists the spots it can move to while that isn't known; the WAYS card's NIGHT rows and the gates room's two edges follow $CAB9 (`caravanOf()`, `CARAVAN`, as world.js `W.caravan`). Tested: `native/ctr/test/caravan3ds.py` reads the cards' text through linkhost `TEXT=1` (new `link_text_hook`) on tests/caravantest.py's states and checks it against that test's expected rows: 18 of 18 cases. An Azahar test build from Rain Storm River shows the night card's caravan rows; the release boots there. vcmaphost: VC 0.9 matches the app in 86 of 90 views, every caravan view among them (the other 4: the known one-step palette lag in the map around the card). Neither is on the SD card yet (it has 0.21 and VC 0.7). To check on the device: the night card's caravan line against where the caravan really is, after a move in a game past Rottytops' step 6.
- **3DS 0.21-alpha (PLAY TIME fix) not yet on the device.** The user saw PLAY TIME negative and counting down: linkscr.c `hms()` did `frames * 10000` in a 32-bit `long` (3DS), which overflowed past 214,748 frames (about an hour). Now in 64 bits; the count was always right. Azahar with a 3-hour settings file: 0.20 `0:-59:-20`, 0.21 `3:00:21`. Android and Shantae Link don't have it (link.js divides in JS numbers). The VC plugin compiles linkscr.c: VC Link test 0.8 (Nov 19) has this fix and 0.20's two, not yet on the device (vcplugin/README.md). 0.21 isn't in `E:\3ds ports` yet (the drive was unplugged); its how-to note is in the Shantae folder.
- **3DS 0.20-alpha (two of Link 0.14's page fixes in linkscr.c/linkmap.c) not yet on the device.** Risky's Hideout map: `clampRoom` goes around the camera when Shantae's saved position is more than a screen from it (the 3DS drew the region's corner there, no crash). RISKY BOOTS is type 220 only. Not needed on the 3DS: talisman 2's hint (it has only the STORY hint) and GBC 100% (it always runs in GBA mode). linkhost against 0.19: the MAP tab byte-identical from 20 states, only the 4 hideout states change; a made-up type 220 lights her, type 31 doesn't (linkhost's new `P:` poke and `W:` steps). Also in `E:\3ds ports` (SD-card layout, with a how-to note).
- **3DS 0.19-alpha (smoother: the 10-second saves on a worker thread, the Link redraw waits for a light frame, no border work under WIDE VIEW, the 32-tap blipper; SETTINGS > CIRCLE PAD) not yet on the device.** Azahar from 5 busy places (native/ctr/README.md): slowest loop 75-192 -> 24-31 ms (the saves held the game 4-10 frames every 10 s), GB frame about 1.1 ms less. Sound byte-identical (the 3DS's own output in Azahar, 24 driver clips). gambatte-dual.patch's blipper.c change reaches Android at its next build, same output. The Circle Pad itself is untested (Azahar's input can't be driven headless). Test builds log each frame (`TEST_LOG_N`: timing.csv, audio.raw) from a state (`TEST_STATE`).
- **3DS 0.18-alpha (speed: one-pass stereo blipper, drawTop without a row table, top-only flush) not yet on the device.** Azahar 18.0 -> 15.6 ms with WIDE VIEW on; sound byte-identical on the driver. gambatte-dual.patch's blipper change reaches Android at its next build.
- **3DS 0.16-alpha (0.45's spawn window cap) not yet on the device.** Check Water Town Gates' exits and door with WIDE VIEW on.
- **3DS 0.15-alpha WIDE VIEW runs on the user's New 3DS** (native/ctr/README.md): first reading 60 FPS, GB 8.6 TOP 1.6 LINK 0.8 MAX 17.8 ms, 11.0 of 16.7 ms, room not recorded. Still unlooked-at on the 3DS build: the busiest rooms' timing, towns, boss arenas, dialogue. wide.c's speed work reaches Android at its next build (byte-identical shots on the driver).
- **3DS 0.14-alpha not yet on the device** (native/ctr): ROM icons, Shantae, auto dance, MONSTERS. Its auto dance joins a
  running beat after the player's own Select (native/ctr/README.md); Android does the same since 0.56 (DanceBeat.java).
- **0.31 / Shantae Link 0.5 not yet on the device**: icons built from the ROM (no menu visit needed, unowned ones faded).
- **0.30 bestiary not yet on the device**: tested on recorded driver dumps (Spider, Kappa, Ghost lit up), all 46
  pictures decoded on the page, both Dual and RetroArch modes. Shantae Link 0.4 carries it; neither checked on the
  device or on a live RetroArch yet.
- **Not yet confirmed on the device:** the 0.25 adaptive icon, firefly night-only note and signpost drag scrolling, the
  0.26 FF button, and 0.27 (bestiary gone; first build from this machine, clang 21 .so).
- **Shantae Link 0.3 not yet on the device**: tested against the mock, a live RetroArch 1.22.2 on Windows (reads,
  transport, page on live memory, FF, slot stepping) and in headless Chromium.

## Version history
Per-version notes are in CHANGELOG.md (feature bullets) and docs/porting-a-dual-app.md (lessons). Latest:
- 0.60: save states to the Dual Playbook's standard (`12-save-states.md`): one SAVE STATES page in the pause menu and the launcher and the same cards on the Link page's OPTIONS, SAVE and LOAD on each of four cards, tap again (SURE?, 3 s) instead of a Yes/No box, dates and EMPTY, whole-frame pictures, LOADED SLOT n on the game screen.
- 0.59: the Link screen's smoke test fixes: the small boss bars in a strip of their own, signpost names by length, narrow screens' map title shortens the timer before the place name, cuts marked with ".", map labels out from under the side buttons.
- 0.58: boss panel: DRAGON RIDER, STONES LEFT, and counts beaten below zero shown one more (Shantae Link 0.19's page).
- 0.57: the MAP tab in open areas at a readable size (Shantae Link 0.18's page: a 7 x 7 screen window at full detail, about 2.5 screens at x1).
- 0.56: auto dance after the player's own Select joins the running beat while she dances (DanceBeat.java, as the 3DS since 0.14-alpha).
- 0.55: replaced by 0.56 the same day (an animal's Select back stayed the beat's start).
- 0.54: replaced by 0.55 the same day (it also joined to an animal's Select back).
- 0.53: Android's green focus frame (Theme.Black's default focus highlight) off on the app's views (`noFocusFrame`).
- 0.52: no border flash at area changes with WIDE VIEW on (wide.c `cannot_be_wide`).
- 0.51: every boss's health on the MAP tab (Shantae Link 0.17's page), found by script in any slot and not by map id.
- 0.50: in a boss fight the MAP tab shows the boss's health instead of the map (Shantae Link 0.16's page: the Golem; the ship's only after a warp or reload, fixed in 0.51).
- 0.49: the Zombie Caravan on the MAP tab's night and ways cards (Shantae Link 0.15's page).
- 0.48: LINK BUTTONS (SCREENS: NORMAL / LARGE / LARGER): bigger tab bar with the note, gear and FF in it, taller dance rows over the whole page (drag to scroll), taller PROGRESS views, near misses reach small buttons.
- 0.47: Shantae Link 0.14's page fixes (Risky's Hideout map, waiting screen at the title and file select, 100% on a GBC, SIGNED RUNS, talisman 2's hint, Risky Boots met at her fight) and the 3DS port's faster resampler (byte-identical sound).
- 0.46: Dribble Fountain's enemies in the bestiary (50 entries).
- 0.45: spawn window capped at 256 wide (Water Town Gates' exits and door, and 10 more places).
- 0.44: FRAME BLEND removed (setting, wide.c's blending and its test). A saved `blend` pref is ignored; the core's option stays `disabled`.
- 0.43: WIDE VIEW redrawn with the recomp's wide rendering: the app gets one picture instead of a picture and strips (native/wide.c, cpu.cpp's gbx_hook).
- Shantae Dual Recomp 0.1-alpha: the app on the static recompilation (native/recomp), a separate install. Same Java as Dual: Dual's next build carries Native.view, the larger picture buffers and the app's version() too, and needs its usual bump.
- 0.42: SINGLE SCREEN layout, an arrow slides Link in over the game.
- 0.41: WIDE VIEW's strip sprites on the same frame as the middle (the user's vertical line through the barrel).
- 0.40: FrameQueue: one picture per refresh, oldest first (double step then hold while scrolling).
- 0.39: WIDE VIEW's strips follow FRAME BLEND (the join broke while scrolling with it on).
- 0.38: frames reach the screen through the UI thread (tearing with WIDE VIEW).
- 0.37: WIDE VIEW, the level continues beside the picture on wide screens (native/wide.c, spawn window patched in memory).
- 0.36 / Shantae Link 0.12: new launcher icons for both apps.
- 0.35: 3D view engine rework (ramps, cards, one-colour tops and sides, no invisible-wall slabs, town floor, BG overlay).
- 0.34: dance pop-up header reads TAP TO AUTOMATICALLY PERFORM.
- 0.33: auto dance (tap a dance in the pop-up; Shantae Dual only).
- Shantae Link 0.11: the freeze card also shows Android's ANR reason (Close on the dialog, Android 11+). Dialog still ~1 in 10
  for a friend; page stalls ruled out (under 170 ms at CPU / 6); FLAG_NOT_FOCUSABLE still the suspect.
- Shantae Link 0.10: map polling as Xenogears Link's (RetroArch.setHot/setPace, ra.js pacing, ShantaeMap.track). Not yet
  measured live: on Nov 3 the Windows RetroArch opened no command port (network_cmd_enable is on; cause unknown).
- Shantae Link 0.9: freeze report (N.beat / N.lastHang, as Xenogears Link 2.0.0.18) for a friend's "isn't responding"
  dialog; open question whether FLAG_NOT_FOCUSABLE causes it (linkapp/README.md).
- Shantae Link 0.8: the Dual 0.34 page (all of Dual's Link screen except auto dance, which needs N.input).
- Shantae Link 0.7: works with RetroArch's mGBA core (HRAM read as FF80-FFFE; mock `--core mgba`); checked on a live
  mGBA (mgba_libretro.dll now in C:\RetroArch-Win64\cores; network RetroPad recipe in linkapp/README.md).
- 0.32 / Shantae Link 0.6: Shantae on the SHANTAE tab from the ROM; Link's RetroArch address setting removed.
- 0.31 / Shantae Link 0.5: every inventory icon built from the ROM at start.
- Shantae Link 0.4: the 0.30 page (bestiary) and the 0.29 icon fix.
- 0.30: bestiary back, 46 enemies with pictures decoded from the ROM.
- Shantae Link 0.3: inventory icons in RetroArch mode (copied only when ra.js `videoComplete()`).
- Shantae Link 0.2: checked against a live RetroArch; SAVE steps the slot (no SAVE_STATE_SLOT in 1.22.2).
- Shantae Link 0.1 (RetroArch companion, linkapp/).
- 0.29: inventory icons only copied once the screen has settled (0.28 could keep black ones).
- 0.28: game-styled menus removed (one plain look; extraction records the title theme only).
- 0.27: bestiary removed; first build in Claude Code (Windows + WSL).
- 0.26: FF button, this hand-off.
- 0.25: adaptive icon, night-only note, signpost drag.
- 0.24: bestiary capture, timer opens the night card, name swaps.
- 0.23: lighthouse map fix, showreel.
- 0.22: ending card.
