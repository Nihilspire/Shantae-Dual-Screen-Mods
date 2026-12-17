/* linkhost.c - desktop test for the 3DS Link screen: loads the ROM and a driver save state in the desktop core, runs
 * frames with link_work() every frame (as the 3DS frontend does), applies taps, and writes the Link screen as a PPM.
 *   linkhost ROM STATE OUT.ppm [frames] [script] [select 0|1]
 * script: ";"-separated steps, each "t:X,Y" (tap), "p:BITS:N" (hold Game Boy pad bits for N frames), "r:N" (run N
 * frames), "P:ADDR,VAL" (poke, hex), "W:N" (the Link screen's per-frame work N times, no game frame), "S:A,B" (swap object
 * nodes A and B). TEXT=1 prints every drawing's strings (a "DRAW" line, then "T x y colour size |text|" per string; the
 * colour is an index of COL). The picture uses
 * the ROM's font and the game's graphics: keep it out of chat.
 * The menu (0.26, as main.c, over slots.c's files at SLOTS=base, default /tmp/linkhost/shantae): "g:1" taps the gear,
 * "m:X,Y" taps the menu, "K:N" a menu button (MKEY_*: 0 up 1 down 2 left 3 right 4 A), "b:1" is B, "C:MS" moves the menu's
 * clock on, "q:s" / "q:l" are L+X / L+Y. While it's open, each step draws it ("DRAW MENU" with TEXT=1). NOW=seconds sets
 * the clock TODAY counts from, VIEW=268 WIDE VIEW's width.
 * 0.28: each tap prints "tap X,Y -> result" and one that asks for the menu opens it (the quiet screen and the shop card
 * have no gear); TEXT=1 prints an "INFO ..." line after each drawing (link_info: the view, FF, the tour's card, the
 * shop's entry, the logo's box). "f:N" is link_ff(N) (2 toggles), "F:N" FF's button held (1) or not, "o:N" link_tour(N)
 * (1 starts it as APP TOUR, 0 ends it as SKIP). The tour never starts by itself unless TOUR=1 (the older tests run long
 * enough for it). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/stat.h>
#include "../gbcore.h"
#include "linkscr.h"
#include "slots.h"

/* what the desktop core build expects from its frontend (drive.c has the real tracers) */
void gb_log(const char *m) { (void)m; }
int gbx_trace_on, gbx_pctrace_on;
void gbx_pctrace(unsigned pc, unsigned bank, unsigned op, unsigned a, unsigned hl, unsigned de) {}
void gbx_trace_write(unsigned a, unsigned v, unsigned pc, unsigned bank, unsigned hl, unsigned sp) {}

static int peek(unsigned a) { return gb_peek(a); }
static int wram(unsigned b, unsigned o) { return gb_wram(b, o); }
static int vram(unsigned b, unsigned o) { return gb_vram(b, o); }
static int16_t snd[16384];
static LinkIn in;
static uint16_t top[400 * 240];
static long nf;
static LinkMenu menu;
static int menuOn;
static void textOut(const char *s, int x, int y, int c, int size) { printf("T %d %d %d %d |%s|\n", x, y, c, size, s); }
/* TEXT=1: each drawing prints a "DRAW" line, then its strings (an unchanged page draws nothing, so its block is empty:
   what's on screen is the last block with strings) */
static int textOn;
/* STANDIN=1 (0.26): menu pictures safe to share: the slots' pictures a gradient, and every string a bar of its colour
   (each character a 6 x 7 block) instead of the ROM's font. linkscr.c's COL, as RGB565: */
static int standin, nbar;
static struct { int x, y, c, size; char s[48]; } bar[256];
static const uint16_t BARCOL[] = { 0x0823, 0x1865, 0x594F, 0xFF0E, 0xFF9C, 0x8BD3, 0xCDDB, 0xFE09, 0x7F13, 0xE2C9, 0xFACF, 0x5989,
                                   0x7F1F, 0xB39D, 0x6EDE, 0x38CB, 0x0000, 0x28C7, 0x1043, 0x9BD7, 0x3949, 0x7146 };
static void barHook(const char *s, int x, int y, int c, int size) {
    if (textOn) textOut(s, x, y, c, size);
    if (nbar < 256) { bar[nbar].x = x; bar[nbar].y = y; bar[nbar].c = c; bar[nbar].size = size; snprintf(bar[nbar].s, sizeof bar[nbar].s, "%s", s); nbar++; }
}
static void standinBars(uint16_t *fb) {                        /* over the glyphs: a block per character, spaces left clear */
    for (int b = 0; b < nbar; b++) {
        const int z = bar[b].size; const uint16_t ink = BARCOL[bar[b].c % 22];
        for (int i = 0; bar[b].s[i]; i++) {
            const int x0 = bar[b].x + i * 8 * z, y0 = bar[b].y;
            uint16_t bg = ink; int seen = 0;                   /* the cell's background: a pixel that isn't the ink */
            for (int y = y0; y < y0 + 8 * z && !seen; y++) for (int x = x0; x < x0 + 8 * z && !seen; x++)
                if (x >= 0 && x < LINK_W && y >= 0 && y < LINK_H && fb[y * LINK_W + x] != ink) { bg = fb[y * LINK_W + x]; seen = 1; }
            for (int y = y0; y < y0 + 8 * z; y++) for (int x = x0; x < x0 + 8 * z; x++) {
                if (x < 0 || x >= LINK_W || y < 0 || y >= LINK_H) continue;
                const int on = bar[b].s[i] != ' ' && x - x0 < 6 * z && y - y0 >= z;   /* 6 x 7 of the 8 x 8 cell */
                fb[y * LINK_W + x] = on ? ink : bg;
            }
        }
    }
}
static void draw(uint16_t *fb, LinkIn *in) {
    if (menuOn) {                                              /* the menu instead of the page while it's open */
        if (textOn) printf("DRAW MENU\n");
        if (textOn || standin) link_text_hook = standin ? barHook : textOut;
        nbar = 0;
        link_menu_draw(fb, &menu);
        if (standin) standinBars(fb);
    } else {                                                   /* 0.28: STANDIN=1 here too (crop to the app's own parts: the page
                                                                  keeps the ROM's icons, logo and map) */
        if (textOn) printf("DRAW\n");
        if (textOn || standin) link_text_hook = standin ? barHook : textOut;
        nbar = 0;
        const int drew = link_draw(fb, in);
        if (standin && drew) standinBars(fb);
        if (textOn) { static char ib[1024]; link_info(ib, sizeof ib); printf("INFO drew=%d %s\n", drew, ib); }
    }
    link_text_hook = NULL;
}
static int64_t mtimeOf(const char *p) { struct stat s; return stat(p, &s) ? 0 : (int64_t)s.st_mtime; }
/* as main.c: the gear opens the menu (the picture saves get, then the slots), and what a press returns is done */
static void menuOpen(void) {
    int w, h, fr; const uint16_t *p = gb_frame(&w, &h, &fr);
    static uint16_t grad[288 * 144];                           /* STANDIN: a gradient in the game picture's shape instead */
    if (standin && w <= 288 && h <= 144) {
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) grad[y * w + x] = (uint16_t)((x * 31 / w) << 11 | (y * 63 / h) << 5 | 20);
        p = grad;
    }
    menu.shapeW = slots_grab(p, w, h);
    if (getenv("FRAME")) {                                     /* FRAME=out.ppm: the frame the picture was made from, whole */
        FILE *ff = fopen(getenv("FRAME"), "wb");
        if (ff) { fprintf(ff, "P6 %d %d 255\n", w, h); for (int i = 0; i < w * h; i++) { uint16_t c = p[i]; fputc(c >> 11, ff); fputc((c >> 5) & 63, ff); fputc(c & 31, ff); } fclose(ff); }
    }
    slots_read(&menu); menuOn = 1;
    printf("menu open: picture %d wide, slots %d%d%d%d\n", menu.shapeW, menu.have[0], menu.have[1], menu.have[2], menu.have[3]);
}
static void menuAct(int act) {
    if (act == MENU_OLD3DS) link_old3ds(!link_old3ds(-1));
    if (act == MENU_FRAMESKIP) link_frameskip(!link_frameskip(-1));
    if (act == MENU_WIDE) link_wide(!link_wide(-1));
    if (act == MENU_CPAD) link_cpad(!link_cpad(-1));
    if (act >= MENU_LOAD) {
        int ok = slots_load(act - MENU_LOAD); link_menu_done(act, ok);
        printf("load slot %d: %s\n", act - MENU_LOAD + 1, ok ? "ok" : "failed");
        if (ok) menuOn = 0;
    } else if (act >= MENU_SAVE) {
        int ok = slots_save(act - MENU_SAVE, link_place(&in), menu.now); link_menu_done(act, ok); slots_read(&menu);
        printf("save slot %d: %s\n", act - MENU_SAVE + 1, ok ? "ok" : "failed");
    } else if (act == MENU_RESUME || act == MENU_QUIT) menuOn = 0;
}
static void frames(int n, unsigned pad) {
    for (int i = 0; i < n; i++) { gb_set_pad(pad | link_dance_pad()); gb_run(); gb_audio(snd, 16384); link_work(&in); if (++nf % 10 == 0) link_border(top, &in); }   /* as main.c */
    gb_set_pad(0);
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: linkhost ROM STATE OUT.ppm [frames] [script] [select]\n"); return 1; }
    FILE *f = fopen(argv[1], "rb"); if (!f) return 1;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *rom = malloc(n); if (fread(rom, 1, n, f) != (size_t)n) return 1; fclose(f);
    size_t romLen = (size_t)n;
    if (!link_init(rom, romLen)) { fprintf(stderr, "no font\n"); return 1; }
    gb_init(".", "/tmp");
    if (gb_load(argv[1])) { fprintf(stderr, "load failed\n"); return 1; }
    f = fopen(argv[2], "rb"); if (!f) return 1;
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    void *st = malloc(n); if (fread(st, 1, n, f) != (size_t)n) return 1; fclose(f);
    if (!gb_state_load(st, n)) { fprintf(stderr, "state failed\n"); return 1; }
    menu.n3ds = !getenv("O3DS");                               /* O3DS=1: the menu as on an old 3DS */
    if (getenv("MS")) {                                        /* MS=drawn,gb,top,link,max: the timing line (tenths of a ms) */
        int v[5] = { 0 }; sscanf(getenv("MS"), "%d,%d,%d,%d,%d", v, v + 1, v + 2, v + 3, v + 4);
        menu.drawn = v[0]; menu.msGb = v[1]; menu.msTop = v[2]; menu.msLink = v[3]; menu.msMax = v[4];
    }
    if (getenv("PREFS")) {                                     /* PREFS=file: a settings file to load (and save back) */
        static uint8_t pb[256]; FILE *pf = fopen(getenv("PREFS"), "rb");
        if (pf) { size_t pn = fread(pb, 1, sizeof pb, pf); fclose(pf); link_prefs_load(pb, pn); printf("prefs %zu bytes: old3ds %d borders %d cpad %d\n", pn, link_old3ds(-1), link_borders(-1), link_cpad(-1)); }
    }
    if (getenv("MONS")) {                                      /* MONS=file: the monsters met to start from */
        static uint8_t mb[LINK_MONSTERS_MAX]; FILE *mf = fopen(getenv("MONS"), "rb");
        if (mf) { size_t mn = fread(mb, 1, sizeof mb, mf); fclose(mf); link_monsters_load(mb, mn); }
    }
    LinkIn i0 = { peek, wram, vram, gb_cgbpal, rom, romLen, 0, 60, 0 };
    in = i0;
    if (!getenv("TOUR")) link_tour(2);                         /* 0.28: TOUR=1, the first tour as on a new install */
    slots_init(getenv("SLOTS") ? getenv("SLOTS") : "/tmp/linkhost/shantae");
    slots_mtime = mtimeOf;
    menu.now = getenv("NOW") ? strtoll(getenv("NOW"), NULL, 10) : (int64_t)time(NULL);
    menu.ms = 1000; menu.fps = 60;
    standin = getenv("STANDIN") != NULL;
    if (getenv("VIEW")) gb_view(atoi(getenv("VIEW")), 144);   /* VIEW=268: WIDE VIEW, as on a New 3DS */
    static uint16_t fb[LINK_W * LINK_H];
    frames(argc > 4 ? atoi(argv[4]) : 10, 0);
    if (argc > 6) in.buttons = (unsigned)atoi(argv[6]) << 2;
    textOn = getenv("TEXT") != NULL;
    draw(fb, &in);
    if (argc > 5 && argv[5][0]) {
        for (char *p = argv[5]; *p; ) {
            if (p[0] == 't' && p[1] == ':') {
                int x = atoi(p + 2), y = atoi(strchr(p, ',') + 1), r = link_tap(x, y, &in);
                printf("tap %d,%d -> %d\n", x, y, r);
                if (r >= 0) { gb_poke(0xCA84, r); printf("equip %d\n", r); }
                if (r == LINK_TAP_MENU) menuOpen();                  /* 0.28: as main.c (the quiet screen's and shop's taps) */
            } else if (p[0] == 'f' && p[1] == ':') { printf("ff %d\n", link_ff(atoi(p + 2)));
            } else if (p[0] == 'F' && p[1] == ':') { in.ff = (unsigned)atoi(p + 2);
            } else if (p[0] == 'o' && p[1] == ':') { printf("tour %d\n", link_tour(atoi(p + 2)));
            } else if (p[0] == 'p' && p[1] == ':') {
                unsigned bits = strtoul(p + 2, NULL, 10); int k = atoi(strchr(p + 2, ':') + 1); frames(k, bits);
            } else if (p[0] == 'r' && p[1] == ':') frames(atoi(p + 2), 0);
            else if (p[0] == 'w' && p[1] == ':') {                 /* w:X0,Y0,X1,Y1: a pen stroke (the ending card's signature) */
                int v[4] = { 0 }; char *q = p + 2;
                for (int j = 0; j < 4; j++) { v[j] = atoi(q); q = strchr(q, ','); if (!q) break; q++; }
                link_pen(v[0], v[1]); link_pen(v[2], v[3]); link_pen(-1, -1);
            } else if (p[0] == 'g' && p[1] == ':') {                 /* g:1: the gear (0.26: opens the menu as main.c) */
                int r = link_tap(310, 8, &in);
                if (r == LINK_TAP_MENU) menuOpen();
            } else if (p[0] == 'm' && p[1] == ':') {                 /* m:X,Y: a tap on the gear's menu */
                int r = link_menu_tap(atoi(p + 2), atoi(strchr(p, ',') + 1), &menu);
                printf("menu tap %d,%d -> %d focus %d (old3ds %d frameskip %d wide %d cpad %d)\n", atoi(p + 2), atoi(strchr(p, ',') + 1), r, link_menu_focus(), link_old3ds(-1), link_frameskip(-1), link_wide(-1), link_cpad(-1));
                menuAct(r);
            } else if (p[0] == 'K' && p[1] == ':') {                 /* K:N: a menu button (MKEY_*) */
                int r = link_menu_key(atoi(p + 2), &menu);
                printf("menu key %d -> %d focus %d\n", atoi(p + 2), r, link_menu_focus());
                menuAct(r);
            } else if (p[0] == 'b' && p[1] == ':') {                 /* b:1: B on the menu */
                int r = link_menu_back(); printf("back -> %d\n", r);
                if (!r) menuOn = 0;
            } else if (p[0] == 'C' && p[1] == ':') {                 /* C:MS: the menu's clock on by MS milliseconds */
                menu.ms += (uint32_t)atoi(p + 2); int r = link_menu_poll(&menu);
                printf("clock +%d -> %d\n", atoi(p + 2), r);
            } else if (p[0] == 'q' && p[1] == ':') {                 /* q:s / q:l: L+X / L+Y, as main.c */
                if (p[2] == 's') { int ok = slots_quick_save(); link_note(ok ? "QUICK SAVED" : "SAVE FAILED"); printf("quick save: %d\n", ok); }
                else { int r = slots_quick_load(); link_note(r > 0 ? "QUICK LOADED" : r < 0 ? "NO QUICK SAVE YET" : "LOAD FAILED"); printf("quick load: %d\n", r); }
            } else if (p[0] == 'k' && p[1] == ':') {                 /* k:N: 3DS button N (KEY3_*) pressed on the menu */
                printf("listening %d, button %d ->", link_menu_listening(), atoi(p + 2)); link_menu_bind(atoi(p + 2));
                for (int a = 0; a < ACT_N; a++) printf(" %d", link_key(a));
                printf("\n");
            } else if (p[0] == 'P' && p[1] == ':') {                 /* P:ADDR,VAL (hex): a poke between frames; D000-DFFF goes to WRAM
                                                                        bank 3 (the object nodes) whatever SVBK is (0.20: a made-up object) */
                unsigned a = (unsigned)strtoul(p + 2, NULL, 16), v = (unsigned)strtoul(strchr(p, ',') + 1, NULL, 16), sv = (unsigned)gb_peek(0xFF70);
                if (a >= 0xD000 && a < 0xE000) gb_poke(0xFF70, (sv & 0xF8) | 3);
                gb_poke(a, v);
                if (a >= 0xD000 && a < 0xE000) gb_poke(0xFF70, sv);
            } else if (p[0] == 'S' && p[1] == ':') {                 /* S:A,B: object nodes A and B swapped (0.23: a boss in another slot) */
                int na = atoi(p + 2), nb = atoi(strchr(p, ',') + 1); unsigned sv = (unsigned)gb_peek(0xFF70);
                gb_poke(0xFF70, (sv & 0xF8) | 3);
                for (int k = 0; k < 0x7E; k++) {
                    unsigned ad = 0xD000 + na * 0x7E + k, bd = 0xD000 + nb * 0x7E + k; int va = gb_peek(ad), vb = gb_peek(bd);
                    gb_poke(ad, vb); gb_poke(bd, va);
                }
                gb_poke(0xFF70, sv);
            } else if (p[0] == 'W' && p[1] == ':') {                 /* W:N: link_work N times with no game frame (sees a P: object
                                                                        before the game runs it) */
                for (int j = atoi(p + 2); j > 0; j--) { link_work(&in); if (++nf % 10 == 0) link_border(top, &in); }
            } else if (p[0] == 'd' && p[1] == ':') {                 /* d:DX,DY,N: drag by (DX, DY) per frame for N frames */
                int dx = atoi(p + 2), dy = atoi(strchr(p, ',') + 1), k = atoi(strchr(strchr(p, ',') + 1, ',') + 1);
                for (int j = 0; j < k; j++) { link_drag(dx, dy, &in); frames(1, 0); }
            }
            draw(fb, &in);
            p = strchr(p, ';'); if (!p) break; p++;
        }
    }
    draw(fb, &in);
    /* for the tests: the player's cel bank (node 0 +$2E: after a transformation dance, Monkey 60, Elephant 6F, Spider 77,
       Harpy 70), and the monsters met (MONS=file also loads and saves them) */
    { static uint8_t mb[LINK_MONSTERS_MAX]; size_t mn = link_monsters_save(mb, sizeof mb); int met = 0;
      if (mn) for (int i = 0; i < 46; i++) met += mb[4 + i];
      printf("cel bank %02X, hearts %d, %s, %s %d monsters\n", gb_wram(3, 0x2E), gb_peek(0xCA80), link_place(&in), mn ? "new:" : "none new,", met);
      if (mn && getenv("MONS")) { FILE *mf = fopen(getenv("MONS"), "wb"); if (mf) { fwrite(mb, 1, mn, mf); fclose(mf); } } }
    f = fopen(argv[3], "wb");
    fprintf(f, "P6 %d %d 255\n", LINK_W, LINK_H);
    for (int i = 0; i < LINK_W * LINK_H; i++) {
        uint16_t c = fb[i];
        fputc((c >> 11) << 3, f); fputc(((c >> 5) & 63) << 2, f); fputc((c & 31) << 3, f);
    }
    fclose(f);
    if (getenv("TOP")) {                                       /* TOP=out.ppm: the top screen, borders + game at 1.5x */
        link_border(top, &in);
        int w, h, fr; const uint16_t *pic = gb_frame(&w, &h, &fr);
        for (int y = 0; y < 216; y++) for (int x = 0; x < 240; x++) top[(12 + y) * 400 + 80 + x] = pic[(y * 2 / 3) * w + x * 2 / 3];
        f = fopen(getenv("TOP"), "wb");
        fprintf(f, "P6 400 240 255\n");
        for (int i = 0; i < 400 * 240; i++) { uint16_t c = top[i]; fputc((c >> 11) << 3, f); fputc(((c >> 5) & 63) << 2, f); fputc((c & 31) << 3, f); }
        fclose(f);
    }
    if (getenv("MENU")) {                                      /* MENU=out.ppm: the gear's menu as it is (0.26: opened if it isn't) */
        if (!menuOn) { link_tap(310, 8, &in); menuOpen(); }
        draw(fb, &in);
        f = fopen(getenv("MENU"), "wb");
        fprintf(f, "P6 %d %d 255\n", LINK_W, LINK_H);
        for (int i = 0; i < LINK_W * LINK_H; i++) { uint16_t c = fb[i]; fputc((c >> 11) << 3, f); fputc(((c >> 5) & 63) << 2, f); fputc((c & 31) << 3, f); }
        fclose(f);
    }
    if (getenv("PREFS")) {
        static uint8_t pb[256]; size_t pn = link_prefs_save(pb, sizeof pb); FILE *pf = pn ? fopen(getenv("PREFS"), "wb") : NULL;
        if (pf) { fwrite(pb, 1, pn, pf); fclose(pf); printf("prefs saved %zu bytes\n", pn); }
    }
    { static uint8_t hb[4096]; size_t hn = link_hall_take(hb, sizeof hb); if (hn) printf("ending card saved: %zu bytes, %.10s %.5s\n", hn, hb + 4, hb + 16); }
    printf("CA84=%02X state=%02X map=%s zoom=%d\n", gb_peek(0xCA84), gb_peek(0xC39D), map_status(), map_zoom_level());
    { extern int map_objects(char *, int); static char ob[4096]; int k = map_objects(ob, sizeof ob); if (k) printf("objects %d\n%s", k, ob); }
    return 0;
}
