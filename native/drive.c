/* drive.c - desktop test driver. Usage: drive rom script
 * script lines:  run N [buttons]   (buttons: U D L R A B T(start) E(select))
 *                tap buttons | shot out.ppm | dump out.bin | save f | load f | peek addr [n] | poke addr val
 *                oc 0|1 (overclock) | opt key value | reset | lag N buttons (count frames where the game polled no input)
 * dump layout: CPU view $0000-$FFFF | WRAM banks 0-7 (0x8000) | VRAM banks 0-1 (0x4000) | BG pal 64 | OBJ pal 64 | SRAM */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gbcore.h"
#include "libretro.h"
void gb_log(const char *m) { if (getenv("GBLOG")) fputs(m, stderr); }
static unsigned parse(const char *s) {
  unsigned b = 0;
  for (; s && *s; s++) switch (*s) {
    case 'U': b |= 1 << RETRO_DEVICE_ID_JOYPAD_UP; break;   case 'D': b |= 1 << RETRO_DEVICE_ID_JOYPAD_DOWN; break;
    case 'L': b |= 1 << RETRO_DEVICE_ID_JOYPAD_LEFT; break; case 'R': b |= 1 << RETRO_DEVICE_ID_JOYPAD_RIGHT; break;
    case 'A': b |= 1 << RETRO_DEVICE_ID_JOYPAD_A; break;    case 'B': b |= 1 << RETRO_DEVICE_ID_JOYPAD_B; break;
    case 'T': b |= 1 << RETRO_DEVICE_ID_JOYPAD_START; break; case 'E': b |= 1 << RETRO_DEVICE_ID_JOYPAD_SELECT; break; }
  return b;
}
static long frames;
int gbx_trace_on, gbx_pctrace_on; static FILE *pcout; static long pcmax;
void gbx_pctrace(unsigned pc, unsigned bank, unsigned op, unsigned a, unsigned hl, unsigned de) {
  if (pcmax-- <= 0) { gbx_pctrace_on = 0; return; }
  fprintf(pcout, "%02X:%04X %02X a=%02X hl=%04X de=%04X f=%ld\n", pc < 0x4000 ? 0 : bank, pc, op, a, hl, de, frames);
} static unsigned tlo = 1, thi = 0, tmax = 0, tcount = 0; static FILE *tout;
void gbx_trace_write(unsigned a, unsigned v, unsigned pc, unsigned bank, unsigned hl, unsigned sp) {
  if (a < tlo || a > thi || tcount >= tmax) return;
  tcount++;
  unsigned r[4]; for (int i = 0; i < 4; i++) r[i] = gb_peek(sp + 2 + 2 * i) | gb_peek(sp + 3 + 2 * i) << 8;
  fprintf(tout ? tout : stdout, "W %04X %02X ly=%3d pc=%02X:%04X f=%ld hl=%04X vbk=%d b96=%02X stk=%04X,%04X,%04X,%04X svbk=%d\n", a, v, gb_peek(0xFF44), bank, pc, frames, hl,
    gb_peek(0xFF4F) & 1, gb_peek(0xFF96), r[0], r[1], r[2], r[3], (gb_peek(0xFF70) & 7) ? gb_peek(0xFF70) & 7 : 1);
} static int16_t tmp[16384];
static void step(void) { gb_run(); gb_audio(tmp, 16384); frames++; }

/* ---- REWIND checks (0.65, River King Dual 0.23's driver without its SGB parts; tests/rewind/rewind.sh):
 * rw ON MB | walk N SEED [START] (N frames of a made-up walk, its buttons from SEED and the frame's number; each state's hash,
 * and the picture's width and whether WIDE VIEW's sides held more than one colour, kept) | back K (K steps back as the app
 * takes them: a step, then a frame with no buttons; each rebuilt state checked against the hash kept, and the picture
 * against the one first drawn from that state) | step1 (one step back, no frame) | load1 (a step, nothing checked) |
 * ramhash TAG (a hash of $8000-$FFFF, the battery RAM and the picture) | rwdiff | rwinfo */
const uint8_t *rw_newest(size_t *n);
static uint64_t fnv(uint64_t h, const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; } return h; }
static uint64_t raw_hash(void) {
  static uint8_t *b; static size_t bn; size_t n = gb_raw_state_size();
  if (bn < n) { free(b); b = calloc(1, n); bn = n; }
  memset(b, 0, n);                                 /* as rewind.c takes them */
  gb_raw_state_save(b); return fnv(1469598103934665603ULL, b, n);
}
static uint64_t ram_hash(void) {
  uint64_t h = 1469598103934665603ULL; uint8_t v;
  for (unsigned a = 0x8000; a < 0x10000; a++) { v = (uint8_t)gb_peek(a); h = fnv(h, &v, 1); }
  size_t sn; const uint8_t *s = gb_sram(&sn); if (s) h = fnv(h, s, sn);
  int w, hh, f; const uint16_t *p = gb_frame(&w, &hh, &f); h = fnv(h, (const uint8_t *)p, (size_t)w * hh * 2);
  return h;
}
/* The picture now: its width, and 1 if WIDE VIEW's sides (left of the real picture and right of it) are all one colour */
static int pic_flat(int *wout) {
  int w, h, f; const uint16_t *p = gb_frame(&w, &h, &f); *wout = w;
  if (w <= 160) return 1;
  int l = gb_wide_left(); uint16_t c0 = p[0];
  for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) if ((x < l || x >= l + 160) && p[y * w + x] != c0) return 0;
  return 1;
}
static uint64_t hstack[40000]; static short wstack[40000]; static unsigned char fstack[40000]; static int hn;
static unsigned walk_pad(int seed, int a) {        /* a made-up walk: a move every 12 frames (no START: it opens the game's menu) */
  static const char *moves[] = { "R", "R", "RA", "L", "LA", "B", "RB", "D", "U", "", "LB", "UA" };
  unsigned x = (unsigned)seed * 2654435761u ^ (unsigned)(a / 12) * 40503u; x ^= x >> 13; x *= 1274126177u; x ^= x >> 16;
  return parse(moves[x % 12]);
}
static void keep_state(void) {
  if (hn >= 40000) return;
  int w; fstack[hn] = (unsigned char)pic_flat(&w); wstack[hn] = (short)w; hstack[hn++] = raw_hash();
}
/* A load then a save may differ in the PPU's fields for the line being drawn, which gambatte's PPU::loadState works out
 * again (endx) or leaves as they were outside a line (loadSpriteList: the sprite list and its next and current sprite);
 * every state is taken in VBlank and the next line sets them all. And in the battery save, which a step leaves as it is
 * now (gbcore.c gb_raw_state_load). Anywhere else would be a fault. */
#define NF 7
static const char *const fname[NF] = { "endx", "spattr", "spbyte0", "spbyte1", "nsprite", "csprite", "sram" };
static size_t f_off[NF], f_len[NF]; static int f_ok;
static int field_of(const uint8_t *st, size_t n, size_t i) {
  if (!f_ok) { for (int k = 0; k < NF; k++) if (!gb_state_field(st, n, fname[k], &f_off[k], &f_len[k])) f_len[k] = 0; f_ok = 1; }
  for (int k = 0; k < NF; k++) if (f_len[k] && i >= f_off[k] && i < f_off[k] + f_len[k]) return k;
  return -1;
}
static void ppm(const char *path) {
  int w, h, f; const uint16_t *p = gb_frame(&w, &h, &f); FILE *o = fopen(path, "wb"); if (!o) return;
  fprintf(o, "P6 %d %d 255\n", w, h);
  for (int i = 0; i < w * h; i++) { uint16_t c = p[i]; fputc((c >> 11) << 3, o); fputc(((c >> 5) & 63) << 2, o); fputc((c & 31) << 3, o); }
  fclose(o);
}
/* just_stepped: REWIND takes no state after a step. wide_lost: a step's picture 160 wide where the first drawn from that
 * state was wide; sides_lost: its sides one colour where the first's weren't (porting-log: film a held rewind's sides).
 * ppu_only / battery: steps whose load then save differed only in those fields; bad_other: anywhere else. shots: each
 * step's picture as DIR/b_N.ppm, N the state's place in the walk (tests/rewind/rewind.sh holds them against play). */
static int bad_rebuilt, bad_other, ppu_only, battery, steps_back, at_oldest, just_stepped, wide_lost, sides_lost, wide_seen;
static const char *shots;
static void back1(int frame_after) {
  int r = rw_step();
  if (r < 0) { printf("rw_step -1\n"); return; }
  if (r == 1 && hn > 1) hn--;
  if (r == 0) at_oldest++;
  steps_back++;
  size_t n; const uint8_t *cur = rw_newest(&n);
  uint64_t hc = fnv(1469598103934665603ULL, cur, n);
  if (hc != hstack[hn - 1]) bad_rebuilt++;
  if (raw_hash() != hc) {
    uint8_t *b2 = calloc(1, n); gb_raw_state_save(b2); int other = 0, ppu = 0, bat = 0;
    for (size_t i = 0; i < n; i++) if (cur[i] != b2[i]) { int k = field_of(cur, n, i); if (k < 0) other++; else if (k == NF - 1) bat++; else ppu++; }
    if (other) {
      bad_other++;
      static int shown;
      if (shown++ < 3) {
        printf("load-save differs at:"); int q = 0;
        for (size_t i = 0; i < n; i++) if (cur[i] != b2[i] && field_of(cur, n, i) < 0 && q++ < 16) printf(" %zx:%02x/%02x", i, cur[i], b2[i]);
        printf(" (%d bytes outside the PPU's line fields and the battery save)\n", other);
      }
    } else { if (ppu) ppu_only++; if (bat) battery++; }
    free(b2);
  }
  if (frame_after) {
    gb_set_pad(0); step();
    if (r == 1 && hn < 40000) {                    /* the picture first drawn from this state was kept with the next one */
      int w, fl = pic_flat(&w);
      if (wstack[hn] > 160) { wide_seen++; if (w <= 160) wide_lost++; else if (fl && !fstack[hn]) sides_lost++; }
    }
    if (shots) { char p[600]; snprintf(p, sizeof p, "%s/b_%d.ppm", shots, hn); ppm(p); }
  } else just_stepped = 1;
}
static const char *exdir;
static void sink(int id, const void *d, size_t n, void *u) {
  static const char *names[] = { "title.wav" };
  char p[512]; snprintf(p, sizeof p, "%s/%s", exdir, names[id]); FILE *f = fopen(p, "wb"); fwrite(d, 1, n, f); fclose(f);
  fprintf(stderr, "extract: %s %zu bytes\n", names[id], n);
}
static int progress(int pct, void *u) { if (pct % 10 == 0) fprintf(stderr, "extract %d%%\n", pct); return 0; }
int main(int argc, char **argv) {
  gb_init(".", "/tmp");
  if (getenv("GBHW")) gb_set_option("gambatte_gb_hwmode", getenv("GBHW"));
  if (gb_load(argv[1])) { fprintf(stderr, "load failed\n"); return 1; }
  fprintf(stderr, "fps %.4f rate %.0f state %zu\n", gb_fps(), gb_rate(), gb_state_size());
  FILE *sc = strcmp(argv[2], "-") ? fopen(argv[2], "r") : stdin; char line[256];
  while (fgets(line, sizeof line, sc)) {
    char cmd[32] = "", a[200] = "", b[64] = ""; sscanf(line, "%31s %199s %63s", cmd, a, b);
    if (!strcmp(cmd, "run")) { int n = atoi(a); gb_set_pad(parse(b)); for (int i = 0; i < n; i++) step(); }
    else if (!strcmp(cmd, "wideinfo")) { int w, h, f; gb_frame(&w, &h, &f); printf("wide %d %d %d %d\n", w, gb_wide_left(), gb_wide_top(), gb_wide_bg_out()); }
    else if (!strcmp(cmd, "view")) gb_view(atoi(a), atoi(b));   /* WIDE VIEW: the picture's width, 160 off (the recomp build takes a height too) */
    else if (!strcmp(cmd, "gfx")) gb_gfx_set(atoi(a));            /* GRAPHICS' effects (0.68): packets on or off */
    else if (!strcmp(cmd, "gfxpack")) {                           /* the packet, then the picture as RGB565 (tests/gfx) */
      int n, w, h, f; const uint8_t *k = gb_gfx_pack(&n); const uint16_t *p = gb_frame(&w, &h, &f); FILE *o = fopen(a, "wb");
      if (k) { fwrite(k, 1, n, o); fwrite(p, 2, w * h, o); } fclose(o); }
    else if (!strcmp(cmd, "gfxcheck")) { int w, h, f, o[12]; gb_gfx_check(gb_frame(&w, &h, &f), o);
      printf("gfxcheck %s w %d flags %d compared %d other %d sky %d wall %d sharp %d near %d sprite %d alone %d\n", a, w, o[0], o[1], o[2], o[3], o[5], o[6], o[7], o[9], o[11]); fflush(stdout); }
    else if (!strcmp(cmd, "tap")) { for (int k = 0; k < 2; k++) { gb_set_pad(k ? 0 : parse(a)); for (int i = 0; i < 6; i++) step(); } }
    else if (!strcmp(cmd, "shot")) { int w, h, f; const uint16_t *p = gb_frame(&w, &h, &f); FILE *o = fopen(a, "wb");
      fprintf(o, "P6 %d %d 255\n", w, h);
      for (int i = 0; i < w * h; i++) { uint16_t c = p[i]; fputc((c >> 11) << 3, o); fputc(((c >> 5) & 63) << 2, o); fputc((c & 31) << 3, o); }
      fclose(o); }
    else if (!strcmp(cmd, "dump")) { FILE *o = fopen(a, "wb");
      for (unsigned x = 0; x < 0x10000; x++) fputc(gb_peek(x), o);
      for (unsigned x = 0; x < 0x8000; x++) fputc(gb_wram(x >> 12, x), o);
      for (unsigned x = 0; x < 0x4000; x++) fputc(gb_vram(x >> 13, x), o);
      fwrite(gb_cgbpal(0), 1, 64, o); fwrite(gb_cgbpal(1), 1, 64, o);
      size_t n; const uint8_t *s = gb_sram(&n); if (s) fwrite(s, 1, n, o); fclose(o); }
    else if (!strcmp(cmd, "save")) { size_t n = gb_state_size(); void *buf = malloc(n); gb_state_save(buf, n); FILE *o = fopen(a, "wb"); fwrite(buf, 1, n, o); fclose(o); free(buf); }
    else if (!strcmp(cmd, "load")) { FILE *i = fopen(a, "rb"); if (!i) { printf("no %s\n", a); continue; } fseek(i, 0, SEEK_END); size_t n = ftell(i); rewind(i); void *buf = malloc(n); fread(buf, 1, n, i); fclose(i); printf("load %d\n", gb_state_load(buf, n)); free(buf); }
    else if (!strcmp(cmd, "warp")) printf("warp %d\n", gb_warp((int)strtol(a, 0, 16)));
    else if (!strcmp(cmd, "poke")) { gb_poke(strtoul(a, 0, 16), strtoul(b, 0, 16)); }
    else if (!strcmp(cmd, "peek")) { unsigned ad = strtoul(a, 0, 16); int n = b[0] ? atoi(b) : 1; printf("%04X:", ad); for (int i = 0; i < n; i++) printf(" %02X", gb_peek(ad + i)); printf("\n"); fflush(stdout); }
    else if (!strcmp(cmd, "trace")) { char c[16] = "", f[128] = ""; sscanf(line, "%*s %199s %63s %15s %127s", a, b, c, f);
      tlo = strtoul(a, 0, 16); thi = strtoul(b, 0, 16); tmax = c[0] ? atoi(c) : 100000; tcount = 0; gbx_trace_on = 1;
      if (tout) fclose(tout); tout = f[0] ? fopen(f, "w") : NULL; }
    else if (!strcmp(cmd, "untrace")) gbx_trace_on = 0;
    else if (!strcmp(cmd, "pctrace")) { pcout = fopen(a, "w"); pcmax = atol(b); gbx_pctrace_on = 1; }
    else if (!strcmp(cmd, "wav")) {   /* wav file N [buttons]: run N frames recording audio (16-bit stereo, core rate) */
      FILE *o = fopen(a, "wb"); int n = atoi(b); unsigned rate = (unsigned)gb_rate(); long bytes = 0;
      unsigned char hdr[44] = {0}; fwrite(hdr, 1, 44, o);
      for (int i = 0; i < n; i++) { gb_run(); int k = gb_audio(tmp, 16384); fwrite(tmp, 2, k, o); bytes += k * 2; frames++; }
      fseek(o, 0, SEEK_SET);
      unsigned v[11] = { 0x46464952, 36 + bytes, 0x45564157, 0x20746d66, 16, 0x00020001, rate, rate * 4, 0x00100004, 0x61746164, bytes };
      fwrite(v, 4, 11, o); fclose(o); }
    else if (!strcmp(cmd, "extract")) { exdir = strdup(a); printf("extract result %d\n", gb_extract(sink, progress, NULL)); }
    else if (!strcmp(cmd, "sramsave")) printf("sramsave %d\n", gb_sram_save(a, 1));
    else if (!strcmp(cmd, "sramload")) printf("sramload %d\n", gb_sram_load(a));
    else if (!strcmp(cmd, "oc")) gb_set_overclock(atoi(a));
    else if (!strcmp(cmd, "opt")) gb_set_option(a, b);
    else if (!strcmp(cmd, "reset")) gb_reset();
    else if (!strcmp(cmd, "reload")) { gb_unload(); if (gb_load(argv[1])) { fprintf(stderr, "reload failed\n"); return 1; } }   /* as quitting to the launcher and starting again */
    else if (!strcmp(cmd, "drops")) { extern unsigned gbx_vram_drops; extern unsigned gbx_pal_drops; printf("drops %u %u\n", gbx_vram_drops, gbx_pal_drops); gbx_vram_drops = gbx_pal_drops = 0; fflush(stdout); }
    else if (!strcmp(cmd, "rw")) { rw_set(atoi(a), atoi(b), 1); hn = 0; }
    else if (!strcmp(cmd, "walk")) { char c[16], n[16], sd[16], st[16] = "0"; sscanf(line, "%15s %15s %15s %15s", c, n, sd, st);
      int N = atoi(n), S = atoi(sd), A0 = atoi(st);
      for (int i = 0; i < N; i++) { gb_set_pad(walk_pad(S, A0 + i)); step(); if (just_stepped) just_stepped = 0; else keep_state(); } }
    else if (!strcmp(cmd, "back")) { int K = atoi(a); bad_rebuilt = bad_other = ppu_only = battery = steps_back = at_oldest = wide_lost = sides_lost = wide_seen = 0;
      static char dir[512]; if (b[0]) { snprintf(dir, sizeof dir, "%s", b); shots = dir; }
      for (int i = 0; i < K; i++) back1(1);
      shots = NULL;
      printf("back %d: rebuilt wrong %d, load-save differs elsewhere %d (PPU line fields %d, battery kept %d), at oldest %d, wide %d lost %d sides lost %d\n",
             steps_back, bad_rebuilt, bad_other, ppu_only, battery, at_oldest, wide_seen, wide_lost, sides_lost);
      fflush(stdout); }
    else if (!strcmp(cmd, "load1")) { rw_step(); just_stepped = 1; }   /* a step, nothing checked (rwdiff after it) */
    else if (!strcmp(cmd, "step1")) { bad_rebuilt = bad_other = ppu_only = battery = steps_back = at_oldest = 0; back1(0);
      printf("step1: rebuilt wrong %d, load-save differs elsewhere %d\n", bad_rebuilt, bad_other); fflush(stdout); }
    else if (!strcmp(cmd, "ramhash")) { printf("ramhash %s %016llx\n", a, (unsigned long long)ram_hash()); fflush(stdout); }
    else if (!strcmp(cmd, "srampoke")) { size_t sn; uint8_t *s = (uint8_t *)gb_sram(&sn); unsigned o = strtoul(a, 0, 16); if (s && o < sn) s[o] = (uint8_t)strtoul(b, 0, 16); }
    else if (!strcmp(cmd, "srampeek")) { size_t sn; const uint8_t *s = gb_sram(&sn); unsigned o = strtoul(a, 0, 16); printf("srampeek %x %02x\n", o, s && o < sn ? s[o] : 0); fflush(stdout); }
    else if (!strcmp(cmd, "rwdiff")) {   /* where the newest state REWIND kept and a fresh one differ */
      size_t n; const uint8_t *cur = rw_newest(&n); uint8_t *b2 = calloc(1, n ? n : 1); if (n) gb_raw_state_save(b2); int k = 0;
      printf("rwdiff:"); for (size_t i = 0; i < n; i++) if (cur[i] != b2[i]) { if (k++ < 24) printf(" %zx:%02x/%02x", i, cur[i], b2[i]); }
      printf(" (%d bytes)\n", k); free(b2); fflush(stdout); }
    else if (!strcmp(cmd, "rwinfo")) { int o[10]; rw_info(o);
      printf("rwinfo states %d history %d KB state %d B take %d us mean %d us step %d B budget %d MB on %d\n", o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7]); fflush(stdout); }
    else if (!strcmp(cmd, "echo")) { printf("%s", line + 5); fflush(stdout); }
  }
  fprintf(stderr, "frames %ld\n", frames);
  return 0;
}
