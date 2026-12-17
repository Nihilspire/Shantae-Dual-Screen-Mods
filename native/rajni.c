/* Shantae Dual: RetroAchievements' JNI, Native.ra* (package com.jack.shantaedual), over ra.h. New for 0.63 with ra.c
 * (the user: "Rewrite glue"; ra.h says why); Native.java and Ra.java are unchanged. A file of its own so the PC test
 * (tests/cheevos/jvm) can build it with ra.c and rcheevos for the PC's JVM. Only in the gambatte build: the recomp
 * alpha's library has none of it (Java checks).
 *
 * Nothing here calls back into Java. The app's network thread takes each request (raNext), sends it over HTTPS and
 * hands back the answer (raReply); the UI takes the events (raPoll). Text crosses as UTF-8 bytes, so any character in
 * RA's titles and names gets through. */
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ra.h"

#define NATIVE(name) Java_com_jack_shantaedual_Native_##name
#define VISIBLE __attribute__((visibility("default")))

/* n bytes from s as a new byte[] */
static jbyteArray to_java(JNIEnv *env, const char *s, size_t n)
{
    jbyteArray a = (*env)->NewByteArray(env, (jsize)n);
    if (a && n) (*env)->SetByteArrayRegion(env, a, 0, (jsize)n, (const jbyte *)s);
    return a;
}

/* Zeroes n bytes through a volatile pointer, so the compiler can't drop it as a store nobody reads before free. */
static void wipe(char *p, size_t n)
{
    volatile char *v = p;
    while (n--) *v++ = 0;
}

/* a malloc'd string's bytes as a byte[] ("" for NULL), the string freed (and wiped first if it held a secret) */
static jbyteArray to_java_and_free(JNIEnv *env, char *s, int secret)
{
    size_t n = s ? strlen(s) : 0;
    jbyteArray a = to_java(env, s ? s : "", n);
    if (s && secret) wipe(s, n);
    free(s);
    return a;
}

/* A byte[] (UTF-8) as a malloc'd C string, *size bytes held; NULL when it's null, empty, starts with a 0 byte or is
 * longer than max. */
static char *from_java(JNIEnv *env, jbyteArray a, jsize max, size_t *size)
{
    jsize n;
    char *s;
    *size = 0;
    if (!a) return NULL;
    n = (*env)->GetArrayLength(env, a);
    if (n <= 0 || n > max || !(s = (char *)malloc((size_t)n + 1))) return NULL;
    (*env)->GetByteArrayRegion(env, a, 0, n, (jbyte *)s);
    s[n] = '\0';
    *size = (size_t)n + 1;
    if (!s[0]) {
        wipe(s, *size);
        free(s);
        *size = 0;
        return NULL;
    }
    return s;
}

VISIBLE JNIEXPORT jboolean JNICALL NATIVE(raInit)(JNIEnv *env, jclass cls)
{
    (void)env; (void)cls;
    return sd_ra_init() ? JNI_TRUE : JNI_FALSE;
}

/* With token false the secret is the password the player typed: it only passes through to rc_client, which sends it
 * once and keeps the token RetroAchievements gives back. Its bytes are wiped here once used. */
VISIBLE JNIEXPORT void JNICALL NATIVE(raLogin)(JNIEnv *env, jclass cls, jbyteArray user, jbyteArray secret,
                                               jboolean token)
{
    size_t un, sn;
    char *u = from_java(env, user, 255, &un), *s = from_java(env, secret, 511, &sn);
    (void)cls;
    if (u && s) sd_ra_login(u, s, token ? 1 : 0);
    if (s) wipe(s, sn);
    free(s);
    free(u);
}

VISIBLE JNIEXPORT void JNICALL NATIVE(raLogout)(JNIEnv *env, jclass cls) { (void)env; (void)cls; sd_ra_logout(); }
VISIBLE JNIEXPORT void JNICALL NATIVE(raUnload)(JNIEnv *env, jclass cls) { (void)env; (void)cls; sd_ra_unload_game(); }
VISIBLE JNIEXPORT void JNICALL NATIVE(raReset)(JNIEnv *env, jclass cls) { (void)env; (void)cls; sd_ra_reset(); }
VISIBLE JNIEXPORT void JNICALL NATIVE(raIdle)(JNIEnv *env, jclass cls) { (void)env; (void)cls; sd_ra_idle(); }

/* Hashes the ROM (the whole file) and asks for its set: not on the UI thread. */
VISIBLE JNIEXPORT void JNICALL NATIVE(raLoad)(JNIEnv *env, jclass cls, jstring rom)
{
    const char *path;
    (void)cls;
    if (!rom || !(path = (*env)->GetStringUTFChars(env, rom, NULL))) return;
    sd_ra_load_game(path);
    (*env)->ReleaseStringUTFChars(env, rom, path);
}

/* The next request to send, waiting up to waitMs for one: { id, url, post data or null, content type or null }, or
 * null. A request that can't be handed over is answered as "nothing came back", so rc_client tries it again. */
VISIBLE JNIEXPORT jobjectArray JNICALL NATIVE(raNext)(JNIEnv *env, jclass cls, jint wait_ms)
{
    sd_ra_request_t r;
    jclass string_class;
    jobjectArray out;
    char id[16];
    const char *field[4];
    (void)cls;
    if (!sd_ra_next_request(&r, wait_ms)) return NULL;
    string_class = (*env)->FindClass(env, "java/lang/String");
    out = string_class ? (*env)->NewObjectArray(env, 4, string_class, NULL) : NULL;
    if (!out) {
        sd_ra_reply(r.id, SD_RA_NO_ANSWER, NULL, 0);
        return NULL;
    }
    snprintf(id, sizeof id, "%u", r.id);
    field[0] = id;
    field[1] = r.url;
    field[2] = r.post;
    field[3] = r.content_type;
    for (int i = 0; i < 4; i++) {
        jstring s;
        if (!field[i]) continue;
        if (!(s = (*env)->NewStringUTF(env, field[i]))) {
            sd_ra_reply(r.id, SD_RA_NO_ANSWER, NULL, 0);
            return NULL;
        }
        (*env)->SetObjectArrayElement(env, out, i, s);
        (*env)->DeleteLocalRef(env, s);
    }
    return out;
}

/* The answer to request id: its HTTP status and body, or SD_RA_NO_ANSWER when nothing came back. */
VISIBLE JNIEXPORT void JNICALL NATIVE(raReply)(JNIEnv *env, jclass cls, jint id, jint status, jbyteArray body)
{
    jsize n = body ? (*env)->GetArrayLength(env, body) : 0;
    char *b = NULL;
    (void)cls;
    if (n > 0) {
        if (!(b = (char *)malloc((size_t)n + 1))) {   /* no room for it: as if nothing came, so it's asked again */
            sd_ra_reply((unsigned)id, SD_RA_NO_ANSWER, NULL, 0);
            return;
        }
        (*env)->GetByteArrayRegion(env, body, 0, n, (jbyte *)b);
        b[n] = '\0';
    }
    sd_ra_reply((unsigned)id, status, b, b ? (size_t)n : 0);
    free(b);
}

/* The next event's line (ra.h sd_ra_take_event) in UTF-8, or null when none waits. */
VISIBLE JNIEXPORT jbyteArray JNICALL NATIVE(raPoll)(JNIEnv *env, jclass cls)
{
    char *e = sd_ra_take_event();
    (void)cls;
    return e ? to_java_and_free(env, e, 0) : NULL;
}

/* "user\x1ftoken\x1fsoftcore points", empty when no one's logged in. */
VISIBLE JNIEXPORT jbyteArray JNICALL NATIVE(raUser)(JNIEnv *env, jclass cls)
{
    (void)cls;
    return to_java_and_free(env, sd_ra_user_text(), 1);
}

/* "game id\x1ftitle\x1funlocked\x1ftotal\x1fhash", empty with no set. */
VISIBLE JNIEXPORT jbyteArray JNICALL NATIVE(raGame)(JNIEnv *env, jclass cls)
{
    (void)cls;
    return to_java_and_free(env, sd_ra_game_text(), 0);
}

/* The ACHIEVEMENTS page's list (ra.h sd_ra_list_text), empty with no set. */
VISIBLE JNIEXPORT jbyteArray JNICALL NATIVE(raList)(JNIEnv *env, jclass cls)
{
    size_t n = 0;
    char *s = sd_ra_list_text(&n);
    jbyteArray a = to_java(env, s ? s : "", s ? n : 0);
    (void)cls;
    free(s);
    return a;
}

VISIBLE JNIEXPORT jstring JNICALL NATIVE(raUserAgent)(JNIEnv *env, jclass cls)
{
    char ua[64];
    (void)cls;
    sd_ra_user_agent_clause(ua, sizeof ua);
    return (*env)->NewStringUTF(env, ua);
}
