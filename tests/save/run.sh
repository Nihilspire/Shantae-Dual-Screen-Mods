#!/bin/bash
# tests/save (0.65, Wario Land 2 Dual 0.20's): IMPORT SAVE / EXPORT SAVE.
#   bash tests/save/run.sh          (needs out/host/drive, the ROM and st/d4.st in the work folder)
# 1. verdict.py: SaveFile.gameFiles (the import's check) against the game's own answer on the file screen, file by file,
#    on the driver; the game loads what it takes without writing over it. Makes the saves step 2 uses.
# 2. SaveFile.java (the app's own file) on the PC's JVM: sizes, footers, RetroArch's RZIP v1/v2, the toasts, export names,
#    the old save and every state set aside together byte for byte, pruning.
# The SYSTEM page's rows and the question are in tests/launchertest.py.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
WK=${SHANTAE_WORK:-/home/claude/work}
W=$WK/save
rm -rf "$W"; mkdir -p "$W/java"
javac -nowarn -d "$W/java" "$ROOT/app/src/com/jack/shantaedual/SaveFile.java" "$HERE/SaveFileTest.java"
python3 "$HERE/verdict.py"
java -cp "$W/java" com.jack.shantaedual.SaveFileTest "$W/new.srm" "$W/three.srm" "$W/files"
