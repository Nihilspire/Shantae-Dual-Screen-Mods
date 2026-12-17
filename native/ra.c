/* Shantae Dual: RetroAchievements, softcore only: ra.h's native side. New code for 0.63 (the user: "Rewrite glue"),
 * written from rcheevos' own API (native/rcheevos/include/rc_client.h, MIT) and this app's needs; ra.h says why.
 *
 * - rcheevos' rc_client does the real work: the login, the set, each achievement's logic, the unlocks and every
 *   request to RetroAchievements.org. It runs softcore only: hardcore, encore, unofficial and spectator are off (the
 *   app has save states, fast forward, warps and options that change the game; RA's server takes a client it doesn't
 *   know as softcore anyway).
 * - sd.lock is held round every rc_client call, whichever thread makes it: the emulation thread's frames, the network
 *   thread's answers, the UI's logins and loads. rc_client's callbacks into this file therefore run under it too.
 * - Nothing here calls Java. Requests wait in a list until the host takes one, sends it and answers it; events wait
 *   as lines of text until the host takes them. Both lists have their own lock, q.lock, taken after sd.lock or
 *   alone, never the other way round.
 * - Memory is RA's Game Boy Color map as RetroArch's gambatte core lays it out (its libretro.cpp memory descriptors),
 *   since RA's sets are made and checked there: fixed banks, not the ones the CPU has paged in.
 *     $0000-$7FFF  the ROM file's banks 0 and 1          $C000-$CFFF  WRAM bank 0
 *     $8000-$9FFF  VRAM bank 0                           $D000-$DFFF  WRAM bank 1, whatever SVBK pages in
 *     $A000-$BFFF  the battery RAM (8 KB on this cart)   $E000-$FDFF  the echo of $C000-$DDFF
 *     $FE00-$FE9F  OAM; $FF00-$FFFF I/O, HRAM, IE        0x10000-0x15FFF  WRAM banks 2-7 (the objects are in bank 3,
 *                  as the core keeps them                                 at 0x11000; tests/cheevos/ramap.c)
 *   $FEA0-$FEFF and 0x16000 on (more battery RAM banks: this cartridge has one) have nothing behind them, as in
 *   RetroArch, so an achievement reading there is unsupported.
 * - The memory is read only inside sd_ra_frame, after each whole frame on the emulation thread. rc_client also checks
 *   every address a set uses as the set loads, which happens on the network thread and maybe before any frame: there
 *   every address the map has reads as 0, since "nothing there" would turn those achievements off for the session.
 * - RA's server adds an entry of its own to the set of a client it doesn't know, "Warning: Unknown Emulator" (0
 *   points, RAWeb's Achievement::CLIENT_WARNING_ID), which unlocks itself a few seconds in. It isn't one of the
 *   game's, so it stays out of the list, the counts and the events; rc_client still keeps it and sends its unlock.
 */
#include <errno.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "rc_client.h"
#include "rc_consoles.h"
#include "rc_hash.h"

#include "gbcore.h"
#include "ra.h"

#ifdef ANDROID
#include <android/log.h>
#define SAY(...) __android_log_print(ANDROID_LOG_INFO, "ShantaeDualRA", __VA_ARGS__)
#else
#define SAY(...) (fprintf(stderr, "ra: " __VA_ARGS__), fputc('\n', stderr))
#endif

#define EVENTS_MAX 64            /* events waiting for the host; past that the oldest goes */
#define WARNING_ID 101000001u    /* RAWeb's Achievement::CLIENT_WARNING_ID: see above */
#define PROGRESS_MAX (8L << 20)  /* a ".ra" file bigger than this isn't progress */

/* Everything rc_client's side needs, under sd.lock. */
static struct {
    pthread_mutex_t lock;
    rc_client_t *client;
    int live;                    /* a game is loaded in the core (gbjni.c) */
    int in_frame;                /* inside sd_ra_frame: the core's memory holds a whole frame */
    size_t sram_size;            /* the cartridge's battery RAM, as the core last said */
    unsigned long frames;        /* frames rc_client has been given */
    char hash[33];               /* the ROM's, for a load's error event */
    uint8_t *waiting;            /* a state's progress that loaded before its set (sd_ra_state_loaded) */
    size_t waiting_size;
} sd = { .lock = PTHREAD_MUTEX_INITIALIZER, .sram_size = 0x2000 };

/* A request rc_client made, until the host answers it. */
typedef struct call {
    struct call *next;
    unsigned id;
    int taken;                   /* the host has it */
    char *url, *post, *type;
    rc_client_server_callback_t done;
    void *done_data;
} call_t;

/* An event for the host, as ra.h's line of text. */
typedef struct line {
    struct line *next;
    int type;
    unsigned id;
    char *text;
} line_t;

/* The two lists, under q.lock. */
static struct {
    pthread_mutex_t lock;
    pthread_cond_t added;        /* a request was added */
    call_t *calls;               /* in the order made */
    unsigned last_id;
    line_t *first, *last;
    unsigned lines;
} q = { .lock = PTHREAD_MUTEX_INITIALIZER, .added = PTHREAD_COND_INITIALIZER };

/* ---- text ---- */

typedef struct {
    char *s;
    size_t len, cap;
    int failed;                  /* memory ran out: the text is lost */
} text_t;

static void text_add(text_t *t, const char *s, size_t n)
{
    if (t->failed) return;
    if (t->len + n + 1 > t->cap) {
        size_t cap = t->cap ? t->cap : 256;
        char *p;
        while (cap < t->len + n + 1) cap *= 2;
        if (!(p = (char *)realloc(t->s, cap))) { t->failed = 1; return; }
        t->s = p;
        t->cap = cap;
    }
    memcpy(t->s + t->len, s, n);
    t->len += n;
    t->s[t->len] = '\0';
}

/* RA's text, its control characters (the separators too) as spaces */
static void text_ra(text_t *t, const char *s)
{
    if (!s) return;
    while (*s) {
        size_t n = 0;
        while (s[n] && (unsigned char)s[n] >= 0x20) n++;
        text_add(t, s, n);
        s += n;
        if (*s) { text_add(t, " ", 1); s++; }
    }
}

static void text_fmt(text_t *t, const char *fmt, ...) __attribute__((format(printf, 2, 3)));

static void text_fmt(text_t *t, const char *fmt, ...)
{
    char part[160];
    va_list ap;
    int n;
    va_start(ap, fmt);
    n = vsnprintf(part, sizeof part, fmt, ap);
    va_end(ap);
    if (n > 0) text_add(t, part, (size_t)n < sizeof part ? (size_t)n : sizeof part - 1);
}

static void text_sep(text_t *t) { text_add(t, "\x1f", 1); }

/* the finished text, malloc'd ("" for none), or NULL when memory ran out */
static char *text_done(text_t *t)
{
    if (t->failed) { free(t->s); return NULL; }
    if (!t->s) return strdup("");
    return t->s;
}

/* ---- RA's warning entry, and the counts without it ---- */

static int is_server_warning(const rc_client_achievement_t *a)
{
    if (!a) return 0;
    if (a->id == WARNING_ID) return 1;
    return a->points == 0 && a->title && strncmp(a->title, "Warning: ", 9) == 0;
}

typedef struct { unsigned unlocked, total, points, points_total, unsupported; } tally_t;

static unsigned minus(unsigned v, unsigned by) { return v > by ? v - by : 0; }

/* rc_client's summary of the loaded set, with RA's warning entry taken back out. Under sd.lock. */
static tally_t set_tally(rc_client_t *c)
{
    rc_client_user_game_summary_t s;
    rc_client_achievement_list_t *l;
    tally_t t;
    memset(&s, 0, sizeof s);
    rc_client_get_user_game_summary(c, &s);
    t.unlocked = s.num_unlocked_achievements;   /* softcore unlocks: hardcore is never on */
    t.total = s.num_core_achievements;
    t.points = s.points_unlocked;
    t.points_total = s.points_core;
    t.unsupported = s.num_unsupported_achievements;
    l = rc_client_create_achievement_list(c, RC_CLIENT_ACHIEVEMENT_CATEGORY_CORE,
                                          RC_CLIENT_ACHIEVEMENT_LIST_GROUPING_LOCK_STATE);
    if (!l) return t;
    for (uint32_t b = 0; b < l->num_buckets; b++) {
        for (uint32_t i = 0; i < l->buckets[b].num_achievements; i++) {
            const rc_client_achievement_t *a = l->buckets[b].achievements[i];
            if (!is_server_warning(a)) continue;
            t.total = minus(t.total, 1);
            t.points_total = minus(t.points_total, a->points);
            if (a->unlocked & RC_CLIENT_ACHIEVEMENT_UNLOCKED_SOFTCORE) {
                t.unlocked = minus(t.unlocked, 1);
                t.points = minus(t.points, a->points);
            }
            if (a->bucket == RC_CLIENT_ACHIEVEMENT_BUCKET_UNSUPPORTED) t.unsupported = minus(t.unsupported, 1);
        }
    }
    rc_client_destroy_achievement_list(l);
    return t;
}

/* ---- events ---- */

/* Queues an event's line (ra.h) for the host. Under sd.lock (for sd.frames). */
static void note(int type, unsigned id, unsigned points, const char *title, const char *desc, const char *badge)
{
    text_t t = { 0 };
    line_t *l;
    char *text;
    text_fmt(&t, "%d\x1f%u\x1f%u\x1f", type, id, points);
    text_ra(&t, title);
    text_sep(&t);
    text_ra(&t, desc);
    text_fmt(&t, "\x1f%lu\x1f", sd.frames);
    text_ra(&t, badge);
    if (!(text = text_done(&t))) return;
    if (type != RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_UPDATE)
        SAY("event %d: id %u, %u points, \"%s\" \"%s\"", type, id, points, title ? title : "", desc ? desc : "");
    pthread_mutex_lock(&q.lock);
    if (type == RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_UPDATE && q.last && q.last->type == type &&
        q.last->id == id) {
        /* a count moves every frame it changes: the newer update replaces the one still waiting, so a run of them
         * can't push an unlock out of the queue */
        free(q.last->text);
        q.last->text = text;
        text = NULL;
    } else if ((l = (line_t *)malloc(sizeof *l)) != NULL) {
        l->next = NULL;
        l->type = type;
        l->id = id;
        l->text = text;
        text = NULL;
        if (q.lines == EVENTS_MAX) {   /* full: the oldest goes */
            line_t *old = q.first;
            q.first = old->next;
            if (!q.first) q.last = NULL;
            q.lines--;
            free(old->text);
            free(old);
        }
        if (q.last) q.last->next = l;
        else q.first = l;
        q.last = l;
        q.lines++;
    }
    pthread_mutex_unlock(&q.lock);
    free(text);   /* only when no room could be made for it */
}

char *sd_ra_take_event(void)
{
    char *text = NULL;
    pthread_mutex_lock(&q.lock);
    if (q.first) {
        line_t *l = q.first;
        q.first = l->next;
        if (!q.first) q.last = NULL;
        q.lines--;
        text = l->text;
        free(l);
    }
    pthread_mutex_unlock(&q.lock);
    return text;
}

static void RC_CCONV on_event(const rc_client_event_t *e, rc_client_t *c)
{
    const rc_client_achievement_t *a = e->achievement;
    (void)c;
    if (is_server_warning(a)) {
        SAY("event %u for RA's warning entry %u: not shown", (unsigned)e->type, a->id);
        return;
    }
    switch (e->type) {
    case RC_CLIENT_EVENT_ACHIEVEMENT_TRIGGERED:
    case RC_CLIENT_EVENT_ACHIEVEMENT_CHALLENGE_INDICATOR_SHOW:
    case RC_CLIENT_EVENT_ACHIEVEMENT_CHALLENGE_INDICATOR_HIDE:
        if (a) note((int)e->type, a->id, a->points, a->title, a->description, a->badge_name);
        break;
    case RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_SHOW:
    case RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_UPDATE:
        if (a) note((int)e->type, a->id, a->points, a->title, a->measured_progress, a->badge_name);
        break;
    case RC_CLIENT_EVENT_SUBSET_COMPLETED:
        if (e->subset) note((int)e->type, e->subset->id, 0, e->subset->title, "", e->subset->badge_name);
        else note((int)e->type, 0, 0, "", "", "");
        break;
    case RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_HIDE:
    case RC_CLIENT_EVENT_GAME_COMPLETED:
    case RC_CLIENT_EVENT_DISCONNECTED:
    case RC_CLIENT_EVENT_RECONNECTED:
        note((int)e->type, 0, 0, "", "", "");
        break;
    case RC_CLIENT_EVENT_SERVER_ERROR:
        if (e->server_error) note((int)e->type, 0, 0, e->server_error->api, e->server_error->error_message, "");
        else note((int)e->type, 0, 0, "", "", "");
        break;
    default:   /* leaderboards count for nothing in softcore, and RESET only follows turning hardcore on */
        break;
    }
}

static void RC_CCONV on_log(const char *message, const rc_client_t *c)
{
    (void)c;
    SAY("rc %s", message);
}

/* ---- memory ---- */

/* One byte of RA's map at address a (the table above), or -1 where the map has nothing. Under sd.lock. */
static int map_byte(uint32_t a)
{
    if (a >= 0x16000u || (a >= 0xFEA0u && a < 0xFF00u)) return -1;
    if (a >= 0xA000u && a < 0xC000u && a - 0xA000u >= sd.sram_size) return -1;
    if (!sd.in_frame) return 0;   /* outside a frame: see above */
    if (a >= 0x10000u) return gb_wram(2u + ((a - 0x10000u) >> 12), a);   /* gb_wram and gb_vram take the offset's low bits */
    switch (a >> 12) {
    case 0x8: case 0x9:
        return gb_vram(0, a - 0x8000u);                    /* bank 0, whichever VBK has paged in */
    case 0xA: case 0xB: {
        size_t n = 0;
        const uint8_t *s = gb_sram(&n);
        return s && a - 0xA000u < n ? s[a - 0xA000u] : 0;
    }
    case 0xC: case 0xE:
        return gb_wram(0, a);                              /* bank 0, and its echo */
    case 0xD:
        return gb_wram(1, a);                              /* bank 1, whichever SVBK has paged in */
    case 0xF:
        return a < 0xFE00u ? gb_wram(1, a) : gb_peek(a);   /* bank 1's echo; then the core's own bytes, read with no side
                                                              effects */
    default: {                                             /* the ROM's bank 1 at $4000, not the paged one */
        size_t n = 0;
        const uint8_t *r = gb_rom(&n);
        return r && a < n ? r[a] : 0;
    }
    }
}

static uint32_t RC_CCONV read_bytes(uint32_t address, uint8_t *buffer, uint32_t num_bytes, rc_client_t *c)
{
    uint32_t n = 0;
    (void)c;
    while (n < num_bytes) {
        int v = map_byte(address + n);
        if (v < 0) break;
        buffer[n++] = (uint8_t)v;
    }
    return n;
}

/* ---- the network ---- */

static void call_free(call_t *k)
{
    if (!k) return;
    free(k->url);
    free(k->post);
    free(k->type);
    free(k);
}

static char *copy_or_null(const char *s) { return s ? strdup(s) : NULL; }

/* rc_client's server call (under sd.lock): the request waits in q.calls for the host */
static void RC_CCONV send_request(const rc_api_request_t *r, rc_client_server_callback_t done, void *done_data,
                                  rc_client_t *c)
{
    call_t *k = (call_t *)calloc(1, sizeof *k);
    (void)c;
    if (k) {
        k->url = strdup(r->url ? r->url : "");
        k->post = copy_or_null(r->post_data);
        k->type = copy_or_null(r->content_type);
        k->done = done;
        k->done_data = done_data;
    }
    if (!k || !k->url || (r->post_data && !k->post) || (r->content_type && !k->type)) {
        rc_api_server_response_t none;
        call_free(k);
        memset(&none, 0, sizeof none);
        none.http_status_code = RC_API_SERVER_RESPONSE_RETRYABLE_CLIENT_ERROR;   /* no memory: rc_client tries later */
        done(&none, done_data);
        return;
    }
    pthread_mutex_lock(&q.lock);
    k->id = ++q.last_id;
    if (!q.calls) {
        q.calls = k;
    } else {
        call_t *end = q.calls;
        while (end->next) end = end->next;
        end->next = k;
    }
    pthread_cond_broadcast(&q.added);
    pthread_mutex_unlock(&q.lock);
}

int sd_ra_next_request(sd_ra_request_t *out, int wait_ms)
{
    struct timespec until;
    int got = 0, timed_out = 0;
    if (wait_ms > 0) {
        clock_gettime(CLOCK_REALTIME, &until);
        until.tv_sec += wait_ms / 1000;
        until.tv_nsec += (long)(wait_ms % 1000) * 1000000L;
        if (until.tv_nsec >= 1000000000L) {
            until.tv_sec++;
            until.tv_nsec -= 1000000000L;
        }
    }
    pthread_mutex_lock(&q.lock);
    for (;;) {
        call_t *k = q.calls;
        while (k && k->taken) k = k->next;
        if (k) {
            k->taken = 1;
            out->id = k->id;
            out->url = k->url;
            out->post = k->post;
            out->content_type = k->type;
            got = 1;
            break;
        }
        if (wait_ms <= 0 || timed_out) break;
        if (pthread_cond_timedwait(&q.added, &q.lock, &until) == ETIMEDOUT) timed_out = 1;   /* then one last look */
    }
    pthread_mutex_unlock(&q.lock);
    return got;
}

void sd_ra_reply(unsigned id, int http_status, const char *body, size_t len)
{
    call_t *k = NULL;
    rc_api_server_response_t r;
    pthread_mutex_lock(&q.lock);
    for (call_t **p = &q.calls; *p; p = &(*p)->next) {
        if ((*p)->id == id) {
            k = *p;
            *p = k->next;
            break;
        }
    }
    pthread_mutex_unlock(&q.lock);
    if (!k) return;
    memset(&r, 0, sizeof r);
    r.body = body;
    r.body_length = body ? len : 0;
    r.http_status_code = http_status;
    pthread_mutex_lock(&sd.lock);
    k->done(&r, k->done_data);
    pthread_mutex_unlock(&sd.lock);
    call_free(k);
}

int sd_ra_pending(void)
{
    int n = 0;
    pthread_mutex_lock(&q.lock);
    for (const call_t *k = q.calls; k; k = k->next) n++;
    pthread_mutex_unlock(&q.lock);
    return n;
}

/* ---- the player and the set ---- */

static void drop_waiting(void)
{
    free(sd.waiting);
    sd.waiting = NULL;
    sd.waiting_size = 0;
}

static void RC_CCONV login_done(int result, const char *error, rc_client_t *c, void *userdata)
{
    const rc_client_user_t *u = result == RC_OK ? rc_client_get_user_info(c) : NULL;
    (void)userdata;
    if (u) note(SD_RA_EV_LOGIN, 0, u->score_softcore, u->display_name, "", "");
    else note(SD_RA_EV_LOGIN, (unsigned)-result, 0, error ? error : "login failed", "", "");
}

static void RC_CCONV load_done(int result, const char *error, rc_client_t *c, void *userdata)
{
    const rc_client_game_t *g;
    tally_t t;
    char counts[32];
    (void)userdata;
    if (result != RC_OK) {   /* a state's progress waiting for this set stays for the next try */
        note(SD_RA_EV_LOAD, (unsigned)-result, 0, error ? error : "no achievements for this game", sd.hash, "");
        return;
    }
    if (sd.waiting) {
        int r = rc_client_deserialize_progress_sized(c, sd.waiting, sd.waiting_size);
        SAY("a state's progress from before the set: %zu bytes, %s (%d)", sd.waiting_size,
            r == RC_OK ? "put in" : "refused", r);
        drop_waiting();
    }
    g = rc_client_get_game_info(c);
    t = set_tally(c);
    snprintf(counts, sizeof counts, "%u/%u", t.unlocked, t.total);
    note(SD_RA_EV_LOAD, 0, g ? g->id : 0, g ? g->title : "", counts, g ? g->badge_name : "");
}

int sd_ra_init(void)
{
    int ok;
    pthread_mutex_lock(&sd.lock);
    if (!sd.client && (sd.client = rc_client_create(read_bytes, send_request)) != NULL) {
        const char *verbose = getenv("SD_RA_VERBOSE");
        rc_client_set_hardcore_enabled(sd.client, 0);
        rc_client_set_encore_mode_enabled(sd.client, 0);
        rc_client_set_unofficial_enabled(sd.client, 0);
        rc_client_set_spectator_mode_enabled(sd.client, 0);
        rc_client_set_event_handler(sd.client, on_event);
        rc_client_enable_logging(sd.client, verbose && *verbose ? RC_CLIENT_LOG_LEVEL_VERBOSE : RC_CLIENT_LOG_LEVEL_WARN,
                                 on_log);
    }
    ok = sd.client != NULL;
    pthread_mutex_unlock(&sd.lock);
    return ok;
}

void sd_ra_set_host(const char *host)
{
    pthread_mutex_lock(&sd.lock);
    /* "" is rc_client's word for RetroAchievements.org (NULL would crash it). The image host is left alone: set on
     * its own in rcheevos 12.3 it makes the badge URLs from an unset web host as a set loads. Ra.java makes the
     * pictures' URLs itself from the badge names. */
    if (sd.client) rc_client_set_host(sd.client, host ? host : "");
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_login(const char *user, const char *secret, int is_token)
{
    pthread_mutex_lock(&sd.lock);
    if (sd.client) {
        if (is_token) rc_client_begin_login_with_token(sd.client, user, secret, login_done, NULL);
        else rc_client_begin_login_with_password(sd.client, user, secret, login_done, NULL);
    }
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_logout(void)
{
    pthread_mutex_lock(&sd.lock);
    if (sd.client) rc_client_logout(sd.client);
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_load_game(const char *rom_path)
{
    char h[33] = { 0 };
    rc_hash_iterator_t it;
    int hashed;
    /* RA identifies a Game Boy Color game by the MD5 of the whole file; rcheevos' own hasher, outside the lock (it
     * reads the file) */
    memset(&it, 0, sizeof it);
    rc_hash_initialize_iterator(&it, rom_path, NULL, 0);
    hashed = rc_hash_generate(h, RC_CONSOLE_GAMEBOY_COLOR, &it);
    rc_hash_destroy_iterator(&it);
    pthread_mutex_lock(&sd.lock);
    if (!hashed) {
        note(SD_RA_EV_LOAD, 1, 0, "could not read the ROM", "", "");
    } else {
        memcpy(sd.hash, h, sizeof sd.hash);
        SAY("the ROM's hash: %s", sd.hash);
        if (sd.client) rc_client_begin_load_game(sd.client, sd.hash, load_done, NULL);
    }
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_unload_game(void)
{
    /* a state's progress waiting for the set stays: the app unloads to ask again for a set that failed, for the same
     * game (Ra.resumed) */
    pthread_mutex_lock(&sd.lock);
    if (sd.client) rc_client_unload_game(sd.client);
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_idle(void)
{
    pthread_mutex_lock(&sd.lock);
    if (sd.client) rc_client_idle(sd.client);
    pthread_mutex_unlock(&sd.lock);
}

/* ---- gbjni.c's hooks ---- */

void sd_ra_live(int on)
{
    pthread_mutex_lock(&sd.lock);
    sd.live = on;
    if (!on) drop_waiting();   /* the game is over: what waited was its */
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_reset(void)
{
    pthread_mutex_lock(&sd.lock);
    if (sd.client) rc_client_reset(sd.client);
    drop_waiting();
    pthread_mutex_unlock(&sd.lock);
}

void sd_ra_frame(void)
{
    pthread_mutex_lock(&sd.lock);
    if (sd.live && sd.client) {
        size_t n = 0;
        if (gb_sram(&n) && n) sd.sram_size = n;
        sd.in_frame = 1;
        sd.frames++;
        rc_client_do_frame(sd.client);
        sd.in_frame = 0;
    }
    pthread_mutex_unlock(&sd.lock);
}

/* path + suffix, malloc'd */
static char *path_with(const char *path, const char *suffix)
{
    size_t a = strlen(path), b = strlen(suffix);
    char *s = (char *)malloc(a + b + 1);
    if (s) {
        memcpy(s, path, a);
        memcpy(s + a, suffix, b + 1);
    }
    return s;
}

/* Writes the n bytes to f by way of "f.tmp" and a rename, so a write cut short never leaves half a file. 1: done. */
static int file_put(const char *f, const uint8_t *data, size_t n)
{
    char *tmp = path_with(f, ".tmp");
    FILE *o;
    int ok = 0;
    if (!tmp) return 0;
    if ((o = fopen(tmp, "wb")) != NULL) {
        ok = fwrite(data, 1, n, o) == n;
        if (fclose(o) != 0) ok = 0;
        if (ok && rename(tmp, f) != 0) ok = 0;
        if (!ok) remove(tmp);
    }
    free(tmp);
    return ok;
}

/* The whole of f, malloc'd; NULL when there's no such file, or it's empty, unreadable or too big to be progress. */
static uint8_t *file_get(const char *f, size_t *n)
{
    FILE *i = fopen(f, "rb");
    uint8_t *data = NULL;
    long size = 0;
    *n = 0;
    if (!i) return NULL;
    if (fseek(i, 0, SEEK_END) == 0) size = ftell(i);
    if (size > 0 && size < PROGRESS_MAX && fseek(i, 0, SEEK_SET) == 0 && (data = (uint8_t *)malloc((size_t)size))) {
        if (fread(data, 1, (size_t)size, i) == (size_t)size) {
            *n = (size_t)size;
        } else {
            free(data);
            data = NULL;
        }
    }
    fclose(i);
    return data;
}

void sd_ra_state_saved(const char *state_path)
{
    char *f = path_with(state_path, ".ra");
    if (!f) return;
    pthread_mutex_lock(&sd.lock);
    if (sd.client && rc_client_is_game_loaded(sd.client)) {
        size_t n = rc_client_progress_size(sd.client);
        uint8_t *data = n ? (uint8_t *)malloc(n) : NULL;
        int ok = data && rc_client_serialize_progress_sized(sd.client, data, n) == RC_OK && file_put(f, data, n);
        if (!ok) remove(f);
        SAY("%s: %zu bytes of progress, %s", f, n, ok ? "written" : "NOT written");
        free(data);
    } else if (sd.waiting) {
        /* No set yet, but a loaded state's progress waits for it. Nothing can have been counted without a set, so
         * that is this state's progress too. */
        int ok = file_put(f, sd.waiting, sd.waiting_size);
        if (!ok) remove(f);
        SAY("%s: %zu bytes of progress from before the set, %s", f, sd.waiting_size, ok ? "written" : "NOT written");
    } else {
        remove(f);   /* no set (RetroAchievements off, or the set not come yet) and nothing waiting: an old file goes */
    }
    pthread_mutex_unlock(&sd.lock);
    free(f);
}

void sd_ra_state_loaded(const char *state_path)
{
    char *f = path_with(state_path, ".ra");
    size_t n = 0;
    uint8_t *data = f ? file_get(f, &n) : NULL;
    pthread_mutex_lock(&sd.lock);
    drop_waiting();   /* this state's progress, or its having none, wins over anything still waiting */
    if (sd.client && rc_client_is_game_loaded(sd.client)) {
        int r = rc_client_deserialize_progress_sized(sd.client, data, n);   /* none: every count starts over */
        SAY("%s: %s (%d)", f ? f : state_path, data ? "progress put back" : "no progress, counts start over", r);
        free(data);
    } else if (data) {
        /* CONTINUE loads its state at once, and the set comes over the network after it (or later still, if that
         * fetch fails): the progress waits and goes in as the set loads (load_done) */
        sd.waiting = data;
        sd.waiting_size = n;
        SAY("%s: %zu bytes of progress, kept until the set loads", f, n);
    }
    pthread_mutex_unlock(&sd.lock);
    free(f);
}

/* ---- what the host shows ---- */

char *sd_ra_user_text(void)
{
    text_t t = { 0 };
    const rc_client_user_t *u;
    pthread_mutex_lock(&sd.lock);
    u = sd.client ? rc_client_get_user_info(sd.client) : NULL;
    if (u) {
        text_ra(&t, u->username);
        text_sep(&t);
        text_ra(&t, u->token);
        text_fmt(&t, "\x1f%u", u->score_softcore);
    }
    pthread_mutex_unlock(&sd.lock);
    return text_done(&t);
}

char *sd_ra_game_text(void)
{
    text_t t = { 0 };
    pthread_mutex_lock(&sd.lock);
    if (sd.client && rc_client_is_game_loaded(sd.client)) {
        const rc_client_game_t *g = rc_client_get_game_info(sd.client);
        if (g) {
            tally_t n = set_tally(sd.client);
            text_fmt(&t, "%u\x1f", g->id);
            text_ra(&t, g->title);
            text_fmt(&t, "\x1f%u\x1f%u\x1f", n.unlocked, n.total);
            text_ra(&t, g->hash);
        }
    }
    pthread_mutex_unlock(&sd.lock);
    return text_done(&t);
}

char *sd_ra_list_text(size_t *len)
{
    text_t t = { 0 };
    char *s = NULL;
    *len = 0;
    pthread_mutex_lock(&sd.lock);
    if (sd.client && rc_client_is_game_loaded(sd.client)) {
        const rc_client_game_t *g = rc_client_get_game_info(sd.client);
        rc_client_achievement_list_t *l;
        if (g) {
            tally_t n = set_tally(sd.client);
            text_ra(&t, g->title);
            text_fmt(&t, "\x1f%u\x1f%u\x1f%u\x1f%u\x1f%u\x1f", n.unlocked, n.total, n.points, n.points_total,
                     n.unsupported);
            text_ra(&t, g->badge_name);
            l = rc_client_create_achievement_list(sd.client, RC_CLIENT_ACHIEVEMENT_CATEGORY_CORE,
                                                  RC_CLIENT_ACHIEVEMENT_LIST_GROUPING_PROGRESS);
            if (l) {
                for (uint32_t b = 0; b < l->num_buckets; b++) {
                    const rc_client_achievement_bucket_t *k = &l->buckets[b];
                    for (uint32_t i = 0; i < k->num_achievements; i++) {
                        const rc_client_achievement_t *a = k->achievements[i];
                        if (is_server_warning(a)) continue;
                        text_fmt(&t, "\x1e%u\x1f%u\x1f%u\x1f", (unsigned)k->bucket_type, a->id, a->points);
                        text_ra(&t, a->title);
                        text_sep(&t);
                        text_ra(&t, a->description);
                        text_sep(&t);
                        text_ra(&t, a->measured_progress);
                        text_fmt(&t, "\x1f%.1f\x1f%llu\x1f%u\x1f%.2f\x1f", (double)a->measured_percent,
                                 a->unlock_time > 0 ? (unsigned long long)a->unlock_time : 0ULL, (unsigned)a->type,
                                 (double)a->rarity);
                        text_ra(&t, a->badge_name);
                    }
                }
                rc_client_destroy_achievement_list(l);
            }
            if ((s = text_done(&t)) != NULL) *len = t.len;
        }
    }
    pthread_mutex_unlock(&sd.lock);
    return s;
}

/* ---- the tests' clock, and the User-Agent ---- */

static rc_clock_t RC_CCONV frame_clock(const rc_client_t *c)
{
    (void)c;
    return (rc_clock_t)(1000000u + sd.frames * 1000u / 60u);   /* retries and pings timed in frames (under sd.lock) */
}

void sd_ra_frame_clock(int on)
{
    pthread_mutex_lock(&sd.lock);
    if (sd.client) rc_client_set_get_time_millisecs_function(sd.client, on ? frame_clock : NULL);
    pthread_mutex_unlock(&sd.lock);
}

size_t sd_ra_user_agent_clause(char *out, size_t size)
{
    if (!size) return 0;
    out[0] = '\0';
    pthread_mutex_lock(&sd.lock);
    if (sd.client) rc_client_get_user_agent_clause(sd.client, out, size);
    pthread_mutex_unlock(&sd.lock);
    return strlen(out);
}
