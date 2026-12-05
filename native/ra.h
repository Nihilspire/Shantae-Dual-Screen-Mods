/* Shantae Dual: RetroAchievements, softcore only (ra.c), from 0.61 (the user: "Read the playbook and add softcore RA
 * support"; Dual Playbook 13). rajni.c gives it to Java (Native.ra*); tests/cheevos runs it on the PC against mock
 * servers. Secret of Mana Dual 0.34's ra.h for the Game Boy Color, with Portrait of Ruin Dual 0.31's state files. */
#ifndef SD_RA_H
#define SD_RA_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Our own events, past rc_client's (RC_CLIENT_EVENT_*, 1-19). */
#define SD_RA_EV_LOGIN 100   /* id: 0 or rc_client's error; title: the user's name or the error */
#define SD_RA_EV_LOAD  101   /* id: 0 or the error; points: game id; title: the game or the error;
                                description: "unlocked/total"; badge: the game's icon name */

typedef struct {
    unsigned id;
    const char *url;          /* valid until sd_ra_reply(id, ...) */
    const char *post;         /* NULL for a GET */
    const char *content_type; /* NULL: application/x-www-form-urlencoded */
} sd_ra_request_t;

int sd_ra_init(void);                       /* the client, softcore. 1 = ready */
void sd_ra_set_host(const char *host);      /* NULL or "": RetroAchievements.org (the tests' mock only) */
void sd_ra_login(const char *user, const char *secret, int is_token);
void sd_ra_logout(void);
void sd_ra_load_game(const char *rom_path); /* hashes the ROM (rcheevos' own GBC hash: the file's MD5), then its set */
void sd_ra_unload_game(void);
void sd_ra_live(int live);                  /* 1: a game is loaded (gb_load); 0 before gb_unload */
void sd_ra_reset(void);                     /* the game reset, or a new game without a state: counts start again */
void sd_ra_idle(void);                      /* while paused: pings and retries */

/* Once after every gb_run() of the app's frame loop (gbjni.c runFrame), on the emulation thread: fast-forward frames
 * too; none while paused. */
void sd_ra_frame(void);

/* Progress beside a save state, "<state>.ra" (.tmp, then renamed). saved: after the state's file is written (none
 * kept when no set is loaded and nothing waits: an old file goes). loaded: after a state loads (no file: every count
 * starts again). Before the set has come, a loaded state's bytes wait and go in when it loads. */
void sd_ra_state_saved(const char *state_path);
void sd_ra_state_loaded(const char *state_path);

/* The network: the host takes each request, does it, and answers it. */
int sd_ra_next_request(sd_ra_request_t *out, int wait_ms);   /* 1 = a request in out */
void sd_ra_reply(unsigned id, int http_status, const char *body, size_t len);
int sd_ra_pending(void);                    /* requests not yet answered */

/* Events for the host's messages: "type\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fframe\x1fbadge". 0 = none
 * waiting. badge: the achievement's badge name on RA; for the set's load the game's icon name; for a bonus set
 * complete that set's icon name; else "". RA's own "Warning: Unknown Emulator" entry gives no event. */
int sd_ra_poll_event(char *out, size_t size);

size_t sd_ra_user(char *out, size_t size);   /* "user\x1ftoken\x1fsoftcore score" or "" */
size_t sd_ra_game(char *out, size_t size);   /* "game id\x1ftitle\x1funlocked\x1ftotal\x1fhash" or "" */
/* The ACHIEVEMENTS page: the set's whole list, grouped as rc_client groups it for a player (active challenges,
 * recently unlocked, almost there, not yet sent, locked, unsupported, unlocked). malloc'd, the caller frees; NULL when
 * no set is loaded. Records split by \x1e, fields by \x1f (control characters in RA's text become spaces):
 *   the set:  "title\x1funlocked\x1ftotal\x1fpoints unlocked\x1fpoints in all\x1funsupported\x1ficon"
 *   then one per achievement, in the list's order:
 *             "bucket\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fprogress\x1fpercent\x1funlock time\x1ftype\x1frarity\x1fbadge"
 *   bucket: RC_CLIENT_ACHIEVEMENT_BUCKET_*; progress: "12/600" for a counted one, else ""; percent: 0-100;
 *   unlock time: Unix seconds, 0 = locked; type: RC_CLIENT_ACHIEVEMENT_TYPE_* (1 missable, 2 progression, 3 win);
 *   rarity: the share of RA's players who have it (softcore), 0 if the server didn't say; icon, badge: the picture
 *   names on RA. RA's warning entry is left out of the list and every count (sd_ra_game's and the load event's too). */
char *sd_ra_list(size_t *len);
size_t sd_ra_user_agent_clause(char *out, size_t size);   /* "rcheevos/12.3" */
void sd_ra_frame_clock(int on);             /* tests: rc_client's clock counts frames (60 a second) */

#ifdef __cplusplus
}
#endif
#endif
