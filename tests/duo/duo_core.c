/* duo_core.c - Dual's emulator core as a shared library, for the showcase reel's filming rig (duo_rig.py, through ctypes).
 * Same sources as the app (gbcore.c, wide.c, gambatte with the Dual patch); built by build_core.sh, outside out/. */
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include "gbcore.h"
#include "libretro.h"

/* the host build's core calls these (drive.c has the real ones) */
int gbx_trace_on, gbx_pctrace_on;
void gbx_pctrace(unsigned pc, unsigned bank, unsigned op, unsigned a, unsigned hl, unsigned de) {}
void gbx_trace_write(unsigned a, unsigned v, unsigned pc, unsigned bank, unsigned hl, unsigned sp) {}
void gb_log(const char *m) {}

static int16_t snd[16384];

/** n frames with these buttons held (libretro joypad bits). */
void duo_run(unsigned bits, int n) {
  gb_set_pad(bits);
  for (int i = 0; i < n; i++) { gb_run(); gb_audio(snd, 16384); }
}
/** The picture as RGB888, as Android expands RGB565. Returns its width (160, or WIDE VIEW's); always 144 high. */
int duo_pic(uint8_t *rgb) {
  int w, h, f; const uint16_t *p = gb_frame(&w, &h, &f);
  for (int i = 0; i < w * h; i++) {
    unsigned c = p[i], r = c >> 11, g = (c >> 5) & 63, b = c & 31;
    rgb[i * 3] = r << 3 | r >> 2; rgb[i * 3 + 1] = g << 2 | g >> 4; rgb[i * 3 + 2] = b << 3 | b >> 2;
  }
  return w;
}
/** What the Link page's mem() needs: the CPU's view (64 KB), then WRAM banks 0-7 (32 KB). */
void duo_dump(uint8_t *out) {
  for (unsigned x = 0; x < 0x10000; x++) out[x] = (uint8_t)gb_peek(x);
  for (unsigned x = 0; x < 0x8000; x++) out[0x10000 + x] = (uint8_t)gb_wram(x >> 12, x);
}
int duo_save(const char *path) {
  static uint8_t buf[1 << 20]; size_t n = gb_state_size();
  if (n > sizeof buf || !gb_state_save(buf, n)) return -1;
  FILE *f = fopen(path, "wb"); if (!f) return -2;
  fwrite(buf, 1, n, f); fclose(f); return 0;
}
int duo_load(const char *path) {
  static uint8_t buf[1 << 20]; FILE *f = fopen(path, "rb"); if (!f) return -2;
  size_t n = fread(buf, 1, sizeof buf, f); fclose(f);
  return gb_state_load(buf, n) ? 0 : -1;
}
/** Into memory and back: the planner tries a button and takes it back. */
int duo_mark(uint8_t *buf, int max) { size_t n = gb_state_size(); return (int)n <= max && gb_state_save(buf, n) ? (int)n : 0; }
int duo_back(const uint8_t *buf, int n) { return gb_state_load(buf, n); }
int duo_snaplen(void) { return GB_SNAP_LEN; }
