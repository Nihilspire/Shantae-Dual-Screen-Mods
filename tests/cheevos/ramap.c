/* tests/cheevos/ramap.c (0.61): RetroAchievements' GBC addresses (native/ra.c's map_byte) against the real core (gbcore.c
 * over the patched gambatte), with the ROM and driver states from the work folder. ra.c is included whole so its memory
 * reader can be called; rc_client itself is not started (tests/cheevos/jvm runs it over the network code). After Wario
 * Land 2 Dual 0.14's tests/ra/ramap.c, for this map: the fixed banks RetroArch's gambatte core gives RA (libretro.cpp's
 * memory descriptors), not the CPU's paged ones. 0.63: the same checks on the rewritten ra.c (map_byte, read_bytes,
 * sd.in_frame, sd.sram_size). Checks, per state:
 *  - $0000-$7FFF: the ROM file's banks 0 and 1 (gb_rom; $0000-$3FFF is also the CPU's view), whatever bank the game has
 *    paged in at $4000;
 *  - $8000-$9FFF: VRAM bank 0 (gb_vram), whatever VBK says;
 *  - $A000-$BFFF: the battery RAM (gb_sram, 8 KB on this cartridge, one bank);
 *  - $C000-$CFFF: WRAM bank 0, the CPU's view too; $D000-$DFFF: WRAM bank 1 whatever SVBK pages in (the CPU's view when
 *    SVBK is 0 or 1); $E000-$FDFF their echo;
 *  - $FE00-$FE9F (OAM) and $FF00-$FFFF (I/O, HRAM, IE): the CPU's view; $FEA0-$FEFF: none;
 *  - 0x10000-0x15FFF: WRAM banks 2-7 (the objects' bank 3 at 0x11000: the CPU's $D000 when SVBK is 3); 0x16000 on: none
 *    (no more battery RAM banks); read_bytes stops at the first address with nothing behind it;
 *  - outside a frame everything there answers 0 (rc_client checks addresses as the set loads, on another thread).
 * Built and run by tests/cheevos/ramap.sh. */
#include "../../native/ra.c"

void gb_log(const char *m) { (void)m; }
/* the host build's core calls the desktop driver's tracers (drive.c): off here */
int gbx_trace_on, gbx_pctrace_on;
void gbx_pctrace(unsigned pc, unsigned bank, unsigned op, unsigned a, unsigned hl, unsigned de) { (void)pc; (void)bank; (void)op; (void)a; (void)hl; (void)de; }
void gbx_trace_write(unsigned a, unsigned v, unsigned pc, unsigned bank, unsigned hl, unsigned sp) { (void)a; (void)v; (void)pc; (void)bank; (void)hl; (void)sp; }

static int fails, checks;
static void check(int ok, const char *what, const char *st)
{
    checks++;
    if (!ok) fails++;
    printf("%s %s (%s)\n", ok ? "PASS" : "FAIL", what, st);
}

static int load_state(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    rewind(f);
    void *b = malloc(n);
    int ok = fread(b, 1, n, f) == (size_t)n;
    fclose(f);
    int r = ok ? gb_state_load(b, n) : -1;
    free(b);
    return r;
}

static int16_t snd[16384];

int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "ramap ROM STATE...\n"); return 2; }
    gb_init(".", "/tmp");
    if (gb_load(argv[1])) { printf("FAIL the ROM didn't load\n"); return 1; }
    int seen_svbk[8] = { 0 }, banked = 0;
    for (int s = 2; s < argc; s++) {
        const char *st = strrchr(argv[s], '/') ? strrchr(argv[s], '/') + 1 : argv[s];
        if (load_state(argv[s]) != 1) {   /* gb_state_load: 1 loaded */ check(0, "state loaded", st); continue; }
        for (int i = 0; i < 30; i++) { gb_run(); gb_audio(snd, 16384); }
        size_t n = 0, rn = 0;
        const uint8_t *sr = gb_sram(&n), *rom = gb_rom(&rn);
        check(sr && n == 0x2000, "gb_sram is 8 KB", st);
        check(rom && rn >= 0x8000, "gb_rom has banks 0 and 1", st);
        if (!sr || n != 0x2000 || !rom || rn < 0x8000) continue;
        sd.sram_size = n;

        sd.in_frame = 0;
        int zero = 1;
        for (uint32_t a = 0; a < 0x16000; a += 0x101) if (a < 0xFEA0 || a >= 0xFF00) zero &= map_byte(a) == 0;
        check(zero && map_byte(0xFEA0) == -1 && map_byte(0x16000) == -1, "outside a frame: zeros; $FEA0 and 0x16000: none", st);

        sd.in_frame = 1;
        int r0 = 1, r1 = 1, cpu0 = 1, paged = 1;
        for (uint32_t a = 0; a < 0x8000; a++) {
            if (a < 0x4000) { r0 &= map_byte(a) == rom[a]; cpu0 &= map_byte(a) == gb_peek(a); }
            else { r1 &= map_byte(a) == rom[a]; paged &= gb_peek(a) == rom[a]; }
        }
        char what[160];
        snprintf(what, sizeof what, "$0000-$7FFF: the ROM's banks 0 and 1 (the CPU has %s at $4000)", paged ? "bank 1" : "another bank");
        check(r0 && r1 && cpu0, what, st);
        if (!paged) banked++;
        int vb = 1, vbk = gb_peek(0xFF4F) & 1;
        for (uint32_t a = 0x8000; a < 0xA000; a++) vb &= map_byte(a) == gb_vram(0, a - 0x8000);
        snprintf(what, sizeof what, "$8000-$9FFF: VRAM bank 0 (VBK %d)", vbk);
        check(vb, what, st);
        int bat = 1;
        for (uint32_t a = 0xA000; a < 0xC000; a++) bat &= map_byte(a) == sr[a - 0xA000];
        check(bat, "$A000-$BFFF: the battery RAM", st);
        int svbk = gb_peek(0xFF70) & 7, w0 = 1, w1 = 1, wcpu = 1, echo = 1;
        seen_svbk[svbk]++;
        for (uint32_t i = 0; i < 0x1000; i++) {
            w0 &= map_byte(0xC000 + i) == gb_wram(0, i) && map_byte(0xC000 + i) == gb_peek(0xC000 + i);
            w1 &= map_byte(0xD000 + i) == gb_wram(1, i);
            if (svbk <= 1) wcpu &= map_byte(0xD000 + i) == gb_peek(0xD000 + i);
        }
        for (uint32_t a = 0xE000; a < 0xFE00; a++) echo &= map_byte(a) == map_byte(a - 0x2000);
        snprintf(what, sizeof what, "$C000: WRAM bank 0, $D000: WRAM bank 1 (SVBK %d%s), $E000-$FDFF their echo", svbk,
                 svbk <= 1 ? ": the CPU's view too" : "");
        check(w0 && w1 && wcpu && echo, what, st);
        int hi = 1;
        for (uint32_t a = 0xFE00; a < 0x10000; a++) hi &= (a >= 0xFEA0 && a < 0xFF00) ? map_byte(a) == -1 : map_byte(a) == gb_peek(a);
        check(hi, "$FE00-$FE9F, $FF00-$FFFF: the CPU's view; $FEA0-$FEFF: none", st);
        int banks = 1, obj = 1;
        for (uint32_t a = 0x10000; a < 0x16000; a++) banks &= map_byte(a) == gb_wram(2 + (a - 0x10000) / 0x1000, a & 0xFFF);
        if (svbk == 3) for (uint32_t i = 0; i < 0x1000; i++) obj &= map_byte(0x11000 + i) == gb_peek(0xD000 + i);
        snprintf(what, sizeof what, "0x10000-0x15FFF: WRAM banks 2-7%s", svbk == 3 ? " (0x11000 is the CPU's $D000 with SVBK 3)" : "");
        check(banks && obj, what, st);
        uint8_t buf[8];
        uint32_t got = read_bytes(0x15FFC, buf, 8, NULL), got2 = read_bytes(0xFE9E, buf, 4, NULL);
        check(got == 4 && got2 == 2 && map_byte(0x16000) == -1, "read_bytes stops at 0x16000 and $FEA0", st);
        /* the addresses the mock set uses, as RA reads them in play */
        snprintf(what, sizeof what, "state $C39D=%02X map $CBFD=%02X X $CB43=%02X gems $CA7D=%d node 0x11000=%02X",
                 map_byte(0xC39D), map_byte(0xCBFD), map_byte(0xCB43), map_byte(0xCA7D) | map_byte(0xCA7E) << 8, map_byte(0x11000));
        check(1, what, st);
        sd.in_frame = 0;
    }
    printf("SVBK at the frames' ends:");
    for (int i = 0; i < 8; i++) if (seen_svbk[i]) printf(" %d (%d states)", i, seen_svbk[i]);
    printf("; a bank other than 1 at $4000 in %d states\n", banked);
    printf(fails ? "%d of %d FAILED\n" : "ALL PASS (%d checks)\n", fails ? fails : checks, checks);
    return fails != 0;
}
