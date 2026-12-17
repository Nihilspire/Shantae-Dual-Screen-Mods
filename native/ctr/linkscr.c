/* linkscr.c - Shantae Dual 3DS Link screen (alpha): SHANTAE and PROGRESS pages, the dance list on Select.
 * A C port of the parts of assets/link (shantae.js, link.js, world.js) that need no browser. RAM layout and names:
 * SHANTAE-RAM.md. Graphics: the font comes from the player's ROM; hearts, bars and frames are drawn here.
 * 0.28 (Android Dual 0.62-0.66): the quiet screen with the game's logo, the shop card, the end card's date beside the
 * signature, the app tour and an FF button. */
#include <string.h>
#include <stdio.h>
#include <stdarg.h>
#include <time.h>
#include "linkscr.h"

#define RGB(r, g, b) (uint16_t)((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3))
enum { BG, PANEL, SEL, INK, WHITE, GREY, LGREY, GOLD, GREEN, RED, HEART, HEART0, GEM, PURPLE, TEAL, DPURPLE, BLACK, DARK1, DARK2, LINE1, LINE2, DRED, NCOL };
static const uint16_t COL[NCOL] = {
    RGB(12, 4, 24), RGB(30, 12, 44), RGB(90, 42, 120), RGB(248, 224, 112), RGB(248, 240, 224), RGB(136, 120, 152),
    RGB(200, 184, 216), RGB(248, 192, 72), RGB(120, 224, 152), RGB(224, 88, 74), RGB(248, 88, 120), RGB(90, 48, 72),
    RGB(120, 224, 248), RGB(176, 112, 232), RGB(104, 216, 240), RGB(58, 24, 88), RGB(0, 0, 0), RGB(42, 24, 56), RGB(20, 10, 30), RGB(154, 122, 184), RGB(58, 42, 78), RGB(112, 40, 48) };

/* ------------------------------------------------------------------ font (the game's, from the ROM) */
static uint8_t font[0x800];      /* glyph c (0-127) at c*16: GB 2bpp, ink = colour 1; 0-31 are HUD icons */
static int haveFont;

static void lzss(const uint8_t *src, size_t n, uint8_t *out, int len, int skip) {   /* as RomGfx.lzss */
    uint8_t ring[4096]; memset(ring, ' ', sizeof ring);
    int r = 0xFEE, o = 0; size_t p = 0;
    while (o < len + skip && p < n) {
        int flags = src[p++];
        for (int k = 0; k < 8 && o < len + skip; k++, flags >>= 1) {
            if (flags & 1) { if (p >= n) return; uint8_t c = src[p++]; if (o >= skip) out[o - skip] = c; o++; ring[r] = c; r = (r + 1) & 0xFFF; }
            else {
                if (p + 1 >= n) return;
                int lo = src[p], hi = src[p + 1], pos = lo | ((hi & 0xF0) << 4), m = (hi & 15) + 3; p += 2;
                for (int i = 0; i < m && o < len + skip; i++) { uint8_t c = ring[(pos + i) & 0xFFF]; if (o >= skip) out[o - skip] = c; o++; ring[r] = c; r = (r + 1) & 0xFFF; }
            }
        }
    }
}
static void buildFromRom(const uint8_t *rom, size_t len);
static void buildLogo(const uint8_t *rom, size_t len);
int link_init(const uint8_t *rom, size_t len) {
    if (len < 0x3964A3 + 0x1000) return 0;
    lzss(rom + 0x3964A3, len - 0x3964A3, font, 0x800, 0x1000);        /* tiles $100-$17F of the HUD/font tileset */
    haveFont = 1;
    buildFromRom(rom, len);                                           /* the icons and Shantae */
    buildLogo(rom, len);                                              /* 0.28: the quiet screen's logo */
    return 1;
}

/* ------------------------------------------------------------------ drawing */
static uint16_t *F;
static int FW = LINK_W, FH = LINK_H;    /* the buffer drawn into: the Link screen, or the top screen's 400x240 borders */
static void rect(int x, int y, int w, int h, int c) {
    for (int j = y; j < y + h; j++) if (j >= 0 && j < FH)
        for (int i = x; i < x + w; i++) if (i >= 0 && i < FW) F[j * FW + i] = COL[c];
}
static void glyph(int ch, int x, int y, int c) {
    if (!haveFont || ch < 0 || ch > 127) return;
    const uint8_t *t = font + ch * 16;
    for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) {
        int v = ((t[j * 2] >> (7 - i)) & 1) | (((t[j * 2 + 1] >> (7 - i)) & 1) << 1);
        if (v == 1 && x + i >= 0 && x + i < FW && y + j >= 0 && y + j < FH) F[(y + j) * FW + x + i] = COL[c];
    }
}
/* tests (0.22, linkhost TEXT=1): each string drawn, where, its colour (an index of COL) and size */
void (*link_text_hook)(const char *s, int x, int y, int c, int size);
static void text(const char *s, int x, int y, int c) { if (link_text_hook) link_text_hook(s, x, y, c, 1); for (; *s; s++, x += 8) if (*s > ' ') glyph(*s, x, y, c); }
static void textR(const char *s, int xr, int y, int c) { text(s, xr - 8 * (int)strlen(s), y, c); }
static void textC(const char *s, int xc, int y, int c) { text(s, xc - 4 * (int)strlen(s), y, c); }
/* centred at twice the size (0.23, the boss panel's names): each font pixel 2x2 */
static void textC2(const char *s, int xc, int y, int c) {
    int x = xc - 8 * (int)strlen(s);
    if (link_text_hook) link_text_hook(s, x, y, c, 2);
    for (; *s; s++, x += 16) if (haveFont && *s > ' ') {
        const uint8_t *t = font + (*s & 127) * 16;
        for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++)
            if (((t[j * 2] >> (7 - i)) & 1) && !((t[j * 2 + 1] >> (7 - i)) & 1)) rect(x + i * 2, y + j * 2, 2, 2, c);
    }
}
static const char *HEART_PX[] = { ".##.##.", "#######", "#######", ".#####.", "..###..", "...#..." };
static void heart(int x, int y, int quarters) {        /* drawn here: filled from the left by quarters */
    for (int j = 0; j < 6; j++) for (int i = 0; i < 7; i++) if (HEART_PX[j][i] == '#')
        rect(x + i, y + j, 1, 1, (i * 4) / 7 < quarters ? HEART : HEART0);
}

/* ------------------------------------------------------------------ game facts */
static const char *ITEMS[] = { "S.VIAL", "M.VIAL", "L.VIAL", "MUFFIN", "CREAM", "CANDY", "MINTS", "GREEDY", "STORM",
                               "FLASH", "PIKE", "FIRE" };
static const char *ITEM_NOTE[] = { "A FEW HEARTS", "SEVERAL HEARTS", "ALL HEARTS", "SAVES YOU FROM PITS", "SLIP PAST ENEMIES",
                                   "LEAVE A LABYRINTH", "DOUBLE ATTACK", "DOUBLE LOOT", "THUNDER CLOUD", "RANGED SHOT",
                                   "ORBITING MINES", "FAST FIRE SHOT" };
static const char *DANCES[][2] = { {"MONKEY", "DR"}, {"ELEPHANT", "DL"}, {"SPIDER", "DA"}, {"HARPY", "DB"}, {"HEALING", "DUA"},
    {"WARP 1", "DULR"}, {"WARP 2", "DURLBA"}, {"WARP 3", "DURRBA"}, {"WARP 4", "DULLBA"}, {"WARP 5", "DUBLBR"}, {"TINKERBAT", "DUU"} };
/* world.js: rooms keyed by region bank:high byte and the room's top-left corner */
static const struct { uint8_t bank, hi; uint16_t x, y; const char *name; } ROOMS[] = {
    {0x72,0x4B,256,1024,"SCUTTLE TOWN"}, {0x51,0x4F,0,0,"SHANTAE'S LIGHTHOUSE"}, {0x51,0x4F,32,1198,"RISKY'S SHIP"},
    {0x58,0x40,32,0,"SCARECROW FIELD"}, {0x58,0x40,0,1152,"GECKO MATCH"}, {0x59,0x73,552,8,"SCUTTLE TOWN GATES"},
    {0x59,0x73,32,8,"DRIBBLE FOUNTAIN ENT."}, {0x59,0x73,1072,8,"WATER TOWN GATES"}, {0x59,0x73,1576,8,"OASIS TOWN GATES"},
    {0x59,0x73,2096,8,"ZOMBIE CARAVAN GATES"}, {0x59,0x73,2608,8,"BANDIT TOWN GATES"}, {0x66,0x40,32,512,"SPIDERWOOD FOREST"},
    {0x66,0x40,1280,2304,"GOBLIN FOREST"}, {0x66,0x40,256,2560,"FOREST SIDE AREA"}, {0x66,0x40,1280,2816,"GHOST FOREST"},
    {0x66,0x40,1280,5120,"ARCHER FOREST"}, {0x85,0x67,256,768,"WATERFALL LAKE"}, {0x85,0x67,256,1752,"HIDDEN WATERFALL"},
    {0x85,0x67,256,256,"ZOMBIE SWAMP"}, {0x9F,0x40,258,136,"RAIN STORM RIVER"}, {0xB1,0x4E,256,1280,"SNAIL WASTELAND"},
    {0xB1,0x4E,2304,2304,"EAGLE WASTELAND"}, {0xB1,0x4E,256,256,"NAGA WASTELAND"}, {0xA3,0x63,1024,256,"MOUNT POINTY"},
    {0x8C,0x5A,512,144,"MUD BOG"}, {0xAB,0x74,256,1280,"LADIES DESERT"}, {0xAB,0x74,256,256,"MENS DESERT"} };
static const struct { uint8_t bank; const char *name; } LABS[] = {
    {0x4A,"DRIBBLE FOUNTAIN"}, {0xBE,"GOLEM MINE"}, {0x8F,"CACKLE MOUND"}, {0xCA,"TWINKLE PALACE"}, {0xD4,"RISKY'S HIDEOUT"} };
static const struct { uint8_t map; const char *name; } TOWNS[] = {
    {0x04,"SCUTTLE TOWN"}, {0x30,"WATER TOWN"}, {0x31,"ZOMBIE CARAVAN"}, {0x34,"OASIS TOWN"}, {0x35,"BANDIT TOWN"} };

/* ------------------------------------------------------------------ world.js links, for the map cards (0.10) */
/* towns: the street is a room of region 9B:67 at (0, y); door n leads to a building room of region ib:ih at door[n];
 * the door names are the town's label table in the ROM (3-byte far pointers to strings) */
static const struct { const char *name; uint8_t map, gate, lb; uint16_t la, y; uint8_t ib, ih; uint16_t door[8][2]; } TOWN[] = {
    {"SCUTTLE TOWN", 0x04, 6, 0x29, 0x732E, 0, 0x9B, 0x67, {{0,0},{1304,624},{2624,336},{672,360},{1800,360},{248,360},{0,0},{1248,360}}},
    {"WATER TOWN", 0x30, 4, 0x29, 0x765D, 768, 0xBB, 0x62, {{0,0},{2864,872},{672,872},{1800,872},{0,0},{1264,872},{2336,880},{248,872}}},
    {"OASIS TOWN", 0x34, 4, 0x29, 0x76CE, 1120, 0xBB, 0x62, {{0,0},{2816,1400},{672,1384},{1800,1384},{0,0},{1264,1384},{248,1384},{2336,1384}}},
    {"ZOMBIE CARAVAN", 0x31, 4, 0x2A, 0x56FC, 1376, 0xBB, 0x62, {{0,0},{1800,1896},{672,1896},{2336,1896},{0,0},{1264,1896},{248,1896},{0,0}}},
    {"BANDIT TOWN", 0x35, 4, 0x2A, 0x5ECB, 1632, 0xBB, 0x62, {{0,0},{1264,2408},{248,2408},{672,2408},{0,0},{2336,2408},{2848,2416},{1800,2408}}} };
/* the caves (region B8:46): cave n's corner, and where its two ends come out */
static const uint16_t CAVE_AT[13][2] = { {0,0}, {256,256}, {768,256}, {1536,256}, {2560,256}, {3072,256}, {3840,256}, {4608,256},
                                         {5376,256}, {256,768}, {0,0}, {768,768}, {1536,768} };
static const char *const CAVES[13][2] = { {0,0}, {"NAGA WASTELAND",0}, {"LADIES DESERT","NAGA WASTELAND"}, {"MUD BOG",0},
    {"SPIDERWOOD FOREST","GOBLIN FOREST"}, {"GOBLIN FOREST","WATERFALL LAKE"}, {0,"FOREST SIDE AREA"},
    {"WATERFALL LAKE","HIDDEN WATERFALL"}, {"SNAIL WASTELAND","GHOST FOREST"}, {"ARCHER FOREST",0}, {0,0},
    {"HIDDEN WATERFALL","SNAIL WASTELAND"}, {"FOREST SIDE AREA","GOBLIN FOREST"} };
/* walking off the left / right edge */
static const char *const EDGE[][3] = {
    {"SCUTTLE TOWN GATES","NAGA WASTELAND","SCARECROW FIELD"}, {"SCARECROW FIELD","SCUTTLE TOWN GATES","SPIDERWOOD FOREST"},
    {"SPIDERWOOD FOREST","SCARECROW FIELD","DRIBBLE FOUNTAIN ENT."}, {"DRIBBLE FOUNTAIN ENT.","SPIDERWOOD FOREST","WATERFALL LAKE"},
    {"WATERFALL LAKE","DRIBBLE FOUNTAIN ENT.","WATER TOWN GATES"}, {"WATER TOWN GATES","WATERFALL LAKE","RAIN STORM RIVER"},
    {"RAIN STORM RIVER","WATER TOWN GATES","SNAIL WASTELAND"}, {"SNAIL WASTELAND","RAIN STORM RIVER","ZOMBIE SWAMP"},
    {"ZOMBIE SWAMP","SNAIL WASTELAND","GHOST FOREST"}, {"GHOST FOREST","ZOMBIE SWAMP","ARCHER FOREST"},
    {"ARCHER FOREST","GHOST FOREST","MOUNT POINTY"},   /* the caravan's gates: CARAVAN below */
    {"MOUNT POINTY","ARCHER FOREST","EAGLE WASTELAND"}, {"EAGLE WASTELAND","MOUNT POINTY","MUD BOG"},
    {"BANDIT TOWN GATES",0,"EAGLE WASTELAND"}, {"MUD BOG","EAGLE WASTELAND","OASIS TOWN GATES"},
    {"OASIS TOWN GATES","MUD BOG","LADIES DESERT"}, {"LADIES DESERT","OASIS TOWN GATES",0}, {"MENS DESERT",0,"NAGA WASTELAND"},
    {"NAGA WASTELAND","MENS DESERT","SCUTTLE TOWN GATES"} };
/* doors from the overworld into towns and labyrinths */
static const char *const DOORS[][2] = { {"SCUTTLE TOWN GATES","SCUTTLE TOWN"}, {"WATER TOWN GATES","WATER TOWN"},
    {"OASIS TOWN GATES","OASIS TOWN"}, {"BANDIT TOWN GATES","BANDIT TOWN"}, {"ZOMBIE CARAVAN GATES","ZOMBIE CARAVAN"},
    {"DRIBBLE FOUNTAIN ENT.","DRIBBLE FOUNTAIN"}, {"ZOMBIE SWAMP","CACKLE MOUND"}, {"MOUNT POINTY","TWINKLE PALACE"},
    {"MENS DESERT","GOLEM MINE"} };
static const char *const LAB_TO[] = { "DRIBBLE FOUNTAIN ENT.", "MENS DESERT", "ZOMBIE SWAMP", "MOUNT POINTY", 0 };   /* as LABS */
/* The Zombie Caravan (0.22, as world.js in Shantae Link 0.15; SHANTAE-RAM.md "Zombie Caravan"): at night its gates take
 * the place of one of four edges, $CAB9 = 1-4. The left area's right edge and the right area's left edge lead to the gates,
 * and the gates' own edges lead back to the two. A new game puts it at 4. It only moves once Rottytops' step $CA9D is 6;
 * then each nightfall sets $C3FD, and the first caravan edge walked after that picks another spot (never the old one), so
 * until then tonight's spot isn't known. */
static const char *const CARAVAN[5][2] = { {0, 0}, {"MENS DESERT", "NAGA WASTELAND"}, {"EAGLE WASTELAND", "MUD BOG"},
    {"RAIN STORM RIVER", "SNAIL WASTELAND"}, {"GHOST FOREST", "ARCHER FOREST"} };
static const char *const CARAVAN_SHORT[5] = { 0, "MENS DESERT / NAGA", "EAGLE / MUD BOG", "RAIN STORM / SNAIL", "GHOST / ARCHER" };
typedef struct { int at, was; } Caravan;                        /* at: tonight's spot, 0 = not known yet (it moves); was: its spot */
static Caravan caravanOf(const LinkIn *in) {                    /* world.js W.caravan with shantae.js st.caravan */
    int spot = in->peek(0xCAB9) & 255, started = (in->peek(0xCA9D) & 255) == 6, due = (in->peek(0xC3FD) & 255) != 0;
    int night = (in->peek(0xC3EA) & 0x80) != 0;
    Caravan c; c.was = spot >= 1 && spot <= 4 ? spot : 4;
    c.at = started && (due || !night) ? 0 : c.was;
    return c;
}
enum { RK_NONE, RK_FIELD, RK_CAVE, RK_TOWN, RK_BUILDING, RK_LAB };
typedef struct { const char *name; int kind, n, town, door; } Place;   /* n: the cave, or the labyrinth's LABS index */
/* world.js W.room: the room she's in from the region ($C9FA:$C9F9) and the room's corner ($C9E9, $C9EC) */
static Place worldRoom(int tb, int th, int x, int y) {
    Place p = { 0, RK_NONE, 0, -1, 0 };
    for (size_t i = 0; i < sizeof ROOMS / sizeof ROOMS[0]; i++)
        if (ROOMS[i].bank == tb && ROOMS[i].hi == th && ROOMS[i].x == x && ROOMS[i].y == y) { p.name = ROOMS[i].name; p.kind = RK_FIELD; return p; }
    if (tb == 0xB8 && th == 0x46)
        for (int n = 1; n < 13; n++) if (CAVE_AT[n][0] == x && CAVE_AT[n][1] == y) { p.name = "CAVE"; p.kind = RK_CAVE; p.n = n; return p; }
    for (int k = 0; k < 5; k++) {
        if (tb == 0x9B && th == 0x67 && x == 0 && y == TOWN[k].y) { p.name = TOWN[k].name; p.kind = RK_TOWN; p.town = k; return p; }
        for (int d = 1; d < 8; d++)
            if (TOWN[k].door[d][0] && tb == TOWN[k].ib && th == TOWN[k].ih && x == TOWN[k].door[d][0] && y == TOWN[k].door[d][1]) {
                p.name = TOWN[k].name; p.kind = RK_BUILDING; p.town = k; p.door = d; return p;
            }
    }
    for (size_t i = 0; i < sizeof LABS / sizeof LABS[0]; i++) if (LABS[i].bank == tb) { p.name = LABS[i].name; p.kind = RK_LAB; p.n = (int)i; return p; }
    return p;
}
typedef struct { char tag[12]; char name[32]; } Way;
static void addWay(Way *w, int *n, const char *tag, const char *name) {
    if (*n >= 10) return;
    snprintf(w[*n].tag, sizeof w[*n].tag, "%s", tag); snprintf(w[*n].name, sizeof w[*n].name, "%s", name); (*n)++;
}
/* world.js W.links: where this room leads (cv: the Zombie Caravan, for its gates and the four edges it can take) */
static int worldLinks(const Place *p, const Caravan *cv, Way *w) {
    int n = 0; char b[32];
    if (p->kind == RK_TOWN) { snprintf(b, sizeof b, "%s GATES", TOWN[p->town].name); addWay(w, &n, "GATES", b); return n; }
    if (p->kind == RK_BUILDING) { addWay(w, &n, "DOOR", TOWN[p->town].name); return n; }
    if (p->kind == RK_LAB) { if (LAB_TO[p->n]) addWay(w, &n, "EXIT", LAB_TO[p->n]); return n; }
    if (p->kind == RK_CAVE) {
        if (CAVES[p->n][0]) addWay(w, &n, "1", CAVES[p->n][0]);
        if (CAVES[p->n][1]) addWay(w, &n, "2", CAVES[p->n][1]);
        return n;
    }
    if (p->kind != RK_FIELD) return 0;
    if (!strcmp(p->name, "ZOMBIE CARAVAN GATES")) {             /* its edges lead back to the areas of the spot it's on */
        addWay(w, &n, "<", CARAVAN[cv->was][0]); addWay(w, &n, ">", CARAVAN[cv->was][1]);
    } else for (size_t i = 0; i < sizeof EDGE / sizeof EDGE[0]; i++) if (!strcmp(EDGE[i][0], p->name)) {
        if (EDGE[i][1]) addWay(w, &n, "<", EDGE[i][1]);
        if (EDGE[i][2]) addWay(w, &n, ">", EDGE[i][2]);
    }
    if (!strcmp(p->name, "EAGLE WASTELAND")) addWay(w, &n, "SIDE", "BANDIT TOWN GATES");
    for (int s = 1; s <= 4; s++)                                 /* the caravan's edge at night: tonight's, or the three it may move to */
        for (int side = 0; side < 2; side++)
            if (!strcmp(CARAVAN[s][side], p->name) && (cv->at ? s == cv->at : s != cv->was))
                addWay(w, &n, side ? "NIGHT<" : "NIGHT>", cv->at ? "CARAVAN GATES" : "MAYBE CARAVAN");
    for (size_t i = 0; i < sizeof DOORS / sizeof DOORS[0]; i++) if (!strcmp(DOORS[i][0], p->name)) addWay(w, &n, "DOOR", DOORS[i][1]);
    for (int c = 1; c < 13; c++) for (int s = 0; s < 2; s++)
        if (CAVES[c][s] && !strcmp(CAVES[c][s], p->name)) {
            snprintf(b, sizeof b, "CAVE %d", c); addWay(w, &n, b, CAVES[c][1 - s] ? CAVES[c][1 - s] : "DEAD END");
        }
    return n;
}
static int romb(const LinkIn *in, int bank, unsigned a) {
    size_t o = a < 0x4000 ? a : (size_t)bank * 0x4000 + (a - 0x4000);
    return in->rom && o < in->romLen ? in->rom[o] : 0;
}
/* a town's door n name from its label table (map.js townLabels), or "" */
static void townLabel(const LinkIn *in, int k, int n, char *out, size_t cap) {
    out[0] = 0;
    unsigned e = TOWN[k].la + 3 * (n - 1), a = romb(in, TOWN[k].lb, e) | romb(in, TOWN[k].lb, e + 1) << 8;
    int b = romb(in, TOWN[k].lb, e + 2);
    if (n < 1 || n > 8 || a < 0x4000 || a >= 0x8000 || !b) return;
    size_t i = 0;
    for (; i + 1 < cap && i < 24; i++) {
        int ch = romb(in, b, a + (unsigned)i);
        if (ch < 32 || ch > 126) break;
        out[i] = (char)(ch >= 'a' && ch <= 'z' ? ch - 32 : ch);
    }
    out[i] = 0;
}

/* the signposts (link.js loadRom): "Welcome to NAME. West: W, East: E" in the ROM at $A5F00, chained east */
typedef struct { char name[28], west[28], east[28]; } Sign;
static Sign signs[24]; static int nsigns = -1;
static void tidy(char *s) {                                     /* "- " -> "-", single spaces, trimmed, upper case */
    char o[64]; int n = 0;
    for (const char *p = s; *p && n < 63; p++) {
        if (*p == ' ' && (n == 0 || o[n - 1] == ' ' || o[n - 1] == '-')) continue;
        o[n++] = (char)(*p >= 'a' && *p <= 'z' ? *p - 32 : *p);
    }
    while (n && o[n - 1] == ' ') n--;
    o[n] = 0; strcpy(s, o);
}
static int signChar(char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '-' || c == ' '; }
static int isWs(char c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r'; }
static void loadSigns(const LinkIn *in) {
    if (nsigns >= 0 || !in->rom || in->romLen < 0xA5F00 + 0x600) return;
    char t[0x601]; Sign list[24]; int n = 0;
    for (int i = 0; i < 0x600; i++) { int c = in->rom[0xA5F00 + i]; t[i] = c >= 32 && c < 127 ? (char)c : '|'; }
    t[0x600] = 0;
    for (char *p = t; n < 24 && (p = strstr(p, "Welcome to ")); ) {
        char *q = p + 11; p++;
        if (!strncmp(q, "the ", 4)) q += 4;
        char *a = q; while (signChar(*q)) q++;
        if (*q != '.' || q == a) continue;
        int la = (int)(q - a); q++;
        while (isWs(*q)) q++;
        if (strncmp(q, "West:", 5)) continue;
        q += 5; while (isWs(*q)) q++;
        char *w = q; while (signChar(*q)) q++;
        if (*q != ',') continue;
        int lw = (int)(q - w); q++;
        while (isWs(*q)) q++;
        if (strncmp(q, "East:", 5)) continue;
        q += 5; while (isWs(*q)) q++;
        char *e = q; while (signChar(*q)) q++;
        if (*q != '|' || q == e) continue;
        Sign *s = &list[n++];
        snprintf(s->name, sizeof s->name, "%.*s", la, a); snprintf(s->west, sizeof s->west, "%.*s", lw, w);
        snprintf(s->east, sizeof s->east, "%.*s", (int)(q - e), e);
        tidy(s->name); tidy(s->west); tidy(s->east);
    }
    /* walk west from the first as far as the signs go, then east along the chain; the rest at the end */
    int start = 0, used[24] = { 0 }; nsigns = 0;
    if (!n) return;
    for (int k = 0; k < n; k++) {
        int prev = -1;
        for (int j = 0; j < n; j++) if (!strcmp(list[j].name, list[start].west)) prev = j;
        if (prev < 0 || used[prev]) break;
        used[start] = 1; start = prev;
    }
    memset(used, 0, sizeof used);
    for (int c = start; c >= 0 && !used[c]; ) {
        used[c] = 1; signs[nsigns++] = list[c];
        int nx = -1; for (int j = 0; j < n; j++) if (!strcmp(list[j].name, list[c].east)) nx = j;
        c = nx;
    }
    for (int j = 0; j < n; j++) if (!used[j]) signs[nsigns++] = list[j];
}

/* ------------------------------------------------------------------ state from RAM (shantae.js S.parse) */
typedef struct {
    uint8_t items[12], hearts, maxHearts, equipped, squids, fireflies, state, map, flags[33], gear[4];
    int gems, time, x, y, squidGot, stones, tals, dances[11], frames;
    char area[24];
} St;
static int rd(const LinkIn *in, unsigned a) { return in->peek(a) & 255; }
static int rd16(const LinkIn *in, unsigned a) { return rd(in, a) | rd(in, a + 1) << 8; }
static void readSt(const LinkIn *in, St *s) {
    for (int i = 0; i < 12; i++) s->items[i] = rd(in, 0xCA70 + i);
    s->gems = rd16(in, 0xCA7D); s->hearts = rd(in, 0xCA80); s->maxHearts = rd(in, 0xCA82); s->equipped = rd(in, 0xCA84);
    s->squids = rd(in, 0xCA8A); s->fireflies = rd(in, 0xCA8B);
    s->gear[0] = rd(in, 0xCABC); s->gear[1] = rd(in, 0xCABB); s->gear[2] = rd(in, 0xCABA); s->gear[3] = rd(in, 0xCABD);   /* boot sash cuff tiara */
    for (int i = 0; i < 33; i++) s->flags[i] = rd(in, 0xCB1B + i);
    s->state = rd(in, 0xC39D); s->time = rd16(in, 0xC3E9); s->map = rd(in, 0xCBFD);
    s->x = rd16(in, 0xCB43); s->y = rd16(in, 0xCB45); s->frames = rd16(in, 0xC377);   /* the game's frame counter */
    s->stones = s->tals = 0;
    for (int i = 0; i < 4; i++) { s->stones += !!(s->flags[0x1D] & (0x10 << i)); s->tals += !!(s->flags[0x1E] & (0x10 << i)); }
    int d1 = s->flags[0x1F], d2 = s->flags[0x20];
    int dl[11] = { d1 & 1, d1 & 2, d1 & 4, d1 & 8, d1 & 16, d1 & 32, d1 & 64, d2 & 1, d1 & 128, d2 & 2, d2 & 4 };
    for (int i = 0; i < 11; i++) s->dances[i] = !!dl[i];
    s->squidGot = 0;
    for (int n = 1; n <= 20; n++) s->squidGot += !!(s->flags[(n + 10) >> 3] & (1 << ((n + 10) & 7)));
    /* the place: region ($C9FA bank : $C9F9 high byte) and the room's corner ($C9E9, $C9EC) */
    int tb = rd(in, 0xC9FA), th = rd(in, 0xC9F9), rx = rd16(in, 0xC9E9), ry = rd16(in, 0xC9EC);
    s->area[0] = 0;
    for (size_t i = 0; i < sizeof ROOMS / sizeof ROOMS[0]; i++)
        if (ROOMS[i].bank == tb && ROOMS[i].hi == th && ROOMS[i].x == rx && ROOMS[i].y == ry) { snprintf(s->area, sizeof s->area, "%s", ROOMS[i].name); return; }
    for (size_t i = 0; i < sizeof LABS / sizeof LABS[0]; i++) if (LABS[i].bank == tb) { snprintf(s->area, sizeof s->area, "%s", LABS[i].name); return; }
    if (tb == 0xB8 && th == 0x46) { snprintf(s->area, sizeof s->area, "CAVE"); return; }
    for (size_t i = 0; i < sizeof TOWNS / sizeof TOWNS[0]; i++) if (TOWNS[i].map == s->map) { snprintf(s->area, sizeof s->area, "%s", TOWNS[i].name); return; }
}

/* ------------------------------------------------------------------ icons and Shantae, from the ROM (link.js 0.31, 0.32)
 * The inventory screen's two LZSS tilesets (7A:6515 and 7A:7113) and its BG palettes (7A:7C30, 64 bytes). Each icon is
 * 2x2 tiles of that screen's BG map: tile, CGB attribute, in map order (tiles are $8800-addressed). So every icon is
 * there from the first boot, owned or not; 0.2-0.13 copied them from VRAM the first time the inventory was open.
 * Shantae: the inventory's BG map, 20x18 (tile, attribute) words at 7A:7C72, gives her backdrop (columns 1-9, rows 1-17);
 * her sprites are object cels in bank 7B (body, face and hair, one per Fighter's Gear piece), OBJ palettes at 7B:427A. */
static uint16_t iconPx[ICON_N][256];
static uint8_t iconA[ICON_N][256], iconHave[ICON_N];
static const char *ICON_MAP[ICON_N] = {
    "800C810CB00CB10C", "0002010230023102", "0A0F1E071A0F5C07", "FE07FF07D80CD90C", "0402050214021502", "A40CA50CB40CB50C",
    "2202230232023302", "A00FA10FA20FA22F", "820C830CB20CB30C", "3F07AF074F07BF07", "A60CA70CB60CB70C", "020F030F120F130F",
    "A400A500B400B500", "2603270336033703", "A80EA90EB80EB90E", "A200A300B200B300",
    "2806290638062E06", "A600A700B600B700", "0803082318031823", "8600870096009700", "8000802090009020", "C606C626D606D626" };
static int hexv(char c) { return c <= '9' ? c - '0' : c - 'A' + 10; }
static uint16_t cgb565(const uint8_t *pal, int i) {            /* colour i of a BGR555 table */
    int c = pal[i * 2] | pal[i * 2 + 1] << 8, r = c & 31, g = (c >> 5) & 31, b = c >> 10 & 31;
    return (uint16_t)(r << 11 | g << 6 | (g >> 4) << 5 | b);
}
/* an 8x8 2bpp tile into a w x h RGB565 buffer; colour 0 is skipped unless see0 */
static void tileInto(uint16_t *dst, int w, int h, const uint8_t *t, int x, int y, const uint16_t col[4], int see0, int hf, int vf) {
    for (int yy = 0; yy < 8; yy++) for (int xx = 0; xx < 8; xx++) {
        int ry = vf ? 7 - yy : yy, rx = hf ? 7 - xx : xx, v = ((t[ry * 2] >> (7 - rx)) & 1) | (((t[ry * 2 + 1] >> (7 - rx)) & 1) << 1);
        if ((!v && !see0) || x + xx < 0 || x + xx >= w || y + yy < 0 || y + yy >= h) continue;
        dst[(y + yy) * w + x + xx] = col[v];
    }
}
static void palCols(uint16_t col[4], const uint8_t *pal, int p) { for (int q = 0; q < 4; q++) col[q] = cgb565(pal, p * 4 + q); }
static void iconFromRom(int key, uint8_t *const bank[2], const uint8_t *pal) {
    const char *e = ICON_MAP[key];
    uint16_t *px = iconPx[key]; uint8_t *al = iconA[key];
    for (int k = 0; k < 4; k++) {
        int t = hexv(e[k * 4]) << 4 | hexv(e[k * 4 + 1]), at = hexv(e[k * 4 + 2]) << 4 | hexv(e[k * 4 + 3]);
        uint16_t c[4]; palCols(c, pal, at & 7);
        tileInto(px, 16, 16, bank[(at >> 3) & 1] + (t < 128 ? 256 + t : t) * 16, (k & 1) * 8, (k >> 1) * 8, c, 1, at & 0x20, at & 0x40);
    }
    memset(al, 1, 256);
    /* the inventory panel colour behind some icons: see-through when it fills the corners and is light */
    uint16_t bg = px[0]; int corners = (px[15] == bg) + (px[240] == bg) + (px[255] == bg) + 1;
    int lum = ((bg >> 11) * 8 * 30 + ((bg >> 5) & 63) * 4 * 59 + (bg & 31) * 8 * 11) / 100;
    if (corners >= 3 && lum > 96) for (int i = 0; i < 256; i++) if (px[i] == bg) al[i] = 0;
    iconHave[key] = 1;
}
#define FIG_W 72
#define FIG_H 136
#define FIG_KEY 0xF81F                                          /* see-through in a layer */
enum { FIG_BODY, FIG_BOOT, FIG_SASH, FIG_CUFF, FIG_TIARA, FIG_TOP, FIG_N };
static uint16_t figL[FIG_N][FIG_W * FIG_H];
static int haveFig;
/* a cel of bank 7B into a layer (B: the bank; a cel's sprites sit at screen (dx, dy - 24), and the panel starts at (8, 8)) */
static void celInto(uint16_t *layer, const uint8_t *B, const uint8_t *opal, unsigned cp) {
    #define B16(a) (B[(a) - 0x4000] | B[(a) - 0x3FFF] << 8)
    unsigned lp = B16(cp), tb = B16(cp + 8);
    if (lp < 0x4000 || lp + 0x23 + 120 > 0x8000 || tb < 0x4000) return;
    int n = B[lp + 0x20 - 0x4000];
    for (int k = 0; k < n && k < 40; k++) {
        const uint8_t *e = B + lp + 0x23 + 3 * k - 0x4000;
        int dy = e[0], dx = e[1], at = e[2]; uint16_t c[4]; palCols(c, opal, at & 7);
        for (int h = 0; h < 2; h++) {
            unsigned ta = tb + 1 + (2 * k + h) * 16;
            if (ta + 16 > 0x8000) continue;
            tileInto(layer, FIG_W, FIG_H, B + ta - 0x4000, dx - 8, dy - 32 + ((at & 0x40) ? 1 - h : h) * 8, c, 0, at & 0x20, at & 0x40);
        }
    }
    #undef B16
}
static void buildFromRom(const uint8_t *rom, size_t len) {
    static uint8_t b0[0x1800], b1[0x1800];
    if (len < 0x1F0000) return;
    uint8_t *const bank[2] = { b0, b1 };
    const uint8_t *bgp = rom + 0x1EBC30, *map = rom + 0x1EBC70, *opal = rom + 0x1EC27A, *B = rom + 0x7B * 0x4000;
    lzss(rom + 0x1EA515, 0xC00, b0, 0x1800, 0); lzss(rom + 0x1EB113, 0xAE0, b1, 0x1800, 0);
    for (int k = 0; k < ICON_N; k++) iconFromRom(k, bank, bgp);
    if (map[0] != 20 || map[1] != 18) return;
    for (int f = 0; f < FIG_N; f++) for (int i = 0; i < FIG_W * FIG_H; i++) figL[f][i] = FIG_KEY;
    for (int r = 1; r < 18; r++) for (int c = 1; c < 10; c++) {
        const uint8_t *o = map + 2 + 2 * (r * 20 + c); int t = o[0], at = o[1]; uint16_t col[4]; palCols(col, bgp, at & 7);
        tileInto(figL[FIG_BODY], FIG_W, FIG_H, bank[(at >> 3) & 1] + (t < 128 ? 256 + t : t) * 16, (c - 1) * 8, (r - 1) * 8, col, 1, at & 0x20, at & 0x40);
    }
    /* the menu's B button corner and the bar under her feet */
    for (int y = 112; y < FIG_H; y++) for (int x = 0; x < FIG_W; x++) if (x < 16 || y >= 127) figL[FIG_BODY][y * FIG_W + x] = 0;
    celInto(figL[FIG_BODY], B, opal, 0x42BA);
    celInto(figL[FIG_BOOT], B, opal, 0x47DF); celInto(figL[FIG_CUFF], B, opal, 0x4768);
    celInto(figL[FIG_SASH], B, opal, 0x46CB); celInto(figL[FIG_TIARA], B, opal, 0x462E);
    celInto(figL[FIG_TOP], B, opal, 0x44F9); celInto(figL[FIG_TOP], B, opal, 0x48EE);
    haveFig = 1;
}
/* src over dst, a of 256 */
static uint16_t blend565(uint16_t d, uint16_t s, int a) {
    int r = ((d >> 11) * (256 - a) + (s >> 11) * a) >> 8, g = (((d >> 5) & 63) * (256 - a) + ((s >> 5) & 63) * a) >> 8, b = ((d & 31) * (256 - a) + (s & 31) * a) >> 8;
    return (uint16_t)(r << 11 | g << 5 | b);
}
/* draws icon key at (x, y); faded 1 = only every other pixel (collected, or a firefly by day), 2 = faint (not owned yet) */
static int drawIcon(uint16_t *fb, int key, int x, int y, int faded) {
    if (key < 0 || key >= ICON_N || !iconHave[key]) return 0;
    for (int j = 0; j < 16; j++) for (int i = 0; i < 16; i++) {
        int o = j * 16 + i;
        if (!iconA[key][o] || (faded == 1 && ((i + j) & 1)) || x + i < 0 || x + i >= FW || y + j < 0 || y + j >= FH) continue;
        uint16_t *d = &fb[(y + j) * FW + x + i];
        *d = faded == 2 ? blend565(*d, iconPx[key][o], 77) : iconPx[key][o];
    }
    return 1;
}
static void drawFigLayer(int f, int x, int y, int a) {
    for (int j = 0; j < FIG_H; j++) for (int i = 0; i < FIG_W; i++) {
        uint16_t s = figL[f][j * FIG_W + i];
        if (s == FIG_KEY) continue;
        uint16_t *d = &F[(y + j) * FW + x + i];
        *d = a >= 256 ? s : blend565(*d, s, a);
    }
}

/* ------------------------------------------------------------------ 0.28 drawing helpers */
static void rect565(int x, int y, int w, int h, uint16_t c) {   /* a colour that isn't in COL */
    for (int j = y; j < y + h; j++) if (j >= 0 && j < FH)
        for (int i = x; i < x + w; i++) if (i >= 0 && i < FW) F[j * FW + i] = c;
}
/* text k times the size (each font pixel k x k), mixed a/256 over what's there; as the page's G.text it leaves out the
 * font's frame pieces ([ \ ] { | }), which ROM words can hold: the shop card, the tour, the quiet screen's fallback */
static void textK(const char *s, int x, int y, int c, int k, int a) {
    if (link_text_hook) link_text_hook(s, x, y, c, k);
    for (; *s; s++, x += 8 * k) {
        int ch = (unsigned char)*s;
        if (!haveFont || ch <= ' ' || ch >= 127 || strchr("[\\]{|}", ch)) continue;
        const uint8_t *t = font + ch * 16;
        for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) {
            if (!((t[j * 2] >> (7 - i)) & 1) || ((t[j * 2 + 1] >> (7 - i)) & 1)) continue;
            for (int v = 0; v < k; v++) for (int u = 0; u < k; u++) {
                int px = x + i * k + u, py = y + j * k + v;
                if (px >= 0 && px < FW && py >= 0 && py < FH) F[py * FW + px] = a >= 256 ? COL[c] : blend565(F[py * FW + px], COL[c], a);
            }
        }
    }
}
/* one of the font's HUD icons with its two colours (the page's G.glyph(ink, shade)): the gem, 0x0B */
static void glyph2(int ch, int x, int y, int c1, uint16_t c2) {
    if (!haveFont || ch < 0 || ch > 127) return;
    const uint8_t *t = font + ch * 16;
    for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) {
        int v = ((t[j * 2] >> (7 - i)) & 1) | (((t[j * 2 + 1] >> (7 - i)) & 1) << 1);
        if ((v == 1 || v == 2) && x + i >= 0 && x + i < FW && y + j >= 0 && y + j < FH) F[(y + j) * FW + x + i] = v == 1 ? COL[c1] : c2;
    }
}
/* a picture (px where a is set) in a box-wide square at (x, y): s times as big, or the most whole times that fit; bigger
 * than the box, its middle at 1x (link.js drawFit). alpha < 256 mixes it over what's there */
static void blitFit(const uint16_t *px, const uint8_t *a, int w, int h, int x, int y, int box, int s, int alpha) {
    int sx = 0, sy = 0, cw = w, ch = h, k = s;
    if (w <= 0 || h <= 0) return;
    if (w > box || h > box) { cw = w < box ? w : box; ch = h < box ? h : box; sx = (w - cw) >> 1; sy = (h - ch) >> 1; k = 1; }
    else { if (box / w < k) k = box / w; if (box / h < k) k = box / h; }
    int dx = x + ((box - cw * k) >> 1), dy = y + ((box - ch * k) >> 1);
    for (int j = 0; j < ch * k; j++) for (int i = 0; i < cw * k; i++) {
        int o = (sy + j / k) * w + sx + i / k, X = dx + i, Y = dy + j;
        if (!a[o] || X < 0 || X >= FW || Y < 0 || Y >= FH) continue;
        F[Y * FW + X] = alpha >= 256 ? px[o] : blend565(F[Y * FW + X], px[o], alpha);
    }
}
/* the page's 8x8 right arrow (link.js arrow 'R': EXIT in a shop) at k times the size */
static void arrowR8(int x, int y, int k, int c) {
    static const uint8_t R[4][4] = { { 6, 3, 1, 2 }, { 5, 2, 1, 4 }, { 4, 1, 1, 6 }, { 1, 3, 3, 2 } };
    for (int i = 0; i < 4; i++) rect(x + R[i][0] * k, y + R[i][1] * k, R[i][2] * k, R[i][3] * k, c);
}
/* lines of at most n letters (a longer word is cut), as link.js tourWrap; returns how many */
#define WRAP_W 48
static int wrapText(const char *s, int n, char out[][WRAP_W], int max) {
    char line[WRAP_W]; int ll = 0, nl = 0;
    if (n < 1) return 0;
    if (n > WRAP_W - 1) n = WRAP_W - 1;
    #define PUSH(p, l) do { if (nl < max) { memcpy(out[nl], (p), (size_t)(l)); out[nl][(l)] = 0; nl++; } } while (0)
    for (const char *p = s; *p; ) {
        while (*p == ' ') p++;
        if (!*p) break;
        const char *q = p; while (*q && *q != ' ') q++;
        int wl = (int)(q - p);
        while (wl > n) { if (ll) { PUSH(line, ll); ll = 0; } PUSH(p, n); p += n; wl -= n; }
        if ((ll ? ll + 1 + wl : wl) <= n) { if (ll && wl) line[ll++] = ' '; memcpy(line + ll, p, (size_t)wl); ll += wl; }
        else { PUSH(line, ll); memcpy(line, p, (size_t)wl); ll = wl; }
        p = q;
    }
    if (ll) PUSH(line, ll);
    #undef PUSH
    return nl;
}
/* s in at most n letters: cut with "." (link.js fit) */
static void fitText(char *d, size_t cap, const char *s, int n) {
    int l = (int)strlen(s);
    if (l <= n) { snprintf(d, cap, "%s", s); return; }
    if (n < 2) { snprintf(d, cap, "%.*s", n > 0 ? n : 0, s); return; }
    int k = n - 1; while (k > 0 && s[k - 1] == ' ') k--;
    snprintf(d, cap, "%.*s.", k, s);
}

/* ------------------------------------------------------------------ the game's logo (0.28, link.js buildLogo, Dual 0.65)
 * As the title screen shows it (SHANTAE-RAM.md "Title screen"), the top 6 rows of the picture: the BG, a 20 x 18 map of
 * (tile, attribute) at 0x342B85 and its palettes at 0x34221C, the letters being the palette-1 cells, tile t at 0x1000 + 16t
 * of the tileset LZSS-packed at 0x3417D6; and 18 sprites, the letters' highlights, palettes at 0x3773B4 and tiles in the
 * raw runs after them (LOGO_SPR: OAM y, x, tile, attribute). The red backdrop (palettes 0 and 5) is keyed away by a flood
 * fill over its reds. What's left, cut to its ink: 1887 pixels, 119 x 40. */
#define LOGO_BW 160
#define LOGO_BH 48
static uint16_t logoPx[LOGO_BW * LOGO_BH];
static uint8_t logoA[LOGO_BW * LOGO_BH];
static int logoW, logoH, logoInk;                               /* logoInk 0: no logo (the name instead) */
static const uint8_t LOGO_SPR[18][4] = { {28,127,1,10}, {28,111,3,10}, {28,95,5,10}, {28,80,7,10}, {28,72,9,10}, {19,50,11,10},
    {16,33,13,10}, {16,25,15,10}, {47,134,17,8}, {47,126,19,8}, {47,116,21,8}, {47,66,23,8}, {47,51,25,8}, {47,43,27,8},
    {47,35,29,8}, {47,27,31,8}, {47,78,33,8}, {47,107,35,8} };
static int lbits(const uint8_t *T, int a, int x, int y) { return ((T[a + 2 * y] >> (7 - x)) & 1) | (((T[a + 2 * y + 1] >> (7 - x)) & 1) << 1); }
static int lcol(const uint8_t *P, int p, int q) { return P[p * 8 + q * 2] | P[p * 8 + q * 2 + 1] << 8; }
static void buildLogo(const uint8_t *rom, size_t len) {
    if (len < 0x3773B4 + 0x390) return;
    const uint8_t *map = rom + 0x342B85, *pal = rom + 0x34221C, *blk = rom + 0x3773B4, *src = rom + 0x3417D6;
    static uint8_t set0[0x2000], seen[LOGO_BW * LOGO_BH];
    static int rgb[LOGO_BW * LOGO_BH];
    static uint16_t queue[LOGO_BW * LOGO_BH];
    /* the page's lzss over 0xA10 bytes (it reads 0 past them, within the flag byte it's in) */
    { uint8_t ring[4096]; memset(ring, ' ', sizeof ring); memset(set0, 0, sizeof set0);
      int r = 0xFEE, o = 0; size_t p = 0;
      #define SB(i) ((i) < 0xA10 ? src[i] : 0)
      while (o < 0x1550 && p < 0xA10) {
          int f = SB(p); p++;
          for (int b = 0; b < 8 && o < 0x1550; b++, f >>= 1) {
              if (f & 1) { int c = SB(p); p++; set0[o++] = (uint8_t)c; ring[r] = (uint8_t)c; r = (r + 1) & 0xFFF; continue; }
              int lo = SB(p), hi = SB(p + 1), pos = lo | (hi & 0xF0) << 4, k = (hi & 15) + 3; p += 2;
              for (int j = 0; j < k && o < 0x1550; j++) { uint8_t c = ring[(pos + j) & 0xFFF]; set0[o++] = c; ring[r] = c; r = (r + 1) & 0xFFF; }
          }
      }
      #undef SB
    }
    int back[8], nq = 0;
    for (int q = 0; q < 4; q++) { back[q] = lcol(pal, 0, q); back[4 + q] = lcol(pal, 5, q); }
    for (int y = 0; y < LOGO_BH; y++) for (int x = 0; x < LOGO_BW; x++) {
        int k = y * LOGO_BW + x, o = 2 * ((y >> 3) * 20 + (x >> 3)), t = map[o], at = map[o + 1], c = -1;
        for (int s = 0; s < 18 && c < 0; s++) {                     /* the first sprite in OAM order with ink here */
            int X = x - LOGO_SPR[s][1] + 8, Y = y - LOGO_SPR[s][0] + 16;
            if (X < 0 || X > 7 || Y < 0 || Y > 15) continue;
            int tt = (LOGO_SPR[s][2] & 0xFE) | (Y >> 3), v = lbits(blk, tt < 0x10 ? 0xC1 + 16 * tt : 0x14E + 16 * tt, X, Y & 7);
            if (v) c = lcol(blk, LOGO_SPR[s][3] & 7, v);
        }
        seen[k] = 0;
        if (c >= 0) rgb[k] = c;
        else if ((at & 7) == 1) rgb[k] = lcol(pal, 1, lbits(set0, 0x1000 + 16 * t, x & 7, y & 7));
        else { rgb[k] = 0; seen[k] = 1; queue[nq++] = (uint16_t)k; }    /* the backdrop */
    }
    for (int qi = 0; qi < nq; qi++) {
        int k1 = queue[qi], x1 = k1 % LOGO_BW, y1 = k1 / LOGO_BW;
        for (int d = 0; d < 4; d++) {
            int u = x1 + (d == 0 ? 1 : d == 1 ? -1 : 0), w = y1 + (d == 2 ? 1 : d == 3 ? -1 : 0), n = w * LOGO_BW + u, isBack = 0;
            if (u < 0 || w < 0 || u >= LOGO_BW || w >= LOGO_BH || seen[n]) continue;
            for (int b = 0; b < 8; b++) isBack |= rgb[n] == back[b];
            if (!isBack) continue;
            seen[n] = 1; queue[nq++] = (uint16_t)n;
        }
    }
    int x0 = LOGO_BW, y0 = LOGO_BH, xe = -1, ye = -1, ink = 0;
    for (int k = 0; k < LOGO_BW * LOGO_BH; k++) if (!seen[k]) {
        int x = k % LOGO_BW, y = k / LOGO_BW; ink++;
        if (x < x0) x0 = x;
        if (x > xe) xe = x;
        if (y < y0) y0 = y;
        if (y > ye) ye = y;
    }
    if (ink < 500) return;                                          /* not Shantae's title: the name instead */
    logoW = xe - x0 + 1; logoH = ye - y0 + 1; logoInk = ink;
    for (int y = y0; y <= ye; y++) for (int x = x0; x <= xe; x++) {
        int k = y * LOGO_BW + x, o = (y - y0) * logoW + x - x0, c = rgb[k];
        logoA[o] = !seen[k];
        logoPx[o] = (uint16_t)((c & 31) << 11 | ((c >> 5) & 31) << 6 | (((c >> 5) & 31) >> 4) << 5 | ((c >> 10) & 31));
    }
}

/* ------------------------------------------------------------------ the gear pieces (0.28, link.js gearPic): the shop card
 * shows each as Shantae's figure wears it, cut to its pixels; of the boots, one (the bigger, 8-connected) */
static uint16_t gearPx[4][FIG_W * FIG_H];
static uint8_t gearA[4][FIG_W * FIG_H];
static int gearW[4], gearH[4], gearTried;
static void buildGear(void) {
    static int part[FIG_W * FIG_H];
    static uint16_t q[FIG_W * FIG_H];
    if (gearTried || !haveFig) return;
    gearTried = 1;
    for (int g = 0; g < 4; g++) {                                   /* BOOT SASH CUFF TIARA, as St.gear */
        const uint16_t *L = figL[FIG_BOOT + g];
        int n = 0, best = 0, bestN = 0;
        memset(part, 0, sizeof part);
        for (int i = 0; i < FIG_W * FIG_H; i++) if (L[i] != FIG_KEY && !part[i]) {
            int nq = 0, k; q[nq++] = (uint16_t)i; part[i] = ++n;
            for (k = 0; k < nq; k++) {
                int x = q[k] % FIG_W, y = q[k] / FIG_W;
                for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
                    int u = x + dx, v = y + dy, j = v * FIG_W + u;
                    if (u >= 0 && v >= 0 && u < FIG_W && v < FIG_H && L[j] != FIG_KEY && !part[j]) { part[j] = n; q[nq++] = (uint16_t)j; }
                }
            }
            if (nq > bestN) { bestN = nq; best = n; }
        }
        int x0 = FIG_W, y0 = FIG_H, x1 = -1, y1 = -1;
        for (int i = 0; i < FIG_W * FIG_H; i++) if (part[i] && (g || part[i] == best)) {
            int x = i % FIG_W, y = i / FIG_W;
            if (x < x0) x0 = x;
            if (x > x1) x1 = x;
            if (y < y0) y0 = y;
            if (y > y1) y1 = y;
        }
        if (x1 < 0) continue;
        gearW[g] = x1 - x0 + 1; gearH[g] = y1 - y0 + 1;
        for (int y = 0; y < gearH[g]; y++) for (int x = 0; x < gearW[g]; x++) {
            int i = (y0 + y) * FIG_W + x0 + x, o = y * gearW[g] + x;
            gearPx[g][o] = L[i]; gearA[g][o] = L[i] != FIG_KEY && (g || part[i] == best);
        }
    }
}

/* ------------------------------------------------------------------ top-screen borders (BezelTheme.java + GameView HUD)
 * The game sits at 1.5x (240x216) in the middle of the 400x240 top screen. The borders are the most common textured 2x2
 * background tile on screen right now (above the status bar), tiled and darkened, so they follow the area and day and
 * night; the game is framed in that palette's darkest and brightest colours. The left border shows hearts, gems and
 * lives, the right one the place and the time to dusk or dawn. Nothing is shipped: it's all from the running game. */
#define TOP_W 400
#define TOP_H 240
#define GX 80
#define GY 12
#define GW 240
#define GH 216
static uint16_t thBlock[256], thAccent = 0xE51F, thShade = 0x4A2E;
static int thKey = -2;
static uint16_t rgb565(const uint8_t *pal, int p, int i) {
    int c = pal[p * 8 + i * 2] | pal[p * 8 + i * 2 + 1] << 8, r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31;
    return (uint16_t)(r << 11 | g << 6 | (g >> 4) << 5 | b);
}
static int lum565(uint16_t c) { return (c >> 11) * 8 * 3 + ((c >> 5) & 63) * 4 * 6 + (c & 31) * 8; }
static int tileOff(int lcdc, int t) { return ((lcdc & 0x10) ? t : (t < 128 ? 256 + t : t)) * 16; }
static int coverage(const LinkIn *in, int bank, int off) {
    int n[4] = { 0, 0, 0, 0 };
    for (int y = 0; y < 8; y++) {
        int lo = in->vram(bank, off + y * 2), hi = in->vram(bank, off + y * 2 + 1);
        for (int x = 0; x < 8; x++) n[((lo >> x) & 1) | (((hi >> x) & 1) << 1)]++;
    }
    int distinct = (n[0] > 0) + (n[1] > 0) + (n[2] > 0) + (n[3] > 0), mx = n[0];
    for (int k = 1; k < 4; k++) if (n[k] > mx) mx = n[k];
    return distinct >= 2 ? 64 - mx + 16 : 0;
}
/* the theme for what's on screen now; returns its key (-1: no usable tile, keep the last one) */
static int buildTheme(const LinkIn *in, int area) {
    int lcdc = in->peek(0xFF40), scy = in->peek(0xFF42), scx = in->peek(0xFF43), wy = in->peek(0xFF4A);
    if (!(lcdc & 0x80)) return -1;
    int map = (lcdc & 8) ? 0x1C00 : 0x1800, rows = (lcdc & 0x20) && wy < 144 ? wy / 8 : 18;
    if (rows > 18) rows = 18;
    static uint16_t keys[400]; static uint8_t cnt[400]; int nk = 0, best = -1, bestN = 0, bmx = 0, bmy = 0;
    for (int r = 0; r < rows; r++) for (int col = 0; col < 20; col++) {
        int mx = ((scx >> 3) + col) & 31, my = ((scy >> 3) + r) & 31, t = in->vram(0, map + my * 32 + mx), at = in->vram(1, map + my * 32 + mx);
        if (coverage(in, (at >> 3) & 1, tileOff(lcdc, t)) < 24) continue;
        int k = (at & 0x0F) << 8 | t, i;
        for (i = 0; i < nk && keys[i] != k; i++) {}
        if (i == nk) { keys[nk] = k; cnt[nk] = 0; nk++; }
        if (++cnt[i] > bestN) { bestN = cnt[i]; best = k; bmx = mx & ~1; bmy = my & ~1; }
    }
    if (best < 0 || bestN < 4) return -1;
    int key = best * 64 + (area & 63);
    if (key == thKey) return key;
    const uint8_t *pal = in->cgbpal(0); int p0 = -1;
    for (int dy = 0; dy < 2; dy++) for (int dx = 0; dx < 2; dx++) {
        int mx = (bmx + dx) & 31, my = (bmy + dy) & 31, t = in->vram(0, map + my * 32 + mx), at = in->vram(1, map + my * 32 + mx);
        int bank = (at >> 3) & 1, off = tileOff(lcdc, t), p = at & 7;
        if (p0 < 0) p0 = p;
        for (int y = 0; y < 8; y++) {
            int ry = (at & 0x40) ? 7 - y : y, lo = in->vram(bank, off + ry * 2), hi = in->vram(bank, off + ry * 2 + 1);
            for (int x = 0; x < 8; x++) {
                int rx = (at & 0x20) ? 7 - x : x, q = ((lo >> (7 - rx)) & 1) | (((hi >> (7 - rx)) & 1) << 1);
                thBlock[(dy * 8 + y) * 16 + dx * 8 + x] = rgb565(pal, p, q);
            }
        }
    }
    thAccent = thShade = rgb565(pal, p0, 0);
    for (int i = 1; i < 4; i++) { uint16_t c = rgb565(pal, p0, i); if (lum565(c) > lum565(thAccent)) thAccent = c; if (lum565(c) < lum565(thShade)) thShade = c; }
    return key;
}
static int bordTick;
static uint32_t lastHudSig = 1;
int link_border(uint16_t *buf, const LinkIn *in) {
    int st = in->peek(0xC39D) & 255, map = in->peek(0xCBFD) & 255, night = (in->peek(0xC3EA) & 0x80) != 0;
    int inGame = st == 2 || st == 5;
    /* one theme per map section: the region ($C9FA:$C9F9), the map ($CBFD) and day or night. It's picked once the
       section has been on screen ~1 s (not mid-fade) and kept until it changes, so it doesn't follow the scrolling. */
    static int regKey = -1, regStable, locked;
    int reg = (in->peek(0xC9FA) & 255) << 17 | (in->peek(0xC9F9) & 255) << 9 | map << 1 | night, themeChanged = 0;
    if (reg != regKey) { regKey = reg; regStable = 0; locked = 0; }
    else if (regStable < 6) regStable++;                      /* link_border runs 6 times a second */
    if (inGame && !locked && regStable >= 6) {
        int old = thKey; thKey = -2;
        int key = buildTheme(in, map ^ (night << 5));
        if (key >= 0) { thKey = key; locked = 1; themeChanged = 1; } else thKey = old;
    }
    /* the side panels: what's still to find in this room (left), the place and the clock (right). Hearts, gems and
       lives aren't repeated: the game's own status bar shows them. */
    St s; readSt(in, &s);
    int left = (((s.time & 0x8000) ? 0x10000 : 0x8000) - s.time) / 4 / 60, hl[4], ht[4], known = map_left(hl, ht);
    uint32_t sig = 2166136261u;
    #define MIX(v) sig = (sig ^ (uint32_t)(v)) * 16777619u
    MIX(inGame); MIX(left); MIX(night); MIX(thKey); MIX(known);
    for (int k = 0; k < 4; k++) { MIX(hl[k]); MIX(ht[k]); MIX(iconHave[k == 1 ? ICON_FLY : k == 2 ? ICON_SQUID : ICON_TAL]); }
    for (const char *a = s.area; *a; a++) MIX(*a);
    #undef MIX
    if (!themeChanged && sig == lastHudSig && bordTick++) return 0;
    lastHudSig = sig;
    F = buf; FW = TOP_W; FH = TOP_H;
    /* the tile, darkened (as Android's 0xA0 black wash) once for its 256 pixels, then tiled across the screen. 0.19: the
       wash was worked out for each of the 96,000 pixels, once a second while the clock ran */
    uint16_t dk[256];
    for (int i = 0; i < 256; i++) {
        uint16_t c = thKey >= 0 ? thBlock[i] : 0;
        dk[i] = (uint16_t)((((c >> 11) * 3 / 8) << 11) | ((((c >> 5) & 63) * 3 / 8) << 5) | ((c & 31) * 3 / 8));
    }
    for (int y = 0; y < TOP_H; y++) {
        const uint16_t *r = dk + (y & 15) * 16; uint16_t *d = buf + y * TOP_W;
        for (int x = 0; x < TOP_W; x += 16) memcpy(d + x, r, (size_t)(TOP_W - x < 16 ? TOP_W - x : 16) * 2);
    }
    for (int i = 0; i < 4; i++) {                               /* the frame: shade, accent, black edge */
        uint16_t c = i == 0 ? thShade : i < 3 ? thAccent : 0;
        int d = 4 - i;
        for (int x = GX - d; x < GX + GW + d; x++) { buf[(GY - d) * TOP_W + x] = c; buf[(GY + GH + d - 1) * TOP_W + x] = c; }
        for (int y = GY - d; y < GY + GH + d; y++) { buf[y * TOP_W + GX - d] = c; buf[y * TOP_W + GX + GW + d - 1] = c; }
    }
    if (inGame && haveFont) {
        char b[24];
        /* left border (80 px): heart holders, fireflies, squids and talismans in this room, found / there */
        int lc = GX / 2, y = GY + 16;
        textC("IN THIS", lc, y, GOLD); textC("ROOM", lc, y + 10, GOLD);
        int rows = 0, all = 0, there = 0;
        for (int k = 0; k < 4; k++) { all += ht[k] - hl[k]; there += ht[k]; }
        if (!known) textC("...", lc, y + 30, GREY);
        else if (!there) { textC("NOTHING", lc, y + 30, GREY); textC("TO FIND", lc, y + 40, GREY); }
        else {
            for (int k = 0; k < 4; k++) {
                if (!ht[k]) continue;
                int ry = y + 28 + rows * 22, ix = 10, done = !hl[k];
                int dim = k == 1 && !night && hl[k];               /* fireflies only come out at night */
                int key = k == 1 ? ICON_FLY : k == 2 ? ICON_SQUID : k == 3 ? ICON_TAL : -1;
                if (key < 0 || !drawIcon(buf, key, ix, ry, dim)) {   /* the game's icon once captured, else drawn */
                    if (k == 0) heart(ix + 4, ry + 5, done ? 0 : 4);
                    else rect(ix + 4, ry + 4, 8, 8, k == 1 ? GOLD : k == 2 ? GEM : PURPLE);
                }
                snprintf(b, sizeof b, "%d/%d", ht[k] - hl[k], ht[k]);
                text(b, ix + 22, ry + 4, done ? GREEN : dim ? GREY : WHITE);
                rows++;
            }
            if (all == there) { textC("ALL", lc, y + 32 + rows * 22, GREEN); textC("FOUND", lc, y + 42 + rows * 22, GREEN); }
            else if (hl[1] && !night) { textC("FLIES", lc, y + 32 + rows * 22, GREY); textC("AT NIGHT", lc, y + 42 + rows * 22, GREY); }
        }
        /* right border: the place, and the time to dusk or dawn. 76 px between the frame and the edge, so lines of at
           most 8 letters (up to 3), with the long words split ("SCARE-" "CROW") */
        int rx = GX + GW + (TOP_W - GX - GW) / 2, ry = GY + 16, nl = 0;
        static const char *const SPLIT[][2] = { { "SHANTAE'S LIGHTHOUSE", "LIGHT- HOUSE" }, { "LIGHTHOUSE", "LIGHT- HOUSE" },
            { "SCARECROW", "SCARE- CROW" }, { "SPIDERWOOD", "SPIDER- WOOD" }, { "WATERFALL", "WATER- FALL" }, { "WASTELAND", "WASTE- LAND" } };
        char nm[48], wd[48], ln[3][12] = { "", "", "" };
        snprintf(nm, sizeof nm, "%s", s.area);
        for (size_t i = 0; i < sizeof SPLIT / sizeof SPLIT[0]; i++) {
            char *p = strstr(nm, SPLIT[i][0]);
            if (p && strlen(nm) - strlen(SPLIT[i][0]) + strlen(SPLIT[i][1]) < sizeof nm) {
                snprintf(wd, sizeof wd, "%.*s%s%s", (int)(p - nm), nm, SPLIT[i][1], p + strlen(SPLIT[i][0]));
                memcpy(nm, wd, sizeof nm);
            }
        }
        for (char *w = strtok(nm, " "); w && nl < 3; w = strtok(NULL, " ")) {
            if (ln[nl][0] && strlen(ln[nl]) + 1 + strlen(w) <= 8) { strcat(ln[nl], " "); strcat(ln[nl], w); continue; }
            if (ln[nl][0] && ++nl == 3) break;
            snprintf(ln[nl], sizeof ln[nl], "%.8s", w);
        }
        for (int i = 0; i < 3; i++) textC(ln[i], rx, ry + i * 10, GOLD);
        int lft = (((s.time & 0x8000) ? 0x10000 : 0x8000) - s.time) / 4, secs = lft / 60;
        textC(night ? "DAWN" : "DUSK", rx, ry + 38, night ? PURPLE : GOLD);
        snprintf(b, sizeof b, "%d:%02d", secs / 60, secs % 60); textC(b, rx, ry + 48, LGREY);
    }
    FW = LINK_W; FH = LINK_H;
    return 1;
}

/* ------------------------------------------------------------------ settings and stats (kept by the frontend)
 * Stats as link.js trackStats: counted while the game runs, from the game's own frame counter $C377. A jump of more
 * than 600 frames means a state or save was loaded, and that step isn't counted. */
static struct {
    int32_t borders, progView;
    int32_t t, gemsIn, gemsOut, items, hearts, deaths, dances, nights;
    int64_t since;
    uint8_t keys[8];                                            /* 0.10: KEY3_* + 1 per ACT_*, 0 = the default */
    uint8_t old3ds;                                             /* 0.11: OLD 3DS SPEED */
    uint8_t frameskip;                                          /* 0.12: FRAME SKIP */
    uint8_t narrow;                                             /* 0.15: WIDE VIEW off. Named so: older files hold 0 here, and it's on by default */
    uint8_t nocpad;                                             /* 0.19: CIRCLE PAD off (it moves like the D-pad by default); in the struct's padding, so the file stays 68 bytes */
    uint8_t tour;                                               /* 0.28: the app tour seen to the end or skipped (the padding too: older files hold 0) */
} prefs = { 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, { 0 }, 0, 0, 0, 0, 0 };
static int prefsDirty;
static struct { int ok, frames, gems, hearts, night; uint8_t items[12]; } pv;
static void trackStats(const LinkIn *in) {
    St s; readSt(in, &s);
    int night = (s.time & 0x8000) != 0;
    if (!prefs.since) { prefs.since = (int64_t)time(NULL); prefsDirty = 1; }
    if (s.state != 2 && s.state != 5) { pv.ok = 0; return; }
    if (pv.ok) {
        int df = (s.frames - pv.frames) & 0xFFFF;
        if (df && df <= 600) {
            prefs.t += df;
            int dg = s.gems - pv.gems; if (dg > 0) prefs.gemsIn += dg; else prefs.gemsOut -= dg;
            for (int i = 0; i < 12; i++) if (s.items[i] < pv.items[i]) prefs.items += pv.items[i] - s.items[i];
            if (s.hearts < pv.hearts) prefs.hearts += pv.hearts - s.hearts;
            if (pv.hearts > 0 && s.hearts == 0) prefs.deaths++;
            if (!pv.night && night) prefs.nights++;
            prefsDirty = 1;
        }
    }
    pv.ok = 1; pv.frames = s.frames; pv.gems = s.gems; pv.hearts = s.hearts; pv.night = night; memcpy(pv.items, s.items, 12);
}
size_t link_prefs_save(uint8_t *buf, size_t cap) {
    if (!prefsDirty || cap < 4 + sizeof prefs) return 0;
    memcpy(buf, "SDP1", 4); memcpy(buf + 4, &prefs, sizeof prefs);
    prefsDirty = 0;
    return 4 + sizeof prefs;
}
void link_prefs_load(const uint8_t *buf, size_t n) {
    size_t old = (size_t)((const char *)prefs.keys - (const char *)&prefs);   /* 0.9's file stops before the keys */
    if (n >= 4 + old && n <= 4 + sizeof prefs && !memcmp(buf, "SDP1", 4)) memcpy(&prefs, buf + 4, n - 4);
    if (prefs.progView < 0 || prefs.progView > 3) prefs.progView = 0;
    for (int a = 0; a < 8; a++) if (prefs.keys[a] > KEY3_N) prefs.keys[a] = 0;
    if (prefs.old3ds > 1) prefs.old3ds = 0;
    if (prefs.frameskip > 1) prefs.frameskip = 0;
    if (prefs.narrow > 1) prefs.narrow = 0;
    if (prefs.nocpad > 1) prefs.nocpad = 0;
    if (prefs.tour > 1) prefs.tour = 0;
}
/* the buttons: defaults A, B, START, SELECT and R for fast-forward */
static const uint8_t KEY_DEF[ACT_N] = { KEY3_A, KEY3_B, KEY3_START, KEY3_SELECT, KEY3_R };
int link_key(int act) { return act < 0 || act >= ACT_N ? KEY3_A : prefs.keys[act] ? prefs.keys[act] - 1 : KEY_DEF[act]; }
int link_borders(int set) {
    if (set >= 0 && set != prefs.borders) { prefs.borders = set; prefsDirty = 1; lastHudSig = 1; bordTick = 0; }
    return prefs.borders;
}
int link_old3ds(int set) {
    if (set >= 0 && set != prefs.old3ds) { prefs.old3ds = (uint8_t)set; prefsDirty = 1; }
    return prefs.old3ds;
}
int link_frameskip(int set) {
    if (set >= 0 && set != prefs.frameskip) { prefs.frameskip = (uint8_t)set; prefsDirty = 1; }
    return prefs.frameskip;
}
int link_cpad(int set) {
    if (set >= 0 && set != !prefs.nocpad) { prefs.nocpad = (uint8_t)!set; prefsDirty = 1; }
    return !prefs.nocpad;
}
int link_wide(int set) {
    if (set >= 0 && set == prefs.narrow) { prefs.narrow = (uint8_t)!set; prefsDirty = 1; }
    return !prefs.narrow;
}

/* ------------------------------------------------------------------ monsters (monsters.js, link.js drawMonsters)
 * Every object runs a script; its PC (node +2..+4, nodes in WRAM bank 3 every $7E bytes) lies inside the code of its type.
 * The type table at 0A:4000 (4 bytes per type: $40, script lo, hi, bank) gives each type's first address, so "the type
 * whose script starts last at or before this PC, in the same bank" names any live object. An entry lights up the first
 * time that enemy is on screen. Its picture is one sprite cel from the ROM (SHANTAE-RAM.md "Sprite cels in the ROM"), in
 * the area's OBJ palettes: the game's copy at $C400 when met (a night copy is replaced by a day one later). */
static const struct { uint8_t t0, t1; const char *name, *where; uint8_t bank; uint16_t cel; } MON[] = {
    {108,0,"CLUMP","SCARECROW FIELD",0x64,0x4311}, {107,0,"SCARECROW","SCARECROW FIELD",0x62,0x6C38},
    {113,0,"SPIDER","SPIDERWOOD AND GOBLIN FOREST",0x6E,0x6E9D}, {114,0,"GOBLIN","SPIDERWOOD AND GOBLIN FOREST",0x79,0x6539},
    {126,0,"SNAKE","WATERFALL LAKE",0x8B,0x493B}, {125,0,"FROG","WATERFALL LAKE",0x88,0x755C},
    {127,0,"WATER SERPENT","WATERFALL LAKE",0x8B,0x4E8B}, {150,0,"AARDVARK BEE","LAKES, BOG, FORESTS, DESERT",0xAF,0x765C},
    {116,0,"SENTIENT TOMATO","RAIN STORM RIVER",0x9B,0x426F}, {130,0,"REAPER","RAIN STORM RIVER",0xDB,0x7225},
    {132,0,"GIANT SNAIL","SNAIL WASTELAND",0xC9,0x4780}, {135,0,"PRAYING MANTIS","SNAIL WASTELAND",0xDB,0x507C},
    {136,0,"ZOMBIE","ZOMBIE SWAMP",0xC7,0x724A}, {117,118,"BLOB","GHOST FOREST",0xB0,0x49AD},
    {121,0,"KAPPA","GHOST FOREST",0xC8,0x55BC}, {122,0,"GHOST","GHOST FOREST",0xC8,0x69F8},
    {115,0,"ARCHER","ARCHER FOREST",0x8B,0x77C3}, {123,0,"TOTEM","ARCHER FOREST",0xDD,0x692A},
    {152,0,"WEREWOLF","MOUNT POINTY",0xA8,0x6FBD}, {153,0,"ICE TURTLE","MOUNT POINTY",0xDC,0x715B},
    {133,0,"GRYPHON","EAGLE WASTELAND",0xDA,0x6927}, {147,0,"HANGING SHADOW","MUD BOG",0x9B,0x55D0},
    {148,0,"SHADOW JUMPER","MUD BOG",0xA5,0x7BA6}, {149,0,"DARK SLIME","MUD BOG",0xA8,0x4F26},
    {144,0,"SCARAB","THE DESERTS",0xD9,0x60C6}, {139,0,"SCORPION F","LADIES DESERT",0xA9,0x5550},
    {145,0,"SANDWORM","LADIES DESERT",0xD9,0x72E6}, {134,0,"NAGA","NAGA WASTELAND",0xDC,0x4F5B},
    {48,0,"GOLEM","GOLEM MINE",0x81,0x41F3}, {52,0,"CONSTRUCT","GOLEM MINE",0x81,0x7D43},
    {55,0,"MINE SLUG","GOLEM MINE",0x80,0x44D9}, {73,0,"SHADE","CACKLE MOUND",0x95,0x66CC},
    {74,0,"SHADOW IMP","CACKLE MOUND",0x96,0x4BB2}, {75,0,"SKELETON","CACKLE MOUND",0x98,0x5B00},
    {189,0,"DOLL","CAVES",0xC9,0x6238}, {190,0,"GATE","CAVES",0xC9,0x6519},
    {109,0,"IMP","FIELDS, FORESTS AND CAVES",0x63,0x75D5}, {140,0,"SCORPION M","MENS DESERT",0xAA,0x629F},
    {142,0,"CROW","MENS DESERT",0xD8,0x6829}, {192,0,"GARY","TWINKLE PALACE",0xD0,0x7589},
    {204,0,"BOB","TWINKLE PALACE",0xDC,0x7BD9}, {211,212,"FLYING TINKERBAT","RISKY'S ISLAND",0xE0,0x48D6},
    {208,0,"STEAM TINKERBAT","RISKY'S ISLAND",0xE0,0x4219}, {209,0,"TINKER STACK","RISKY'S ISLAND",0xE0,0x50D2},
    /* Risky Boots: only her fight in the hideout (type 220). Type 31 is her in the Dribble Fountain scenes, which lit her
       up long before any fight (0.20, as monsters.js in Link 0.14) */
    {172,215,"TINKERBAT","SCUTTLE DOCKS, RISKY'S ISLAND",0x7D,0x4DC8}, {220,0,"RISKY BOOTS","RISKY'S ISLAND",0x5F,0x6BFB},
    /* Dribble Fountain's (Android 0.46): at the end, so a saved list keeps its entries (link_monsters_load) */
    {26,0,"EYE BUBBLE","DRIBBLE FOUNTAIN",0x55,0x51DD}, {27,0,"MERMAN","DRIBBLE FOUNTAIN",0x55,0x78FD},
    {28,0,"WATER SPIRIT","DRIBBLE FOUNTAIN",0x57,0x665D}, {29,0,"SEA URCHIN","DRIBBLE FOUNTAIN",0x63,0x6E79} };
#define NMON ((int)(sizeof MON / sizeof MON[0]))
static struct { uint8_t seen[NMON], night[NMON], pal[NMON][64]; } mons;
static int monsDirty;
static int monCount(void) { int n = 0; for (int i = 0; i < NMON; i++) n += mons.seen[i]; return n; }
size_t link_monsters_save(uint8_t *buf, size_t cap) {
    if (!monsDirty || cap < 4 + sizeof mons) return 0;
    memcpy(buf, "SDM1", 4); memcpy(buf + 4, &mons, sizeof mons);
    monsDirty = 0;
    return 4 + sizeof mons;
}
void link_monsters_load(const uint8_t *buf, size_t n) {
    if (n < 4 || memcmp(buf, "SDM1", 4)) return;
    /* a list saved with fewer entries (46 before Dribble Fountain's): seen[old], night[old], pal[old][64], new entries unmet */
    size_t old = (n - 4) / 66;
    if ((n - 4) % 66 || old == 0 || old > (size_t)NMON) return;
    memset(&mons, 0, sizeof mons);
    memcpy(mons.seen, buf + 4, old); memcpy(mons.night, buf + 4 + old, old); memcpy(mons.pal, buf + 4 + 2 * old, old * 64);
}
static int monOfNode(const LinkIn *in, int bank, unsigned pc) {     /* the MON entry of a live object's script, or -1 */
    int t = -1; unsigned best = 0; const uint8_t *tt = in->rom + 0x0A * 0x4000;
    for (int k = 0; k < 256 && tt[k * 4] == 0x40; k++) {
        unsigned a = tt[k * 4 + 1] | tt[k * 4 + 2] << 8;
        if (tt[k * 4 + 3] == bank && a <= pc && a >= best) { best = a; t = k; }
    }
    if (t < 0) return -1;
    for (int i = 0; i < NMON; i++) if (MON[i].t0 == t || (MON[i].t1 && MON[i].t1 == t)) return i;
    return -1;
}
static void updateMonsters(const LinkIn *in) {
    if (!in->rom || in->romLen < 0x0A * 0x4000 + 1024 || rd(in, 0xC39D) != 2) return;
    int any = 0; uint8_t pal[64];
    for (int i = 0; i < 64; i++) { pal[i] = (uint8_t)rd(in, 0xC400 + i); if (i >= 32 && i < 48) any |= pal[i]; }
    if (!any) return;                                               /* the palettes aren't set up yet */
    int cx = rd16(in, 0xC9FB), cy = rd16(in, 0xC9FD), night = (rd(in, 0xC3EA) & 0x80) != 0;
    for (int n = 1; n < 32; n++) {                                  /* node 0 is Shantae */
        unsigned o = n * 0x7E;
        if (in->wram(3, o) != 0) continue;
        unsigned pc = in->wram(3, o + 2) | in->wram(3, o + 3) << 8;
        if (!pc) continue;
        int sx = (in->wram(3, o + 0x34) | in->wram(3, o + 0x35) << 8) - cx, sy = (in->wram(3, o + 0x37) | in->wram(3, o + 0x38) << 8) - cy;
        if (sx < -16 || sx >= 160 || sy < -16 || sy >= 136) continue;
        int e = monOfNode(in, in->wram(3, o + 4), pc);
        if (e < 0) continue;
        if (!mons.seen[e] || (mons.night[e] && !night)) { mons.seen[e] = 1; mons.night[e] = (uint8_t)night; memcpy(mons.pal[e], pal, 64); monsDirty = 1; }
    }
}

static long workN;
static void linkPoll(const LinkIn *in);
void link_work(const LinkIn *in) {
    if (++workN % 10 == 0) trackStats(in);
    if (workN % 12 == 0) updateMonsters(in);
    if (workN % 6 == 0) linkPoll(in);                           /* 0.28: shop, quiet, tour; 10 a second, as the page's tick */
    map_work(in);
}

/* ------------------------------------------------------------------ pages */
enum { P_SHANTAE, P_MAP, P_PROGRESS };
static int page;
static int lastSel, tick;
#define SIG_BOSS 4                                              /* bosses in lastSig: 64 + 5 bytes each, then page, dance pop-up, fps */
#define SIG_END (64 + SIG_BOSS * 5)                             /* then page, dance pop-up, fps (2), view, FF, tour step, tour shown */
static uint8_t lastSig[SIG_END + 8];
static int bossPanelOn;                                         /* a boss fight on the MAP page: the panel, not the map */
/* 0.28: what the Link screen shows in place of the page (link_draw), and the tour's card over it */
enum { VW_PAGE, VW_QUIET, VW_SHOP, VW_CARD };
static int view, tourShown;
/* 0.28 (Dual Playbook 05 "Should be standard" 7): FF, on until tapped again; its button held (LinkIn.ff) lights it too */
static int ffLatch;
int link_ff(int mode) {
    if (mode == 0 || mode == 1) ffLatch = mode;
    else if (mode == 2) ffLatch = !ffLatch;
    if (mode >= 0) memset(lastSig, 0xFF, sizeof lastSig);
    return ffLatch;
}
/* 0.28, the tour (link.js mark()): where the parts it frames were drawn on the page just drawn */
enum { TB_TABS, TB_ITEMS, TB_ZOOM, TB_SIDE, TB_TIMER, TB_VIEWS, TB_NOTE, TB_FF, TB_GEAR, TB_N };
static int tbox[TB_N][4];
static uint8_t thas[TB_N];
static void mark(int k, int x, int y, int w, int h) { tbox[k][0] = x; tbox[k][1] = y; tbox[k][2] = w; tbox[k][3] = h; thas[k] = 1; }
/* 0.26: a short line in the title bar instead of the place, ~2 s (link_draw runs ~6 times a second): LOADED SLOT n after
   the menu's load, and the quick save and load's (L+X / L+Y) */
static char noteTxt[32]; static int noteT;
void link_note(const char *s) { snprintf(noteTxt, sizeof noteTxt, "%s", s); noteT = tick + 12; memset(lastSig, 0xFF, sizeof lastSig); }
/* drag on the Link screen (dx, dy in Link pixels): pans the map */
static int mcard, signScroll;
void link_drag(int dx, int dy, const LinkIn *in) {
    (void)in;
    if (view != VW_PAGE || tourShown || page != P_MAP || bossPanelOn) return;   /* 0.28: not on the quiet screen, a shop or the tour */
    if (mcard == 5) signScroll -= dy;                           /* C_SIGNS: the signpost list scrolls */
    else map_pan(dx, dy);
}

static void frame(int x, int y, int w, int h, const char *title) {
    rect(x, y, w, h, PANEL);
    rect(x, y, w, 1, GOLD); rect(x, y + h - 1, w, 1, GOLD); rect(x, y, 1, h, GOLD); rect(x + w - 1, y, 1, h, GOLD);
    if (title) { rect(x + 8, y - 4, 8 * (int)strlen(title) + 8, 9, BG); text(title, x + 12, y - 4, GOLD); }
}
static void mmss(char *b, size_t n, int frames) { int s = frames / 60; snprintf(b, n, "%d:%02d", s / 60, s % 60); }

/* a framed 18 px slot with the game's icon: full colour when owned, faint when not */
static void slotIcon(int key, int have, int x, int y) {
    int edge = have ? LGREY : LINE2;
    rect(x, y, 18, 18, have ? DPURPLE : DARK2);
    rect(x, y, 18, 1, edge); rect(x, y + 17, 18, 1, edge); rect(x, y, 1, 18, edge); rect(x + 17, y, 1, 18, edge);
    drawIcon(F, key, x + 1, y + 1, have ? 0 : 2);
}
/* SHANTAE (link.js drawStatusFigure): hearts and gems, then Shantae in the gear she has beside items, stones, talismans
 * and the rest; below her what each gear piece she has lets her do */
#define FIG_X 6
#define FIG_Y 36
#define ITEM_X 86
#define ITEM_CW 38
#define ITEM_CH 20
static int itemMsgT;
static void pageShantae(const St *s) {
    char b[48];
    int full = s->maxHearts / 4;
    for (int i = 0; i < full && i < 14; i++) { int q = s->hearts - i * 4; heart(14 + i * 9, 25, q < 0 ? 0 : q > 4 ? 4 : q); }
    snprintf(b, sizeof b, "%d", s->gems); textR(b, 308, 24, WHITE); text("GEMS", 308 - 8 * ((int)strlen(b) + 5), 24, GEM);
    /* Shantae: the gear she has on her and the rest faint, as the game stacks them */
    rect(FIG_X - 1, FIG_Y - 1, FIG_W + 2, FIG_H + 2, DRED);
    if (haveFig) {
        static const uint8_t ORDER[4] = { 0, 2, 1, 3 };          /* boot, cuff, sash, tiara; s->gear is boot, sash, cuff, tiara */
        drawFigLayer(FIG_BODY, FIG_X, FIG_Y, 256);
        for (int i = 0; i < 4; i++) { int g = ORDER[i]; drawFigLayer(FIG_BOOT + g, FIG_X, FIG_Y, s->gear[g] ? 256 : 56); }
        drawFigLayer(FIG_TOP, FIG_X, FIG_Y, 256);
    }
    /* right of her: the 12 items (tap to equip) */
    mark(TB_ITEMS, ITEM_X, FIG_Y, 6 * ITEM_CW - 2, 2 * ITEM_CH - 2);
    for (int i = 0; i < 12; i++) {
        int x = ITEM_X + (i % 6) * ITEM_CW, y = FIG_Y + (i / 6) * ITEM_CH, n = s->items[i], on = i == s->equipped && n > 0;
        if (on) {
            rect(x, y, ITEM_CW - 2, ITEM_CH - 2, SEL);
            rect(x, y, ITEM_CW - 2, 1, GOLD); rect(x, y + ITEM_CH - 3, ITEM_CW - 2, 1, GOLD); rect(x, y, 1, ITEM_CH - 2, GOLD); rect(x + ITEM_CW - 3, y, 1, ITEM_CH - 2, GOLD);
        }
        slotIcon(ICON_ITEM + i, n > 0, x, y);
        if (n) { snprintf(b, sizeof b, "%d", n > 99 ? 99 : n); text(b, x + 19, y + 5, on ? GOLD : WHITE); }
    }
    /* stones and talismans */
    int ry = FIG_Y + 44, st = s->flags[0x1D], ta = s->flags[0x1E], got = 0, nd = 0;
    for (int i = 0; i < 4; i++) {
        slotIcon(ICON_STONE + i, !!(st & (0x10 << i)), ITEM_X + i * 19, ry);
        slotIcon(ICON_TAL + i, !!(ta & (0x10 << i)), ITEM_X + 82 + i * 19, ry);
        got += !!s->gear[i];
    }
    /* squids, fireflies, gear */
    ry += 22;
    drawIcon(F, ICON_SQUID, ITEM_X, ry, 0); snprintf(b, sizeof b, "%d", s->squids > 99 ? 99 : s->squids); text(b, ITEM_X + 18, ry + 5, TEAL);
    drawIcon(F, ICON_FLY, ITEM_X + 76, ry, 0); snprintf(b, sizeof b, "%d", s->fireflies > 99 ? 99 : s->fireflies); text(b, ITEM_X + 94, ry + 5, INK);
    snprintf(b, sizeof b, "GEAR %d/4", got); text(b, ITEM_X + 152, ry + 5, got == 4 ? GOLD : LGREY);
    /* the equipped item and what it does */
    ry += 19;
    if (itemMsgT > tick) text("NONE LEFT", ITEM_X, ry, RED);
    else if (s->equipped < 12 && s->items[s->equipped]) { text(ITEMS[s->equipped], ITEM_X, ry, GOLD); text(ITEM_NOTE[s->equipped], ITEM_X, ry + 10, LGREY); }
    else text("TAP AN ITEM TO EQUIP", ITEM_X, ry, GREY);
    /* the dances: tap for the list */
    for (int i = 0; i < 11; i++) nd += s->dances[i];
    snprintf(b, sizeof b, "DANCES %d OF 11", nd); text(b, ITEM_X, 152, LGREY);
    /* below her: what each gear piece she has lets her do */
    static const char *GEAR_NOTE[4] = { "BOOT DOUBLE-TAP UP: SPIN KICK", "SASH ATTACK IN A KICK: DRILL", "CUFF HOLD ATTACK: ELBOW DASH", "TIARA ATTACK IN A DASH: TWIRL" };
    int y = 178;
    for (int i = 0; i < 4; i++) if (s->gear[i]) { text(GEAR_NOTE[i], FIG_X, y, LGREY); y += 10; }
}

/* the 100% checklist (link.js completion): PROGRESS > ITEMS and the ending card */
typedef struct { const char *name; int got, of; } Row;
static int completion(const St *s, Row R[6]) {
    int holders = (s->maxHearts - 12) / 4; if (holders < 0) holders = 0; if (holders > 7) holders = 7;
    int warps = 0; for (int k = 5; k <= 9; k++) warps += s->dances[k];
    int squids = s->squidGot; if (warps * 4 + s->squids > squids) squids = warps * 4 + s->squids; if (squids > 20) squids = 20;
    int gear = 0; for (int i = 0; i < 4; i++) gear += !!s->gear[i];
    int dances = 0; for (int i = 0; i < 11; i++) dances += s->dances[i];
    Row r[6] = { {"HEART HOLDERS", holders, 7}, {"FIREFLIES", s->fireflies > 12 ? 12 : s->fireflies, 12},
        {"WARP SQUIDS", squids, 20}, {"TALISMANS", s->tals, 4}, {"FIGHTER GEAR", gear, 4}, {"DANCES", dances, 11} };
    int done = 0, total = 0; for (int i = 0; i < 6; i++) { R[i] = r[i]; done += r[i].got; total += r[i].of; }
    return done * 100 / total;
}
/* frames -> h:mm:ss at the Game Boy's 59.7275 Hz. 0.21: in 64 bits; `long` is 32 bits on the 3DS, so frames * 10000
   overflowed past 214,748 frames (about an hour) and PLAY TIME went negative and counted down (the count itself was right) */
static void hms(char *b, size_t n, long frames) {
    long s = (long)((long long)frames * 10000 / 597275);
    snprintf(b, n, "%ld:%02ld:%02ld", s / 3600, s / 60 % 60, s % 60);
}

enum { V_ITEMS, V_STORY, V_STATS, V_MONSTERS };                 /* as kept in the settings file */
static int storyOpen, statArm;
static void viewItems(const St *s) {
    char b[40]; Row R[6];
    int pc = completion(s, R), done = 0, total = 0;
    for (int i = 0; i < 6; i++) { done += R[i].got; total += R[i].of; }
    frame(6, 44, 308, 174, "COLLECTION");
    snprintf(b, sizeof b, "COMPLETION %d%%", pc); text(b, 14, 54, GOLD);
    rect(14, 66, 292, 4, SEL); rect(14, 66, 292 * done / total, 4, GOLD);
    for (int i = 0; i < 6; i++) {
        int y = 80 + i * 22, ok = R[i].got >= R[i].of;
        rect(12, y - 3, 296, 14, PANEL + (i & 1));
        text(R[i].name, 16, y, ok ? GREEN : INK);
        snprintf(b, sizeof b, "%d/%d", R[i].got, R[i].of); textR(b, 304, y, ok ? GREEN : WHITE);
    }
}
/* the story hint (link.js STORY), hidden until tapped: the next step from the stones and transformation dances */
static const char *STORY[][2] = {
    { "THE STEAM ENGINE", "RISKY STOLE SCUTTLE TOWN'S STEAM ENGINE. HEAD EAST THROUGH SCARECROW FIELD AND SPIDERWOOD FOREST TO WATER TOWN, THEN INTO THE DRIBBLE FOUNTAIN LABYRINTH." },
    { "DRIBBLE FOUNTAIN", "YOU HAVE THE MONKEY DANCE: CLIMB WALLS WITH IT IN DRIBBLE FOUNTAIN, FIND THE BOSS AND WIN THE DRIBBLE STONE." },
    { "THE GOLEM STONE", "NEXT STONE: HEAD FOR OASIS TOWN IN THE DESERT, THEN FIND THE GOLEM MINE." },
    { "GOLEM MINE", "YOU HAVE THE ELEPHANT DANCE: SMASH THROUGH BLOCKS IN THE GOLEM MINE AND BEAT ITS BOSS FOR THE GOLEM STONE." },
    { "THE ZOMBIE CARAVAN", "FIND THE ZOMBIE CARAVAN. IT ONLY APPEARS AT NIGHT. ROTTYTOPS CAN TAKE YOU TO THE CACKLE MOUND LABYRINTH." },
    { "CACKLE MOUND", "YOU HAVE THE SPIDER DANCE: CLIMB WEBS AND WALLS IN CACKLE MOUND AND BEAT ITS BOSS FOR THE SIMMER STONE." },
    { "THE TWINKLE STONE", "LAST STONE: THE TWINKLE PALACE NEAR THE TOP OF MOUNT POINTY. BANDIT TOWN IS ON THE WAY." },
    { "TWINKLE PALACE", "YOU HAVE THE HARPY DANCE: FLY THROUGH TWINKLE PALACE AND BEAT ITS BOSS FOR THE TWINKLE STONE." },
    { "RISKY BOOTS", "ALL FOUR STONES ARE YOURS. TAKE THE FIGHT TO RISKY BOOTS AND HER TINKERTANK." } };
static int storyStep(const St *s) {
    for (int k = 0; k < 4; k++) if (!(s->flags[0x1D] & (0x10 << k))) return k * 2 + (s->dances[k] ? 1 : 0);
    return 8;
}
static void viewStory(const St *s) {
    char b[48];
    int step = storyStep(s);
    frame(6, 44, 308, 174, "STORY");
    text("STONES", 14, 56, LGREY);
    for (int i = 0; i < 4; i++) {
        int have = !!(s->flags[0x1D] & (0x10 << i)), x = 70 + i * 22;
        if (!(have && drawIcon(F, ICON_STONE + i, x, 52, 0))) rect(x + 4, 56, 8, 8, have ? GEM : SEL);
    }
    snprintf(b, sizeof b, "STEP %d OF 9", step + 1); text(b, 14, 76, GOLD);
    rect(14, 88, 292, 3, SEL); rect(14, 88, 292 * step / 8, 3, GOLD);
    if (!storyOpen) {
        rect(14, 100, 292, 32, PANEL); rect(14, 100, 292, 1, GOLD); rect(14, 131, 292, 1, GOLD); rect(14, 100, 1, 32, GOLD); rect(305, 100, 1, 32, GOLD);
        textC("TAP TO SHOW A HINT", 160, 106, WHITE); textC("(SPOILS THE NEXT STEP)", 160, 118, GREY);
        return;
    }
    text(STORY[step][0], 14, 100, INK);
    /* the hint, word-wrapped to 36 letters a line */
    const char *p = STORY[step][1]; int y = 114;
    while (*p && y < 196) {
        int n = (int)strlen(p), cut = n;
        if (n > 36) { cut = 36; while (cut > 0 && p[cut] != ' ') cut--; if (!cut) cut = 36; }
        snprintf(b, sizeof b, "%.*s", cut, p); text(b, 14, y, LGREY);
        p += cut; while (*p == ' ') p++;
        y += 11;
    }
    text("TAP TO HIDE", 14, 204, GREY);
}
static void viewStats(void) {
    char v[8][24];
    hms(v[0], sizeof v[0], prefs.t);
    snprintf(v[1], 24, "%ld", (long)prefs.gemsIn); snprintf(v[2], 24, "%ld", (long)prefs.gemsOut);
    snprintf(v[3], 24, "%ld", (long)prefs.items);
    if (prefs.hearts % 4) snprintf(v[4], 24, "%ld.%02ld", (long)prefs.hearts / 4, (long)prefs.hearts % 4 * 25); else snprintf(v[4], 24, "%ld", (long)prefs.hearts / 4);
    snprintf(v[5], 24, "%ld", (long)prefs.deaths); snprintf(v[6], 24, "%ld", (long)prefs.dances); snprintf(v[7], 24, "%ld", (long)prefs.nights);
    static const char *L[8] = { "PLAY TIME", "GEMS EARNED", "GEMS SPENT", "ITEMS USED", "HEARTS LOST", "TIMES DOWN", "DANCES", "NIGHTS" };
    frame(6, 44, 308, 174, "STATS");
    for (int i = 0; i < 8; i++) {
        int y = 56 + i * 17;
        rect(12, y - 4, 296, 15, PANEL + (i & 1));
        text(L[i], 16, y, LGREY); textR(v[i], 304, y, WHITE);
    }
    char b[24]; time_t t = (time_t)prefs.since; struct tm *d = gmtime(&t);
    if (d) { snprintf(b, sizeof b, "SINCE %02d/%02d/%02d", d->tm_mon + 1, d->tm_mday, d->tm_year % 100); text(b, 14, 199, GREY); }
    int armed = statArm > tick;
    rect(242, 194, 64, 18, armed ? RED : PANEL); rect(242, 194, 64, 1, GOLD); rect(242, 211, 64, 1, GOLD);
    textC(armed ? "SURE?" : "RESET", 274, 199, WHITE);
}
/* a monster's cel, fitted and centred in a box; 0 if it doesn't decode */
static int drawCel(const LinkIn *in, int m, int bx, int by, int bw, int bh) {
    int bank = MON[m].bank; unsigned cp = MON[m].cel;
    unsigned lp = romb(in, bank, cp) | romb(in, bank, cp + 1) << 8, tb = romb(in, bank, cp + 8) | romb(in, bank, cp + 9) << 8;
    int n = romb(in, bank, lp + 0x20);
    if (!n || n > 40) return 0;
    int nt = romb(in, bank, tb) * 2, x0 = 9999, y0 = 9999, x1 = -9999, y1 = -9999;
    for (int k = 0; k < n; k++) {
        int dy = (int8_t)romb(in, bank, lp + 0x23 + 3 * k), dx = (int8_t)romb(in, bank, lp + 0x24 + 3 * k);
        if (dx < x0) x0 = dx;
        if (dy < y0) y0 = dy;
        if (dx + 8 > x1) x1 = dx + 8;
        if (dy + 16 > y1) y1 = dy + 16;
    }
    int W = x1 - x0, H = y1 - y0;
    if (W <= 0 || H <= 0 || W > 256 || H > 256) return 0;
    uint16_t pal[32]; for (int i = 0; i < 32; i++) pal[i] = cgb565(mons.pal[m], i);
    int sc = 65536, s2 = bw * 65536 / W, s3 = bh * 65536 / H;        /* never bigger than the game draws it */
    if (s2 < sc) sc = s2;
    if (s3 < sc) sc = s3;
    int ox = bx + (bw - (W * sc >> 16)) / 2, oy = by + (bh - (H * sc >> 16)) / 2;
    for (int k = 0; k < n; k++) {
        int dy = (int8_t)romb(in, bank, lp + 0x23 + 3 * k), dx = (int8_t)romb(in, bank, lp + 0x24 + 3 * k), at = romb(in, bank, lp + 0x25 + 3 * k);
        for (int half = 0; half < 2; half++) {
            int ti = 2 * k + half; if (ti >= nt) continue;
            for (int r = 0; r < 8; r++) {
                int lo = romb(in, bank, tb + 1 + ti * 16 + r * 2), hi = romb(in, bank, tb + 1 + ti * 16 + r * 2 + 1);
                for (int x = 0; x < 8; x++) {
                    int v = ((lo >> (7 - x)) & 1) | (((hi >> (7 - x)) & 1) << 1); if (!v) continue;
                    int xx = (at & 0x20) ? 7 - x : x, yy = r + half * 8; if (at & 0x40) yy = 15 - yy;
                    int px = ox + ((dx - x0 + xx) * sc >> 16), py = oy + ((dy - y0 + yy) * sc >> 16);
                    if (px >= 0 && px < FW && py >= 0 && py < FH) F[py * FW + px] = pal[(at & 7) * 4 + v];
                }
            }
        }
    }
    return 1;
}
/* PROGRESS > MONSTERS: every enemy, lit up with its picture the first time it's on screen; unmet ones show where to look */
#define MON_X 6
#define MON_Y 40
#define MON_CW 44
#define MON_CH 40
#define MON_COLS 7
#define MON_ROWS 3
#define MON_TOP (MON_Y + 18)
#define MON_INFO 198
#define MON_PAGES ((NMON + MON_COLS * MON_ROWS - 1) / (MON_COLS * MON_ROWS))
static int monScroll, monPick = -1;
static void viewMonsters(const LinkIn *in) {
    char b[24]; int seen = monCount();
    snprintf(b, sizeof b, "MET %d OF %d", seen, NMON); text(b, MON_X, MON_Y, GOLD);
    rect(MON_X, MON_Y + 10, 308, 3, DARK1); rect(MON_X, MON_Y + 10, 308 * seen / NMON, 3, GOLD);
    int start = monScroll * MON_COLS * MON_ROWS;
    for (int k = 0; k < MON_COLS * MON_ROWS && start + k < NMON; k++) {
        int m = start + k, x = MON_X + (k % MON_COLS) * MON_CW, y = MON_TOP + (k / MON_COLS) * MON_CH, on = mons.seen[m], pick = monPick == m;
        rect(x + 1, y + 1, MON_CW - 2, MON_CH - 2, pick ? SEL : on ? DPURPLE : DARK2);
        int edge = pick ? GOLD : on ? LINE1 : LINE2;
        rect(x + 1, y + 1, MON_CW - 2, 1, edge); rect(x + 1, y + MON_CH - 2, MON_CW - 2, 1, edge);
        rect(x + 1, y + 1, 1, MON_CH - 2, edge); rect(x + MON_CW - 2, y + 1, 1, MON_CH - 2, edge);
        if (!(on && drawCel(in, m, x + 3, y + 3, MON_CW - 6, MON_CH - 6))) textC(on ? "!" : "?", x + MON_CW / 2, y + MON_CH / 2 - 4, on ? INK : LINE2);
    }
    if (monPick >= 0) {
        int met = mons.seen[monPick];
        text(met ? MON[monPick].name : "???", MON_X, MON_INFO, met ? WHITE : GREY);
        text(MON[monPick].where, MON_X, MON_INFO + 10, LGREY);
    } else text("TAP ONE FOR ITS NAME", MON_X, MON_INFO + 4, GREY);
    snprintf(b, sizeof b, "%d/%d >", monScroll + 1, MON_PAGES); textR(b, MON_X + 308, MON_INFO + 10, GOLD);
}
static void tapMonsters(int x, int y) {
    if (y >= MON_INFO - 2 && x >= MON_X + 244) { monScroll = (monScroll + 1) % MON_PAGES; monPick = -1; return; }
    if (y < MON_TOP || y >= MON_TOP + MON_ROWS * MON_CH || x < MON_X || x >= MON_X + MON_COLS * MON_CW) return;
    int m = monScroll * MON_COLS * MON_ROWS + (y - MON_TOP) / MON_CH * MON_COLS + (x - MON_X) / MON_CW;
    if (m < NMON) monPick = monPick == m ? -1 : m;
}
static const uint8_t PROG_TAB[4] = { V_ITEMS, V_MONSTERS, V_STORY, V_STATS };
static void pageProgress(const St *s, const LinkIn *in) {
    static const char *V[4] = { "ITEMS", "MONSTERS", "STORY", "STATS" };
    mark(TB_VIEWS, 6, 23, 3 * 77 + 75, 13);
    for (int i = 0; i < 4; i++) {
        int on = prefs.progView == PROG_TAB[i], x = 6 + i * 77;
        rect(x, 23, 75, 13, on ? SEL : PANEL);
        if (on) rect(x, 35, 75, 1, GOLD);
        textC(V[i], x + 38, 26, on ? WHITE : LGREY);
    }
    if (prefs.progView == V_STORY) viewStory(s); else if (prefs.progView == V_STATS) viewStats();
    else if (prefs.progView == V_MONSTERS) viewMonsters(in); else viewItems(s);
}

/* the dance list. Select in play starts a dance and pops the list up; it closes once she moves, after 20 s or on another
 * map. The note in the tab bar opens it too and it then stays until closed.
 * Auto dance (link.js danceFor, 0.33): tap a learned dance and the app dances it. Select starts the beat; input k is taken
 * when pressed at frame 18 + 64k after it (a window of about 24 frames; SHANTAE-RAM.md "Dance timing"). link_dance_pad
 * plays the presses on the game's own frames, so fast-forward and frame skip keep the beat. */
static struct { int on, manual, t, x, y, map; } dp;
static struct { uint16_t pad[16]; uint8_t len[16]; int n, i, left, which; } ad;
/* The player's own Select: the beat then runs until she moves or dances, and another Select does nothing. A dance can start
 * on any later beat (frame 20 + 64n from the press, +-10; driver, 0.14), so auto dance joins it without pressing Select. */
static struct { int on, x, y, map; long at; } beat;
static long adFrames;
static int adBusy(void) { return ad.i < ad.n; }
static unsigned danceBit(char k) { return k == 'U' ? 16 : k == 'D' ? 32 : k == 'L' ? 64 : k == 'R' ? 128 : k == 'A' ? 256 : 1; }
static void adStep(unsigned pad, int len) { ad.pad[ad.n] = (uint16_t)pad; ad.len[ad.n++] = (uint8_t)len; }
static void danceFor(int i) {
    const char *keys = DANCES[i][1];
    ad.n = ad.i = 0; ad.which = i;
    if (beat.on) {                                               /* on the next beat of the player's own (already counted) */
        int el = (int)(adFrames - beat.at), wait = (20 - el % 64 + 64) % 64;
        if (wait < 6) wait += 64;
        adStep(0, wait);
    } else {
        adStep(4, 2);                                            /* Select */
        adStep(0, 18);
        prefs.dances++; prefsDirty = 1;                          /* link_draw's count only sees the player's own Select */
    }
    for (int k = 0; keys[k]; k++) { if (k) adStep(0, 61); adStep(danceBit(keys[k]), 3); }
    ad.left = ad.len[0];
    beat.on = 0; dp.on = 0;
}
unsigned link_dance_pad(void) {
    adFrames++;
    if (!adBusy()) return 0;
    unsigned p = ad.pad[ad.i];
    if (--ad.left <= 0 && ++ad.i < ad.n) ad.left = ad.len[ad.i];
    return p;
}
/* a dance input: an arrow, or the button's letter */
static void danceKey(char k, int x, int y, int c) {
    static const char *UP[7] = { "...#...", "..###..", ".#.#.#.", "...#...", "...#...", "...#...", "...#..." };
    if (k == 'A' || k == 'B') { glyph(k, x, y, c); return; }
    for (int j = 0; j < 7; j++) for (int i = 0; i < 7; i++) if (UP[j][i] == '#') {
        int px = k == 'U' ? i : k == 'D' ? i : k == 'L' ? j : 6 - j, py = k == 'U' ? j : k == 'D' ? 6 - j : i;
        rect(x + px, y + py, 1, 1, c);
    }
}
#define DP_ROW0 46
#define DP_ROWH 14
static void dancePop(const St *s) {
    char b[24]; int busy = adBusy(), n = 0, auto_ = s->state == 2;
    frame(14, 28, 292, 190, "DANCES");
    text(busy ? "DANCING..." : auto_ ? "TAP TO AUTOMATICALLY PERFORM:" : "SELECT, THEN ON THE BEAT:", 24, 34, busy ? GOLD : LGREY);
    for (int i = 0; i < 11; i++) {
        int y = DP_ROW0 + i * DP_ROWH, have = s->dances[i], on = busy && ad.which == i, len = (int)strlen(DANCES[i][1]);
        n += have;
        if (on) rect(20, y - 3, 280, DP_ROWH - 1, SEL);
        text(have ? DANCES[i][0] : "?????", 24, y, on ? GOLD : have ? INK : GREY);
        for (int k = 0; k < len; k++) danceKey(DANCES[i][1][k], 296 - (len - k) * 10, y, have ? WHITE : GREY);
    }
    snprintf(b, sizeof b, "%d OF 11 LEARNED", n); text(b, 24, DP_ROW0 + 11 * DP_ROWH + 2, GOLD);
}
/* a tap with the list open: a learned dance is danced; anything else closes the list */
static void tapDancePop(int x, int y, const St *s) {
    int r = (y - (DP_ROW0 - 3)) / DP_ROWH;
    if (x >= 14 && x < 306 && y >= DP_ROW0 - 3 && r < 11 && s->state == 2 && s->dances[r] && !adBusy()) danceFor(r);
    else dp.on = 0;
}
static const char *NOTE_PX[8] = { "....####", "....#..#", "....#..#", "....#..#", "..###.##", ".####.##", ".####...", "..##...." };
/* the tab bar (0.28): SHANTAE, MAP and PROGRESS 80 wide, then the note, then FF in the corner (0.1-0.27: 92 wide tabs
   and the note in the corner) */
#define TAB_Y 222
#define TAB_W 82                                                /* a tab and its gap */
#define NOTE_X 246
#define NOTE_W 36
#define FF_X 284
#define FF_W 36
static void noteButton(void) {
    rect(NOTE_X, TAB_Y, NOTE_W, 18, dp.on ? SEL : PANEL);
    if (dp.on) { rect(NOTE_X, TAB_Y, NOTE_W, 1, GOLD); rect(NOTE_X, 239, NOTE_W, 1, GOLD); rect(NOTE_X, TAB_Y, 1, 18, GOLD); rect(NOTE_X + NOTE_W - 1, TAB_Y, 1, 18, GOLD); }
    for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) if (NOTE_PX[j][i] == '#') rect(NOTE_X + 14 + i, 227 + j, 1, 1, dp.on ? GOLD : LGREY);
    mark(TB_NOTE, NOTE_X, TAB_Y, NOTE_W, 18);
}
/* FF (link.js ffButton): lit (the tab colour, a gold line and arrows) while on or while its button is held */
static const char *FF_PX[7] = { "#...#...", "##..##..", "###.###.", "########", "###.###.", "##..##..", "#...#..." };
static void ffButton(int on) {
    rect565(FF_X + 1, TAB_Y, FF_W - 2, LINK_H - TAB_Y, on ? COL[SEL] : RGB(26, 12, 36));
    rect(FF_X + 1, TAB_Y, FF_W - 2, 1, on ? GOLD : DRED);
    int gx = FF_X + (FF_W - 8) / 2, gy = TAB_Y + (LINK_H - TAB_Y - 7) / 2;
    for (int j = 0; j < 7; j++) for (int i = 0; i < 8; i++) if (FF_PX[j][i] == '#') rect(gx + i, gy + j, 1, 1, on ? GOLD : LGREY);
    mark(TB_FF, FF_X, TAB_Y, FF_W, LINK_H - TAB_Y);
}

/* the gear in the top right corner (opens the menu), drawn here */
static const char *GEAR_PX[] = { ".....###.....", "..#..###..#..", ".###########.", "..#########..", "..###...###..",
    "####.....####", "####.....####", "####.....####", "..###...###..", "..#########..", ".###########.", "..#..###..#..",
    ".....###....." };
static void gear(int x, int y, int c) {
    for (int j = 0; j < 13; j++) for (int i = 0; i < 13; i++) if (GEAR_PX[j][i] == '#') rect(x + i, y + j, 1, 1, c);
}
#define GEAR_X 303
#define GEAR_Y 3

/* ------------------------------------------------------------------ ending card (link.js endingCard)
 * While the credits roll (and on THE END after them) node 0 or 1 runs the credits code: bank $1C, PC $7040 and up
 * (SHANTAE-RAM.md, "Defeat and ending"). The card shows the date and time, play time and collection, and a box to sign
 * with the stylus. SAVE hands the signed card to the frontend (link_hall_take), which appends it to a file.
 * 0.28 (Dual Playbook 05 "End report", Android 0.65): the date and time beside the signature field, on its row, so the field
 * takes the date line's room (0.9-0.27: the date over the rows and the field the card's width, 304 x 94; now 216 x 109) */
#define SIG_X 8
#define SIG_Y 97
#define SIG_W 216
#define SIG_H 109
#define DATE_X (SIG_X + SIG_W + 8)                              /* the date's column: 10 letters, the clock at 2x under it */
static struct { int on, saved, pc, penX, penY, monsters; long frames; int32_t deaths; char date[12], clock[8]; Row rows[6]; } card;
static uint8_t sigPx[SIG_W * SIG_H], hallBuf[64 + SIG_W * SIG_H / 8];
static size_t hallLen;
static int inCredits(const LinkIn *in, const St *s) {
    if (s->state == 2 || s->state == 5) return 0;
    for (int i = 0; i < 2; i++) {
        int o = i * 0x7E + 2, pc = in->wram(3, o) | in->wram(3, o + 1) << 8, bank = in->wram(3, o + 2);
        if (bank == 0x1C && pc >= 0x7040) return 1;
    }
    return 0;
}
static void cardStart(const St *s) {
    memset(&card, 0, sizeof card); memset(sigPx, 0, sizeof sigPx);
    card.on = 1; card.penX = -1;
    time_t t = time(NULL); struct tm *d = gmtime(&t);       /* the 3DS clock is local time */
    if (d) { snprintf(card.date, sizeof card.date, "%04d-%02d-%02d", d->tm_year + 1900, d->tm_mon + 1, d->tm_mday);
             snprintf(card.clock, sizeof card.clock, "%02d:%02d", d->tm_hour, d->tm_min); }
    card.pc = completion(s, card.rows); card.frames = prefs.t; card.deaths = prefs.deaths; card.monsters = monCount();
    prefsDirty = 1;
}
static void endingCard(void) {
    text("QUEST COMPLETE", 6, 6, GOLD); gear(GEAR_X, GEAR_Y, LGREY);
    rect(0, 18, LINK_W, 1, SEL);
    struct { const char *l; char v[16]; int c; } R[10];
    int n = 0;
    R[n].l = "PLAY TIME"; hms(R[n].v, 16, card.frames); R[n++].c = WHITE;
    R[n].l = "COMPLETION"; snprintf(R[n].v, 16, "%d%%", card.pc); R[n].c = card.pc >= 100 ? GREEN : GOLD; n++;
    static const char *SHORT[6] = { "HEARTS", "FIREFLIES", "WARP SQUIDS", "TALISMANS", "GEAR", "DANCES" };
    for (int i = 0; i < 6; i++) { R[n].l = SHORT[i]; snprintf(R[n].v, 16, "%d/%d", card.rows[i].got, card.rows[i].of);
                                  R[n++].c = card.rows[i].got >= card.rows[i].of ? GREEN : WHITE; }
    R[n].l = "MONSTERS MET"; snprintf(R[n].v, 16, "%d/%d", card.monsters, NMON); R[n++].c = card.monsters >= NMON ? GREEN : WHITE;
    R[n].l = "TIMES DOWN"; snprintf(R[n].v, 16, "%ld", (long)card.deaths); R[n++].c = WHITE;
    for (int i = 0; i < n; i++) {
        int col = i / 5, row = i % 5, x0 = 8 + col * 156;
        text(R[i].l, x0, 25 + row * 11, LGREY); textR(R[i].v, x0 + 148, 25 + row * 11, R[i].c);
    }
    text(card.saved ? "SIGNED AND SAVED" : "SIGN YOUR NAME", SIG_X, SIG_Y - 12, card.saved ? GREEN : INK);
    rect(SIG_X - 1, SIG_Y - 1, SIG_W + 2, SIG_H + 2, PANEL); rect(SIG_X, SIG_Y, SIG_W, SIG_H, BG);
    rect(SIG_X + 8, SIG_Y + SIG_H - 9, SIG_W - 16, 1, SEL);                /* the signing line */
    for (int j = 0; j < SIG_H; j++) for (int i = 0; i < SIG_W; i++) if (sigPx[j * SIG_W + i]) F[(SIG_Y + j) * LINK_W + SIG_X + i] = COL[WHITE];
    {   /* 0.28: the date over the time (2x), beside the field in the middle of its height (link.js endingCard, beside) */
        int mid = SIG_Y + SIG_H / 2;
        text(card.date, DATE_X, mid - 14, WHITE);
        textC2(card.clock, DATE_X + 40, mid - 2, GOLD);
    }
    if (!card.saved) {
        rect(204, 212, 48, 18, PANEL); textC("CLEAR", 228, 217, LGREY);
        rect(258, 212, 54, 18, SEL); textC("SAVE", 285, 217, WHITE);
    }
}
static void sigDot(int x, int y) {                              /* a 2 px pen */
    for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) {
        int px = x - SIG_X + i, py = y - SIG_Y + j;
        if (px >= 0 && px < SIG_W && py >= 0 && py < SIG_H) sigPx[py * SIG_W + px] = 1;
    }
}
void link_pen(int x, int y) {
    if (!card.on || card.saved) return;
    if (x < 0 || x < SIG_X || x >= SIG_X + SIG_W || y < SIG_Y || y >= SIG_Y + SIG_H) { card.penX = -1; return; }
    if (card.penX < 0) sigDot(x, y);
    else {                                                      /* a line from the last point (Bresenham) */
        int x0 = card.penX, y0 = card.penY, dx = x > x0 ? x - x0 : x0 - x, dy = -(y > y0 ? y - y0 : y0 - y);
        int sx = x0 < x ? 1 : -1, sy = y0 < y ? 1 : -1, err = dx + dy;
        for (int k = 0; k < 1000; k++) {
            sigDot(x0, y0);
            if (x0 == x && y0 == y) break;
            int e2 = 2 * err;
            if (e2 >= dy) { err += dy; x0 += sx; }
            if (e2 <= dx) { err += dx; y0 += sy; }
        }
    }
    card.penX = x; card.penY = y;
}
/* the signed card, once, for the frontend to append to its file: "SDH2" (0.14; "SDH1" had no monsters), date, clock, play
 * frames, completion, times down, width, height, monsters met, then the signature as SIG_W x SIG_H bits */
size_t link_hall_take(uint8_t *buf, size_t cap) {
    size_t n = hallLen;
    if (!n || cap < n) return 0;
    memcpy(buf, hallBuf, n); hallLen = 0;
    return n;
}
static void cardSave(void) {
    int ink = 0; for (size_t i = 0; i < sizeof sigPx; i++) ink |= sigPx[i];
    if (!ink) return;
    uint8_t *p = hallBuf;
    memcpy(p, "SDH2", 4); memcpy(p + 4, card.date, 12); memcpy(p + 16, card.clock, 8);
    int32_t v[6] = { (int32_t)card.frames, card.pc, card.deaths, SIG_W, SIG_H, card.monsters }; memcpy(p + 24, v, sizeof v);
    p += 24 + sizeof v;
    memset(p, 0, SIG_W * SIG_H / 8);
    for (int i = 0; i < SIG_W * SIG_H; i++) if (sigPx[i]) p[i >> 3] |= 0x80 >> (i & 7);
    hallLen = (size_t)(p - hallBuf) + SIG_W * SIG_H / 8;
    card.saved = 1;
}

/* ------------------------------------------------------------------ boss health (link.js 0.20; the panel 0.16; all bosses 0.17)
 * A boss is an object node (WRAM bank 3, 32 of them every $7E from $D000): the one that runs the boss's script. Which slot
 * that is differs from fight to fight, so every slot is looked at, and the map id ($CBFD) isn't used: only warps and reloads
 * write it. Each entry: the script bank and the PC windows its fight uses (no other object of that fight does), the full
 * health, and where the health is (a kind and an offset). In a fight the MAP page shows the panel instead of the map; the
 * other pages keep the small bar. Numbers and how they were found: SHANTAE-RAM.md "Object nodes and bosses". */
enum { BH_8, BH_16, BH_ADDR, BH_HITS, BH_TANK };   /* 8-bit in the node; 16-bit in the node, below 0 when beaten; the same at $C021;
                                                      a count of hits taken; the Tinkertank (its parts and core) */
static const struct { const char *name; uint8_t bank, kind, off, full; uint16_t win[2][2]; } BOSS[] = {
    { "TINKER SHIP", 0x1A, BH_8, 0x64, 10, {{0x5300, 0x5600}} },         /* 1 off a hit */
    { "GIANT EYE", 0x1B, BH_ADDR, 0, 8, {{0x4FE0, 0x5750}} },            /* Dribble Fountain, 2 off a hit */
    { "GOLEM", 0x25, BH_16, 0x64, 39, {{0x5575, 0x55D4}} },              /* Golem Mine, 2 off a hit */
    { "HORNED KNIGHT", 0x25, BH_16, 0x64, 29, {{0x6600, 0x7300}} },      /* Cackle Mound, 1 off a whip hit */
    { "DRAGON RIDER", 0x27, BH_16, 0x6D, 11, {{0x6D00, 0x7780}} },       /* Twinkle Palace (0.25: the user's name, was PILLAR MASK),
                                                                            1 off a whip hit while it's down */
    { "TINKERTANK", 0x1B, BH_TANK, 0x63, 39, {{0x6CB0, 0x6CC6}} },       /* four cogs, their stones, then the core */
    { "RISKY BOOTS", 0x17, BH_HITS, 0x6A, 25, {{0x4FF0, 0x6600}, {0x6610, 0x6F00}} } };   /* the hideout */
#define NBOSS ((int)(sizeof BOSS / sizeof BOSS[0]))
#define NODE(i) ((i) * 0x7E)
static struct { const char *name; int hp, max; } boss[NBOSS + 2]; static int nboss;   /* the bosses up now, in BOSS's order */
static void bossAdd(const char *name, int hp, int max) { if (nboss < NBOSS + 2) { boss[nboss].name = name; boss[nboss].hp = hp; boss[nboss++].max = max; } }
static int nodeB(const LinkIn *in, int i, int o) { return in->wram(3, NODE(i) + o) & 255; }
static int nodeW(const LinkIn *in, int i, int o) { return nodeB(in, i, o) | nodeB(in, i, o + 1) << 8; }
/* the Tinkertank: the cogs and stones left ($C015-$C018, one per corner: 0 whole, 1 cog broken, 2 and 3 its stone too; the
 * coloured stones were LAMPS until 0.25, the user's word), and the core behind the shutter (39, only hit once all four stones
 * are broken): the node with the core's hook, 39 while it isn't loaded. The core is beaten below 0, so it's shown one more
 * (0.25, link.js Link 0.19): 40 full, 1 at its last hit */
static void readTank(const LinkIn *in, int b) {
    int core = BOSS[b].full, cogs = 0, stones = 0;
    for (int j = 0; j < 32; j++) {
        int hk = nodeW(in, j, 0x1B);
        if (nodeB(in, j, 0x19) == 0x1B && nodeB(in, j, 0x1A) == 0xC3 && hk >= 0x71A0 && hk < 0x7300) { core = nodeW(in, j, BOSS[b].off); break; }
    }
    if (core > 0x7FFF) return;                                  /* beaten */
    for (int i = 0; i < 4; i++) { int v = rd(in, 0xC015 + i) & 0x7F; cogs += !v; stones += v < 2; }
    bossAdd(BOSS[b].name, (core < BOSS[b].full ? core : BOSS[b].full) + 1, BOSS[b].full + 1);
    if (cogs) bossAdd("COGS LEFT", cogs, 4);
    if (stones) bossAdd("STONES LEFT", stones, 4);
}
static void readBoss(const LinkIn *in, const St *s) {
    nboss = 0;
    if (s->state != 2 || !in->wram) return;
    uint8_t stt[32], bk[32]; int pc[32];
    for (int i = 0; i < 32; i++) { stt[i] = nodeB(in, i, 0); bk[i] = nodeB(in, i, 4); pc[i] = nodeW(in, i, 2); }
    for (int b = 0; b < NBOSS; b++) {
        int at = -1;
        for (int i = 0; i < 32 && at < 0; i++) if (stt[i] != 0xFF && bk[i] == BOSS[b].bank)
            for (int w = 0; w < 2; w++) if (pc[i] >= BOSS[b].win[w][0] && pc[i] < BOSS[b].win[w][1]) at = i;
        if (at < 0) continue;
        int hp, k = BOSS[b].kind, o = BOSS[b].off;
        if (k == BH_TANK) { readTank(in, b); continue; }
        if (k == BH_ADDR) hp = rd16(in, 0xC021);
        else if (k == BH_16) hp = nodeW(in, at, o);
        else { hp = nodeB(in, at, o); if (k == BH_HITS) hp = hp >= BOSS[b].full ? 0 : BOSS[b].full - hp; }
        int full = BOSS[b].full;
        if (k == BH_16 || k == BH_ADDR) {                       /* a 16-bit count ends below zero: beaten */
            if (hp > 999) continue;
            hp++; full++;                                        /* 0.25 (link.js Link 0.19): shown one more, so the last hit is at 1 */
        } else if (hp <= 0) continue;                            /* the ship and Risky are beaten at 0 already */
        bossAdd(BOSS[b].name, hp, hp > full ? hp : full);
    }
}
static int bossBar(int i, int w) { int m = boss[i].max > 0 ? boss[i].max : 1, h = boss[i].hp; return w * (h > m ? m : h) / m; }
static int bossLow(int i) { return boss[i].hp * 4 <= boss[i].max; }   /* a quarter or less: red */
static void drawBoss(void) {                                    /* the small bars on the other pages */
    int w = 200, x = LINK_W - w - 6, y = 218 - nboss * 22;
    for (int i = 0; i < nboss; i++, y += 22) {
        char b[16];
        rect(x, y, w, 20, BG); rect(x, y, w, 1, RED); rect(x, y + 19, w, 1, RED); rect(x, y, 1, 20, RED); rect(x + w - 1, y, 1, 20, RED);
        text(boss[i].name, x + 4, y + 3, WHITE);
        snprintf(b, sizeof b, "%d/%d", boss[i].hp, boss[i].max); textR(b, x + w - 4, y + 3, LGREY);
        rect(x + 4, y + 13, w - 8, 4, HEART0);
        rect(x + 4, y + 13, bossBar(i, w - 8), 4, bossLow(i) ? RED : HEART);
    }
}
/* the MAP page in a fight, instead of the map (link.js drawBossPanel): a box per entry with the name, a bar and the numbers */
static void drawBossPanel(void) {
    int n = nboss, gap = 8, ph = 199, bh = (ph - gap * (n + 1)) / n, w = LINK_W, bw = w - 16;
    if (bh > 84) bh = 84;
    if (bh < 44) bh = 44;
    int top = (ph - n * bh - (n - 1) * gap) / 2; if (top < gap) top = gap;
    for (int i = 0; i < n; i++) {
        int y = 21 + top + i * (bh + gap), by = y + bh - 26, low = bossLow(i); char b[16];
        rect(0, y, w, bh, BG);
        rect(0, y, w, 1, RED); rect(0, y + bh - 1, w, 1, RED); rect(0, y, 1, bh, RED); rect(w - 1, y, 1, bh, RED);
        textC2(boss[i].name, w / 2, y + 6, WHITE);
        rect(8, by, bw, 10, HEART0); rect(8, by, bossBar(i, bw), 10, low ? RED : HEART);
        for (int k = 1; k < 10; k++) rect(8 + (bw * k + 5) / 10, by, 1, 10, BG);
        snprintf(b, sizeof b, "%d / %d", boss[i].hp, boss[i].max); textC(b, w / 2, y + bh - 12, low ? RED : LGREY);
    }
}

/* ------------------------------------------------------------------ map cards (map.js 0.12-0.25)
 * Buttons down the map's left edge with an icon and a count: WAYS (where the room leads), DOORS (a town's doors, with the
 * names from the ROM), ITEMS (what's here to collect), ROOMS (all the rooms of the region) and SIGNS (the signposts).
 * Tapping one opens a card over the map; tapping the card or the button again closes it. The NIGHT card opens from the
 * dusk/dawn timer in the title bar. */
enum { C_NONE, C_WAYS, C_DOORS, C_ITEMS, C_ROOMS, C_SIGNS, C_NIGHT };   /* C_SIGNS is 5 in link_drag */
static int signMax;
static struct { int x, y, w, h, key; } side[6]; static int nside;
static int cardX, cardY, cardW, cardH;                          /* the open card's box (cardW 0: none) */
static void side2(int c, int x, int y, int a, int b, int w, int h) { rect(x + a * 2, y + b * 2, w * 2, h * 2, c); }
static void sideIcon(int k, int x, int y, int on) {            /* 8x8 drawn at 2x, as map.js sideIcon (no game art) */
    if (k == C_WAYS) { side2(TEAL, x, y, 0, 3, 5, 2); side2(TEAL, x, y, 4, 1, 1, 6); side2(TEAL, x, y, 5, 2, 1, 4); side2(TEAL, x, y, 6, 3, 1, 2); }
    else if (k == C_DOORS) { side2(GOLD, x, y, 1, 0, 6, 8); side2(DPURPLE, x, y, 2, 1, 4, 7); side2(GOLD, x, y, 4, 4, 1, 1); }
    else if (k == C_ITEMS) { for (int j = 0; j < 6; j++) for (int i = 0; i < 7; i++) if (HEART_PX[j][i] == '#') side2(HEART, x, y, i, j + 1, 1, 1); }
    else if (k == C_ROOMS) { side2(LGREY, x, y, 0, 0, 3, 3); side2(LGREY, x, y, 4, 0, 4, 3); side2(GOLD, x, y, 0, 4, 4, 4); side2(LGREY, x, y, 5, 4, 3, 4); }
    else if (k == C_SIGNS) { side2(RGB(160, 112, 64), x, y, 3, 3, 2, 5); side2(on ? GOLD : INK, x, y, 0, 0, 8, 4); side2(DPURPLE, x, y, 1, 1, 6, 1); }
}
/* the landmark tags on the map (linkmap.c): 0 plain, 1 her door, 2 a way out, 3 gold */
static void mapTag(uint16_t *fb, const char *s, int x, int y, int style) {
    (void)fb;
    int w = 8 * (int)strlen(s);
    rect(x - 2, y - 2, w + 4, 12, style == 1 ? GOLD : BLACK);
    text(s, x, y, style == 1 ? BLACK : style == 2 ? TEAL : style == 3 ? GOLD : WHITE);
}
/* left / right arrows, drawn here: the game's font has other symbols at '<' and '>' */
static void arrow(int x, int y, int right, int c) {
    static const char *A[7] = { "...#...", "..##...", ".######", "#######", ".######", "..##...", "...#..." };
    for (int j = 0; j < 7; j++) for (int i = 0; i < 7; i++) if (A[j][i] == '#') rect(x + (right ? 6 - i : i), y + j, 1, 1, c);
}
static void textArrows(const char *s, int x, int y, int c) {   /* text, with '<' and '>' as arrows */
    if (link_text_hook) link_text_hook(s, x, y, c, 1);
    for (; *s; s++, x += 8) { if (*s == '<' || *s == '>') arrow(x, y, *s == '>', c); else if (*s > ' ') glyph(*s, x, y, c); }
}
typedef struct { char a[36]; int ca; char b[40]; int cb; char r[16]; int cr; int hi; } CRow;
static void cut(char *d, size_t cap, const char *s, int n) {
    if ((int)strlen(s) > n && n > 1) snprintf(d, cap, "%.*s.", n - 1, s); else snprintf(d, cap, "%s", s);
}
static int townDoorList(int k, int *out) {                      /* a town's door numbers: its buildings and the gates */
    int n = 0;
    for (int d = 1; d < 8; d++) if (TOWN[k].door[d][0] || d == TOWN[k].gate) out[n++] = d;
    return n;
}
static void mapCards(const LinkIn *in, const St *s) {
    int tb = rd(in, 0xC9FA), th = rd(in, 0xC9F9);
    Place pl = worldRoom(tb, th, rd16(in, 0xC9E9), rd16(in, 0xC9EC));
    Caravan cv = caravanOf(in);
    Way ways[12]; int nw = worldLinks(&pl, &cv, ways);
    if (map_has_genie()) addWay(ways, &nw, "G", "GUARDIAN GENIE");
    int hl[4], ht[4], known = map_left(hl, ht), left = 0, total = 0;
    for (int k = 0; k < 4; k++) { left += hl[k]; total += ht[k]; }
    int town = pl.kind == RK_TOWN || pl.kind == RK_BUILDING ? pl.town : -1, doors[8], nd = town >= 0 ? townDoorList(town, doors) : 0;
    int nrooms = map_rooms();
    loadSigns(in);
    /* the side buttons */
    struct { int key; char n[4]; } bs[6]; int nb = 0;
    if (nw) { bs[nb].key = C_WAYS; snprintf(bs[nb++].n, 4, "%d", nw); }
    if (nd) { bs[nb].key = C_DOORS; snprintf(bs[nb++].n, 4, "%d", nd); }
    if (known && total) { bs[nb].key = C_ITEMS; snprintf(bs[nb++].n, 4, left ? "%d" : "OK", left); }
    if (nrooms) { bs[nb].key = C_ROOMS; snprintf(bs[nb++].n, 4, "%d", nrooms); }
    if (nsigns > 0) { bs[nb].key = C_SIGNS; bs[nb++].n[0] = 0; }
    int y = 23; nside = 0;
    for (int i = 0; i < nb; i++) {
        int h = bs[i].n[0] ? 32 : 22, on = mcard == bs[i].key;
        rect(1, y, 34, h, on ? SEL : BG);
        rect(1, y, 34, 1, on ? GOLD : GREY); rect(1, y + h - 1, 34, 1, on ? GOLD : GREY); rect(1, y, 1, h, on ? GOLD : GREY); rect(34, y, 1, h, on ? GOLD : GREY);
        sideIcon(bs[i].key, 10, y + 3, on);
        if (bs[i].n[0]) textC(bs[i].n, 18, y + 22, !strcmp(bs[i].n, "OK") ? GREEN : WHITE);
        side[nside].x = 1; side[nside].y = y; side[nside].w = 34; side[nside].h = h; side[nside++].key = bs[i].key;
        y += h + 3;
    }
    if (nside) mark(TB_SIDE, 1, 23, 34, side[nside - 1].y + side[nside - 1].h - 23);   /* 0.28: the tour frames them all */
    /* the open card */
    cardW = 0;
    if (!mcard) return;
    int ok = mcard == C_NIGHT;
    for (int i = 0; i < nb; i++) ok |= bs[i].key == mcard;
    if (!ok) { mcard = C_NONE; return; }
    CRow R[24]; int nr = 0, maxc = 33, night = (s->time & 0x8000) != 0;
    char title[40] = "", t[16];
    int nightLeft = ((night ? 0x10000 : 0x8000) - s->time) / 4;
    memset(R, 0, sizeof R);
    #define ROW(A, CA, B, CB) do { if (nr < 24) { cut(R[nr].a, sizeof R[nr].a, A, maxc); R[nr].ca = CA; \
        cut(R[nr].b, sizeof R[nr].b, B, maxc - (int)strlen(R[nr].a)); R[nr].cb = CB; nr++; } } while (0)
    if (mcard == C_WAYS) {
        snprintf(title, sizeof title, "THIS PLACE LEADS TO");
        for (int i = 0; i < nw; i++) { char b[40]; snprintf(b, sizeof b, " %s", ways[i].name); ROW(ways[i].tag, TEAL, b, WHITE); }
    } else if (mcard == C_DOORS) {
        int cur = pl.kind == RK_TOWN ? rd(in, 0xCBD6) : pl.door;
        snprintf(title, sizeof title, pl.kind == RK_TOWN ? "DOORS ON THIS STREET" : "DOORS IN TOWN");
        for (int i = 0; i < nd; i++) {
            int d = doors[i], on = d == cur, gate = d == TOWN[town].gate;
            char nm[32], a[8], b[40];
            townLabel(in, town, d, nm, sizeof nm);
            if (!nm[0]) snprintf(nm, sizeof nm, "DOOR %d", d);
            snprintf(a, sizeof a, "%2d", d); snprintf(b, sizeof b, " %s", nm);
            ROW(a, on ? GOLD : gate ? TEAL : LGREY, b, on ? GOLD : gate ? TEAL : WHITE);
            R[nr - 1].hi = on;
        }
        ROW("TEAL IS THE WAY OUT", TEAL, "", WHITE);
    } else if (mcard == C_ITEMS) {
        static const char *NM[4] = { "HEART HOLDER", "FIREFLY", "BABY SQUID", "TALISMAN" };
        snprintf(title, sizeof title, "TO COLLECT HERE");
        for (int k = 0; k < 4; k++) {
            if (!ht[k]) continue;
            char a[24], r[12]; int all = !hl[k];
            if (ht[k] > 1) snprintf(a, sizeof a, "%s X%d", NM[k], ht[k]); else snprintf(a, sizeof a, "%s", NM[k]);
            if (all) snprintf(r, sizeof r, "ALL GOT"); else snprintf(r, sizeof r, "%d LEFT", hl[k]);
            ROW(a, all ? GREY : WHITE, "", WHITE);
            snprintf(R[nr - 1].r, sizeof R[nr - 1].r, "%s", r); R[nr - 1].cr = all ? GREEN : GOLD;
            if (k == 1 && !all) {                                /* fireflies only come out at night */
                mmss(t, sizeof t, nightLeft);
                if (night) ROW(" NIGHT ONLY: OUT NOW", GOLD, "", WHITE); else ROW(" NIGHT ONLY: IN ", PURPLE, t, LGREY);
            }
        }
        ROW("BLINKING ON THE MAP", GREY, "", WHITE);
    } else if (mcard == C_NIGHT) {
        snprintf(title, sizeof title, night ? "IT IS NIGHT" : "IT IS DAY");
        mmss(t, sizeof t, nightLeft);
        ROW(night ? "DAWN IN " : "NIGHT IN ", LGREY, t, night ? GOLD : PURPLE);
        ROW(night ? "ENEMIES HAVE DOUBLE HEALTH" : "AT NIGHT ENEMIES HAVE", night ? RED : WHITE, "", WHITE);
        if (!night) ROW("DOUBLE HEALTH", WHITE, "", WHITE);
        char b[40];
        if (known && ht[1]) {
            if (hl[1]) snprintf(b, sizeof b, "%s%d", night ? "FIREFLIES OUT HERE: " : "FIREFLIES HERE AT NIGHT: ", hl[1]);
            else snprintf(b, sizeof b, "ALL FIREFLIES HERE GOT");
            ROW(b, hl[1] ? INK : GREEN, "", WHITE);
        } else ROW("NO FIREFLIES IN THIS AREA", GREY, "", WHITE);
        /* the Zombie Caravan (0.22, map.js caravanRows): the two areas its gates are between tonight, or, while a move is
           due, the three spots it can move to. This card fits 33 letters a row, so the page's full rows */
        ROW(night ? "ZOMBIE CARAVAN TONIGHT" : "ZOMBIE CARAVAN AT NIGHT", TEAL, "", WHITE);
        if (cv.at) {
            snprintf(b, sizeof b, "BETWEEN %s", CARAVAN[cv.at][0]); ROW(b, WHITE, "", WHITE);
            snprintf(b, sizeof b, "AND %s", CARAVAN[cv.at][1]); ROW(b, WHITE, "", WHITE);
        } else {
            ROW("IT MOVES: ONE OF THESE", LGREY, "", WHITE);
            for (int sp = 1; sp <= 4; sp++) if (sp != cv.was) { snprintf(b, sizeof b, " %s", CARAVAN_SHORT[sp]); ROW(b, WHITE, "", WHITE); }
        }
        if (!night && known && hl[1]) ROW("FIREFLIES DIM ON THE MAP", GREY, "", WHITE);
    } else if (mcard == C_ROOMS) snprintf(title, sizeof title, "ALL ROOMS HERE");
    else if (mcard == C_SIGNS) snprintf(title, sizeof title, "SEQUIN LAND SIGNPOSTS");
    #undef ROW
    int x = 38, w = 278, h = 16 + nr * 10 + 4;
    if (mcard == C_ROOMS || mcard == C_SIGNS) h = 195;
    if (h > 195) h = 195;
    y = 23;
    rect(x, y, w, h, BG);
    rect(x, y, w, 1, GOLD); rect(x, y + h - 1, w, 1, GOLD); rect(x, y, 1, h, GOLD); rect(x + w - 1, y, 1, h, GOLD);
    rect(x + 1, y + 1, w - 2, 12, DPURPLE);
    text(title, x + 6, y + 3, GOLD);
    cardX = x; cardY = y; cardW = w; cardH = h;
    int ry = y + 17;
    for (int i = 0; i < nr; i++) {
        if (ry + 8 > y + h - 2) break;
        if (R[i].hi) rect(x + 2, ry - 1, w - 4, 10, SEL);
        textArrows(R[i].a, x + 6, ry, R[i].ca);
        text(R[i].b, x + 6 + 8 * (int)strlen(R[i].a), ry, R[i].cb);
        if (R[i].r[0]) textR(R[i].r, x + w - 6, ry, R[i].cr);
        ry += 10;
    }
    if (mcard == C_ROOMS) map_rooms_draw(F, x + 4, ry, w - 8, y + h - 4 - ry);
    if (mcard == C_SIGNS) {                                     /* a list you drag up and down */
        int top = ry, viewH = y + h - 3 - top, rowH = 20, all = nsigns * rowH, lw = w - 12;
        signMax = all > viewH ? all - viewH : 0;
        if (signScroll > signMax) signScroll = signMax;
        if (signScroll < 0) signScroll = 0;
        for (int i = 0; i < nsigns; i++) {
            int yy = top + i * rowH - signScroll;
            if (yy + rowH - 3 <= top || yy >= top + viewH) continue;
            if (yy < top || yy + rowH - 3 > top + viewH) continue;   /* whole rows only (no clipping in rect/text) */
            rect(x + 4, yy, lw, rowH - 3, DPURPLE);
            text(signs[i].name, x + 8, yy + 1, INK);
            char a[24], b[24]; int half = (lw - 8) / 16 - 2;
            snprintf(a, sizeof a, "%.*s", half, signs[i].west); snprintf(b, sizeof b, "%.*s", half, signs[i].east);
            arrow(x + 8, yy + 9, 0, GREY); text(a, x + 17, yy + 9, LGREY);
            textR(b, x + lw - 9, yy + 9, LGREY); arrow(x + lw - 7, yy + 9, 1, GREY);
        }
        if (signMax) {
            int bh = viewH * viewH / all; if (bh < 12) bh = 12;
            rect(x + w - 6, top, 3, viewH, PANEL); rect(x + w - 6, top + (viewH - bh) * signScroll / signMax, 3, bh, GOLD);
        }
    }
}

/* ------------------------------------------------------------------ 0.28: the shop card (link.js SHOP, Dual 0.66)
 * While a shop's list is up on the game screen, the Link screen shows the entry the game's cursor is on, in place of the
 * quiet screen: its icon (the inventory's from the ROM; a gear piece cut from Shantae's figure), its name, the price, how
 * many she has, and what the game doesn't warn about (a purchase that won't fit: counts stop at 99; gear she has: sold
 * again), how many more gems it needs, then the game's own description, whole, from the ROM; the shop's entries run along
 * the bottom, the cursor's framed in gold, those not worth buying now faint. SHANTAE-RAM.md "Shops": the list is the script
 * 1A:6C91-735F in the shopkeeper's node (slot 9 in Scuttle Town, else 7); Thanks! and too few gems are the game's text code
 * (bank $01) in that node, and so is Exit's "Come again!", with the list gone; $CC8F-$CC91 the table (far pointer, bank
 * $1F), $CC92 its entries, $CC96 the cursor's. An entry, 20 bytes: [stock flag][name and price, 9 letters][how many]
 * [price][the count's address][far pointer to the description]. */
#define SHOP_MAX 16
typedef struct { char name[12]; int qty, price, dest; char text[164]; } ShopEntry;
typedef struct { int ptr, n, town; ShopEntry e[SHOP_MAX]; } ShopTable;
static const uint16_t SHOP_TABLES[5] = { 0x47FF, 0x488C, 0x4969, 0x4A32, 0x4AFB };   /* $C000 1-5, TOWN[]'s order */
static const char *const SHOP_ITEM[12] = { "SMALL VIAL", "MEDIUM VIAL", "LARGE VIAL", "FLOAT MUFFIN", "VANISH CREAM", "EXIT CANDY",
    "TWIN MINTS", "GREEDY JAR", "STORM PUFF", "FLASH BOLT", "PIKE BALL", "FIREBALL" };
static const char *const SHOP_GEAR[4] = { "BOOT", "SASH", "CUFF", "TIARA" };   /* St.gear's order */
static ShopTable shopT[8]; static int nShopT;
static int shopOn, shopSlot = -1, shopCur;
static const ShopTable *shopTab;
static const ShopTable *shopTable(const LinkIn *in, int ptr) {   /* the table whose first entry is at 1F:ptr, from the ROM */
    for (int i = 0; i < nShopT; i++) if (shopT[i].ptr == ptr) return shopT[i].n ? &shopT[i] : NULL;
    ShopTable *t = &shopT[nShopT < 8 ? nShopT++ : 7];
    memset(t, 0, sizeof *t); t->ptr = ptr; t->town = -1;
    if (ptr < 0x4001 || ptr >= 0x8000 || !in->rom) return NULL;
    const uint8_t *R = in->rom; const size_t L = in->romLen, base = (size_t)0x1F * 0x4000 + (size_t)ptr - 0x4001;
    int n = base < L ? R[base] : 0;
    if (n < 1 || n > SHOP_MAX || base + 1 + 20 * (size_t)n > L) return NULL;
    for (int i = 0; i < n; i++) {
        const size_t e = base + 1 + 20 * (size_t)i; ShopEntry *E = &t->e[i]; int k = 0;
        #define EW(o) (R[e + (o)] | R[e + (o) + 1] << 8)
        for (int j = 2; j < 11 && R[e + j] != ' '; j++) { int c = R[e + j]; if (c >= 'a' && c <= 'z') c -= 32; E->name[k++] = c >= 32 && c < 127 ? (char)c : '?'; }
        E->name[k] = 0;
        E->qty = EW(11); E->price = EW(13); E->dest = EW(15);
        const int at = EW(17), tb = R[e + 19];
        #undef EW
        if (at >= 0x4000 && at < 0x7FFF) {                      /* the description: a pointer to the text, then the text, $FF */
            const size_t ho = (size_t)tb * 0x4000 + (size_t)at - 0x4000;
            const int ta = ho + 2 <= L ? (R[ho] | R[ho + 1] << 8) : 0;
            if (ta >= 0x4000 && ta < 0x8000) {
                const size_t to = (size_t)tb * 0x4000 + (size_t)ta - 0x4000; int m = 0;
                for (size_t j = 0; j < 160 && to + j < L && R[to + j] != 0xFF; j++) {
                    int c = R[to + j]; if (c < 32 || c >= 127) c = ' ';
                    if (c == ' ' && (m == 0 || E->text[m - 1] == ' ')) continue;   /* whitespace runs as one space, trimmed */
                    E->text[m++] = (char)c;
                }
                while (m && E->text[m - 1] == ' ') m--;
                E->text[m] = 0;
            }
        }
    }
    t->n = n;
    for (int k = 0; k < 5; k++) if (SHOP_TABLES[k] == ptr) t->town = k;
    return t;
}
static void shopTick(const LinkIn *in, const St *s) {            /* 10 a second (link.js shopTick) */
    if (s->state != 5 || !in->wram || !in->rom) { shopOn = 0; shopSlot = -1; return; }
    int slot = -1, kept = 0;
    for (int i = 0; i < 32 && slot < 0; i++) {
        const int pc = nodeW(in, i, 2);
        if (nodeB(in, i, 0) != 0xFF && nodeB(in, i, 4) == 0x1A && pc >= 0x6C91 && pc < 0x7360) slot = i;
    }
    if (slot < 0 && shopSlot >= 0 && nodeB(in, shopSlot, 0) != 0xFF && nodeB(in, shopSlot, 4) == 0x01) { slot = shopSlot; kept = 1; }
    shopSlot = slot; shopOn = 0;
    if (slot < 0 || rd(in, 0xCC91) != 0x1F) return;
    const ShopTable *t = shopTable(in, rd16(in, 0xCC8F));
    const int cur = rd(in, 0xCC96);
    if (t && rd(in, 0xCC92) == t->n && cur < t->n && !(kept && !t->e[cur].dest)) { shopOn = 1; shopTab = t; shopCur = cur; }   /* Exit: Come again! */
}
/* an entry as it stands for her (link.js shopEntry) */
typedef struct { const char *name; int item, gear, exit, haveBad, bad; char have[24], warn[28]; } ShopLook;
static void shopLook(const ShopEntry *e, const St *s, ShopLook *o) {
    const int ii = e->dest >= 0xCA70 && e->dest < 0xCA7C ? e->dest - 0xCA70 : -1;
    const int gi = e->dest == 0xCABC ? 0 : e->dest == 0xCABB ? 1 : e->dest == 0xCABA ? 2 : e->dest == 0xCABD ? 3 : -1;
    char fitMsg[28] = "";
    memset(o, 0, sizeof *o); o->name = e->name; o->item = o->gear = -1; o->exit = !e->dest;
    if (ii >= 0) {
        const int n = s->items[ii];
        o->name = SHOP_ITEM[ii]; o->item = ii; snprintf(o->have, sizeof o->have, "YOU HAVE %d", n);
        if (n >= 99) snprintf(fitMsg, sizeof fitMsg, "NO MORE WILL FIT");            /* the game still takes the gems */
        else if (n + e->qty > 99) snprintf(fitMsg, sizeof fitMsg, "ONLY %d MORE WILL FIT", 99 - n);
    } else if (gi >= 0) {
        o->name = SHOP_GEAR[gi]; o->gear = gi; o->haveBad = !!s->gear[gi];
        snprintf(o->have, sizeof o->have, "%s", o->haveBad ? "YOU HAVE IT ALREADY" : "YOU DON'T HAVE IT");   /* OUT, and sold again */
    } else if (o->exit) o->name = "EXIT";
    if (!o->exit && s->gems < e->price) { const int k = e->price - s->gems; snprintf(o->warn, sizeof o->warn, "NEED %d MORE GEM%s", k, k > 1 ? "S" : ""); }
    else snprintf(o->warn, sizeof o->warn, "%s", fitMsg);
    o->bad = !o->exit && (o->warn[0] || o->haveBad);
}
static void shopPic(const ShopLook *o, int x, int y, int box, int s, int a) {   /* its icon, as link.js drawFit */
    if (o->item >= 0 && iconHave[o->item]) blitFit(iconPx[o->item], iconA[o->item], 16, 16, x, y, box, s, a);
    else if (o->gear >= 0) { buildGear(); if (gearW[o->gear]) blitFit(gearPx[o->gear], gearA[o->gear], gearW[o->gear], gearH[o->gear], x, y, box, s, a); }
}
static void box1(int x, int y, int w, int h, int c) { rect(x, y, w, 1, c); rect(x, y + h - 1, w, 1, c); rect(x, y, 1, h, c); rect(x + w - 1, y, 1, h, c); }
/* the card: the page's panel (4, 4, W - 8, tab bar - 8) as the 3DS draws its frames (the title on the edge), inner box
   12, 16, 296 x 194: the icon at 3x in a 52 px box, the name at 2x, 37 letters a line of description, 14 entries a row */
#define SHOP_FX 4
#define SHOP_FY 8
#define SHOP_FW 312
#define SHOP_FH 210
static struct { int shown, lines, strip, n, slots[SHOP_MAX][4]; } shopSaw;   /* for link_info */
static void ffButton(int on);
static void drawShop(const St *s, int lit) {
    const ShopTable *t = shopTab; const ShopEntry *e = &t->e[shopCur]; ShopLook o; shopLook(e, s, &o);
    char title[40], gem[8], b[48];
    rect(0, 0, LINK_W, LINK_H, BG);
    snprintf(gem, sizeof gem, "%d", s->gems < 999 ? s->gems : 999);
    if (t->town >= 0) snprintf(title, sizeof title, "%s SHOP", TOWN[t->town].name); else snprintf(title, sizeof title, "SHOP");
    if ((int)(strlen(title) + 3 + strlen(gem)) > (LINK_W - 8) / 8 - 3) snprintf(title, sizeof title, "SHOP");
    frame(SHOP_FX, SHOP_FY, SHOP_FW, SHOP_FH, NULL);
    {   /* the title on the frame's edge, and the gems after it (the page's panel extra: the icon 8 on, the count 24 on) */
        const int tl = (int)strlen(title), tx = SHOP_FX + 12 + tl * 8;
        rect(SHOP_FX + 8, SHOP_FY - 4, tl * 8 + 24 + 8 * (int)strlen(gem) + 8, 9, BG);
        text(title, SHOP_FX + 12, SHOP_FY - 4, GOLD);
        glyph2(0x0B, tx + 8, SHOP_FY - 4, GEM, RGB(0x38, 0x78, 0xA8));
        text(gem, tx + 24, SHOP_FY - 4, WHITE);
    }
    const int px = SHOP_FX + 8, py = SHOP_FY + 8, pw = SHOP_FW - 16, ph = SHOP_FH - 16;
    const int sc = ph >= 150 && pw >= 200 ? 3 : 2, bx = 16 * sc + 4;
    int x = px, y = py;
    rect(x, y, bx, bx, DPURPLE); box1(x, y, bx, bx, o.bad ? RED : LGREY);
    if (o.exit) arrowR8(x + 2 + 4 * sc, y + 2 + 4 * sc, sc, GOLD);
    else shopPic(&o, x + 2, y + 2, 16 * sc, sc, 256);
    /* beside it: the name at 2x on a line (or two), else at 1x; the price, how many she has, what's wrong */
    const int tx = x + bx + 8, mc = (px + pw - tx) / 8;
    int ny = y + 2, ns = 1, nn = 1;
    char nl[2][WRAP_W];
    fitText(nl[0], sizeof nl[0], o.name, mc);
    const int L = (int)strlen(o.name);
    if (L * 2 <= mc) { snprintf(nl[0], sizeof nl[0], "%s", o.name); ns = 2; }
    else for (int k = L - 1; k > 0 && ns == 1; k--) if (o.name[k] == ' ' && k * 2 <= mc && (L - k - 1) * 2 <= mc) {
        snprintf(nl[0], sizeof nl[0], "%.*s", k, o.name); snprintf(nl[1], sizeof nl[1], "%s", o.name + k + 1); ns = 2; nn = 2;
    }
    for (int i = 0; i < nn; i++) { textK(nl[i], tx, ny, GOLD, ns, 256); ny += ns == 2 ? 18 : 10; }
    ny += ns == 2 ? 4 : 2;
    if (!o.exit) {
        char pre[16] = "";
        if (e->qty > 1) snprintf(pre, sizeof pre, "%d FOR ", e->qty);
        if (pre[0]) text(pre, tx, ny, WHITE);
        const int gx = tx + (int)strlen(pre) * 8;
        glyph2(0x0B, gx, ny, GEM, RGB(0x38, 0x78, 0xA8));
        snprintf(b, sizeof b, "%d", e->price); text(b, gx + 10, ny, WHITE); ny += 11;
        fitText(b, sizeof b, o.have, mc); text(b, tx, ny, o.haveBad ? RED : LGREY); ny += 11;
        if (o.warn[0]) { fitText(b, sizeof b, o.warn, mc); text(b, tx, ny, RED); ny += 11; }
    }
    y = (y + bx > ny - 3 ? y + bx : ny - 3) + 8;
    /* the game's own words, then the shop's entries along the bottom (when there's room for both) */
    static char lines[12][WRAP_W];
    const int nl2 = wrapText(e->text, pw / 8, lines, 12), per = (pw + 2) / 20 < 1 ? 1 : (pw + 2) / 20;
    const int rows = (t->n + per - 1) / per, sh = rows * 20 - 2;
    const int strip = rows <= 2 && y + nl2 * 10 + 6 + sh <= py + ph, bottom = strip ? py + ph - sh - 6 : py + ph;
    int shown = 0;
    for (int i = 0; i < nl2; i++) if (y + 8 <= bottom) { textK(lines[i], px, y, WHITE, 1, 256); y += 10; shown++; }
    shopSaw.shown = shown; shopSaw.lines = nl2; shopSaw.strip = strip; shopSaw.n = 0;
    if (strip) {
        const int sy = py + ph - sh, sx0 = px + (pw - ((per < t->n ? per : t->n) * 20 - 2)) / 2;
        for (int k = 0; k < t->n; k++) {
            const int sx = sx0 + (k % per) * 20, yy = sy + (k / per) * 20, on = k == shopCur;
            ShopLook eo; shopLook(&t->e[k], s, &eo);
            rect(sx, yy, 18, 18, on ? SEL : DPURPLE); box1(sx, yy, 18, 18, on ? GOLD : LINE2);
            if (eo.exit) arrowR8(sx + 5, yy + 5, 1, GOLD);
            else shopPic(&eo, sx + 1, yy + 1, 16, 1, eo.bad && !on ? 90 : 256);   /* not worth buying now: faint (35%) */
            shopSaw.slots[k][0] = sx; shopSaw.slots[k][1] = yy; shopSaw.slots[k][2] = on; shopSaw.slots[k][3] = eo.bad; shopSaw.n = k + 1;
        }
    }
    ffButton(lit);
}

/* ------------------------------------------------------------------ 0.28: the quiet screen (link.js quietTick, drawQuiet;
 * Dual 0.65, Dual Playbook 05) Nothing of the page while the game shows its own screens: the title, file select, the intro
 * ($C39D 1), a scene ($CB70), an area change, fade or respawn ($C3D5 1 in play; 2 is the Tinkertank's fight, played) and
 * talk ($C39D 5 off a town's street, where 5 is walking too). Two polls start it, three end it; the end card at once. The
 * game's logo from the ROM at half opacity, centred, on the night sky; FF in its corner. There's no gear here, so on the 3DS
 * a tap anywhere but FF opens the menu (Android has its own way to the pause menu). */
static int quietOn, quietRun, quietOff, qTick;
static struct { int x, y, w, h, s; } qBox;
static int quietHeld(const LinkIn *in, const St *s) {
    if (s->state == 1) return 1;
    const int cut = rd(in, 0xCB70) != 0, scr = rd(in, 0xC3D5) == 1;
    if (s->state == 2) return cut || scr;
    if (s->state == 5) {                                        /* map.js onStreet: Shantae's room a town's street now */
        const int tb = rd(in, 0xC9FA);
        return cut || scr || !tb || worldRoom(tb, rd(in, 0xC9F9), rd16(in, 0xC9E9), rd16(in, 0xC9EC)).kind != RK_TOWN;
    }
    return cut;
}
static void quietTick(const LinkIn *in, const St *s, int cr) {
    if (!cr && s->state != 2 && s->state != 5 && !s->maxHearts) { quietOn = 1; quietRun = quietOff = 0; return; }
    if (!cr && quietHeld(in, s)) { quietOff = 0; if (++quietRun >= 2) quietOn = 1; return; }
    quietRun = 0;
    if (quietOn && (++quietOff >= 3 || cr)) quietOn = 0;          /* the end card shows at once */
    if (!quietOn) quietOff = 0;
}
static void drawQuiet(int lit) {
    rect(0, 0, LINK_W, LINK_H, BG);
    const int lw = logoInk ? logoW : 56, lh = logoInk ? logoH : 8, barH = LINK_H - TAB_Y;   /* no logo: the name, 7 letters */
    int s = (LINK_W - 16) / lw, s2 = (LINK_H - 2 * barH - 16) / lh;
    if (s2 < s) s = s2;
    if (s > 3) s = 3;
    if (s < 1) s = 1;
    const int x = (LINK_W - lw * s + 1) / 2, y = (LINK_H - lh * s + 1) / 2;
    for (int i = 0; i < 24; i++) {                              /* the night sky's stars, off the logo */
        const int sx = (i * 97 + 31) % LINK_W, sy = (i * 53 + 17) % LINK_H;
        if (sx >= x - 3 && sx < x + lw * s + 3 && sy >= y - 3 && sy < y + lh * s + 3) continue;
        if ((qTick / 4 + i * 7) % 24 < 16) rect(sx, sy, 1, 1, i % 3 == 0 ? GOLD : i % 3 == 1 ? PURPLE : WHITE);
    }
    if (logoInk) {
        for (int j = 0; j < lh; j++) for (int i = 0; i < lw; i++) {
            const int o = j * lw + i;
            if (!logoA[o]) continue;
            for (int v = 0; v < s; v++) for (int u = 0; u < s; u++) {
                uint16_t *d = &F[(y + j * s + v) * FW + x + i * s + u];
                *d = blend565(*d, logoPx[o], 128);
            }
        }
    } else textK("Shantae", x, y, GOLD, s, 128);
    qBox.x = x; qBox.y = y; qBox.w = lw * s; qBox.h = lh * s; qBox.s = s;
    if (noteT > tick) textC(noteTxt, LINK_W / 2, 6, GREEN);      /* the 3DS's own: LOADED SLOT n, QUICK SAVED */
    ffButton(lit);
}

/* ------------------------------------------------------------------ 0.28: the Link screen's app tour (link.js, Dual 0.62;
 * Dual Playbook 14; the C side as Xenogears Dual 3DS 0.4-alpha's) A card with SKIP (BACK after the first) and NEXT (DONE on
 * the last), and a gold frame round the part it talks about, the rest dimmed; the card in the bigger room above or below
 * the frame, or beside it. It starts by itself once a game has been in play for 3 s with nothing else up, until it has
 * been seen to the end or skipped (the settings file's tour byte); the menu's APP TOUR shows it again. A boss fight, the
 * dance list, the quiet screen, a shop or the end card hide it until they're gone. Each step picks the page it is about;
 * the parts the page draws say where they are (mark()), so a part that isn't there (a map still being read) leaves its
 * card unframed in the middle. The player's page and map card come back at the end. While it shows, only its buttons
 * answer a tap. */
#define TOUR_BH 14
enum { TS_TABS, TS_SHANTAE, TS_MAP, TS_BUTTONS, TS_TIME, TS_PROGRESS, TS_DANCES, TS_FF, TS_GEAR, TS_N };
static const struct { const char *id, *title, *words; int page, mark; } TOUR[TS_N] = {
    { "tabs", "THE LINK SCREEN", "This screen follows your game as you play. Tap these tabs to switch between Shantae's status, the map and your progress. The game keeps running during this tour.", P_MAP, TB_TABS },
    { "shantae", "SHANTAE", "Tap one of Shantae's items to equip it, without opening the game's menu. Her hearts, gems, stones, gear and more are shown here too.", P_SHANTAE, TB_ITEMS },
    { "map", "THE MAP", "This is a map of where you are. The white box shows where the game's camera is, and the blinking dot is Shantae. Tap the map to switch between X1, X2 and ALL (shown in its corner), and drag it to look around.", P_MAP, TB_ZOOM },
    { "buttons", "MAP BUTTONS", "These buttons open cards about this place: where its exits lead, a town's doors, what is left to find and more. Tap a card to close it. The bottom one lists Sequin Land's signposts instead.", P_MAP, TB_SIDE },
    { "time", "DUSK AND DAWN", "The title bar shows where you are and how long until dusk or dawn. Tap the time to see what night brings: enemies with double health, fireflies and the Zombie Caravan.", P_MAP, TB_TIMER },
    { "progress", "PROGRESS", "ITEMS counts what you have collected. MONSTERS lists the game's enemies and lights up each one you meet. STORY shows how far the story has come, and a hint for the next step when you tap it. STATS shows your play time, gems and more.", P_PROGRESS, TB_VIEWS },
    { "dances", "DANCES", "The music note opens your list of dances. Tap one you have learned and Shantae dances it for you. When you press Select to dance, the list opens by itself.", P_PROGRESS, TB_NOTE },
    { "ff", "FAST-FORWARD", "Tap this to run the game three times as fast, with no sound. Tap it again to go back to normal speed. Holding %s does the same while you hold it.", P_PROGRESS, TB_FF },
    { "gear", "THE MENU", "The gear pauses the game and opens the menu: SAVE STATES for your four slots, SETTINGS, APP TOUR to see this tour again, and QUIT. When this screen shows the game's logo or a shop, tap anywhere but FF to open it.", P_PROGRESS, TB_GEAR } };
static int tourAt = -1, tourCalm, tourFrames = -1, tourNever, tourBackPage, tourBackCard;
static const char *const KEY3_NAME[KEY3_N];
static void tourWords(int i, char *b, size_t n) {              /* FF's words name the button that holds it (SETTINGS) */
    const char *w = TOUR[i].words, *k = strstr(w, "%s");
    if (!k) snprintf(b, n, "%s", w);
    else snprintf(b, n, "%.*s%s%s", (int)(k - w), w, KEY3_NAME[link_key(ACT_FF)], k + 2);
}
static void tourStart(void) {
    if (tourAt >= 0) return;
    tourBackPage = page; tourBackCard = mcard;
    mcard = C_NONE;                                             /* closed while the tour shows the map */
    tourAt = 0; tourCalm = 0;
    memset(lastSig, 0xFF, sizeof lastSig);
}
static void tourEnd(int seen) {
    if (tourAt >= 0) { page = tourBackPage; if (tourBackCard && !mcard) mcard = tourBackCard; }   /* the player's page and card */
    tourAt = -1;
    if (seen) { prefs.tour = 1; prefsDirty = 1; }
    memset(lastSig, 0xFF, sizeof lastSig);
}
static void tourStep(int d) { if (tourAt + d < 0 || tourAt + d >= TS_N) tourEnd(1); else tourAt += d; }
/* 10 a second: the first tour starts once a game has been running for 3 s with nothing else up (its frame counter moving:
   not paused), in play or a town's street (states 2 and 5) */
static void tourTick(const St *s, int cr) {
    const int moved = s->frames != tourFrames;
    tourFrames = s->frames;
    if (tourAt >= 0 || prefs.tour || tourNever) { tourCalm = 0; return; }
    const int calm = moved && (s->state == 2 || s->state == 5) && !cr && !card.on && !nboss && !dp.on && !quietOn && !shopOn && !adBusy();
    if (!calm) tourCalm = 0;
    else if (++tourCalm > 30) tourStart();
}
int link_tour(int act) {
    if (act == 0) tourEnd(1);
    else if (act == 1) tourStart();
    else if (act == 2) tourNever = 1;
    return tourAt;
}
/* where the card goes (link.js tourPlace): the bigger room above or below the frame, at the screen's width (304), then the
   other; then beside it, the wider side first; with no frame, the middle; else over it. In whole 8 px rows. */
typedef struct { int x, y, w, h, nl; const char *at; } TourCard;
static char tourLines[16][WRAP_W];
static int tourFit(const char *s, int w, int x0, int y0, int x1, int y1, int cy2, int beside, TourCard *c) {
    const int n = wrapText(s, (w - 20) / 8, tourLines, 16), h = (28 + TOUR_BH + 10 * n + 7) / 8 * 8;
    if (w < 176 || w > x1 - x0 || h > y1 - y0) return 0;      /* 176: the longest title and n/N on one line */
    int y = y0 + ((y1 - y0 - h) >> 1);
    if (beside) {                                               /* centred on cy (cy2 = 2 cy), Math.round */
        const int t2 = cy2 - h; y = t2 >= 0 ? (t2 + 1) / 2 : -((-t2) / 2);
        if (y > y1 - h) y = y1 - h;
        if (y < y0) y = y0;
    }
    c->x = x0 + ((x1 - x0 - w) >> 1); c->y = y; c->w = w; c->h = h; c->nl = n;
    return 1;
}
static void tourPlace(const int *r, const char *s, TourCard *c) {
    const int full = (LINK_W - 16 < 320 ? LINK_W - 16 : 320) / 8 * 8;
    if (!r) { if (tourFit(s, full, 0, 2, LINK_W, LINK_H - 2, 0, 0, c)) { c->at = "middle"; return; } }
    else {
        int ro[2][2] = { { 2, r[1] - 4 }, { r[1] + r[3] + 4, LINK_H - 2 } }; const char *rn[2] = { "above", "below" };
        int first = ro[1][1] - ro[1][0] > ro[0][1] - ro[0][0] ? 1 : 0;
        for (int k = 0; k < 2; k++) { const int q = k ? !first : first; if (tourFit(s, full, 0, ro[q][0], LINK_W, ro[q][1], 0, 0, c)) { c->at = rn[q]; return; } }
        int si[2][2] = { { 2, r[0] - 4 }, { r[0] + r[2] + 4, LINK_W - 2 } }; const char *sn[2] = { "left", "right" };
        first = si[1][1] - si[1][0] > si[0][1] - si[0][0] ? 1 : 0;
        for (int k = 0; k < 2; k++) {
            const int q = k ? !first : first, room = si[q][1] - si[q][0], w = (room < 320 ? room : 320) / 8 * 8;
            if (tourFit(s, w, si[q][0], 2, si[q][1], LINK_H - 2, 2 * r[1] + r[3], 1, c)) { c->at = sn[q]; return; }
        }
    }
    const int n = wrapText(s, (full - 20) / 8, tourLines, 16), h = (28 + TOUR_BH + 10 * n + 7) / 8 * 8;
    c->x = (LINK_W - full) >> 1; c->y = (LINK_H - h) >> 1; if (c->y < 0) c->y = 0; c->w = full; c->h = h; c->nl = n; c->at = "over";
}
static struct { int step, has, r[4], card[4], btn[2][4]; const char *at; } tourSaw;   /* the card on screen: taps, link_info */
static void tourButton(const char *label, int x, int y, int w, int h, int main) {
    rect(x, y, w, h, main ? SEL : DPURPLE); box1(x, y, w, h, main ? GOLD : DRED);
    textC(label, x + w / 2, y + (h - 8) / 2, main ? WHITE : INK);
}
static void drawTour(void) {
    const int i = tourAt < TS_N ? tourAt : TS_N - 1, last = i == TS_N - 1, has = thas[TOUR[i].mark];
    int r[4] = { 0, 0, 0, 0 };
    if (has) {                                                  /* the frame on the screen */
        const int *b = tbox[TOUR[i].mark], rx = b[0] > 3 ? b[0] : 3, ry = b[1] > 3 ? b[1] : 3;
        r[0] = rx; r[1] = ry; r[2] = (LINK_W - 3 < b[0] + b[2] ? LINK_W - 3 : b[0] + b[2]) - rx; r[3] = (LINK_H - 3 < b[1] + b[3] ? LINK_H - 3 : b[1] + b[3]) - ry;
    }
    for (int y = 0; y < LINK_H; y++) for (int x = 0; x < LINK_W; x++) {   /* everything but the framed part at 40% */
        if (has && x >= r[0] - 3 && x < r[0] + r[2] + 3 && y >= r[1] - 3 && y < r[1] + r[3] + 3) continue;
        F[y * FW + x] = blend565(F[y * FW + x], 0, 154);
    }
    if (has) {                                                  /* a 2 px gold frame, 1 px out from it */
        const uint16_t g = RGB(255, 210, 60);
        rect565(r[0] - 3, r[1] - 3, r[2] + 6, 2, g); rect565(r[0] - 3, r[1] + r[3] + 1, r[2] + 6, 2, g);
        rect565(r[0] - 3, r[1] - 3, 2, r[3] + 6, g); rect565(r[0] + r[2] + 1, r[1] - 3, 2, r[3] + 6, g);
    }
    char words[320], b[16]; TourCard c;
    tourWords(i, words, sizeof words);
    tourPlace(has ? r : NULL, words, &c);
    rect(c.x, c.y, c.w, c.h, PANEL); box1(c.x, c.y, c.w, c.h, GOLD);
    text(TOUR[i].title, c.x + 10, c.y + 8, GOLD);
    snprintf(b, sizeof b, "%d/%d", i + 1, TS_N); textR(b, c.x + c.w - 10, c.y + 8, LGREY);
    for (int k = 0; k < c.nl; k++) textK(tourLines[k], c.x + 10, c.y + 20 + 10 * k, WHITE, 1, 256);
    const int bw = (c.w - 18) >> 1, by = c.y + c.h - 7 - TOUR_BH;
    tourButton(i ? "BACK" : "SKIP", c.x + 7, by, bw, TOUR_BH, 0);
    tourButton(last ? "DONE" : "NEXT", c.x + c.w - 7 - bw, by, bw, TOUR_BH, 1);
    tourSaw.step = i; tourSaw.has = has; memcpy(tourSaw.r, r, sizeof r); tourSaw.at = c.at;
    tourSaw.card[0] = c.x; tourSaw.card[1] = c.y; tourSaw.card[2] = c.w; tourSaw.card[3] = c.h;
    tourSaw.btn[0][0] = c.x + 7; tourSaw.btn[1][0] = c.x + c.w - 7 - bw;
    for (int k = 0; k < 2; k++) { tourSaw.btn[k][1] = by; tourSaw.btn[k][2] = bw; tourSaw.btn[k][3] = TOUR_BH; }
}
static void tourTap(int x, int y) {                             /* only its buttons answer */
    for (int k = 0; k < 2; k++) {
        const int *b = tourSaw.btn[k];
        if (x >= b[0] && x < b[0] + b[2] && y >= b[1] && y < b[1] + b[3]) { tourStep(k ? 1 : -1); break; }
    }
    memset(lastSig, 0xFF, sizeof lastSig);
}

/* 10 a second from link_work: what the Link screen shows in place of the page, and the tour's start */
static void linkPoll(const LinkIn *in) {
    St s; readSt(in, &s);
    const int cr = inCredits(in, &s);
    qTick++;
    shopTick(in, &s);
    quietTick(in, &s, cr);
    readBoss(in, &s);
    tourTick(&s, cr);
}
static size_t addf(char *b, size_t cap, size_t n, const char *fmt, ...) {
    if (n >= cap) return n;
    va_list ap; va_start(ap, fmt); int k = vsnprintf(b + n, cap - n, fmt, ap); va_end(ap);
    return k < 0 ? n : n + (size_t)k >= cap ? cap - 1 : n + (size_t)k;
}
size_t link_info(char *b, size_t cap) {
    static const char *const VN[4] = { "page", "quiet", "shop", "card" };
    size_t n = 0;
    if (!cap) return 0;
    b[0] = 0;
    n = addf(b, cap, n, "view=%s ff=%d page=%d tour=%d", VN[view], ffLatch, page, tourShown ? tourSaw.step : -1);
    if (view == VW_QUIET) n = addf(b, cap, n, " logo=%d,%d,%d box=%d,%d,%d,%d s=%d", logoW, logoH, logoInk, qBox.x, qBox.y, qBox.w, qBox.h, qBox.s);
    if (view == VW_SHOP && shopTab) {
        n = addf(b, cap, n, " shop=%d,%d,%d slot=%d lines=%d/%d strip=%d slots=", shopTab->town, shopCur, shopTab->n, shopSlot, shopSaw.shown, shopSaw.lines, shopSaw.strip);
        for (int k = 0; k < shopSaw.n; k++) n = addf(b, cap, n, "%s%d:%d:%d:%d", k ? ";" : "", shopSaw.slots[k][0], shopSaw.slots[k][1], shopSaw.slots[k][2], shopSaw.slots[k][3]);
        buildGear();
        n = addf(b, cap, n, " gear=%dx%d,%dx%d,%dx%d,%dx%d", gearW[0], gearH[0], gearW[1], gearH[1], gearW[2], gearH[2], gearW[3], gearH[3]);
    }
    if (tourShown) {
        const int *r = tourSaw.r, *c = tourSaw.card;
        n = addf(b, cap, n, " step=%s frame=%d,%d,%d,%d card=%d,%d,%d,%d at=%s btn=%d,%d,%d,%d;%d,%d,%d,%d", TOUR[tourSaw.step].id,
                 tourSaw.has ? r[0] : -1, r[1], r[2], r[3], c[0], c[1], c[2], c[3], tourSaw.at,
                 tourSaw.btn[0][0], tourSaw.btn[0][1], tourSaw.btn[0][2], tourSaw.btn[0][3], tourSaw.btn[1][0], tourSaw.btn[1][1], tourSaw.btn[1][2], tourSaw.btn[1][3]);
    }
    n = addf(b, cap, n, " seen=%d", prefs.tour);
    return n;
}

int link_draw(uint16_t *fb, const LinkIn *in) {
    St s; readSt(in, &s);
    tick++;
    /* the credits: the ending card instead of the pages */
    int cr = inCredits(in, &s);
    const int lit = ffLatch || in->ff;                          /* 0.28: FF lit while it's on or its button is held */
    if (cr && !card.on) cardStart(&s);
    if (!cr && card.on && (s.state == 2 || s.state == 5)) card.on = 0;   /* a new game or a state loaded */
    if (card.on) {                                              /* the card wins over the quiet screen, a shop and the tour */
        F = fb; FW = LINK_W; FH = LINK_H; view = VW_CARD; tourShown = 0;
        rect(0, 0, LINK_W, LINK_H, BG); endingCard(); return 1;
    }
    /* Select in play starts a dance: show the list for about 5 s (the Dual app closes it when she moves; alpha: time) */
    int sel = (in->buttons >> 2) & 1;
    if (sel && !lastSel && s.state == 2) {
        dp.on = 1; dp.manual = 0; dp.t = tick; dp.x = s.x; dp.y = s.y; dp.map = s.map; prefs.dances++; prefsDirty = 1;
        if (!beat.on) { beat.on = 1; beat.at = adFrames; beat.x = s.x; beat.y = s.y; beat.map = s.map; }
    }
    lastSel = sel;
    if (beat.on && ((in->buttons & ~4u) || s.map != beat.map || s.x != beat.x || s.y != beat.y)) beat.on = 0;   /* she moved or danced */
    if (dp.on && !dp.manual) {                                  /* link_draw runs ~6 times a second */
        int age = tick - dp.t, dx = s.x - dp.x, dy = s.y - dp.y;
        if (age > 120 || s.map != dp.map || (age > 4 && (dx > 3 || dx < -3 || dy > 3 || dy < -3))) dp.on = 0;
    }
    /* 0.28: the quiet screen (the title and file select at once, as the poll) and the shop card in place of the page */
    if (s.state != 2 && s.state != 5 && !s.maxHearts) { quietOn = 1; quietRun = quietOff = 0; }
    const int vw = shopOn && shopTab && s.state == 5 ? VW_SHOP : quietOn ? VW_QUIET : VW_PAGE;
    uint8_t sig[sizeof lastSig]; memset(sig, 0, sizeof sig);
    readBoss(in, &s);
    /* the tour shows over the page in play with no boss fight or dance list up (link.js tourLive), on its step's page */
    const int live = vw == VW_PAGE && tourAt >= 0 && (s.state == 2 || s.state == 5) && !nboss && !dp.on;
    if (live) page = TOUR[tourAt].page;
    bossPanelOn = vw == VW_PAGE && page == P_MAP && nboss > 0;
    if (vw == VW_PAGE) {
        memcpy(sig, &s, 64 < sizeof s ? 64 : sizeof s);
        for (int i = 0; i < nboss && i < SIG_BOSS; i++) {       /* id (by its name), hp and max: redraw when they change */
            uint8_t *q = sig + 64 + i * 5;
            q[0] = (uint8_t)(boss[i].name[0] + boss[i].name[1]); q[1] = boss[i].hp & 255; q[2] = boss[i].hp >> 8; q[3] = boss[i].max & 255; q[4] = 1;
        }
        sig[SIG_END] = page; sig[SIG_END + 1] = dp.on | adBusy() << 1 | (noteT > tick) << 2; sig[SIG_END + 2] = in->fps; sig[SIG_END + 3] = in->fps >> 8;
    } else if (vw == VW_QUIET) {
        sig[0] = (uint8_t)(qTick / 4); sig[1] = noteT > tick;
    } else {                                                    /* the shop: the entry, the gems, counts and gear */
        sig[0] = (uint8_t)(shopTab->town + 1); sig[1] = (uint8_t)shopCur; sig[2] = (uint8_t)shopTab->n;
        sig[3] = s.gems & 255; sig[4] = s.gems >> 8; memcpy(sig + 5, s.items, 12); memcpy(sig + 17, s.gear, 4); sig[21] = noteT > tick;
    }
#ifdef CTR_TEST
    if (vw != VW_PAGE) { sig[SIG_END + 2] = in->fps; sig[SIG_END + 3] = in->fps >> 8; }
#endif
    sig[SIG_END + 4] = (uint8_t)vw; sig[SIG_END + 5] = (uint8_t)lit; sig[SIG_END + 6] = (uint8_t)(live ? tourAt + 1 : 0); sig[SIG_END + 7] = 1;
    /* the map follows the camera and STATS counts the time: those are always drawn */
    if (!memcmp(sig, lastSig, sizeof sig) && tick > 1 && (vw != VW_PAGE || page == P_SHANTAE)) return 0;
    memcpy(lastSig, sig, sizeof sig);
    F = fb; FW = LINK_W; FH = LINK_H;
    view = vw; tourShown = 0; memset(thas, 0, sizeof thas);
    char b[48], t[16];
    if (vw == VW_QUIET) drawQuiet(lit);
    else if (vw == VW_SHOP) drawShop(&s, lit);
    else {
        rect(0, 0, LINK_W, LINK_H, BG);
        /* title bar: the place and the time to dusk or dawn ($C3E9: +4 a frame, night from $8000) */
        int night = (s.time & 0x8000) != 0, left = ((night ? 0x10000 : 0x8000) - s.time) / 4;
        mmss(t, sizeof t, left);
        if (noteT > tick) text(noteTxt, 6, 6, GREEN);           /* 0.26: LOADED SLOT n, QUICK SAVED ... */
        else text(s.area[0] ? s.area : "SHANTAE", 6, 6, GOLD);
        snprintf(b, sizeof b, "%s %s", night ? "DAWN" : "DUSK", t); textR(b, GEAR_X - 6, 6, night ? PURPLE : GOLD);
        mark(TB_TIMER, GEAR_X - 6 - 8 * (int)strlen(b) - 2, 4, 8 * (int)strlen(b) + 4, 12);
        gear(GEAR_X, GEAR_Y, LGREY); mark(TB_GEAR, GEAR_X, GEAR_Y, 13, 13);
        rect(0, 18, LINK_W, 1, SEL);
        if (page == P_SHANTAE) pageShantae(&s);
        else if (page == P_PROGRESS) pageProgress(&s, in);
        else if (bossPanelOn) drawBossPanel();                  /* a boss fight: its health instead of the map and its cards (link.js drawWorld) */
        else {
            if (!map_draw(fb, 0, 21, LINK_W, 199, in, drawIcon, mapTag)) textC(map_status(), 160, 116, GREY);
            else {                                              /* the zoom level in the map's corner (tap to change) */
                int z = map_zoom_level(); const char *zt = z == 1 ? "X1" : z == 2 ? "X2" : "ALL";
                int w = 8 * (int)strlen(zt) + 4; rect(LINK_W - w, 21, w, 11, BG); text(zt, LINK_W - w + 2, 23, GOLD);
                mark(TB_ZOOM, LINK_W - w, 21, w, 11);
            }
            mapCards(in, &s);
        }
        if (!bossPanelOn) drawBoss();
        if (dp.on) dancePop(&s);
        /* tab bar (0.28: the tabs 80 wide, then the note and FF) */
        static const char *TABS[] = { "SHANTAE", "MAP", "PROGRESS" };
        for (int i = 0; i < 3; i++) { rect(i * TAB_W, TAB_Y, TAB_W - 2, 18, i == page ? SEL : PANEL); textC(TABS[i], i * TAB_W + (TAB_W - 2) / 2, 227, i == page ? WHITE : LGREY); }
        mark(TB_TABS, 0, TAB_Y, 3 * TAB_W - 2, 18);
        noteButton();
        ffButton(lit);
        if (live) { drawTour(); tourShown = 1; }
    }
#ifdef CTR_TEST
    if (in->fps) { snprintf(b, sizeof b, "%u", in->fps); rect(LINK_W - 8 * (int)strlen(b) - 2, 211, 8 * (int)strlen(b) + 2, 10, BG); textR(b, LINK_W, 212, GREY); }   /* scripted tests read the frame count here */
#endif
    return 1;
}

enum { MP_PAUSED, MP_SETTINGS, MP_STATES };                     /* the menu's pages */
static int menuPage, listenAct = -1;                            /* the page; on SETTINGS, the action waiting for a button */
static int menuFocus, armSlot = -1, armAct, menuMsgCol;          /* 0.26: the D-pad's button, the armed one (SURE?), the message's colour */
static uint32_t armUntil; static char menuMsg[32];
static void menuReset(int pg) { menuPage = pg; listenAct = -1; menuFocus = 0; armSlot = -1; menuMsg[0] = 0; tourCalm = 0; }
int link_tap(int x, int y, const LinkIn *in) {
    if (view == VW_QUIET || view == VW_SHOP) {                  /* 0.28: FF, and anywhere else the menu (no gear here) */
        if (x >= FF_X && y >= TAB_Y) { link_ff(2); return -1; }
        menuReset(MP_PAUSED); return LINK_TAP_MENU;
    }
    if (tourShown && view == VW_PAGE) { tourTap(x, y); return -1; }   /* 0.28: only the tour's buttons */
    if (x >= GEAR_X - 8 && y < 20) { menuReset(MP_PAUSED); return LINK_TAP_MENU; }
    if (card.on) {                                              /* the ending card: CLEAR and SAVE */
        if (!card.saved && y >= 212 && y < 230) {
            if (x >= 204 && x < 252) { memset(sigPx, 0, sizeof sigPx); card.penX = -1; }
            else if (x >= 258 && x < 312) cardSave();
        }
        return -1;
    }
    if (y >= TAB_Y) {
        if (x < NOTE_X) { page = x / TAB_W; if (page > P_PROGRESS) page = P_PROGRESS; }
        else if (x < FF_X) { dp.on = !dp.on; dp.manual = 1; }  /* the note: the dance list */
        else link_ff(2);                                        /* 0.28: FF */
        memset(lastSig, 0xFF, sizeof lastSig);
        return -1;
    }
    if (dp.on) { St s; readSt(in, &s); tapDancePop(x, y, &s); memset(lastSig, 0xFF, sizeof lastSig); return -1; }
    if (y < 18 && x >= 190) {                                   /* the dusk/dawn timer: the NIGHT card on the map */
        St s; readSt(in, &s);
        if (s.state == 2 || s.state == 5) { mcard = page == P_MAP && mcard == C_NIGHT ? C_NONE : C_NIGHT; page = P_MAP; memset(lastSig, 0xFF, sizeof lastSig); }
        return -1;
    }
    if (page == P_MAP && y >= 21 && y < 220) {
        if (bossPanelOn) return -1;                             /* the boss panel: nothing to tap */
        for (int i = 0; i < nside; i++)                         /* a side button: its card (again: closed) */
            if (x >= side[i].x && x < side[i].x + side[i].w && y >= side[i].y && y < side[i].y + side[i].h) {
                mcard = mcard == side[i].key ? C_NONE : side[i].key;
                if (mcard == C_SIGNS) signScroll = 0;
                return -1;
            }
        if (cardW && x >= cardX && x < cardX + cardW && y >= cardY && y < cardY + cardH) { mcard = C_NONE; return -1; }
        map_zoom();                                             /* tap the map: x1 -> x2 -> ALL */
        return -1;
    }
    if (page == P_PROGRESS) {
        if (y >= 22 && y < 37) { int v = (x - 6) / 77; if (x >= 6 && v < 4 && PROG_TAB[v] != prefs.progView) { prefs.progView = PROG_TAB[v]; prefsDirty = 1; } }
        else if (prefs.progView == V_MONSTERS) tapMonsters(x, y);
        else if (prefs.progView == V_STORY && y >= 96 && y < 218) storyOpen = !storyOpen;
        else if (prefs.progView == V_STATS && y >= 192 && y < 214 && x >= 240) {
            if (statArm <= tick) statArm = tick + 24;           /* tap again within ~4 s */
            else {
                int32_t b = prefs.borders, v = prefs.progView; uint8_t k[8], nw = prefs.narrow, o3 = prefs.old3ds, fs = prefs.frameskip, nc = prefs.nocpad, tr = prefs.tour;
                memcpy(k, prefs.keys, sizeof k);
                memset(&prefs, 0, sizeof prefs); prefs.borders = b; prefs.progView = v; prefs.narrow = nw; prefs.since = (int64_t)time(NULL);
                memcpy(prefs.keys, k, sizeof k);
                prefs.old3ds = o3; prefs.frameskip = fs; prefs.nocpad = nc;   /* 0.19: RESET counts only the stats (it cleared these two) */
                prefs.tour = tr;                                /* 0.28: and the tour stays seen */
                prefsDirty = 1; statArm = 0;
            }
        }
        return -1;
    }
    if (page == P_SHANTAE) {
        St s; readSt(in, &s);
        if (y >= FIG_Y && y < FIG_Y + 2 * ITEM_CH && x >= ITEM_X && x < ITEM_X + 6 * ITEM_CW) {   /* an item: equip it */
            int i = (y - FIG_Y) / ITEM_CH * 6 + (x - ITEM_X) / ITEM_CW;
            if (!s.items[i]) { itemMsgT = tick + 12; return -1; }
            if (s.state == 2 || s.state == 5) return i;
        } else if (y >= 148 && y < 164 && x >= ITEM_X) { dp.on = 1; dp.manual = 1; }   /* the dances: the list */
    }
    return -1;
}

const char *link_place(const LinkIn *in) {
    static St s; readSt(in, &s);
    return s.area[0] ? s.area : (s.state == 2 || s.state == 5) ? "SHANTAE" : "TITLE";
}

/* ------------------------------------------------------------------ the menu (gear)
 * PAUSED: RESUME, SAVE STATES, SETTINGS, APP TOUR (0.28), QUIT. SAVE STATES (0.26, the Dual Playbook's 12-save-states.md; 0.1-0.25 had three
 * slots side by side on the first page, saving and loading at a tap): four cards, 2 x 2, each the game's picture when it was
 * saved (or a dim EMPTY frame), SLOT n, when (or EMPTY, 0.27), the place, and SAVE and LOAD. SAVE on an empty slot saves at once; SAVE on a
 * used one and LOAD arm (red, SURE?) and a second press acts; LOAD on an empty slot is dim. One armed button at a time:
 * another button, BACK or 3 s without a press disarm it. The line under the cards says what the second press will do. */
#define CARD_W 154
#define CARD_H 88
#define CARD_X(i) (4 + ((i) & 1) * 158)
#define CARD_Y(i) (24 + ((i) >> 1) * 93)
#define CB_W 68                                                 /* SAVE and LOAD in a card */
#define CB_H 13
#define CB_X(k) ((k) ? 80 : 6)
#define CB_Y 74
#define PAUSE_Y(i) (30 + (i) * 40)
static void button(int x, int y, int w, int h, const char *label, int on) {
    rect(x, y, w, h, on ? SEL : PANEL);
    rect(x, y, w, 1, on ? GOLD : GREY); rect(x, y + h - 1, w, 1, on ? GOLD : GREY);
    rect(x, y, 1, h, on ? GOLD : GREY); rect(x + w - 1, y, 1, h, on ? GOLD : GREY);
    textC(label, x + w / 2, y + (h - 8) / 2, on ? WHITE : GREY);
}
static void focusBox(int x, int y, int w, int h) {             /* where the D-pad is: a white edge round the button */
    rect(x - 2, y - 2, w + 4, 1, WHITE); rect(x - 2, y + h + 1, w + 4, 1, WHITE);
    rect(x - 2, y - 2, 1, h + 4, WHITE); rect(x + w + 1, y - 2, 1, h + 4, WHITE);
}
/* days from 1970-01-01 to a calendar date (Howard Hinnant's days_from_civil) */
static long dayNo(const struct tm *t) {
    int y = t->tm_year + 1900, m = t->tm_mon + 1, d = t->tm_mday;
    y -= m <= 2;
    long era = (y >= 0 ? y : y - 399) / 400; unsigned yoe = (unsigned)(y - era * 400);
    unsigned doy = (unsigned)((153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1), doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + (long)doe - 719468;
}
/* when a slot was saved, on the console's clock (local time: a 3DS keeps no time zone): TODAY 14:05, YESTERDAY 9:12,
   NOV 3 14:05, another year NOV 3 2025 */
static void whenText(char *b, size_t n, int64_t when, int64_t now) {
    static const char *const MON3[12] = { "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC" };
    time_t tw = (time_t)when, tn = (time_t)now; struct tm a, c;
    b[0] = 0;
    if (!localtime_r(&tw, &a) || !localtime_r(&tn, &c)) return;
    long d = dayNo(&c) - dayNo(&a);
    if (d == 0) snprintf(b, n, "TODAY %d:%02d", a.tm_hour, a.tm_min);
    else if (d == 1) snprintf(b, n, "YESTERDAY %d:%02d", a.tm_hour, a.tm_min);
    else if (a.tm_year == c.tm_year) snprintf(b, n, "%s %d %d:%02d", MON3[a.tm_mon], a.tm_mday, a.tm_hour, a.tm_min);
    else snprintf(b, n, "%s %d %d", MON3[a.tm_mon], a.tm_mday, a.tm_year + 1900);
}
/* the place in a card's 18 characters: the three longer names shortened, anything else cut with "." */
static void placeFit(char *o, size_t n, const char *s) {
    static const char *const SHORT[][2] = { { "DRIBBLE FOUNTAIN ENT.", "DRIBBLE FOUNTAIN" }, { "SHANTAE'S LIGHTHOUSE", "LIGHTHOUSE" },
                                            { "ZOMBIE CARAVAN GATES", "CARAVAN GATES" } };
    for (size_t k = 0; k < sizeof SHORT / sizeof SHORT[0]; k++) if (!strcmp(s, SHORT[k][0])) { snprintf(o, n, "%s", SHORT[k][1]); return; }
    if (strlen(s) <= 18) { snprintf(o, n, "%s", s); return; }
    snprintf(o, n, "%.17s", s);
    for (size_t l = strlen(o); l && o[l - 1] == ' '; l--) o[l - 1] = 0;
    strncat(o, ".", n - strlen(o) - 1);
}
/* Shantae from the SHANTAE page at a third (24 x 45), dimmed: a used slot without its picture (the Playbook: the game's
   logo, dimmed, never a blank box) */
static void figSmall(int x, int y, int a) {
    for (int j = 0; j < FIG_H / 3; j++) for (int i = 0; i < FIG_W / 3; i++) {
        uint16_t c = FIG_KEY;
        for (int k = 0; k < FIG_N; k++) { uint16_t s = figL[k][(j * 3 + 1) * FIG_W + i * 3 + 1]; if (s != FIG_KEY) c = s; }
        if (c == FIG_KEY || x + i < 0 || x + i >= FW || y + j < 0 || y + j >= FH) continue;
        uint16_t *d = &F[(y + j) * FW + x + i]; *d = blend565(*d, c, a);
    }
}
/* the SETTINGS page (0.10): the top screen's borders, OLD 3DS SPEED (0.11), and which 3DS button does each action */
static const char *const KEY3_NAME[KEY3_N] = { "A", "B", "X", "Y", "L", "R", "ZL", "ZR", "START", "SELECT" };
static const char *const ACT_NAME[ACT_N] = { "GAME BOY A", "GAME BOY B", "START", "SELECT", "FAST-FORWARD" };
/* rows 14 px high, 15 apart (0.19: the BUTTONS box has a sixth row, CIRCLE PAD) */
#define ROW_H 14
#define SYS_ROW(i) (30 + (i) * 15)
#define SET_ROW(i) (105 + (i) * 15)
static void fpsLine(const LinkMenu *m) {                         /* the title bar: FPS, and the pictures shown if fewer */
    char b[32];
    if (!m->fps) return;
    if (m->drawn && m->drawn + 2 < m->fps) snprintf(b, sizeof b, "%u FPS, %u SHOWN", m->fps, m->drawn);
    else snprintf(b, sizeof b, "%u FPS", m->fps);
    textR(b, GEAR_X - 6, 6, GREY);
}
static void menuSettings(const LinkMenu *m) {
    char b[48];
    text("SETTINGS", 6, 6, GOLD);
    fpsLine(m);
    gear(GEAR_X, GEAR_Y, GOLD);
    rect(0, 18, LINK_W, 1, SEL);
    int slow = !m->n3ds || prefs.old3ds;                        /* FRAME SKIP only acts at the old 3DS's speed */
    frame(6, 26, 308, 66, "SYSTEM");
    text("BORDERS", 16, SYS_ROW(0) + 3, INK);
    button(200, SYS_ROW(0), 108, ROW_H, prefs.borders ? "ON" : "OFF", prefs.borders);
    text(m->n3ds && prefs.old3ds ? "WIDE VIEW (NEW SPEED)" : "WIDE VIEW", 16, SYS_ROW(1) + 3, slow ? GREY : INK);
    button(200, SYS_ROW(1), 108, ROW_H, !m->n3ds ? "NEW 3DS ONLY" : prefs.narrow ? "OFF" : "ON", !slow && !prefs.narrow);
    text("OLD 3DS SPEED", 16, SYS_ROW(2) + 3, m->n3ds ? INK : GREY);
    button(200, SYS_ROW(2), 108, ROW_H, !m->n3ds ? "NEW 3DS ONLY" : prefs.old3ds ? "ON" : "OFF", m->n3ds && prefs.old3ds);
    text(slow ? "FRAME SKIP" : "FRAME SKIP (OLD SPEED)", 16, SYS_ROW(3) + 3, slow ? INK : GREY);
    button(200, SYS_ROW(3), 108, ROW_H, prefs.frameskip ? "ON" : "OFF", prefs.frameskip && slow);
    frame(6, 99, 308, 100, listenAct >= 0 ? "PRESS ITS NEW BUTTON, TAP: CANCEL" : "BUTTONS: TAP ONE, PRESS A BUTTON");
    for (int i = 0; i < ACT_N; i++) {
        int y = SET_ROW(i), lis = listenAct == i;
        text(ACT_NAME[i], 16, y + 3, INK);
        button(200, y, 108, ROW_H, lis ? "PRESS ONE" : KEY3_NAME[link_key(i)], 1);
        if (lis) { rect(200, y, 108, 1, GOLD); rect(200, y + ROW_H - 1, 108, 1, GOLD); }
    }
    text("CIRCLE PAD (AS D-PAD)", 16, SET_ROW(ACT_N) + 3, INK);   /* 0.19 */
    button(200, SET_ROW(ACT_N), 108, ROW_H, prefs.nocpad ? "OFF" : "ON", !prefs.nocpad);
    button(8, 208, 98, 18, "DEFAULTS", 1);
    button(214, 208, 98, 18, "BACK", 1);
    if (m->msGb) {                                              /* the timing: what a frame costs, against 16.7 ms */
        snprintf(b, sizeof b, "GB %d.%d TOP %d.%d LINK %d.%d MAX %d.%d MS", m->msGb / 10, m->msGb % 10, m->msTop / 10,
                 m->msTop % 10, m->msLink / 10, m->msLink % 10, m->msMax / 10, m->msMax % 10);
        textC(b, 160, 229, m->msGb + m->msTop + m->msLink > 167 ? GOLD : GREY);
    } else textC(prefs.nocpad ? "D-PAD MOVES  L+X/L+Y: QUICK STATE" : "D-PAD/CIRCLE PAD MOVE  L+X/L+Y: QUICK", 160, 229, GREY);
}
int link_menu_listening(void) { return listenAct; }
void link_menu_bind(int key3) {
    int a = listenAct;
    listenAct = -1;
    if (a < 0 || key3 < 0 || key3 >= KEY3_N) return;
    int old = link_key(a);
    for (int i = 0; i < ACT_N; i++) if (i != a && link_key(i) == key3) prefs.keys[i] = (uint8_t)(old + 1);   /* swap */
    prefs.keys[a] = (uint8_t)(key3 + 1);
    prefsDirty = 1;
}
/* SAVE STATES' BACK, and B there (it disarms too) */
static void statesBack(void) { armSlot = -1; menuMsg[0] = 0; menuPage = MP_PAUSED; menuFocus = 1; }
int link_menu_back(void) {
    if (listenAct >= 0) { listenAct = -1; return 1; }
    if (menuPage == MP_STATES) { statesBack(); return 1; }
    if (menuPage == MP_SETTINGS) { menuPage = MP_PAUSED; menuFocus = 2; return 1; }
    return 0;
}
int link_menu_focus(void) { return menuFocus; }
static int armedOn(const LinkMenu *m, int i, int k) { return armSlot == i && armAct == k && (int32_t)(armUntil - m->ms) > 0; }

#define PAUSE_N 5                                               /* 0.28: APP TOUR before QUIT */
static const char *const PAUSE_ROW[PAUSE_N] = { "RESUME", "SAVE STATES", "SETTINGS", "APP TOUR", "QUIT" };
static void menuPaused(const LinkMenu *m) {
    text("PAUSED", 6, 6, GOLD);
    fpsLine(m);
    gear(GEAR_X, GEAR_Y, GOLD);
    rect(0, 18, LINK_W, 1, SEL);
    for (int i = 0; i < PAUSE_N; i++) {
        button(60, PAUSE_Y(i), 200, 30, PAUSE_ROW[i], 1);
        if (menuFocus == i) focusBox(60, PAUSE_Y(i), 200, 30);
    }
    textC("B: RESUME  L+X/L+Y: QUICK SAVE/LOAD", 160, 225, GREY);
}
static void slotCard(const LinkMenu *m, int i) {
    char b[32];
    const int x = CARD_X(i), y = CARD_Y(i), used = m->have[i];
    snprintf(b, sizeof b, "SLOT %d", i + 1);
    frame(x, y, CARD_W, CARD_H, b);
    /* the picture in its own shape (53 x 48 for the Game Boy's 10:9, wider with WIDE VIEW), centred; an empty slot's frame
       has the shape a save now would have */
    int pw = used && m->thumb[i] ? m->thumbW[i] : m->shapeW > 0 && m->shapeW <= THUMB_WMAX ? m->shapeW : 53;
    const int px = x + (CARD_W - pw) / 2, py = y + 6;
    rect(px - 1, py - 1, pw + 2, THUMB_H + 2, used ? GOLD : SEL);
    rect(px, py, pw, THUMB_H, BG);
    if (used && m->thumb[i]) for (int j = 0; j < THUMB_H; j++) memcpy(F + (py + j) * FW + px, m->thumb[i] + j * pw, (size_t)pw * 2);
    else if (used) figSmall(px + (pw - FIG_W / 3) / 2, py + 1, 96);
    else textC("EMPTY", px + pw / 2, py + 20, GREY);
    if (used && m->when[i]) { whenText(b, sizeof b, m->when[i], m->now); textC(b, x + CARD_W / 2, y + 56, LGREY); }
    else if (!used) textC("EMPTY", x + CARD_W / 2, y + 56, GREY);   /* 0.27: the date line too, as the guide's card reads */
    if (used && m->place[i][0]) { placeFit(b, sizeof b, m->place[i]); textC(b, x + CARD_W / 2, y + 65, LGREY); }
    for (int k = 0; k < 2; k++) {
        const int bx = x + CB_X(k), by = y + CB_Y;
        if (armedOn(m, i, k)) {                                 /* armed: the warning colour (STATS' RESET has it too) */
            rect(bx, by, CB_W, CB_H, RED);
            rect(bx, by, CB_W, 1, GOLD); rect(bx, by + CB_H - 1, CB_W, 1, GOLD); rect(bx, by, 1, CB_H, GOLD); rect(bx + CB_W - 1, by, 1, CB_H, GOLD);
            textC("SURE?", bx + CB_W / 2, by + (CB_H - 8) / 2, WHITE);
        } else button(bx, by, CB_W, CB_H, k ? "LOAD" : "SAVE", k == 0 || used);
        if (menuFocus == i * 2 + k) focusBox(bx, by, CB_W, CB_H);
    }
}
static void menuStates(const LinkMenu *m) {
    char b[40];
    text("SAVE STATES", 6, 6, GOLD);
    gear(GEAR_X, GEAR_Y, GOLD);
    rect(0, 18, LINK_W, 1, SEL);
    for (int i = 0; i < MENU_SLOTS; i++) slotCard(m, i);
    button(4, 208, 64, 30, "BACK", 1);
    /* the line under the cards: what a second press will do, else the last save's or failure's message */
    if (armSlot >= 0 && armedOn(m, armSlot, armAct)) {
        if (!armAct) { snprintf(b, sizeof b, "TAP AGAIN TO SAVE OVER SLOT %d.", armSlot + 1); text(b, 76, 219, WHITE); }
        else {
            snprintf(b, sizeof b, "TAP AGAIN TO LOAD SLOT %d.", armSlot + 1); text(b, 76, 213, WHITE);
            text("PLAY SINCE THEN IS LOST.", 76, 225, WHITE);
        }
    } else if (menuMsg[0]) text(menuMsg, 76, 219, menuMsgCol);
    else text("L+X/L+Y: QUICK SAVE/LOAD", 76, 219, GREY);
}
void link_menu_draw(uint16_t *fb, const LinkMenu *m) {
    F = fb; FW = LINK_W; FH = LINK_H;
    rect(0, 0, LINK_W, LINK_H, BG);
    memset(lastSig, 0xFF, sizeof lastSig);                      /* the page is drawn again after the menu */
    if (menuPage == MP_SETTINGS) menuSettings(m);
    else if (menuPage == MP_STATES) menuStates(m);
    else menuPaused(m);
}
static int pausedRow(int i) {
    menuFocus = i;
    if (i == 0) return MENU_RESUME;
    if (i == 1) { menuPage = MP_STATES; menuFocus = 0; armSlot = -1; menuMsg[0] = 0; return MENU_REDRAW; }
    if (i == 2) { menuPage = MP_SETTINGS; listenAct = -1; return MENU_REDRAW; }
    if (i == 3) { tourStart(); return MENU_RESUME; }           /* 0.28: APP TOUR, over the game (it waits for play) */
    return MENU_QUIT;
}
/* a press of slot i's SAVE (k 0) or LOAD (k 1), by a tap or A */
static int pressSlot(const LinkMenu *m, int i, int k) {
    menuFocus = i * 2 + k;
    menuMsg[0] = 0;
    if (k && !m->have[i]) { armSlot = -1; return MENU_REDRAW; }     /* LOAD on an empty slot: dim, nothing (but it disarms) */
    if (!k && !m->have[i]) { armSlot = -1; return MENU_SAVE + i; }  /* SAVE on an empty slot: at once */
    if (!armedOn(m, i, k)) { armSlot = i; armAct = k; armUntil = m->ms + 3000; return MENU_REDRAW; }
    armSlot = -1;
    return (k ? MENU_LOAD : MENU_SAVE) + i;
}
int link_menu_tap(int x, int y, const LinkMenu *m) {
    if (x >= GEAR_X - 8 && y < 20) return MENU_RESUME;
    if (menuPage == MP_SETTINGS) {
        if (listenAct >= 0) { listenAct = -1; return MENU_REDRAW; }   /* a tap cancels */
        if (y >= 26 && y < SYS_ROW(1) && x >= 196) return MENU_BORDERS;
        if (y >= SYS_ROW(1) && y < SYS_ROW(2) && x >= 196) return m->n3ds ? MENU_WIDE : MENU_NONE;
        if (y >= SYS_ROW(2) && y < SYS_ROW(3) && x >= 196) return m->n3ds ? MENU_OLD3DS : MENU_NONE;
        if (y >= SYS_ROW(3) && y < 92 && x >= 196) return MENU_FRAMESKIP;
        for (int i = 0; i < ACT_N; i++) if (y >= SET_ROW(i) && y < SET_ROW(i) + 15 && x >= 120) { listenAct = i; return MENU_REDRAW; }
        if (y >= SET_ROW(ACT_N) && y < SET_ROW(ACT_N) + 15 && x >= 120) return MENU_CPAD;
        if (y >= 206 && y < 228) {
            if (x < 109) { memset(prefs.keys, 0, sizeof prefs.keys); prefs.nocpad = 0; prefsDirty = 1; return MENU_REDRAW; }
            if (x >= 212) { menuPage = MP_PAUSED; menuFocus = 2; return MENU_REDRAW; }
        }
        return MENU_NONE;
    }
    if (menuPage == MP_STATES) {
        if (x < 70 && y >= 206) { statesBack(); return MENU_REDRAW; }   /* BACK */
        for (int i = 0; i < MENU_SLOTS; i++) for (int k = 0; k < 2; k++) {
            const int bx = CARD_X(i) + CB_X(k), by = CARD_Y(i) + CB_Y;
            if (x >= bx - 2 && x < bx + CB_W + 2 && y >= by - 2 && y < by + CB_H + 2) return pressSlot(m, i, k);
        }
        return MENU_NONE;
    }
    if (x >= 60 && x < 260) for (int i = 0; i < PAUSE_N; i++) if (y >= PAUSE_Y(i) && y < PAUSE_Y(i) + 30) return pausedRow(i);
    return MENU_NONE;
}
int link_menu_key(int key, const LinkMenu *m) {
    if (menuPage == MP_PAUSED) {
        if (menuFocus < 0 || menuFocus >= PAUSE_N) menuFocus = 0;
        if (key == MKEY_A) return pausedRow(menuFocus);
        if (key == MKEY_UP && menuFocus > 0) menuFocus--;
        else if (key == MKEY_DOWN && menuFocus < PAUSE_N - 1) menuFocus++;
        else return MENU_NONE;
        return MENU_REDRAW;
    }
    if (menuPage == MP_STATES) {                                /* the eight buttons as 4 across, 2 down */
        if (menuFocus < 0 || menuFocus > 7) menuFocus = 0;
        const int i = menuFocus / 2, k = menuFocus & 1;
        if (key == MKEY_A) return pressSlot(m, i, k);
        int col = (i & 1) * 2 + k, row = i >> 1;
        if (key == MKEY_LEFT) col--; else if (key == MKEY_RIGHT) col++; else if (key == MKEY_UP) row--; else if (key == MKEY_DOWN) row++;
        if (col < 0 || col > 3 || row < 0 || row > 1) return MENU_NONE;
        menuFocus = (row * 2 + col / 2) * 2 + (col & 1);
        return MENU_REDRAW;
    }
    return MENU_NONE;                                           /* SETTINGS: by tap, as before */
}
int link_menu_poll(const LinkMenu *m) {
    if (armSlot >= 0 && !armedOn(m, armSlot, armAct)) { armSlot = -1; return MENU_REDRAW; }   /* 3 s without a press */
    return MENU_NONE;
}
void link_menu_done(int act, int ok) {
    const int load = act >= MENU_LOAD, n = act - (load ? MENU_LOAD : MENU_SAVE) + 1;
    char b[32];
    if (load && ok) { snprintf(b, sizeof b, "LOADED SLOT %d", n); link_note(b); menuMsg[0] = 0; menuReset(MP_PAUSED); return; }
    if (ok) snprintf(menuMsg, sizeof menuMsg, "SAVED TO SLOT %d", n);
    else snprintf(menuMsg, sizeof menuMsg, "%s", load ? "LOAD FAILED" : "SAVE FAILED");
    menuMsgCol = ok ? GREEN : RED;
}
