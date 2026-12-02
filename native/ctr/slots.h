/* slots.h - the save state files of Shantae Dual 3DS (0.26, the Dual Playbook's 12-save-states.md): four slots,
 * shantae.st1-st4, each with its picture and time in shantae.th1-th4, and the hidden quick state shantae.stq that L+X / L+Y
 * use (never a numbered slot). No 3DS code: main.c and the desktop test (linkhost) both use it. */
#pragma once
#include <stdint.h>
#include "linkscr.h"

void slots_init(const char *base);                     /* the path before ".st1", e.g. "sdmc:/3ds/shantae" */
/* the picture the next saves get: the game's last frame as the menu opened, a third the size (3 x 3 pixels averaged), the
   whole frame in its own shape (160 x 144, or WIDE VIEW's). Returns its width (0: none). */
int slots_grab(const uint16_t *pic, int w, int h);
void slots_read(LinkMenu *m);                          /* have, thumb, thumbW, when and place of each slot */
int slots_save(int i, const char *place, int64_t now); /* slot i (0-3) and its picture: 1 when the state was written */
int slots_load(int i);                                 /* 1 when loaded */
int slots_quick_save(void);                            /* 1 when written */
int slots_quick_load(void);                            /* 1 loaded, 0 failed, -1 none saved yet */
/* a file's time in seconds (as time()), for slots saved before 0.26, whose pictures have none (NULL or 0: not known) */
extern int64_t (*slots_mtime)(const char *path);
