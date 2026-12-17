package com.jack.shantaedual;

import java.util.ArrayList;
import java.util.List;

/** RetroAchievements' card over the game (GameView.drawCard), laid out in game pixels. Plain Java, so tests/cardtest.py
 *  checks it on the PC's JVM with every card Ra.java makes.
 *  0.64: the heading had one line (0.61-0.63), so beside RA's picture (23 letters a line on a 16:9 screen)
 *  "ACHIEVEMENT UNLOCKED: 5 POINTS" showed as "ACHIEVEMENT UNLOCKED..." and "RETROACHIEVEMENTS: SOFTCORE" as
 *  "RETROACHIEVEMENTS:...". Now a heading is never cut:
 *  - it breaks only between words, and first after its colon ("ACHIEVEMENT UNLOCKED:" over "5 POINTS", never
 *    "ACHIEVEMENT UNLOCKED: 5" over "POINTS");
 *  - beside the picture in up to 2 lines: every heading there on 16:10 screens and wider (the Duo's 16:9 too);
 *  - where it won't go there in 2 (an unlock's from 3:2 down, the set's from 4:3 down), across the top of the card,
 *    the picture under it: 2 lines from 4:3 up, 3 on narrower views (10:9: "ACHIEVEMENT" / "UNLOCKED:" /
 *    "5 POINTS");
 *  - a word longer than the card's inside widens the card into its margins ("RETROACHIEVEMENTS:" on a 10:9 view).
 *  The title keeps 2 lines and the description 3, cut with "..." past that, as before. */
final class CardLayout {
    // Game pixels: the card at most 236 wide and 4 in from the view's sides, 5 inside its edge; a letter 8, a line 9;
    // RA's picture 32 square (RA's are 64), 5 from the words.
    static final int MAX_W = 236, MARGIN = 4, PAD = 5, LETTER = 8, STEP = 9, IMG = 32, GAP = 5;
    static final int HEAD_LINES = 2, HEAD_LINES_TOP = 3, TITLE_LINES = 2, DESC_LINES = 3;

    /** The view's width it was laid out for (game pixels), and whether the card has its picture. */
    final float viewW;
    final boolean picture;
    /** The card's size. Across: where the heading starts (beside the picture, or PAD when it's across the top) and
     *  where the title and description start. Down: where the picture starts; the lines start at PAD, the heading's
     *  first, then the title's and the description's, a line (STEP) each. */
    final float w, h, headX, textX, imgY;
    /** The heading across the top, above the picture. */
    final boolean headTop;
    /** Letters a line: the heading's, and the title's and description's (beside the picture). */
    final int headCols, cols;
    final List<String> headLines, titleLines, descLines;

    /** head, title, desc: as texts() gives them. viewW: the view's width in game pixels (GameView: 160 or more). */
    CardLayout(String head, String title, String desc, boolean picture, float viewW) {
        this.viewW = viewW;
        this.picture = picture;
        float cw = Math.min(viewW - 2 * MARGIN, MAX_W);
        int longest = 0;
        for (String s : head.trim().split(" ")) longest = Math.max(longest, s.length());
        float need = 2 * PAD + longest * LETTER;
        if (need > cw) cw = Math.min(viewW - 2, need);   // a heading's word whole: the card reaches into its margins
        int full = cols(cw - 2 * PAD), side = picture ? cols(cw - 2 * PAD - IMG - GAP) : full;
        List<String> hl = wrapHead(head, side);
        headTop = picture && (hl.size() > HEAD_LINES || longest > side);
        if (headTop) hl = wrapHead(head, full);
        headCols = headTop ? full : side;
        headLines = cut(hl, headCols, HEAD_LINES_TOP);   // RA's headings never reach it (tests/cardtest.py)
        cols = side;
        titleLines = wrapCols(title, side, TITLE_LINES);
        descLines = wrapCols(desc, side, DESC_LINES);
        w = cw;
        textX = PAD + (picture ? IMG + GAP : 0);
        headX = headTop ? PAD : textX;
        imgY = PAD + (headTop ? headLines.size() * STEP : 0);
        int below = titleLines.size() + descLines.size(), img = picture ? IMG : 0;
        h = headTop ? 2 * PAD + headLines.size() * STEP + Math.max(below * STEP - 1, img)
                : 2 * PAD + Math.max((headLines.size() + below) * STEP - 1, img);
    }

    /** A card's words as drawn: RA's text in the game's letters (Ra.plain), the heading in capitals. */
    static String[] texts(String head, String title, String desc) {
        return new String[] { Ra.plain(head).toUpperCase(java.util.Locale.ROOT), Ra.plain(title), Ra.plain(desc) };
    }

    /** Letters a line in a room so wide (game pixels); 8 at least. */
    static int cols(float room) { return Math.max(8, (int) Math.floor(room / LETTER + 1e-3)); }

    /** Words to lines of at most n letters, as many as it takes; a word longer than n is cut into pieces. */
    static List<String> lines(String s, int n) {
        List<String> out = new ArrayList<String>();
        String line = "";
        for (String w : s.trim().split(" ")) {
            if (w.isEmpty()) continue;
            while (w.length() > n) { if (!line.isEmpty()) { out.add(line); line = ""; } out.add(w.substring(0, n)); w = w.substring(n); }
            String t = line.isEmpty() ? w : line + " " + w;
            if (t.length() <= n) { line = t; continue; }
            out.add(line);
            line = w;
        }
        if (!line.isEmpty()) out.add(line);
        return out;
    }

    /** At most max lines, the last ending "..." (still n letters at most) if any were left out. */
    static List<String> cut(List<String> out, int n, int max) {
        if (out.size() <= max) return out;
        List<String> c = new ArrayList<String>(out.subList(0, max));
        String last = c.get(max - 1);
        if (last.length() + 3 > n) last = last.substring(0, Math.max(0, n - 3)).trim();
        c.set(max - 1, last + "...");
        return c;
    }

    /** Words to lines of at most n letters (a longer word is cut), at most max lines, the last ending "..." if cut: the
     *  title and the description (GameView.wrapCols before 0.64, which did the heading too, in 1 line). */
    static List<String> wrapCols(String s, int n, int max) { return cut(lines(s, n), n, max); }

    /** The heading at n letters a line: one line if it fits, else broken after its colon, each part by its words. So
     *  every unlock reads "ACHIEVEMENT UNLOCKED:" over its points wherever the card has 21 letters, whatever the points
     *  (and never "ACHIEVEMENT UNLOCKED: 5" over "POINTS"). */
    static List<String> wrapHead(String s, int n) {
        List<String> one = lines(s, n);
        int c = s.indexOf(": ");
        if (one.size() < 2 || c < 0) return one;
        List<String> at = lines(s.substring(0, c + 1), n);
        at.addAll(lines(s.substring(c + 2), n));
        return at;
    }
}
