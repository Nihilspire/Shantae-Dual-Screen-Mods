package com.jack.shantaedual;

import java.util.List;

/**
 * Auto dance after the player's own Select (0.54; the 3DS app has done this since 0.14-alpha, native/ctr/linkscr.c).
 * Select in play starts the game's dance beat, and while it runs another Select does nothing. The page's dance (link.js
 * danceFor) starts with a Select of its own and times its inputs from that, so after the player's Select every input
 * missed the beat. A dance can start on any later beat of the player's: first input pressed at frame 20 + 64n after the
 * press (about +-10; SHANTAE-RAM.md "Dance timing"). So while that beat runs, a dance drops its Select and waits for the
 * beat's next start instead. The beat ends when another button goes in or Shantae moves, is moved or changes room.
 * A Select as an animal doesn't start one: it turns her back (cel banks 46 and 77, then her own 45), and a dance joined to it
 * failed where its own Select works. So a dance only joins while she's in her dance pose: cel bank 42 or 43 (node 0 +$2E),
 * which is all the beat shows from the first frames after the press.
 * Plain Java with no Android parts, so tests/dancebeattest.py runs it on a desktop JVM against the driver.
 */
final class DanceBeat {
    static final int SELECT = 1 << 2;
    private boolean on;
    private long at;            // the frame the player's Select went in on
    private long where;         // map, x and y when it did

    boolean on() { return on; }

    /** The player's own Select went in on frame n, in play, with Shantae at where and in cel bank cel: the beat starts, unless she's
     *  dancing to one already (the game ignores that Select). After an animal's Select back the "beat" is none, and the Select that
     *  really starts her dance must count from itself. */
    void select(long n, long where, int cel) {
        if (!on || !dancing(cel)) { on = true; at = n; this.where = where; }
    }

    /** Each frame while the beat runs: the player's buttons (any but Select ends it), and where Shantae is. */
    void check(int held, long where) {
        if ((held & ~SELECT) != 0 || where != this.where) on = false;
    }

    /** She's dancing: the cel bank (node 0 +$2E) of her dance pose. */
    static boolean dancing(int cel) { return cel == 0x42 || cel == 0x43; }

    /** A dance's steps ({bits, frames}) about to be queued before frame n runs, with node 0's cel bank then. If they start with
     *  Select and a wait (link.js danceFor: Select for 2, wait 18) while the player's beat runs and she dances to it, those two
     *  become one wait for the beat's next start. */
    List<int[]> join(List<int[]> steps, long n, int cel) {
        if (on && dancing(cel) && steps.size() > 2 && steps.get(0)[0] == SELECT && steps.get(1)[0] == 0) {
            int wait = (int) ((20 - (n - at) % 64 + 64) % 64);
            if (wait < 6) wait += 64;                   // too close: the one after
            steps.set(0, new int[] { 0, wait });
            steps.remove(1);
        }
        on = false;
        return steps;
    }

    /** Where Shantae is, as one number: map ($CBFD), x ($CB43) and y ($CB45). */
    static long where(int map, int x, int y) { return (long) map << 32 | (long) (x & 0xFFFF) << 16 | (y & 0xFFFF); }
}
