/* main.c - Shantae Dual 3DS (alpha): the patched gambatte core (gbcore.c) on the top screen, the Link screen
 * (linkscr.c) on the bottom touch screen. libctru only (no citro): both screens are RGB565 framebuffers.
 *
 * The player's ROM (Shantae (USA), CRC32 E994B59B) goes in the same folder as the .3dsx: shantae.gbc, or any .gbc that
 * is Shantae (USA). sdmc:/3ds/shantae-dual/shantae.gbc (0.1-0.4) still works. The battery save, states, settings and
 * monsters met are written next to the ROM. Nothing from the game ships in the .3dsx.
 *
 * Controls: D-pad, A, B, Start, Select as on the Game Boy. R held: fast-forward (3x, no sound); 0.28: FF in the Link
 * screen's tab bar keeps it on until tapped again. A, B, Start, Select and
 * fast-forward can be moved to other buttons on the menu's SETTINGS page. L+X / L+Y: quick save / load (0.26: a state of
 * their own, not slot 1). Start+Select: save and quit. Touch: the Link screen (tabs, tap an item to equip it); the gear in
 * its top right corner pauses and opens the menu (RESUME, SAVE STATES: slots 1-4 with pictures, SETTINGS, APP TOUR, QUIT).
 * 0.28: while the Link screen shows the game's logo (the quiet screen) or a shop's card, a tap anywhere but FF opens it. */
#include <3ds.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <dirent.h>
#include <time.h>
#include "../gbcore.h"
#include "linkscr.h"
#include "slots.h"
#ifdef CTR_TEST
#include "test_script.h"     /* written by native/ctr/test/build_test.sh: #define TEST_SCRIPT {...}, {...} */
#endif

#define OLD_DIR "sdmc:/3ds/shantae-dual"  /* where 0.1-0.4 looked */
#define ROM_CRC 0xE994B59Bu
static char ROMDIR[256], ROM[320], SRM[320], STATE[320], MONS[320], PREFS[320], HALL[320];   /* set by findRom() */
#define BTN(x) (1u << (x))           /* libretro joypad ids: B 0, SELECT 2, START 3, UP 4, DOWN 5, LEFT 6, RIGHT 7, A 8 */
/* the 3DS buttons in linkscr.h's KEY3_* order (ZL and ZR: New 3DS only) */
static const u32 KEY3[KEY3_N] = { KEY_A, KEY_B, KEY_X, KEY_Y, KEY_L, KEY_R, KEY_ZL, KEY_ZR, KEY_START, KEY_SELECT };

void gb_log(const char *m) { (void)m; }
/* the core's write/opcode tracers exist only in the desktop build (GBX_TRACE); nothing to provide here */

static int peek(unsigned a) { return gb_peek(a); }
static int wram(unsigned b, unsigned o) { return gb_wram(b, o); }
static int vram(unsigned b, unsigned o) { return gb_vram(b, o); }

/* ------------------------------------------------------------------ screens */
/* 3DS framebuffers are stored rotated: pixel (x, y) of a 400x240 / 320x240 screen at fb[x * 240 + 239 - y]. */
static void drawTop(const uint16_t *gb, int w, int h) {
    /* source columns for the 1.5x scale, worked out when the width changes: the ARM11 has no divide instruction */
    static int colOf[400], tw = -1;
    const int cols = w > 160 ? 400 : 240;                           /* WIDE VIEW fills the screen, cropping what's over at each side */
    if (tw != w) {
        const int crop = w > 160 ? (w * 3 / 2 - 400) / 2 : 0;
        for (int x = 0; x < cols; x++) colOf[x] = (x + crop) * 2 / 3;
        tw = w;
    }
    uint16_t *fb = (uint16_t *)gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL);
    const int ox = (400 - cols) / 2, oy = (240 - 216) / 2;          /* 160x144 at 1.5x = 240x216, centred */
    for (int x = 0; x < cols; x++) {
        const uint16_t *col = gb + colOf[x];
        uint16_t *dst = fb + (ox + x) * 240 + 239 - oy;
        if (x && colOf[x] == colOf[x - 1]) { memcpy(dst - 215, dst - 240 - 215, 216 * 2); continue; }   /* every third column repeats */
        /* rows: line y shows source line y * 2 / 3, so each three lines are two source lines a, a, b */
        for (int g = 0; g < 72; g++, dst -= 3, col += 2 * w) {
            const uint16_t a = col[0];
            dst[0] = a; dst[-1] = a; dst[-2] = col[w];
        }
    }
    (void)h;
}
/* the borders (linkscr.c link_border, 400x240 row-major) as the top screen's buffers store them, rotated. 0.24 keeps this ready
 * (rotating the 96,000 pixels into each buffer on the first visible frame of a one-screen room or a menu cost it a refresh):
 * showing the borders is a copy, and the game is drawn over the middle after */
static uint16_t borderFb[400 * 240];
static int borderFbOk;
static void rotateBorder(const uint16_t *b) {                      /* in 16 x 16 blocks: a row and a column of cache lines at a time */
    for (int xb = 0; xb < 400; xb += 16) for (int yb = 0; yb < 240; yb += 16)
        for (int y = yb; y < yb + 16; y++) {
            const uint16_t *src = b + y * 400;
            for (int x = xb; x < xb + 16; x++) borderFb[x * 240 + 239 - y] = src[x];
        }
    borderFbOk = 1;
}
static void drawBorder(void) { memcpy(gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), borderFb, sizeof borderFb); }
/* is the picture one colour (sampled)? The black between areas (wide.c cannot_be_wide, 0.52) stays the wide picture */
static int oneColour(const uint16_t *p, int n) { for (int i = 1; i < n; i += 211) if (p[i] != p[0]) return 0; return 1; }
static void clearTop(void) {
    for (int i = 0; i < 2; i++) {
        memset(gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), 0, 400 * 240 * 2);
        gfxFlushBuffers(); gfxSwapBuffers();
    }
}
static int bottomDrawn;                                            /* the bottom screen changed since the last flush */
static void drawBottom(const uint16_t *link) {
    uint16_t *fb = (uint16_t *)gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL);
    for (int x = 0; x < LINK_W; x++) {
        uint16_t *dst = fb + x * 240 + 239;
        for (int y = 0; y < LINK_H; y++) dst[-y] = link[y * LINK_W + x];
    }
    bottomDrawn = 1;
}
/* gfxFlushBuffers flushes both screens every frame; the bottom one only changes 6 times a second */
static void flushScreens(void) {
    GSPGPU_FlushDataCache(gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), 400 * 240 * 2);
    if (bottomDrawn) { GSPGPU_FlushDataCache(gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL), 320 * 240 * 2); bottomDrawn = 0; }
}

/* ------------------------------------------------------------------ sound (NDSP; silent when the DSP firmware is missing) */
#define NBUF 4
#define BUFSAMP 2048                          /* stereo frames per buffer, ~62 ms at 32768 Hz */
static ndspWaveBuf wb[NBUF];
static int16_t *sbuf; static int sfill, scur, haveSound;
static void soundInit(double rate) {
    if (R_FAILED(ndspInit())) return;
    ndspSetOutputMode(NDSP_OUTPUT_STEREO);
    ndspChnSetInterp(0, NDSP_INTERP_LINEAR);
    ndspChnSetRate(0, (float)rate);
    ndspChnSetFormat(0, NDSP_FORMAT_STEREO_PCM16);
    sbuf = (int16_t *)linearAlloc(NBUF * BUFSAMP * 4);
    if (!sbuf) { ndspExit(); return; }
    memset(wb, 0, sizeof wb);
    for (int i = 0; i < NBUF; i++) { wb[i].data_vaddr = sbuf + i * BUFSAMP * 2; wb[i].nsamples = BUFSAMP; wb[i].status = NDSP_WBUF_DONE; }
    haveSound = 1;
}
static void soundPush(const int16_t *s, int n) {      /* n = int16 values, interleaved L R */
    if (!haveSound) return;
    for (int i = 0; i + 1 < n; i += 2) {
        if (wb[scur].status != NDSP_WBUF_DONE) return;             /* the DSP is behind: drop (fast-forward, lag) */
        int16_t *d = (int16_t *)wb[scur].data_vaddr;
        d[sfill * 2] = s[i]; d[sfill * 2 + 1] = s[i + 1];
        if (++sfill == BUFSAMP) {
            DSP_FlushDataCache(d, BUFSAMP * 4);
            ndspChnWaveBufAdd(0, &wb[scur]);
            scur = (scur + 1) % NBUF; sfill = 0;
        }
    }
}

/* ------------------------------------------------------------------ files */
static void *readFile(const char *p, size_t *n) {
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); *n = ftell(f); fseek(f, 0, SEEK_SET);
    void *b = malloc(*n); if (b && fread(b, 1, *n, f) != *n) { free(b); b = NULL; }
    fclose(f); return b;
}
/* state slots (0.26, slots.c): shantae.st1-st4 (st1-st3 are 0.1-0.25's), each with shantae.th1-th4: its picture, time and
 * place; shantae.stq the quick state (L+X / L+Y). The menu's SAVE STATES page shows them. */
static LinkMenu menu;
/* a slot saved before 0.26 has no time in its picture file: the SD card's own time for the state (0: not known). Azahar
 * has no file times: it gives the 3DS's zero, 2000-01-01, which showed as JAN 1 2000 */
static int64_t fileTime(const char *p) {
    u64 t = 0;
    return R_SUCCEEDED(archive_getmtime(p, &t)) && t > 946684800ull + 86400 ? (int64_t)t : 0;
}
/* ------------------------------------------------------------------ writing in the background (0.19)
 * The battery save, the monsters met and the settings were written every 10 s on the game's own thread, and in Azahar
 * those SD card writes held the game 60-170 ms (4 to 10 frames). Now the main thread hands a copy to a worker thread
 * (lower priority, same core: it runs while the main one waits for the screen), which writes the newest copy of each
 * file. Until the worker is stopped at quit, only it writes these three files. */
enum { SAVE_SRM, SAVE_MONS, SAVE_PREFS, SAVE_N };
static struct { uint8_t *buf[2]; size_t cap, n; int pending; } slot[SAVE_N];   /* buf[0] the main thread's, buf[1] the worker's */
static LightLock saveLock; static LightEvent saveEv; static Thread saveThread; static volatile int saveQuit;
static void putFile(int k, const uint8_t *b, size_t n) {
    const char *path = k == SAVE_SRM ? SRM : k == SAVE_MONS ? MONS : PREFS;
    if (k == SAVE_SRM) {                                           /* as gb_sram_save: a .tmp first, then renamed over */
        char tmp[340]; snprintf(tmp, sizeof tmp, "%s.tmp", path);
        FILE *f = fopen(tmp, "wb"); if (!f) return;
        int ok = fwrite(b, 1, n, f) == n; fclose(f);
        if (ok) rename(tmp, path);                                 /* libctru's rename replaces the old file */
        return;
    }
    FILE *f = fopen(path, "wb"); if (f) { fwrite(b, 1, n, f); fclose(f); }
}
static void saveTake(void) {                                       /* the worker: swap each waiting copy in and write it */
    for (int k = 0; k < SAVE_N; k++) {
        size_t n = 0; uint8_t *b = NULL;
        LightLock_Lock(&saveLock);
        if (slot[k].pending) { b = slot[k].buf[0]; slot[k].buf[0] = slot[k].buf[1]; slot[k].buf[1] = b; n = slot[k].n; slot[k].pending = 0; }
        LightLock_Unlock(&saveLock);
        if (n) putFile(k, b, n);
    }
}
static void saveWorker(void *arg) {
    (void)arg;
    for (;;) { LightEvent_Wait(&saveEv); int quit = saveQuit; saveTake(); if (quit) break; }
    saveTake();
}
static void saveInit(size_t srmN) {
    const size_t cap[SAVE_N] = { srmN, LINK_MONSTERS_MAX, 256 };
    for (int k = 0; k < SAVE_N; k++) { slot[k].cap = cap[k]; slot[k].buf[0] = malloc(cap[k] ? cap[k] : 1); slot[k].buf[1] = malloc(cap[k] ? cap[k] : 1); }
    LightLock_Init(&saveLock); LightEvent_Init(&saveEv, RESET_ONESHOT);
    s32 prio = 0x30; svcGetThreadPriority(&prio, CUR_THREAD_HANDLE);
    saveThread = threadCreate(saveWorker, NULL, 16 * 1024, prio < 0x3F ? prio + 1 : prio, -2, false);
}
static void saveQueue(int k, const void *b, size_t n) {
    if (!saveThread || n > slot[k].cap || !slot[k].buf[0] || !slot[k].buf[1]) { putFile(k, b, n); return; }   /* no worker: written here */
    LightLock_Lock(&saveLock);
    memcpy(slot[k].buf[0], b, n); slot[k].n = n; slot[k].pending = 1;
    LightLock_Unlock(&saveLock);
    LightEvent_Signal(&saveEv);
}
static void saveStop(void) {                                       /* at quit: the worker writes what's waiting, then ends */
    if (!saveThread) return;
    saveQuit = 1; LightEvent_Signal(&saveEv);
    threadJoin(saveThread, U64_MAX); threadFree(saveThread); saveThread = NULL;
}
static uint8_t *srmLast; static size_t srmLastN;                   /* the battery save as last handed over */
static void srmMark(void) {
    size_t n; const uint8_t *s = gb_sram(&n);
    free(srmLast); srmLast = s && n ? malloc(n) : NULL; srmLastN = srmLast ? n : 0;
    if (srmLast) memcpy(srmLast, s, n);
}
static void saveSram(void) {                                       /* the battery save, only when the game changed it */
    size_t n; const uint8_t *s = gb_sram(&n);
    if (!s || !n || (srmLast && srmLastN == n && !memcmp(srmLast, s, n))) return;
    srmMark();
    saveQueue(SAVE_SRM, s, n);
}
static void savePrefs(void) {
    uint8_t b[256]; size_t n = link_prefs_save(b, sizeof b);
    if (n) saveQueue(SAVE_PREFS, b, n);
}
static void saveHall(void) {
    static uint8_t b[4096]; size_t n = link_hall_take(b, sizeof b);
    if (n) { FILE *f = fopen(HALL, "ab"); if (f) { fwrite(b, 1, n, f); fclose(f); } }
}

/* ------------------------------------------------------------------ finding the ROM */
static uint32_t crc32(const uint8_t *d, size_t n) {
    static uint32_t T[256]; static int ready;
    if (!ready) { for (uint32_t i = 0; i < 256; i++) { uint32_t c = i; for (int k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320u ^ (c >> 1) : c >> 1; T[i] = c; } ready = 1; }
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = T[(c ^ d[i]) & 255] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}
static void usePath(const char *dir, const char *name) {
    snprintf(ROMDIR, sizeof ROMDIR, "%s", dir);
    snprintf(ROM, sizeof ROM, "%s/%s", dir, name);
    snprintf(SRM, sizeof SRM, "%s/shantae.srm", dir);
    snprintf(STATE, sizeof STATE, "%s/shantae", dir);               /* + .st1-.st4, .th1-.th4 and .stq (slots.c) */
    slots_init(STATE);
    snprintf(MONS, sizeof MONS, "%s/shantae-monsters.bin", dir);  /* the monsters met */
    { char old[320]; snprintf(old, sizeof old, "%s/shantae-icons.bin", dir); remove(old); }   /* 0.5-0.13: icons now come from the ROM */
    snprintf(PREFS, sizeof PREFS, "%s/shantae-link.cfg", dir);    /* settings and the STATS counts */
    snprintf(HALL, sizeof HALL, "%s/shantae-endings.bin", dir);   /* signed ending cards, appended */
}
/* the ROM in folder dir: shantae.gbc, else any .gbc that is Shantae (USA). Loads it into *rom; 1 when found. */
static int findIn(const char *dir, uint8_t **rom, size_t *len) {
    char p[320];
    snprintf(p, sizeof p, "%s/shantae.gbc", dir);
    if ((*rom = readFile(p, len))) { usePath(dir, "shantae.gbc"); return 1; }
    DIR *d = opendir(dir); struct dirent *e;
    if (!d) return 0;
    while ((e = readdir(d))) {
        size_t n = strlen(e->d_name);
        if (n < 5 || strcasecmp(e->d_name + n - 4, ".gbc")) continue;
        snprintf(p, sizeof p, "%s/%s", dir, e->d_name);
        uint8_t *b = readFile(p, len);
        if (b && *len == 0x400000 && crc32(b, *len) == ROM_CRC) { *rom = b; usePath(dir, e->d_name); closedir(d); return 1; }
        free(b);
    }
    closedir(d);
    return 0;
}
/* the folder of the .3dsx (argv[0] from the Homebrew Launcher, e.g. "sdmc:/3ds/Shantae Dual 3DS.3dsx"), then the old place */
static int findRom(int argc, char **argv, uint8_t **rom, size_t *len) {
    char dir[256] = "sdmc:/3ds";
    if (argc > 0 && argv && argv[0] && strchr(argv[0], '/')) {
        snprintf(dir, sizeof dir, "%s", argv[0]);
        *strrchr(dir, '/') = 0;
        if (!strchr(dir, '/')) strcat(dir, "/");                    /* "sdmc:" -> "sdmc:/" */
    }
    if (findIn(dir, rom, len)) return 1;
    if (findIn(OLD_DIR, rom, len)) return 1;
    usePath(dir, "shantae.gbc");                                   /* for the message */
    return 0;
}

static void waitExit(const char *msg) {
    consoleInit(GFX_BOTTOM, NULL);
    printf("\n  SHANTAE DUAL 3DS (alpha)\n\n%s\n\n  Press START to quit.\n", msg);
    while (aptMainLoop()) { hidScanInput(); if (hidKeysDown() & KEY_START) break; gspWaitForVBlank(); }
}

#if defined(CTR_TEST) && defined(TEST_LOG_N)
/* test build: the sound of the logged frames (int16 L R as gb_audio gives it), written as audio.raw beside timing.csv */
static int16_t *tAud; static size_t tAudN;
static void testAudio(const int16_t *s, int n, int frame) {
    if (frame < TEST_LOG_AT - 1 || frame >= TEST_LOG_AT - 1 + TEST_LOG_N) return;
    if (!tAud) tAud = malloc((size_t)TEST_LOG_N * 2400 * sizeof *tAud);
    if (tAud && n > 0 && tAudN + (size_t)n <= (size_t)TEST_LOG_N * 2400) { memcpy(tAud + tAudN, s, (size_t)n * 2); tAudN += (size_t)n; }
}
#endif
#define SCREEN_HZ 59.83                                            /* the 3DS screen's refresh */
#define WIDE_W 268                                                 /* WIDE VIEW: 268 x 1.5 = 402, a pixel over at each side of the 400 */
static struct { u64 gb, top, link, max; int nGb, n; } tm;           /* the frame timing (ticks) over the last second */

/* New 3DS: 804 MHz, the L2 cache and NO SLOWDOWN, unless OLD 3DS SPEED is on (268 MHz, no cache, no overclock: the
   old 3DS's CPU; the New 3DS's extra memory and buttons stay) */
static void applySpeed(bool n3ds) {
    int old = link_old3ds(-1);
    osSetSpeedupEnable(!old);
    gb_set_overclock(n3ds && !old && gb_overclock_supported());   /* NO SLOWDOWN: New 3DS only, the old one has no spare */
    gb_view(n3ds && !old && link_wide(-1) ? WIDE_W : 160, 144);    /* WIDE VIEW likewise */
}

int main(int argc, char **argv) {
    gfxInitDefault();
    osSetSpeedupEnable(true);                                      /* until the settings are read: applySpeed */
    bool n3ds = false; APT_CheckNew3DS(&n3ds);
    menu.n3ds = n3ds;

    size_t romLen = 0;
    uint8_t *rom = NULL;
    if (!findRom(argc, argv, &rom, &romLen)) {
        char msg[400];
        snprintf(msg, sizeof msg, "  Put your Shantae (USA) ROM in the\n  same folder as this app:\n  %s\n  (no game data ships with this app)", ROMDIR);
        waitExit(msg); gfxExit(); return 0;
    }
    if (!link_init(rom, romLen)) { waitExit("  That file isn't Shantae (USA)."); gfxExit(); return 0; }

    gb_init(ROMDIR, ROMDIR);
#if defined(CTR_TEST) && defined(TEST_OPTS)
    TEST_OPTS                                                      /* test build: core options to compare (timing) */
#endif
    if (gb_load_mem(rom, romLen, ROM)) { waitExit("  The core could not load the ROM."); gfxExit(); return 0; }
    /* rom stays: the Link screen's map reads the level data from it */
    { size_t n; uint8_t *mf = readFile(MONS, &n); if (mf) { link_monsters_load(mf, n); free(mf); } }
    { size_t n; uint8_t *pf = readFile(PREFS, &n); if (pf) { link_prefs_load(pf, n); free(pf); } }
    gb_sram_load(SRM);
    srmMark();
    { size_t n; gb_sram(&n); saveInit(n); }
    applySpeed(n3ds);
#if defined(CTR_TEST) && defined(TEST_STATE)
    {   /* test build: start from a driver state next to the ROM (a busy room for the timing log) */
        char p[340]; size_t n; snprintf(p, sizeof p, "%s/%s", ROMDIR, TEST_STATE);
        void *b = readFile(p, &n); if (b) { gb_state_load(b, n); free(b); }
    }
#endif

    gfxSetScreenFormat(GFX_TOP, GSP_RGB565_OES);
    gfxSetScreenFormat(GFX_BOTTOM, GSP_RGB565_OES);
    gfxSetDoubleBuffering(GFX_TOP, true);
    gfxSetDoubleBuffering(GFX_BOTTOM, false);
    clearTop();
    soundInit(gb_rate());

    static uint16_t link[LINK_W * LINK_H];
    static int16_t snd[16384];
    LinkIn in = { peek, wram, vram, gb_cgbpal, rom, romLen, 0, 0 };
    static uint8_t monBuf[LINK_MONSTERS_MAX];
    static uint16_t border[400 * 240];
    int borderCopies = 0;
    u64 secAt = osGetTime(); int frames = 0, frame = 0;
    slots_mtime = fileTime;
    static u32 eat;                                                /* buttons held as the menu closed: not the game's until let go */
    while (aptMainLoop()) {
        hidScanInput();
        u32 held = hidKeysHeld(), down = hidKeysDown();
#ifdef CTR_TEST
        {   /* test build (0.26): 3DS buttons by frame too, the TEST_SCRIPT entries' ninth field (held for the entry's frames,
               pressed on its first), for the menu's D-pad and A and the L+X / L+Y quick state */
            static const struct { int at, len; unsigned pad; int tx, ty, ff, dx, dy; u32 k3; } K[] = { TEST_SCRIPT };
            for (size_t i = 0; i < sizeof K / sizeof K[0]; i++)
                if (K[i].k3 && frame >= K[i].at && frame < K[i].at + K[i].len) { held |= K[i].k3; if (frame == K[i].at) down |= K[i].k3; }
        }
#endif
        eat &= held;
        if ((held & KEY_START) && (held & KEY_SELECT)) break;
        /* quick save / load (0.26: shantae.stq, never a slot; 0.1-0.25 wrote slot 1): no question, a line on the Link screen */
        if ((held & KEY_L) && (down & KEY_X)) link_note(slots_quick_save() ? "QUICK SAVED" : "SAVE FAILED");
        if ((held & KEY_L) && (down & KEY_Y)) { int r = slots_quick_load(); link_note(r > 0 ? "QUICK LOADED" : r < 0 ? "NO QUICK SAVE YET" : "LOAD FAILED"); }
        /* the buttons as set on the menu's SETTINGS page; while L is held, X and Y are the quick save and load */
        u32 game = held & ~eat; if (held & KEY_L) game &= ~(u32)(KEY_X | KEY_Y);
        unsigned pad = 0;
        if (game & KEY3[link_key(ACT_A)]) pad |= BTN(8);
        if (game & KEY3[link_key(ACT_B)]) pad |= BTN(0);
        if (game & KEY3[link_key(ACT_START)]) pad |= BTN(3);
        if (game & KEY3[link_key(ACT_SELECT)]) pad |= BTN(2);
        const u32 cp = link_cpad(-1) ? game : 0;                   /* 0.19: the Circle Pad moves too (SETTINGS > CIRCLE PAD) */
        if ((game & KEY_DUP) || (cp & KEY_CPAD_UP)) pad |= BTN(4);
        if ((game & KEY_DDOWN) || (cp & KEY_CPAD_DOWN)) pad |= BTN(5);
        if ((game & KEY_DLEFT) || (cp & KEY_CPAD_LEFT)) pad |= BTN(6);
        if ((game & KEY_DRIGHT) || (cp & KEY_CPAD_RIGHT)) pad |= BTN(7);
        int tapX = -1, tapY = -1, ff = (game & KEY3[link_key(ACT_FF)]) != 0, dragX = 0, dragY = 0;
        /* touch: a tap acts on release when the stylus didn't move; moving it drags (the map pans) */
        static int tDown, tX0, tY0, tLX, tLY, tDrag;
        if (held & KEY_TOUCH) {
            touchPosition t; hidTouchRead(&t);
            if (!tDown) { tDown = 1; tX0 = tLX = t.px; tY0 = tLY = t.py; tDrag = 0; }
            else {
                if (!tDrag && abs(t.px - tX0) + abs(t.py - tY0) > 6) tDrag = 1;
                if (tDrag) { dragX += t.px - tLX; dragY += t.py - tLY; tLX = t.px; tLY = t.py; }
            }
            link_pen(t.px, t.py);                                  /* the ending card's signature */
        } else if (tDown) { tDown = 0; link_pen(-1, -1); if (!tDrag) { tapX = tX0; tapY = tY0; } }
        (void)down;
#ifdef CTR_TEST
        {   /* test build only (native/ctr/test): Game Boy buttons, taps, drags and fast-forward by frame, because an
               emulator's input can't be driven headless. TEST_SCRIPT entries:
               { frame, frames, pad bits, tap x, tap y, ff, drag dx per frame, drag dy per frame, 3DS keys (0.26, above) } */
            static const struct { int at, len; unsigned pad; int tx, ty, ff, dx, dy; u32 k3; } S[] = { TEST_SCRIPT };
            for (size_t i = 0; i < sizeof S / sizeof S[0]; i++) {
                if (frame < S[i].at || frame >= S[i].at + S[i].len) continue;
                pad |= S[i].pad; ff |= S[i].ff; dragX += S[i].dx; dragY += S[i].dy;
                if (S[i].tx >= 0 && frame == S[i].at) { tapX = S[i].tx; tapY = S[i].ty; }
            }
        }
#endif
        in.ff = (unsigned)ff;                                      /* 0.28: FF lights while its button is held */
        ff |= link_ff(-1);                                         /* 0.28: and runs while it's on (tapped) */
        static int menuOpen;
        if (menuOpen) {                                            /* the gear's menu: the game waits */
            menu.ms = (u32)osGetTime(); menu.now = (int64_t)time(NULL);
            int act = tapX >= 0 ? link_menu_tap(tapX, tapY, &menu) : MENU_NONE;
            if (link_menu_listening() >= 0) {                      /* SETTINGS: the next button pressed is the new one */
                for (int k = 0; k < KEY3_N; k++) if (down & KEY3[k]) { link_menu_bind(k); savePrefs(); act = MENU_REDRAW; break; }
            } else if (down & (KEY_B | KEY_START)) act = link_menu_back() ? MENU_REDRAW : MENU_RESUME;
            else if (act == MENU_NONE) {                           /* 0.26: the D-pad (and Circle Pad) moves, A presses */
                const u32 cpd = link_cpad(-1) ? down : 0;
                if (down & KEY_A) act = link_menu_key(MKEY_A, &menu);
                else if ((down & KEY_DUP) || (cpd & KEY_CPAD_UP)) act = link_menu_key(MKEY_UP, &menu);
                else if ((down & KEY_DDOWN) || (cpd & KEY_CPAD_DOWN)) act = link_menu_key(MKEY_DOWN, &menu);
                else if ((down & KEY_DLEFT) || (cpd & KEY_CPAD_LEFT)) act = link_menu_key(MKEY_LEFT, &menu);
                else if ((down & KEY_DRIGHT) || (cpd & KEY_CPAD_RIGHT)) act = link_menu_key(MKEY_RIGHT, &menu);
            }
            if (act == MENU_NONE) act = link_menu_poll(&menu);     /* a SURE? that ran out */
            if (act == MENU_REDRAW) savePrefs();
            if (act == MENU_QUIT) break;
            if (act >= MENU_LOAD) {                                /* asked twice (linkscr.c): loads, and the game goes on */
                int ok = slots_load(act - MENU_LOAD);
                link_menu_done(act, ok);
                if (ok) { menuOpen = 0; eat = held; }
                else act = MENU_REDRAW;
            } else if (act >= MENU_SAVE) {                         /* an empty slot, or asked twice: the page stays */
                link_menu_done(act, slots_save(act - MENU_SAVE, link_place(&in), (int64_t)time(NULL)));
                slots_read(&menu);
            } else if (act == MENU_BORDERS) {
                if (!link_borders(!link_borders(-1))) clearTop();     /* off: plain black around the game */
                borderCopies = 0; savePrefs();
            } else if (act == MENU_OLD3DS) {
                link_old3ds(!link_old3ds(-1)); applySpeed(n3ds); savePrefs();
            } else if (act == MENU_FRAMESKIP) {
                link_frameskip(!link_frameskip(-1)); savePrefs();
            } else if (act == MENU_WIDE) {
                link_wide(!link_wide(-1)); applySpeed(n3ds); savePrefs();
            } else if (act == MENU_CPAD) {
                link_cpad(!link_cpad(-1)); savePrefs();
            } else if (act == MENU_RESUME) { menuOpen = 0; eat = held; }
            if (!menuOpen) { in.buttons = 0; link_draw(link, &in); drawBottom(link); }
            else if (act != MENU_NONE) { link_menu_draw(link, &menu); drawBottom(link); }
            frame++;
            gfxFlushBuffers(); gfxSwapBuffers(); gspWaitForVBlank();
            continue;
        }
        if (dragX || dragY) link_drag(dragX, dragY, &in);
        gb_set_pad(pad);
        if (tapX >= 0) {
            int item = link_tap(tapX, tapY, &in);
            if (item >= 0) gb_poke(0xCA84, item);                  /* equip as the game's inventory does */
            saveHall();                                            /* SAVE on the ending card */
            savePrefs();                                           /* 0.28: the tour's seen mark (only when something changed) */
            if (item == LINK_TAP_MENU) {
                /* the picture saves get (0.26): the game's last frame, whole and in its shape (WIDE VIEW's too), taken now;
                   the menu is on the bottom screen and the game waits, so it never shows the menu */
                { int pw, ph, fr; const uint16_t *p = gb_frame(&pw, &ph, &fr); menu.shapeW = slots_grab(p, pw, ph); }
                slots_read(&menu); menu.fps = in.fps; menu.ms = (u32)osGetTime(); menu.now = (int64_t)time(NULL);
                menuOpen = 1; savePrefs();
                link_menu_draw(link, &menu); drawBottom(link);
                frame++;
                gfxFlushBuffers(); gfxSwapBuffers(); gspWaitForVBlank();
                continue;
            }
            if (link_draw(link, &in)) drawBottom(link);
        }

        /* FRAME SKIP (old 3DS speed only). A loop that takes longer than a refresh waits for the next one, so a frame a
           little over 16.7 ms halves the game to 30. With it on, each loop runs the fewest Game Boy frames N that fit
           in N refreshes, from the running averages of what a frame and a picture cost (1 ms spare), and shows only
           the last: the game keeps its speed and the screen shows 30 or 20. Paying back time owed instead can lock in:
           3 frames take 3 refreshes, which owes 3 again. */
        static double avgGb, avgOther;                             /* ticks */
        u64 t0 = svcGetSystemTick();
        int runs = ff ? 3 : 1;                                    /* fast-forward (R held, or FF on) */
        if (!ff && link_frameskip(-1) && (!n3ds || link_old3ds(-1)))
            while (runs < 4 && runs * avgGb + avgOther + SYSCLOCK_ARM11 / 1000.0 > runs * (SYSCLOCK_ARM11 / SCREEN_HZ)) runs++;
        for (int r = 0; r < runs; r++) {
            gb_set_pad(pad | link_dance_pad());                    /* auto dance: on the game's own frames */
            gb_wide_skip(r < runs - 1);                            /* only the last is shown */
            gb_run(); frames++;
            int n = gb_audio(snd, 16384);
            if (!ff) soundPush(snd, n);
#if defined(CTR_TEST) && defined(TEST_LOG_N)
            testAudio(snd, n, frame);
#endif
        }
        u64 t1 = svcGetSystemTick();
        link_work(&in);                                            /* inventory icons; a new room's map, a slice a frame */
        u64 t2 = svcGetSystemTick();
        int w, h, fresh; const uint16_t *pic = gb_frame(&w, &h, &fresh);
        /* WIDE VIEW covers the side borders: black above and below it, and the borders back when the real picture is alone */
        static int shownW = 160, topClears;
        if (pic && w != shownW) {
            shownW = w;
            if (w > 160 || !link_borders(-1)) topClears = 2;
            else { if (!borderFbOk) { link_border(border, &in); rotateBorder(border); } borderCopies = 2; }   /* ready (0.24), see below */
        }
        if (shownW > 160) borderCopies = 0;
        if (topClears) { memset(gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), 0, 400 * 240 * 2); topClears--; }
        if (borderCopies) { drawBorder(); borderCopies--; }        /* both of the top screen's buffers get it */
        const int black = pic && w > 160 && oneColour(pic, w * h);  /* between areas, WIDE VIEW on */
        if (pic) drawTop(pic, w, h);
        u64 t3 = svcGetSystemTick();

        /* the Link screen, 6 times a second. 0.19: a redraw due on a frame whose Game Boy part ran long (NO SLOWDOWN's
           busy frames) waits for a lighter one, up to 4 frames, so the two don't add up to a missed refresh. The top
           screen's border is checked on its own frame between, and not while WIDE VIEW covers it. */
        static int linkDue, linkWait;
        static double avgLink = SYSCLOCK_ARM11 / 1000.0 * 3;      /* ticks a redraw takes, running average */
        int linkNow = dragX || dragY || (pad & BTN(2));            /* follow the stylus, catch Select taps */
        if (++frame % 10 == 0) linkDue = 1;
        if (linkDue && !linkNow)
            linkNow = ff || (double)(t3 - t0) + avgLink + SYSCLOCK_ARM11 / 1000.0 < runs * (SYSCLOCK_ARM11 / SCREEN_HZ) || ++linkWait > 4;
        if (linkNow) {
            u64 l0 = svcGetSystemTick();
            in.buttons = pad;
            if (link_draw(link, &in)) { drawBottom(link); avgLink += ((double)(svcGetSystemTick() - l0) - avgLink) / 8; }
            linkDue = 0; linkWait = 0;
        }
        /* the border picture, made again when the area, day/night or HUD changed (link_border is 0 otherwise). 0.19: not while WIDE VIEW
           covers it, except (0.24) in the one-colour frames between areas: on the first and then every 10th, so the one-screen room or the menu
           that follows shows it ready, without a missed refresh. Where it's shown, it waits (at most 30 frames) for a frame with time left. */
        static int borderDue, borderWait, blackRun;
        static double avgBorder = SYSCLOCK_ARM11 / 1000.0 * 3;    /* ticks making it takes, running average */
        blackRun = black ? blackRun + 1 : 0;
        if (link_borders(-1) && (black ? blackRun == 1 || frame % 10 == 5 : shownW <= 160 && frame % 10 == 5)) borderDue = 1;
        if (borderDue && (black || (double)(svcGetSystemTick() - t0) + avgBorder < runs * (SYSCLOCK_ARM11 / SCREEN_HZ) || ++borderWait > 30)) {
            borderDue = borderWait = 0;
            u64 b0 = svcGetSystemTick();
            if (link_border(border, &in)) {
                rotateBorder(border);
                avgBorder += ((double)(svcGetSystemTick() - b0) - avgBorder) / 4;
                if (shownW <= 160) borderCopies = 2;
            }
        }
        if (frame % 600 == 0) {                                    /* every 10 s, written by the worker thread */
            saveSram();                                            /* battery save: only when it changed */
            size_t n = link_monsters_save(monBuf, sizeof monBuf);  /* newly met monsters */
            if (n) saveQueue(SAVE_MONS, monBuf, n);
            savePrefs();                                           /* the STATS counts */
        }
        u64 t4 = svcGetSystemTick();
        flushScreens();
        gfxSwapBuffers();
        u64 t5 = svcGetSystemTick();
        /* the timing for the menu (0.12): sums over a second, shown as the average in tenths of a ms */
        tm.gb += t1 - t0; tm.nGb += runs; tm.link += (t2 - t1) + (t4 - t3); tm.top += (t3 - t2) + (t5 - t4); tm.n++;
        if (t5 - t0 > tm.max) tm.max = t5 - t0;
        if (!ff) { avgGb += ((double)(t1 - t0) / runs - avgGb) / 16; avgOther += ((double)(t5 - t1) - avgOther) / 16; }
        if (osGetTime() - secAt >= 1000) {
            in.fps = frames; frames = 0; secAt = osGetTime();
            const double tenth = SYSCLOCK_ARM11 / 10000.0;
            menu.drawn = tm.n;
            menu.msGb = (int)(tm.gb / tenth / (tm.nGb ? tm.nGb : 1) + 0.5);
            menu.msTop = (int)(tm.top / tenth / tm.n + 0.5);
            menu.msLink = (int)(tm.link / tenth / tm.n + 0.5);
            menu.msMax = (int)(tm.max / tenth + 0.5);
            if (!menu.msGb) menu.msGb = 1;
            memset(&tm, 0, sizeof tm);
        }
#ifdef CTR_TEST
        in.fps = frame * 10 + (pad ? 1 : 0);                        /* test build: frame count, last digit = buttons sent */
#ifdef TEST_LOG_N
        {   /* test build: each loop's parts in ticks for TEST_LOG_N loops from frame TEST_LOG_AT, then timing.csv next to
               the ROM. period = this loop's start to the last one's (two refreshes = a missed one) */
            static u32 L[TEST_LOG_N][9]; static u64 prevT0;
            const int k = frame - TEST_LOG_AT;
            if (k >= 0 && k < TEST_LOG_N) {
                u32 *e = L[k]; e[0] = runs; e[1] = t1 - t0; e[2] = t2 - t1; e[3] = t3 - t2; e[4] = t4 - t3; e[5] = t5 - t4;
                e[6] = prevT0 ? (u32)(t0 - prevT0) : 0;
                int one = 1; if (pic) for (int i = 1; one && i < w * h; i++) one = pic[i] == pic[0];   /* 0.24: the picture's width, one colour? */
                e[7] = (u32)w; e[8] = (u32)one;
            } else if (k == TEST_LOG_N) {
                char p[340];
                snprintf(p, sizeof p, "%s/audio.raw", ROMDIR);
                FILE *a = tAud ? fopen(p, "wb") : NULL; if (a) { fwrite(tAud, 2, tAudN, a); fclose(a); }
                snprintf(p, sizeof p, "%s/timing.csv", ROMDIR);
                FILE *f = fopen(p, "w");
                if (f) {
                    fprintf(f, "frame,runs,gb,work,top,link,flush,period,w,one\n");
                    for (int i = 0; i < TEST_LOG_N; i++)
                        fprintf(f, "%d,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu\n", TEST_LOG_AT + i, (unsigned long)L[i][0], (unsigned long)L[i][1],
                                (unsigned long)L[i][2], (unsigned long)L[i][3], (unsigned long)L[i][4], (unsigned long)L[i][5], (unsigned long)L[i][6],
                                (unsigned long)L[i][7], (unsigned long)L[i][8]);
                    fclose(f);
                }
            }
            prevT0 = t0;
        }
#endif
#endif

        gspWaitForVBlank();
    }
    saveStop();                                                    /* the worker writes what's waiting and ends */
    gb_sram_save(SRM, 1);
    savePrefs();                                                   /* no worker now: written here */
    { size_t n = link_monsters_save(monBuf, sizeof monBuf); if (n) putFile(SAVE_MONS, monBuf, n); }
    if (haveSound) ndspExit();
    gb_unload();
    gfxExit();
    return 0;
}
