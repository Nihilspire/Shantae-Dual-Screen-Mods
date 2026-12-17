/* Shantae Dual: RetroAchievements, softcore only (since 0.61; the user: "Read the playbook and add softcore RA support",
 * Dual Playbook 13). The native side: ra.c runs rcheevos' rc_client, rajni.c hands it to Java (Native.ra*, driven by
 * Ra.java), and tests/cheevos runs both on the PC against a mock server.
 *
 * 0.63 (the user: "Rewrite glue"): ra.h, ra.c and rajni.c are new code, written from rcheevos' own API
 * (native/rcheevos/include/rc_client.h, MIT) and this app's needs. They replace 0.61's glue, which went back through
 * Secret of Mana Dual and Portrait of Ruin Dual to SeedlessDS's ra_client.c (GPL-3.0-or-later): that licence can't
 * share a library with gambatte (GPL-2.0-only). Like the rest of the app's own code they are GPL-2.0-or-later. The
 * calls gbjni.c and the tests make, and the text Ra.java reads, are as before.
 */
#ifndef SD_RA_H
#define SD_RA_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ---- the client ---- */
int sd_ra_init(void);                       /* makes rc_client, softcore; 1 once it's there */
void sd_ra_set_host(const char *host);      /* the tests' mock server; NULL or "": RetroAchievements.org */
void sd_ra_frame_clock(int on);             /* tests: rc_client's clock counts frames, 60 to a second */
size_t sd_ra_user_agent_clause(char *out, size_t size);   /* rcheevos' part of the User-Agent, "rcheevos/12.3" */

/* ---- the player and the set: each answers later with an event ---- */
void sd_ra_login(const char *user, const char *secret, int is_token);   /* a password (sent once) or the kept token */
void sd_ra_logout(void);
void sd_ra_load_game(const char *rom_path); /* RA's GBC hash of the file (its MD5), then the set: off the UI thread */
void sd_ra_unload_game(void);
void sd_ra_idle(void);                      /* while no frames run (paused, menus): rc_client's retries and pings */

/* ---- gbjni.c's hooks, on the emulation thread ---- */
void sd_ra_live(int on);                    /* 1 once a game is loaded in the core, 0 before it's unloaded */
void sd_ra_reset(void);                     /* the game was reset, or a new game began without a state: counts start over */
void sd_ra_frame(void);                     /* after every frame the app runs (fast forward's too); never while paused */
/* Progress beside each save state, in "<state>.ra" (written as ".ra.tmp", then renamed). saved: after the state's own
 * file is written. loaded: after a state loads; with no file every count starts over. A state that loads before its
 * set has come keeps its progress waiting, put in once the set loads (and given to any state saved meanwhile). */
void sd_ra_state_saved(const char *state_path);
void sd_ra_state_loaded(const char *state_path);

/* ---- the network: rc_client's requests wait for the host, which sends each one and hands back the answer ---- */
#define SD_RA_NO_ANSWER (-2)                /* the status for "nothing came back" (rc_client tries again) */
typedef struct {
    unsigned id;
    const char *url;
    const char *post;                       /* NULL: a GET */
    const char *content_type;               /* NULL: form data */
} sd_ra_request_t;                          /* its strings last until the request is answered */
int sd_ra_next_request(sd_ra_request_t *out, int wait_ms);   /* 1: a request in out (waits up to wait_ms for one) */
void sd_ra_reply(unsigned id, int http_status, const char *body, size_t len);
int sd_ra_pending(void);                    /* requests made and not yet answered */

/* ---- what the host shows (each malloc'd: the caller frees it) ---- */
/* Our own event types, after rc_client's RC_CLIENT_EVENT_* (1-19). */
#define SD_RA_EV_LOGIN 100                  /* id: 0, or the error (rc_client's code, made positive); title: the
                                               player's name, or the error's words */
#define SD_RA_EV_LOAD 101                   /* id: 0 or the error, as above (1: the ROM couldn't be read); points: RA's
                                               game id; title: the game, or the error's words; description:
                                               "unlocked/total", or after an error the ROM's hash; badge: the game's
                                               icon */
/* The next event, NULL when none waits: "type\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fframe\x1fbadge", frame being
 * how many frames rc_client had seen. badge: the achievement's badge name on RA; a bonus set's icon for its
 * SUBSET_COMPLETED; else "". A progress indicator's description is its count ("12/600"). RA's own warning entry gives
 * no events. At most 64 wait (then the oldest goes); a count that moves again replaces its last update still waiting.
 * Control characters in RA's text (the separators among them) come out as spaces, here and below. */
char *sd_ra_take_event(void);
char *sd_ra_user_text(void);                /* "user\x1ftoken\x1fsoftcore points", "" when no one's logged in (holds the
                                               token: wipe it before freeing) */
char *sd_ra_game_text(void);                /* "game id\x1ftitle\x1funlocked\x1ftotal\x1fhash", "" with no set */
/* The ACHIEVEMENTS page: the whole set as rc_client groups it for a player (active challenges, recently unlocked,
 * almost there, not yet sent, locked, unsupported, unlocked); NULL with no set. Records split by \x1e, fields by \x1f:
 *   first the set:  "title\x1funlocked\x1ftotal\x1fpoints unlocked\x1fpoints in all\x1funsupported\x1ficon"
 *   then each achievement in the list's order:
 *     "bucket\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fprogress\x1fpercent\x1funlock time\x1ftype\x1frarity\x1fbadge"
 * bucket: RC_CLIENT_ACHIEVEMENT_BUCKET_*; progress: "12/600" for a counted one, else ""; percent: 0-100, one decimal;
 * unlock time: Unix seconds, 0 while locked; type: RC_CLIENT_ACHIEVEMENT_TYPE_* (1 missable, 2 progression, 3 win);
 * rarity: the share of RA's players who have it (softcore), two decimals, 0 when the server didn't say; icon and
 * badge: picture names on RA. RA's warning entry is left out of the list and every count, here and in the events. */
char *sd_ra_list_text(size_t *len);

#ifdef __cplusplus
}
#endif
#endif
