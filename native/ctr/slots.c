/* slots.c - the save state files of Shantae Dual 3DS (0.26): see slots.h.
 *   shantae.stN   the state (gb_state_save), N = 1-4. st1-st3 are 0.1-0.25's slots and keep working.
 *   shantae.thN   0.26 "SDT2": the time saved (int64, seconds as time()), the picture's width and height (uint16), the place
 *                 (24 bytes), then the picture, RGB565 little-endian, width x height (width 0: no picture).
 *                 0.11-0.25 "SDT1": the place (24 bytes) and an 80 x 72 picture (every other pixel), shown at a third.
 *   shantae.stq   the quick state (L+X / L+Y), no picture. 0.1-0.25's L+X wrote slot 1 instead. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../gbcore.h"
#include "slots.h"

int64_t (*slots_mtime)(const char *path);
static char BASE[300];
static uint16_t thumbs[MENU_SLOTS][THUMB_WMAX * THUMB_H], grab[THUMB_WMAX * THUMB_H];
static int grabW;

void slots_init(const char *base) { snprintf(BASE, sizeof BASE, "%s", base); }
static void slotPath(char *p, size_t n, const char *ext, int i) { snprintf(p, n, "%s.%s%d", BASE, ext, i + 1); }

static void *readAll(const char *p, size_t *n) {
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long len = ftell(f); fseek(f, 0, SEEK_SET);
    void *b = len > 0 ? malloc((size_t)len) : NULL;
    if (b && fread(b, 1, (size_t)len, f) != (size_t)len) { free(b); b = NULL; }
    fclose(f); *n = b ? (size_t)len : 0; return b;
}

int slots_grab(const uint16_t *pic, int w, int h) {
    grabW = 0;
    if (!pic || w < 3 || h < THUMB_H * 3) return 0;
    int tw = w / 3; if (tw > THUMB_WMAX) tw = THUMB_WMAX;
    for (int y = 0; y < THUMB_H; y++) for (int x = 0; x < tw; x++) {
        int r = 0, g = 0, b = 0;
        for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) {
            uint16_t c = pic[(y * 3 + j) * w + x * 3 + k];
            r += c >> 11; g += (c >> 5) & 63; b += c & 31;
        }
        grab[y * tw + x] = (uint16_t)((r / 9) << 11 | (g / 9) << 5 | (b / 9));
    }
    return grabW = tw;
}

void slots_read(LinkMenu *m) {
    for (int i = 0; i < MENU_SLOTS; i++) {
        char p[340]; FILE *f;
        slotPath(p, sizeof p, "st", i);
        m->have[i] = (f = fopen(p, "rb")) != NULL; if (f) fclose(f);
        m->thumb[i] = NULL; m->thumbW[i] = 0; m->when[i] = 0; m->place[i][0] = 0;
        if (!m->have[i]) continue;
        if (slots_mtime) m->when[i] = slots_mtime(p);           /* until the picture's own time says otherwise */
        slotPath(p, sizeof p, "th", i);
        size_t n; uint8_t *b = readAll(p, &n);
        if (b && n >= 40 && !memcmp(b, "SDT2", 4)) {
            int64_t t; uint16_t w, h;
            memcpy(&t, b + 4, 8); memcpy(&w, b + 12, 2); memcpy(&h, b + 14, 2);
            if (t) m->when[i] = t;
            memcpy(m->place[i], b + 16, 24); m->place[i][23] = 0;
            if (w && w <= THUMB_WMAX && h == THUMB_H && n == 40 + (size_t)w * h * 2) {
                memcpy(thumbs[i], b + 40, (size_t)w * h * 2); m->thumb[i] = thumbs[i]; m->thumbW[i] = w;
            }
        } else if (b && n == 4 + 24 + 80 * 72 * 2 && !memcmp(b, "SDT1", 4)) {
            memcpy(m->place[i], b + 4, 24); m->place[i][23] = 0;
            const uint8_t *src = b + 28;                        /* 80 x 72 -> 53 x 48: the nearest of every 1.5 */
            for (int y = 0; y < THUMB_H; y++) for (int x = 0; x < 53; x++) memcpy(&thumbs[i][y * 53 + x], src + ((y * 3 / 2) * 80 + x * 3 / 2) * 2, 2);
            m->thumb[i] = thumbs[i]; m->thumbW[i] = 53;
        }
        free(b);
    }
}

/* the state through a .tmp renamed over the old one, so a write that fails leaves the slot as it was */
static int writeState(const char *p) {
    size_t n = gb_state_size(); void *b = n ? malloc(n) : NULL; int ok = 0;
    if (b && gb_state_save(b, n)) {
        char tmp[350]; snprintf(tmp, sizeof tmp, "%s.tmp", p);
        FILE *f = fopen(tmp, "wb");
        if (f) { ok = fwrite(b, 1, n, f) == n; if (fclose(f)) ok = 0; }
        if (ok) ok = rename(tmp, p) == 0;                      /* libctru's rename replaces the old file, as POSIX's */
        if (!ok) remove(tmp);
    }
    free(b); return ok;
}
static int readState(const char *p) {
    size_t n; void *b = readAll(p, &n);
    int ok = b && gb_state_load(b, n);
    free(b); return ok;
}

int slots_save(int i, const char *place, int64_t now) {
    if (i < 0 || i >= MENU_SLOTS) return 0;
    char p[340]; slotPath(p, sizeof p, "st", i);
    if (!writeState(p)) return 0;
    slotPath(p, sizeof p, "th", i);
    remove(p);                                                  /* never the old picture beside the new state */
    uint8_t hd[40] = { 'S', 'D', 'T', '2' }; uint16_t w = (uint16_t)grabW, h = THUMB_H;
    memcpy(hd + 4, &now, 8); memcpy(hd + 12, &w, 2); memcpy(hd + 14, &h, 2);
    snprintf((char *)hd + 16, 24, "%s", place ? place : "");
    FILE *f = fopen(p, "wb");
    if (f) {                                                    /* no picture file: the card shows Shantae, dimmed */
        int ok = fwrite(hd, 1, sizeof hd, f) == sizeof hd && (!w || fwrite(grab, 2, (size_t)w * h, f) == (size_t)w * h);
        if (fclose(f) || !ok) remove(p);
    }
    return 1;
}
int slots_load(int i) {
    if (i < 0 || i >= MENU_SLOTS) return 0;
    char p[340]; slotPath(p, sizeof p, "st", i);
    return readState(p);
}
int slots_quick_save(void) { char p[340]; snprintf(p, sizeof p, "%s.stq", BASE); return writeState(p); }
int slots_quick_load(void) {
    char p[340]; snprintf(p, sizeof p, "%s.stq", BASE);
    FILE *f = fopen(p, "rb"); if (!f) return -1;
    fclose(f);
    return readState(p);
}
