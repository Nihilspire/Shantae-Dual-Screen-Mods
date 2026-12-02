#!/bin/bash
# Builds Dual's core as a shared library for the showcase rig: /home/claude/work/duo/libduocore.so
# (needs out/host/libgambatte.a: make -C native TARGET=host GAMBATTE=$HOME/src/gambatte host)
set -e
ROOT=/home/claude/shantae-dual; OUT=/home/claude/work/duo; mkdir -p $OUT
G=$HOME/src/gambatte
INC=$(make -s -C $ROOT/native TARGET=host GAMBATTE=$G -pn 2>/dev/null | sed -n 's/^INCFLAGS := //p;s/^INCFLAGS = //p' | head -1)
[ -n "$INC" ] || INC="-I$G/common/resample/src -I$G/common -I$G/libgambatte/include -I$G/libgambatte/src -I$G/libgambatte/libretro -I$G/libgambatte/libretro-common/include"
cd $ROOT/native
clang++ -O2 -g -fPIC -shared -I. $INC -D__LIBRETRO__ -DHAVE_STDINT_H -DHAVE_INTTYPES_H -DVIDEO_RGB565 -DNDEBUG -Wno-everything \
  -x c $ROOT/tests/duo/duo_core.c gbcore.c wide.c -x none -Wl,--whole-archive $ROOT/out/host/libgambatte.a -Wl,--no-whole-archive -lm -o $OUT/libduocore.so
ls -la $OUT/libduocore.so
