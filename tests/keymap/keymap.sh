#!/bin/bash
# SETTINGS > CONTROLS > CONTROLLER BUTTONS (Dual 0.65): Keymap.java on the PC (KeymapTest.java, the plain JVM), then the menu's page in
# headless Chromium fed the defaults' list (buttonstest.py). A few seconds. River King Dual 0.23's tests/keymap for Shantae.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
ANDROID_JAR=${ANDROID_JAR:-$HOME/src/platforms/android-33/android.jar}
S=$ROOT/app/src/com/jack/shantaedual
O=$(mktemp -d)
trap 'rm -rf "$O"' EXIT
javac -nowarn --release 8 -encoding UTF-8 -cp "$ANDROID_JAR" -d "$O" \
  "$S/Keymap.java" "$S/Gb.java" "$S/Native.java" "$S/RomGfx.java" "$ROOT/tests/keymap/KeymapTest.java"
# the plain JVM, no android.jar: Keymap and Gb must use nothing of Android's but constants (Gb's RAM reads go through Native, never
# called here, so its library is never loaded)
java -cp "$O" com.jack.shantaedual.KeymapTest "$O/describe.json"
python3 "$ROOT/tests/keymap/buttonstest.py" "$O/describe.json"
