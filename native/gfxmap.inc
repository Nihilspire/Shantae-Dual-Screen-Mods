/* gfxmap.inc - what each pixel of the picture is, for GRAPHICS' effects (0.68, GfxRenderer.java). Part of wide.c, built with
 * SD_GFX only (the gambatte Android library and the desktop driver; the 3DS app and the recomp alpha compile none of it).
 *
 * It only reads: the game's RAM, the picture and the sound are the same with it on or off (tests/gfx/maptest.py).
 *
 * The packet: GFX_HEAD bytes of ints (native order), then a byte a pixel, its kind in the top bits as kind * 2 << 4:
 *   0    open sky: the colour of most of the room's empty one-colour cells
 *   1    the wall behind: scenery nothing stands on
 *   1.5  scenery kept sharp: what can be climbed, a town's gates, and all of a town's street (it has no collision codes)
 *   2    near things: ground, platforms, blocks, what hurts, objects drawn into the background
 *   3    a sprite
 *   4    leave it alone: the status bar, a dialogue box, the black outside a room
 * Ints: 0 magic, 1 width, 2 height, 3 flags (GFX_*), 4 the region, 5 6 the world place of the picture's corner, 7 the times
 * the game's moment was changed under us (a state, a reset), 8 the level's mean brightness, 9 the sky's.
 * The middle comes from the hardware's own tile map and sprites, WIDE VIEW's sides from the level and the game's draw lists,
 * as the picture's own sides do. The collision codes: SHANTAE-RAM.md "Level data", and view3d.js, which found most of them. */

#define GFX_HEAD 128
#define GFX_MAGIC 0x31474653
enum { GFX_FIELD = 1, GFX_TOWN = 2, GFX_NIGHT = 4, GFX_OUTSIDE = 8 };
enum { G_SKY = 0x00, G_WALL = 0x10 * 2, G_SHARP = 0x10 * 3, G_NEAR = 0x10 * 4, G_SPRITE = 0x10 * 6, G_ALONE = 0x10 * 8 };
enum { C_OPEN = 1, C_SOLID, C_SHARP, C_CARD };          /* a cell's kind; C_SOLID with a slope number above it */

static int gfx_on;
static unsigned gfx_epoch;
static union { int32_t i[GFX_HEAD / 4]; uint8_t b[GFX_HEAD + PIC_W * 144]; } gfx_pack;
static int gfx_len;
/** A state was loaded or the game restarted. */
static void gfx_moved(void) { gfx_epoch++; }
#ifdef SD_GFX_CHECK
static uint8_t gfx_entry[PIC_W * 144];                  /* the palette entry each pixel should show (0-31 BG, 32-63 OBJ, 255 none), for the test */
#endif

/* Regions under the open sky: table page, its bank. 59:7300 is the town gates, with rooms under them (gfx_outside). */
static const uint8_t gfx_open[][2] = { {0x40, 0x66}, {0x67, 0x85}, {0x5A, 0x8C}, {0x63, 0xA3}, {0x74, 0xAB}, {0x4E, 0xB1}, {0x40, 0x58}, {0x4B, 0x72}, {0x4F, 0x51} };
/** A town's gates: one screen, all of it the building one walks into. */
static int gfx_gates(void) { return wram[0x9F9] == 0x73 && wram[0x9FA] == 0x59 && camera_y < 144; }
static int gfx_outside(void) {
  if (town_room() || gfx_gates()) return 1;
  for (size_t i = 0; i < sizeof gfx_open / sizeof *gfx_open; i++) if (wram[0x9F9] == gfx_open[i][0] && wram[0x9FA] == gfx_open[i][1]) return 1;
  return 0;
}

/** world_tile with the cell's collision code. */
static int gfx_cell(int x, int y, unsigned *tile, unsigned *attr, unsigned *code) {
  if (town_room()) x = (x % TOWN_WIDTH + TOWN_WIDTH) % TOWN_WIDTH;
  if (x < 0 || y < 0 || x >= 8192 || y >= 8192) return 0;
  unsigned directory = (wram[0x9F9] << 8) + (y >> 8) * 64 + (x >> 8) * 2;
  if (directory < 0x4000 || directory + 1 >= 0x8000) return 0;
  unsigned page = rom8(wram[0x9FA], directory), bank = rom8(wram[0x9FA], directory + 1);
  unsigned cell = (page << 8) + ((y & 255) >> 4) * 32 + ((x & 255) >> 4) * 2;
  if (cell < 0x4000 || cell + 1 >= 0x8000) return 0;
  unsigned lo = rom8(bank, cell), hi = rom8(bank, cell + 1);
  bank = (unsigned)H(0x5F) + (lo & 15);
  unsigned ptr = (hi << 8) | (lo & 240);
  if (ptr < 0x4000 || ptr + 11 >= 0x8000 || bank * (size_t)0x4000 >= romn) return 0;
  unsigned q = ((y & 8) >> 2) + ((x & 8) >> 3);
  *tile = rom8(bank, ptr + q); *attr = rom8(bank, ptr + 4 + q); *code = rom8(bank, ptr + 8 + q);
  return 1;
}

/* ---- the room: its sky, and which solid cells are walls nobody sees ---- */
static uint16_t cell_open[65536], cell_solid[65536];    /* how often a tile (with its attributes) is drawn in open and in solid cells */
static uint8_t room_seen[13];
static int scan_x, scan_y, room_age, sky_count, sky_entry = -1;
static uint32_t sky_mask; static int sky_colours; static uint8_t sky_pal[64]; static int sky_still;
/* The kinds of the cells round the camera, KW x KH of them from kx,ky (in cells): made with each scan. */
#define KW 144
#define KH 72
static uint8_t kinds[KH][KW]; static int kx, ky;

/** 0-3 if the tile is all one colour, else 4. */
static int tile_plain(const uint8_t *p) {
  for (int y = 1; y < 8; y++) if (p[y * 2] != p[0] || p[y * 2 + 1] != p[1]) return 4;
  if ((p[0] != 0 && p[0] != 255) || (p[1] != 0 && p[1] != 255)) return 4;
  return (p[0] & 1) | (p[1] & 1) << 1;
}
static inline unsigned bg15(int e) { const uint8_t *p = gb_cgbpal(0) + e * 2; return (p[0] | p[1] << 8) & 0x7FFF; }
static inline int luma15(unsigned c) { return ((c & 31) * 77 + (c >> 5 & 31) * 151 + (c >> 10 & 31) * 28) >> 5; }   /* 0-248 */

/* How full a slope's cell is at its left and right edge, in pixels, from the bottom (from the top under a ceiling) */
static const struct { uint8_t code, l, r, ceil; } gfx_slope[] = {
  {0x04, 0, 8, 0}, {0x06, 8, 0, 0}, {0x36, 0, 8, 0}, {0x38, 8, 0, 0}, {0x0C, 0, 4, 0}, {0x0E, 4, 8, 0}, {0x10, 8, 4, 0}, {0x12, 4, 0, 0}, {0x08, 0, 8, 1}, {0x0A, 8, 0, 1},
};
#define SLOPE_KINDS ((int)(sizeof gfx_slope / sizeof *gfx_slope))
static int hidden_wall(unsigned key) { return cell_open[key] >= 6 && cell_open[key] >= 2u * cell_solid[key]; }
/** What the level's codes make of the cell at world pixel x,y. */
static int level_kind(int x, int y) {
  unsigned t, a, c;
  if (!gfx_cell(x, y, &t, &a, &c)) return C_OPEN;
  switch (c) {
  case 0x62: case 0x3E: return C_OPEN;
  case 0x02: return hidden_wall(t | a << 8) ? C_OPEN : C_SOLID;
  case 0x2C: case 0x3A: case 0x3C: case 0x2E: return C_SOLID;
  case 0x6E: case 0x70: return C_CARD;
  case 0x00: if (gfx_gates()) return C_SHARP; break;
  default:
    for (int i = 0; i < SLOPE_KINDS; i++) if (gfx_slope[i].code == c) return C_SOLID | (i + 1) << 3;
    return C_SHARP;
  }
  for (int k = 1; k <= 6; k++) {                 /* a crate's side under its one-way top, down to what it stands on: near as well */
    unsigned t2, a2, c2;
    if (!gfx_cell(x, y - k * 8, &t2, &a2, &c2) || (a2 & 7) != (a & 7)) break;
    if (c2 == 0x2E) {
      for (int d = 1; d <= 6; d++) {
        if (!gfx_cell(x, y + d * 8, &t2, &a2, &c2)) break;
        if (c2 == 2 || c2 == 0x2E) return C_SOLID;
        if (c2 || (a2 & 7) != (a & 7)) break;
      }
      break;
    }
    if (c2) break;
  }
  return C_OPEN;
}
/** The kinds round the camera. Scenery that grows out of something near, in its colours and up to 4 cells from it, is kept
 *  sharp with it: a tree's roots, boughs and leaves round its trunk, the end of a log. */
static void kinds_make(void) {
  static uint8_t pal[KH][KW], step[KH][KW];
  kx = ((camera_x + 80) >> 3) - KW / 2; ky = ((camera_y + 72) >> 3) - KH / 2;
  for (int j = 0; j < KH; j++) for (int i = 0; i < KW; i++) {
    unsigned t = 0, a = 0, c = 0; int x = (kx + i) * 8, y = (ky + j) * 8, in = gfx_cell(x, y, &t, &a, &c);
    kinds[j][i] = (uint8_t)level_kind(x, y);
    pal[j][i] = !in || (kinds[j][i] == C_OPEN && tile_plain(vram + tile_data(lcdc, t, a)) < 4) ? 255 : a & 7;
    step[j][i] = kinds[j][i] == C_OPEN ? 0 : 1;
  }
  for (int n = 1; n <= 4; n++) for (int j = 0; j < KH; j++) for (int i = 0; i < KW; i++) {
    if (step[j][i] != n) continue;
    static const int8_t to[4][2] = { {1, 0}, {-1, 0}, {0, 1}, {0, -1} };
    for (int d = 0; d < 4; d++) {
      int u = i + to[d][0], v = j + to[d][1];
      if (u < 0 || v < 0 || u >= KW || v >= KH || step[v][u] || pal[v][u] == 255 || pal[v][u] != pal[j][i]) continue;
      if (d == 3 && (kinds[j][i] & 7) == C_SOLID) continue;      /* what stands on the ground isn't part of it */
      step[v][u] = (uint8_t)(n + 1); kinds[v][u] = C_SHARP;
    }
  }
}
/** What the cell at world pixel x,y is, for the tile drawn there now. */
static int cell_kind(int x, int y, unsigned tile, unsigned attr) {
  unsigned t, a, c, key = tile | attr << 8;
  if (town_room()) return C_SHARP;
  if (!gfx_cell(x, y, &t, &a, &c)) return C_OPEN;
  if (t != tile || a != attr) return cell_open[key] ? C_OPEN : C_SOLID;       /* an object drawn into the map: a rock, a block, a gate; or the hole one left */
  int i = (x >> 3) - kx, j = (y >> 3) - ky;
  return i < 0 || j < 0 || i >= KW || j >= KH ? level_kind(x, y) : kinds[j][i];
}
/** The level around the camera (1024 x 512 of it, within the room). fresh: a new room, whose sky is to be found. */
static void gfx_scan(int fresh) {
  if (fresh) { memset(cell_open, 0, sizeof cell_open); memset(cell_solid, 0, sizeof cell_solid); sky_entry = -1; sky_count = 0; sky_colours = 0; }
  int rx0 = (int)word(wram + 0x9DB), ry0 = (int)word(wram + 0x9DF), rx1 = (int)word(wram + 0x9DD) + 160, ry1 = (int)word(wram + 0x9E1) + 144;
  if (town_room()) { rx0 = 0; rx1 = TOWN_WIDTH; ry1 = ry0 + TOWN_ART; }
  int x0 = clamp(camera_x + 80 - 512, rx0, rx1), x1 = clamp(x0 + 1024, rx0, rx1), y0 = clamp(camera_y + 72 - 256, ry0, ry1), y1 = clamp(y0 + 512, ry0, ry1);
  int count[32] = {0};
  for (int y = y0 & ~7; y < y1; y += 8) for (int x = x0 & ~7; x < x1; x += 8) {
    unsigned t, a, c;
    if (!gfx_cell(x, y, &t, &a, &c)) continue;
    unsigned key = t | a << 8;
    if (c == 2) { if (cell_solid[key] < 65535) cell_solid[key]++; continue; }
    if (c) continue;
    if (cell_open[key] < 65535) cell_open[key]++;
    int p = tile_plain(vram + tile_data(lcdc, t, a));
    if (p < 4) count[(a & 7) * 4 + p]++;
  }
  if (fresh) {                                   /* none under a roof, and black under the open sky is a doorway */
    int best = 0, e = -1, open = gfx_outside();
    for (int i = 0; i < 32; i++) if (open && count[i] && luma15(bg15(i)) >= 12) {
      int n = 0;
      for (int k = 0; k < 32; k++) if (bg15(k) == bg15(i)) n += count[k];
      if (n > best) { best = n; e = i; }
    }
    sky_entry = e; sky_count = best; sky_colours = 0;
  }
  scan_x = camera_x; scan_y = camera_y;
  if (!town_room()) kinds_make();
}
/** The palette entries that show the sky's colour. In a fade every colour runs into the next, so the mask is taken from the
 *  palettes at their fullest: when they hold as many colours as they have in this room, or have stood still for a while. */
static void gfx_sky(void) {
  const uint8_t *pal = gb_cgbpal(0);
  int moved = memcmp(sky_pal, pal, 64) != 0;
  if (moved) { memcpy(sky_pal, pal, 64); sky_still = 0; } else if (sky_still < 1000) sky_still++;
  if (sky_entry < 0) { sky_mask = 0; return; }
  if (!moved && sky_colours && sky_still != 20) return;
  int n = 0;
  for (int i = 0; i < 32; i++) { int k = 0; while (k < i && bg15(k) != bg15(i)) k++; n += k == i; }
  if (n < sky_colours && sky_still < 20) return;
  sky_colours = n; sky_mask = 0;
  for (int i = 0; i < 32; i++) if (bg15(i) == bg15(sky_entry)) sky_mask |= 1u << i;
}
static void gfx_room(void) {
  uint8_t now[13]; memcpy(now, wram + 0x9F8, 3); memcpy(now + 3, wram + 0x9DB, 8); now[11] = (uint8_t)H(0x5F); now[12] = 0;
  /* the camera's range closes in for a fight and opens after it: the same place while the region is and the camera hasn't jumped */
  int same = !memcmp(now, room_seen, 3) && now[11] == room_seen[11] && abs(camera_x - scan_x) < 1024 && abs(camera_y - scan_y) < 1024;
  if (!same) { memcpy(room_seen, now, 13); room_age = 0; gfx_scan(1); }
  else if (++room_age == 10 || room_age == 30 || room_age == 90) gfx_scan(1);     /* the first looks are at tiles still coming in, behind a fade */
  else if (abs(camera_x - scan_x) > 256 || abs(camera_y - scan_y) > 128) gfx_scan(0);
  gfx_sky();
}

static int sky_dark;
/** The kind of a background pixel: idx its colour in the tile, px py its place in the cell on the screen. */
static inline uint8_t pixel_kind(int kind, unsigned attr, int idx, int px, int py) {
  int sky = sky_mask >> ((attr & 7) * 4 + idx) & 1;
  if ((attr & 128) && idx) return G_NEAR;        /* drawn over sprites: something in front */
  switch (kind & 7) {
  case C_SOLID: {
    int s = kind >> 3;
    if (s) {
      int f2 = gfx_slope[s - 1].l * 16 + (gfx_slope[s - 1].r - gfx_slope[s - 1].l) * (2 * px + 1);      /* 16ths */
      if (gfx_slope[s - 1].ceil ? py * 16 >= f2 : (8 - py) * 16 <= f2 - 16) { if (gfx_slope[s - 1].ceil) return sky ? G_SKY : G_WALL; return G_NEAR; }
      if (!gfx_slope[s - 1].ceil) return sky ? G_SKY : G_WALL;
    }
    return sky && !sky_dark ? G_SKY : G_NEAR;    /* sky between a ledge's tufts; where it's black, black is the ground's own outline too */
  }
  case C_SHARP: return sky ? G_SKY : G_SHARP;
  case C_CARD: return idx ? G_NEAR : sky ? G_SKY : G_WALL;
  }
  return sky ? G_SKY : G_WALL;
}

/** After each new picture (width w, as gb_frame gives it): the packet for it. drawn: gb_wide_frame drew the world this time. */
static void gfx_frame(const uint16_t *pic, int w, int drawn) {
  int32_t *head = gfx_pack.i; uint8_t *cls = gfx_pack.b + GFX_HEAD;
  memset(head, 0, GFX_HEAD);
  gfx_len = GFX_HEAD + w * 144;
  head[0] = GFX_MAGIC; head[1] = w; head[2] = 144; head[4] = -1; head[7] = (int32_t)gfx_epoch;
  memset(cls, G_ALONE, (size_t)w * 144);
#ifdef SD_GFX_CHECK
  memset(gfx_entry, 255, sizeof gfx_entry);
#endif
  rom = gb_rom(&romn);
  if (!rom) return;
  wram = gbx_wram(); vram = gbx_vram();
  lcdc = gb_peek(0xFF40);
  if (!(lcdc & 0x80) || !(lcdc & 1) || !wram[0x9FA] || (w > 160 && !drawn)) return;
  if (!drawn) {                                  /* as gb_wide_frame works it out */
    window_y = gb_peek(0xFF4A); window_x = gb_peek(0xFF4B) - 7;
    int dx = committed ? committed_dx : built_dx, dy = committed ? committed_dy : built_dy;
    camera_x = (uint16_t)((committed ? committed_x : (int)word(wram + 0x9FB)) - dx);
    camera_y = (uint16_t)((committed ? committed_y : (int)word(wram + 0x9FD)) - dy);
    scroll_x = camera_x + dx; scroll_y = camera_y + dy;
  }
  int strip = window_strip(); unsigned t, a;
  if ((window_covers() && !strip) || !world_tile(scroll_x, scroll_y, &t, &a) || !map_agrees(status_bar(lcdc, window_x, window_y))) return;
  gfx_room();
  sky_dark = sky_entry < 0 || luma15(bg15(sky_entry)) < 40;
  const int town = town_room(), left = drawn ? shown_left : 0, top = drawn ? shown_top : 0, lines = 144 - strip;
  head[3] = GFX_FIELD | (town ? GFX_TOWN : 0) | (wram[0x3EA] & 0x80 ? GFX_NIGHT : 0) | (gfx_outside() ? GFX_OUTSIDE : 0);
  head[4] = wram[0x9FA] << 8 | wram[0x9F9];
  head[5] = scroll_x - left; head[6] = scroll_y - top;
  head[9] = sky_entry < 0 ? 0 : luma15(bg15(sky_entry));
  if (!mirror[1]) init_mirror();

  /* the sides: the level as gb_wide_frame laid it out */
  if (drawn) {
    const Grid *g = &gfx_grid;
    for (int y = g->y0; y < g->y1; y++) {
      int wy = g->wy0 + y;
      const Cell *line = &g->cells[((wy >> 3) - g->gy0) * g->cols];
      for (int x = g->x0; x < g->x1;) {
        int wx = g->wx0 + x, n = 8 - (wx & 7);
        const Cell *c = &line[(wx >> 3) - g->gx0];
        if (n > g->x1 - x) n = g->x1 - x;
        if (c->data) {
          const uint8_t *p = c->data + ((c->attr & 64) ? 7 - (wy & 7) : wy & 7) * 2;
          int kind = cell_kind(wx, wy, c->tile, c->attr);
          for (int i = 0; i < n; i++) {
            int px = (wx + i) & 7, bit = (c->attr & 32) ? px : 7 - px, idx = (p[0] >> bit & 1) | (p[1] >> bit & 1) << 1;
            cls[y * w + x + i] = pixel_kind(kind, c->attr, idx, px, wy & 7);
#ifdef SD_GFX_CHECK
            gfx_entry[y * w + x + i] = (uint8_t)((c->attr & 7) * 4 + idx);
#endif
          }
        }
        x += n;
      }
    }
    for (int n = visible.count - 1; n >= 0; n--) {
      const Draw *d = &visible.draws[n];
      unsigned count = rom8(d->bank, d->descriptor + 32);
      for (int i = (int)count - 1; i >= 0; i--) {
        unsigned layout = d->descriptor + 35 + i * 3, attr = rom8(d->bank, layout + 2);
        int sy = d->y - camera_y + top + (int8_t)rom8(d->bank, layout) - 16, sx = d->x - camera_x + left + (int8_t)rom8(d->bank, layout + 1) - 8;
        if (sx + 8 <= gfx_x0 || sx >= gfx_x1 || (sx >= left && sx + 8 <= left + 160)) continue;
        for (int y = 0; y < 16; y++) {
          int yy = sy + y;
          if (yy < gfx_y0 || yy >= gfx_y1) continue;
          unsigned gr = d->graphics + 1 + i * 32 + ((attr & 64) ? 15 - y : y) * 2, lo = rom8(d->bank, gr), hi = rom8(d->bank, gr + 1);
          for (int x = 0; x < 8; x++) {
            int xx = sx + x, bit = (attr & 32) ? x : 7 - x, idx = (lo >> bit & 1) | (hi >> bit & 1) << 1;
            if (!idx || xx < gfx_x0 || xx >= gfx_x1 || (xx >= left && xx < left + 160)) continue;
            int bg = background_at(&gfx_grid, xx, yy);
            if (bg >= 0 && (bg & 3) && ((attr & 128) || (bg & 0x100))) continue;
            cls[yy * w + xx] = G_SPRITE;
#ifdef SD_GFX_CHECK
            gfx_entry[yy * w + xx] = (uint8_t)(32 + (attr & 7) * 4 + idx);
#endif
          }
        }
      }
    }
  }

  /* the middle: the hardware's tile map and sprites. behind[]: what a sprite needs to know of the background there */
  static uint8_t behind[144][160];
  const unsigned base = (lcdc & 8) ? 0x1C00 : 0x1800;
  const int x0 = drawn ? clamp(gfx_x0 - left, 0, 160) : 0, x1 = drawn ? clamp(gfx_x1 - left, 0, 160) : 160;
  const int y0 = drawn ? clamp(gfx_y0 - top, 0, lines) : 0, y1 = drawn ? clamp(gfx_y1 - top, 0, lines) : lines;
  memset(behind, 0, sizeof behind);
  for (int y = y0; y < y1; y++) {
    int wy = scroll_y + y;
    for (int x = x0; x < x1;) {
      int wx = scroll_x + x, n = 8 - (wx & 7);
      if (n > x1 - x) n = x1 - x;
      unsigned off = base + (wy >> 3 & 31) * 32 + (wx >> 3 & 31), tile = vram[off], attr = vram[off + 0x2000];
      const uint8_t *p = vram + tile_data(lcdc, tile, attr) + ((attr & 64) ? 7 - (wy & 7) : wy & 7) * 2;
      int kind = cell_kind(wx, wy, tile, attr);
      uint8_t *to = cls + (y + top) * w + left + x;
      for (int i = 0; i < n; i++) {
        int px = (wx + i) & 7, bit = (attr & 32) ? px : 7 - px, idx = (p[0] >> bit & 1) | (p[1] >> bit & 1) << 1;
        to[i] = pixel_kind(kind, attr, idx, px, wy & 7);
        behind[y][x + i] = (uint8_t)(idx | (attr & 128));
#ifdef SD_GFX_CHECK
        gfx_entry[(y + top) * w + left + x + i] = (uint8_t)((attr & 7) * 4 + idx);
#endif
      }
      x += n;
    }
  }
  {                                              /* LCDC says no sprites by now: the game has them off under its status bar */
    const int tall = (lcdc & 4) ? 16 : 8;
    for (int n = 39; n >= 0; n--) {              /* the first listed on top */
      int sy = gb_peek(0xFE00 + n * 4) - 16, sx = gb_peek(0xFE01 + n * 4) - 8; unsigned tile = (unsigned)gb_peek(0xFE02 + n * 4), attr = (unsigned)gb_peek(0xFE03 + n * 4);
      if (sx <= -8 || sx >= 160 || sy <= -16 || sy >= y1) continue;
      if (tall == 16) tile &= 0xFE;
      for (int y = 0; y < tall; y++) {
        int yy = sy + y;
        if (yy < y0 || yy >= y1) continue;
        const uint8_t *p = vram + ((attr & 8) ? 0x2000 : 0) + tile * 16 + ((attr & 64) ? tall - 1 - y : y) * 2;
        for (int x = 0; x < 8; x++) {
          int xx = sx + x, bit = (attr & 32) ? x : 7 - x, idx = (p[0] >> bit & 1) | (p[1] >> bit & 1) << 1;
          if (!idx || xx < x0 || xx >= x1) continue;
          unsigned bg = behind[yy][xx];
          if ((bg & 3) && ((attr & 128) || (bg & 128))) continue;
          cls[(yy + top) * w + left + xx] = G_SPRITE;
#ifdef SD_GFX_CHECK
          gfx_entry[(yy + top) * w + left + xx] = (uint8_t)(32 + (attr & 7) * 4 + idx);
#endif
        }
      }
    }
  }
  /* how bright the level is now: fades */
  int sum = 0, n = 0;
  for (int y = 2; y < 144; y += 4) for (int x = y >> 2 & 3; x < w; x += 4) {
    if (cls[y * w + x] == G_ALONE) continue;
    unsigned c = pic[y * w + x];
    sum += (int)((c >> 11) * 77 + (c >> 6 & 31) * 151 + (c & 31) * 28) >> 5; n++;
  }
  head[8] = n ? sum / n : 0;
}

/** GRAPHICS' effects on or off, between frames. The scroll's hooks run while they're on, as for WIDE VIEW. */
void gb_gfx_set(int on) {
  on = on != 0;
  if (on == gfx_on) return;
  int hooked = view_w > 160;
  gfx_on = on; gfx_len = 0; memset(room_seen, 0, sizeof room_seen);
  if (on && !hooked) gb_wide_reset();
  hook_set(on || hooked);
}
/** The newest picture's packet, or NULL. */
const uint8_t *gb_gfx_pack(int *n) { *n = gfx_len; return gfx_len ? gfx_pack.b : NULL; }
/** After gb_wide_frame gave w (0: the real picture alone). */
void gb_gfx_frame(const uint16_t *native, const uint16_t *wide, int w) {
  if (!gfx_on) return;
  gfx_frame(w ? wide : native, w ? w : 160, w && gfx_drawn);
}
#ifdef SD_GFX_CHECK
/** The picture against what the packet says it's made of: out = field, pixels compared, pixels of another colour, then a count of each kind. */
void gb_gfx_check(const uint16_t *pic, int *out) {
  int w = gfx_pack.i[1]; uint16_t col[64];
  for (int i = 0; i < 64; i++) { const uint8_t *p = gb_cgbpal(i >> 5) + (i & 31) * 2; col[i] = (uint16_t)color_of(p[0] | p[1] << 8); }
  memset(out, 0, 12 * sizeof(int)); out[0] = gfx_pack.i[3];
  for (int i = 0; i < w * 144; i++) {
    out[3 + (gfx_pack.b[GFX_HEAD + i] >> 4)]++;
    if (gfx_entry[i] == 255) continue;
    out[1]++; out[2] += pic[i] != col[gfx_entry[i]];
  }
}
#endif
