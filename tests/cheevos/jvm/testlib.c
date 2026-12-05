/* tests/cheevos/jvm (0.61): the core's side of RetroAchievements, standing in, for a PC build of native/rajni.c + ra.c +
 * rcheevos that the PC's JVM loads as libshantaedual.so. The app's Ra.java and Native.java run over it unchanged.
 * After Wario Land 2 Dual 0.14's tests/ra/jvm/testlib.c.
 *  - what ra.c takes from gbcore: gb_rom (the file's banks 0 and 1), gb_vram (2 banks of 8 KB), gb_sram (8 KB, as
 *    Shantae's cartridge), gb_wram (8 banks of 4 KB) and gb_peek (the CPU's view: ra.c reads only $FE00-$FFFF there),
 *    which the test pokes at RA's GBC addresses, mapped as ra.c reads them;
 *  - RaJniTest's helpers: the server's address, rc_client's clock in frames, live, frames run (sd_ra_frame once after
 *    each, as gbjni's runFrame does after gb_run), pokes, and the state hooks gbjni.c calls. */
#include <jni.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "gbcore.h"
#include "ra.h"

static uint8_t rom[0x8000], vram[2][0x2000], sram[0x2000], wram[8][0x1000], cpu[0x10000];
int gb_peek(unsigned a) { return cpu[a & 0xFFFF]; }
int gb_wram(unsigned bank, unsigned off) { return wram[bank & 7][off & 0xFFF]; }
int gb_vram(unsigned bank, unsigned off) { return vram[bank & 1][off & 0x1FFF]; }
const uint8_t *gb_sram(size_t *n) { if (n) *n = sizeof sram; return sram; }
const uint8_t *gb_rom(size_t *n) { if (n) *n = sizeof rom; return rom; }

#define T(name) Java_com_jack_shantaedual_RaJniTest_##name

JNIEXPORT void JNICALL T(host)(JNIEnv *env, jclass c, jstring url)
{
    (void)c;
    const char *u = (*env)->GetStringUTFChars(env, url, NULL);
    sd_ra_set_host(u);
    (*env)->ReleaseStringUTFChars(env, url, u);
}

JNIEXPORT void JNICALL T(clock)(JNIEnv *env, jclass c, jboolean frames) { (void)env; (void)c; sd_ra_frame_clock(frames ? 1 : 0); }
JNIEXPORT void JNICALL T(live)(JNIEnv *env, jclass c, jboolean on) { (void)env; (void)c; sd_ra_live(on ? 1 : 0); }
JNIEXPORT jint JNICALL T(pending)(JNIEnv *env, jclass c) { (void)env; (void)c; return sd_ra_pending(); }

/* n frames, as the emulation thread runs them */
JNIEXPORT void JNICALL T(frames)(JNIEnv *env, jclass c, jint n)
{
    (void)env; (void)c;
    for (int i = 0; i < n; i++) sd_ra_frame();
}

/* One byte at RA's GBC address, where ra.c reads it: $0000-$7FFF the ROM's banks 0 and 1, $8000-$9FFF VRAM bank 0,
 * $A000-$BFFF the battery RAM, $C000-$CFFF WRAM bank 0, $D000-$DFFF WRAM bank 1 (whatever the CPU has paged in there),
 * $E000-$FDFF their echo, $FE00-$FFFF the CPU's, 0x10000-0x15FFF WRAM banks 2-7. Anything else: nowhere. */
static void poke1(unsigned a, uint8_t v)
{
    if (a >= 0xE000 && a < 0xFE00) a -= 0x2000;
    if (a < 0x8000) rom[a] = v;
    else if (a < 0xA000) vram[0][a - 0x8000] = v;
    else if (a < 0xC000) sram[a - 0xA000] = v;
    else if (a < 0xD000) wram[0][a - 0xC000] = v;
    else if (a < 0xE000) wram[1][a - 0xD000] = v;
    else if (a < 0x10000) cpu[a] = v;
    else if (a < 0x16000) wram[2 + (a - 0x10000) / 0x1000][(a - 0x10000) & 0xFFF] = v;
}

JNIEXPORT void JNICALL T(poke)(JNIEnv *env, jclass c, jint addr, jbyteArray b)
{
    (void)c;
    jsize n = (*env)->GetArrayLength(env, b);
    jbyte v[64];
    if (addr < 0 || n > 64) return;
    (*env)->GetByteArrayRegion(env, b, 0, n, v);
    for (jsize i = 0; i < n; i++) poke1((unsigned)addr + (unsigned)i, (uint8_t)v[i]);
}

/* gbjni.c's state hooks, after a state is written / loaded at path: "<path>.ra" beside it */
JNIEXPORT void JNICALL T(stateSaved)(JNIEnv *env, jclass c, jstring path)
{
    (void)c;
    const char *p = (*env)->GetStringUTFChars(env, path, NULL);
    sd_ra_state_saved(p);
    (*env)->ReleaseStringUTFChars(env, path, p);
}

JNIEXPORT void JNICALL T(stateLoaded)(JNIEnv *env, jclass c, jstring path)
{
    (void)c;
    const char *p = (*env)->GetStringUTFChars(env, path, NULL);
    sd_ra_state_loaded(p);
    (*env)->ReleaseStringUTFChars(env, path, p);
}
