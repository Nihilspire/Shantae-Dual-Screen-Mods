#!/bin/bash
# tests/cheevos/ramap.sh (0.61): RetroAchievements' GBC addresses (native/ra.c) against the real core, over driver states
# (the debug game, the credits, a night walk and every 20th of the rest; tests/cheevos/ramap.c). Builds the host core's
# library first if it's out of date (make, as for out/host/drive). A few seconds.
# Run: wsl -d Ubuntu -e bash /home/claude/shantae-dual/tests/cheevos/ramap.sh
set -e
P=$(cd "$(dirname "$0")/../.." && pwd)
WORK=${SD_WORK:-/home/claude/work}
GAMBATTE=${GAMBATTE:-$HOME/src/gambatte}
B=$WORK/cheevos/map
mkdir -p "$B"
# the Makefile names its library by the folder's real path, or by "../out" when that path has spaces (as here)
ND=$(cd "$P/native" && pwd -P)
case "$ND" in *" "*) LIB=../out/host/libgambatte.a ;; *) LIB=$(dirname "$ND")/out/host/libgambatte.a ;; esac
make -s -C "$ND" TARGET=host GAMBATTE="$GAMBATTE" "$LIB"
RC=$P/native/rcheevos
mapfile -t RCS < <(find "$RC/src" -name '*.c' | sort)
cd "$P/native"
clang -O1 -g -w -std=gnu99 -D_GNU_SOURCE -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP \
  -D__LIBRETRO__ -DHAVE_STDINT_H -DHAVE_INTTYPES_H -DVIDEO_RGB565 -DNDEBUG -DGBX_TRACE \
  -I"$GAMBATTE/libgambatte/libretro-common/include" -I. -I"$RC/include" -I"$RC/src" -o "$B/ramap" "$P/tests/cheevos/ramap.c" \
  gbcore.c wide.c extract.c "${RCS[@]}" "$P/out/host/libgambatte.a" -lstdc++ -lm -lpthread
STATES=("$WORK/st/d4.st" "$WORK/st/after_end.st" "$WORK/st/night_walk.st")
for s in $(ls "$WORK/st" | grep -E '\.st$' | awk 'NR % 20 == 1'); do STATES+=("$WORK/st/$s"); done
"$B/ramap" "$WORK/shantae.gbc" "${STATES[@]}"
