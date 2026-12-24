#!/bin/bash
# tests/rom (0.69): the ROM picker's check, the app's own Gb.java on the PC's JVM. SHANTAE_ROM: the ROM.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
W=${SHANTAE_WORK:-/home/claude/work}; D=$W/romtest; rm -rf "$D"; mkdir -p "$D"
javac -nowarn -d "$D" "${GB_JAVA:-$ROOT/app/src/com/jack/shantaedual/Gb.java}" "$ROOT/app/src/com/jack/shantaedual/Native.java" "$HERE/RomPickTest.java"
java -cp "$D" com.jack.shantaedual.RomPickTest "${SHANTAE_ROM:-$W/shantae.gbc}" "$D"
