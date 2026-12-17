package com.jack.shantaedual;

import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** tests/cardtest.py (0.64): RetroAchievements' cards over the game on the PC's JVM. Every card Ra.java makes, taken from
 *  Ra itself (a stand-in Core and Store, a Ui that keeps the cards), laid out by CardLayout as GameView.drawCard draws
 *  it: at every view width from 160 game pixels (a 10:9 view: a phone held upright, a square screen) to 300 (the card
 *  is 236 wide from 244 up), and at real screens through a port of GameView's picture sums, each with and without the
 *  card's picture (a picture can be missing: not fetched yet, or a file that won't decode).
 *  Args: [preview.json] writes the layouts the previews draw (cardtest.py OUTDIR). */
public class CardLayoutTest {
    static int checks, fails;
    static final Map<String, Integer> failsBy = new LinkedHashMap<String, Integer>();

    static void check(boolean ok, String group, String what) {
        checks++;
        if (ok) return;
        fails++;
        Integer n = failsBy.get(group);
        failsBy.put(group, n == null ? 1 : n + 1);
        if (fails <= 40) System.out.println("FAIL " + what);
    }

    // ------------------------------------------------------------------ the cards, from Ra.java

    static final class Core implements Ra.Core {
        public boolean init() { return true; }
        public void login(byte[] user, byte[] secret, boolean token) {}
        public void logout() {}
        public void load(String romPath) {}
        public void unload() {}
        public void reset() {}
        public void idle() {}
        public String[] next(int waitMs) { return null; }
        public void reply(int id, int status, byte[] body) {}
        public byte[] poll() { return null; }
        public byte[] user() { return "Tester\u001ftoken\u001f0".getBytes(Ra.UTF8); }
        public byte[] game() { return new byte[0]; }
        public byte[] list() { return new byte[0]; }
        public String agentClause() { return ""; }
    }
    static final class Store implements Ra.Store {
        final Map<String, String> s = new HashMap<String, String>();
        final Map<String, Boolean> f = new HashMap<String, Boolean>();
        public boolean flag(String k) { Boolean b = f.get(k); return b != null && b; }
        public void flag(String k, boolean v) { f.put(k, v); }
        public String str(String k) { return s.get(k); }
        public void str(String k, String v) { if (v == null) s.remove(k); else s.put(k, v); }
    }
    /** What Ra asked GameView to show: head, title, desc, picture path. */
    static final List<String[]> made = new ArrayList<String[]>();
    static final List<String> kinds = new ArrayList<String>();
    static final class Ui implements Ra.Ui {
        public void card(String head, String title, String desc, String image) { made.add(new String[] { head, title, desc, image }); }
        public void say(String msg) {}
        public void refresh() {}
    }
    static void expect(String kind, int n, Runnable r) {
        int before = made.size();
        r.run();
        check(made.size() == before + n, "Ra", kind + ": Ra made " + (made.size() - before) + " card(s), expected " + n);
        while (kinds.size() < made.size()) kinds.add(kind);
    }

    static final String LONG_TITLE = "The Half-Genie Who Danced Her Way Through Every Last Labyrinth",
            LONG_DESC = "Collect every Baby Squid, every Firefly and every Heart Holder in Sequin Land, then beat "
                    + "Risky Boots without taking a hit.";

    /** Ra.java's 11 card calls (cardtest.py counts them in the source), each reached through Ra as the app reaches it. */
    static int collect() {
        Store st = new Store();
        st.flag("raOn", true);
        final Ra ra = new Ra(new Core(), st, new Ui(), "CardLayoutTest");
        expect("not logged in (a game starts, no token)", 1, new Runnable() { public void run() {
            ra.gameStart("/sdcard/ROMs/GBC/Shantae (USA).gbc", "Shantae (USA).gbc", true, ""); } });
        expect("unlocked, 0 to 100 points", 101, new Runnable() { public void run() {
            for (int p = 0; p <= 100; p++) ra.event(Ra.EV_TRIGGERED, 900000 + p, p, "Monkey Business", "Learn the Monkey Dance.", "12345"); } });
        expect("unlocked, long words", 1, new Runnable() { public void run() {
            ra.event(Ra.EV_TRIGGERED, 900200, 25, LONG_TITLE, LONG_DESC, "12346"); } });
        expect("set complete", 1, new Runnable() { public void run() { ra.event(Ra.EV_GAME_COMPLETED, 0, 0, "", "", ""); } });
        expect("bonus set complete", 1, new Runnable() { public void run() { ra.event(Ra.EV_SUBSET_COMPLETED, 0, 0, "", "", ""); } });
        expect("offline", 1, new Runnable() { public void run() { ra.event(Ra.EV_DISCONNECTED, 0, 0, "", "", ""); } });
        expect("back online", 1, new Runnable() { public void run() { ra.event(Ra.EV_RECONNECTED, 0, 0, "", "", ""); } });
        expect("server error", 1, new Runnable() { public void run() {
            ra.event(Ra.EV_SERVER_ERROR, 0, 0, "Award achievement", "The server could not be reached.", ""); } });
        expect("could not log in", 1, new Runnable() { public void run() {
            ra.event(Ra.EV_LOGIN, 1, 0, "Could not connect to the server", "", ""); } });
        expect("not logged in (the token refused)", 1, new Runnable() { public void run() {
            ra.event(Ra.EV_LOGIN, -Ra.RC_EXPIRED_TOKEN, 0, "The access token has expired. Please log in again.", "", ""); } });
        expect("the set loaded", 1, new Runnable() { public void run() { ra.event(Ra.EV_LOAD, 0, 0, "Shantae", "12/47", "054321"); } });
        expect("no set", 1, new Runnable() { public void run() {
            ra.event(Ra.EV_LOAD, -Ra.RC_NO_GAME_LOADED, 0, "Unknown game", "", ""); } });
        expect("could not load", 1, new Runnable() { public void run() {
            ra.event(Ra.EV_LOAD, 1, 0, "Could not connect to the server", "", ""); } });
        return 11;
    }

    // ------------------------------------------------------------------ GameView's picture sums (a port)

    /** wantPicture's width (rows 144; WIDE VIEW off, or STRETCH, 160), as gambatte gives it: 288 at most (GB_WIDE_MAX;
     *  Native.PIC_W's 512 is the recomp's). */
    static int picW(int W, int H, boolean wide, boolean stretch) {
        int w = wide && !stretch ? (144 * W / H) & ~1 : 160;
        return Math.max(160, Math.min(288, w));
    }
    /** layoutGame's dst for a picture picW x 144, then onDraw's game pixel for the cards (old: 0.63's, the rows' scale). */
    static float gamePx(int W, int H, int picW, boolean stretch, boolean integer, boolean old) {
        float dl, dt, dr, db;
        if (stretch) { dl = 0; dt = 0; dr = W; db = H; }
        else {
            float s = Math.min(W / (float) picW, H / 144f);
            if (integer && s >= 1) s = (float) Math.floor(s);
            float gw = picW * s, gh = 144 * s, x = (W - gw) / 2f, y = (H - gh) / 2f;
            dl = Math.round(x); dt = Math.round(y); dr = Math.round(x + gw); db = Math.round(y + gh);
        }
        float px = (db - dt) / 144f;
        return stretch && !old ? Math.min(px, (dr - dl) / picW) : px;
    }

    // ------------------------------------------------------------------ the checks

    static String words(String s) {
        StringBuilder b = new StringBuilder();
        for (String w : s.trim().split(" ")) if (!w.isEmpty()) b.append(b.length() > 0 ? " " : "").append(w);
        return b.toString();
    }
    static String join(List<String> l) {
        StringBuilder b = new StringBuilder();
        for (String s : l) b.append(b.length() > 0 ? " " : "").append(s);
        return b.toString();
    }
    static final float E = 1e-3f;

    /** One card at one view width: its heading whole, every line and the picture inside the card and apart, the card
     *  inside the view and the picture's 144 rows. */
    static CardLayout one(String kind, String[] raw, boolean pic, float viewW, String where) {
        String[] t = CardLayout.texts(raw[0], raw[1], raw[2]);
        CardLayout L = new CardLayout(t[0], t[1], t[2], pic, viewW);
        String id = kind + " [" + t[0] + "] " + (pic ? "with" : "no") + " picture, view " + viewW + where;
        int P = CardLayout.PAD, S = CardLayout.STEP, C = CardLayout.LETTER;
        // the heading: all of it, whole words, never cut
        check(join(L.headLines).equals(words(t[0])), "heading whole", id + ": heading " + L.headLines);
        check(L.headLines.size() <= (pic && !L.headTop ? CardLayout.HEAD_LINES : CardLayout.HEAD_LINES_TOP), "heading lines",
                id + ": heading in " + L.headLines.size() + " lines " + L.headLines);
        // 16:10 and wider (the Duo's 16:9 too): beside the picture in 2 lines at most; 4:3 and wider: 2 lines at most
        if (viewW >= 223) check(!L.headTop && L.headLines.size() <= 2, "16:10 and wider: 2 lines beside the picture",
                id + ": heading " + (L.headTop ? "across the top " : "") + L.headLines);
        if (viewW >= 192) check(L.headLines.size() <= 2, "4:3 and wider: 2 lines", id + ": heading " + L.headLines);
        check(L.titleLines.size() <= CardLayout.TITLE_LINES && L.descLines.size() <= CardLayout.DESC_LINES, "title 2, words 3",
                id + ": title " + L.titleLines + " words " + L.descLines);
        // the card: in the view (4 from its sides, or at least 1 when widened for a heading word), in the picture's rows
        int longest = 0;
        for (String w : t[0].split(" ")) longest = Math.max(longest, w.length());
        check(L.w <= CardLayout.MAX_W + E && L.w <= viewW - 2 + E
                && (L.w <= viewW - 2 * CardLayout.MARGIN + E || Math.abs(L.w - (2 * P + longest * C)) < E), "card in the view",
                id + ": card " + L.w + " wide");
        check(4 + L.h <= 144 + E, "card in the picture", id + ": card " + L.h + " tall");
        // every line inside the card's padding; the picture too, clear of every line
        float ix0 = P, iy0 = L.imgY, ix1 = P + CardLayout.IMG, iy1 = L.imgY + CardLayout.IMG;
        if (pic) check(iy1 <= L.h - P + E && ix1 <= L.w - P + E, "picture in the card", id + ": picture at " + L.imgY);
        int k = 0;
        List<String> all = new ArrayList<String>(L.headLines);
        all.addAll(L.titleLines);
        all.addAll(L.descLines);
        for (String s : all) {
            float x0 = k < L.headLines.size() ? L.headX : L.textX, x1 = x0 + s.length() * C, y0 = P + k * S, y1 = y0 + C;
            check(x0 >= P - E && x1 <= L.w - P + E && y1 <= L.h - P + E, "lines in the card", id + ": line \"" + s + "\" at " + x0 + "," + y0);
            if (pic) check(x1 <= ix0 + E || x0 >= ix1 - E || y1 <= iy0 + E || y0 >= iy1 - E, "picture clear of the words",
                    id + ": line \"" + s + "\" over the picture");
            k++;
        }
        check(!pic || L.headTop ? L.headX == P : L.headX == L.textX, "where the heading starts", id + ": heading at " + L.headX);
        check(L.imgY == P + (L.headTop ? L.headLines.size() * S : 0), "picture under a heading across the top", id + ": picture at " + L.imgY);
        return L;
    }

    static String pts(int p) { return p + (p == 1 ? " POINT" : " POINTS"); }

    public static void main(String[] args) throws Exception {
        int sites = collect();
        System.out.println("Ra made " + made.size() + " cards from its " + sites + " card calls");
        // every card at every width from 160 to 300 game pixels, an eighth apart; at each, every unlock laid out alike
        // whatever its points (the same place, the same lines but the points')
        int layouts = 0, unlock0 = kinds.indexOf("unlocked, 0 to 100 points");
        for (int q = 160 * 8; q <= 300 * 8; q++)
            for (int pic = 0; pic < 2; pic++) {
                CardLayout first = null;
                for (int i = 0; i < made.size(); i++) {
                    CardLayout L = one(kinds.get(i), made.get(i), pic == 1, q / 8f, "");
                    layouts++;
                    if (i < unlock0 || i > unlock0 + 100) continue;
                    if (first == null) { first = L; continue; }
                    int n = L.headLines.size();
                    check(L.headTop == first.headTop && n == first.headLines.size()
                            && L.headLines.subList(0, n - 1).equals(first.headLines.subList(0, n - 1)), "every unlock alike",
                            "unlock " + (i - unlock0) + " at view " + q / 8f + ": " + L.headLines + (L.headTop ? " across the top" : "")
                            + ", 0 points: " + first.headLines + (first.headTop ? " across the top" : ""));
                }
            }
        System.out.println(layouts + " layouts swept (every card, view 160 to 300 game pixels an eighth apart, with and without its picture)");

        // the Retroid Pocket Duo's top screen (1920x1080, WIDE VIEW on or off: 256 game pixels): exactly these
        for (int pic = 0; pic < 2; pic++) {
            for (int i = 0; i < made.size(); i++) {
                String[] t = CardLayout.texts(made.get(i)[0], made.get(i)[1], made.get(i)[2]);
                CardLayout L = new CardLayout(t[0], t[1], t[2], pic == 1, 256f);
                List<String> want;
                if (t[0].startsWith("ACHIEVEMENT UNLOCKED: ")) want = Arrays.asList("ACHIEVEMENT UNLOCKED:", t[0].substring(22));
                else if (t[0].equals("RETROACHIEVEMENTS: SOFTCORE")) want = pic == 1 ? Arrays.asList("RETROACHIEVEMENTS:", "SOFTCORE")
                        : Arrays.asList("RETROACHIEVEMENTS: SOFTCORE");
                else want = Arrays.asList(t[0]);
                check(L.headLines.equals(want) && !L.headTop, "the Duo's lines", kinds.get(i) + (pic == 1 ? " with" : " no")
                        + " picture on the Duo: " + L.headLines + ", wanted " + want);
            }
        }
        for (int p = 0, u = kinds.indexOf("unlocked, 0 to 100 points"); p <= 100; p++) {
            String[] t = CardLayout.texts(made.get(u + p)[0], "", "");
            check(t[0].equals("ACHIEVEMENT UNLOCKED: " + pts(p)), "the points", "unlock " + p + ": " + t[0]);
        }

        // real screens: W x H, WIDE VIEW, STRETCH, INTEGER (GameView's sums)
        Object[][] screens = {
            { "Retroid Pocket Duo top, WIDE VIEW on", 1920, 1080, true, false, false },
            { "Retroid Pocket Duo top, WIDE VIEW off", 1920, 1080, false, false, false },
            { "Duo top, WIDE VIEW on, INTEGER", 1920, 1080, true, false, true },
            { "21:9 phone, one screen", 2400, 1080, true, false, false },
            { "5:3 (1280x768)", 1280, 768, true, false, false },
            { "16:10 (1920x1200)", 1920, 1200, true, false, false },
            { "3:2 (1440x960)", 1440, 960, true, false, false },
            { "Link side panel (1.36:1)", 1469, 1080, true, false, false },
            { "4:3 (1024x768)", 1024, 768, true, false, false },
            { "4:3 (640x480), INTEGER", 640, 480, true, false, true },
            { "4:3 (640x480)", 640, 480, true, false, false },
            { "square (720x720)", 720, 720, true, false, false },
            { "phone upright, top half (1080x1170)", 1080, 1170, true, false, false },
            { "phone upright, one screen (1080x2400)", 1080, 2400, true, false, false },
            { "STRETCH, Duo top", 1920, 1080, false, true, false },
            { "STRETCH, 4:3 (640x480)", 640, 480, false, true, false },
            { "STRETCH, square (720x720)", 720, 720, false, true, false },
            { "STRETCH, phone upright (1080x2400)", 1080, 2400, false, true, false },
        };
        Writer pv = args.length > 0 ? new OutputStreamWriter(new FileOutputStream(args[0]), "UTF-8") : null;
        if (pv != null) pv.write("[\n");
        boolean firstPv = true;
        int unlock = kinds.indexOf("unlocked, 0 to 100 points");
        // shown at each screen: 5, 1 and 100 points, not logged in, the set loaded, long words, set complete
        int[] showAt = { unlock + 5, unlock + 1, unlock + 100, kinds.indexOf("not logged in (a game starts, no token)"),
                kinds.indexOf("the set loaded"), kinds.indexOf("unlocked, long words"), kinds.indexOf("set complete") };
        for (Object[] s : screens) {
            String name = (String) s[0];
            int W = (Integer) s[1], H = (Integer) s[2];
            boolean wide = (Boolean) s[3], stretch = (Boolean) s[4], integer = (Boolean) s[5];
            int pw = picW(W, H, wide, stretch);
            // WIDE VIEW's picture is 160 in a one-screen room or a menu: both widths
            for (int picw : pw == 160 ? new int[] { 160 } : new int[] { pw, 160 }) {
                float px = gamePx(W, H, picw, stretch, integer, false), viewW = W / px;
                float oldW = W / gamePx(W, H, picw, stretch, integer, true);
                String where = " on " + name + (picw != pw ? " (a 160 picture)" : "");
                check(viewW >= 160 - E, "views 160 or wider", name + ": view " + viewW + " game pixels");
                if (picw != pw) {
                    for (int i = 0; i < made.size(); i++) for (int pic = 0; pic < 2; pic++) one(kinds.get(i), made.get(i), pic == 1, viewW, where);
                    continue;
                }
                System.out.printf("%n%s: %dx%d, a game pixel %.3f, view %.1f game pixels (%s)%n", name, W, H, px, viewW,
                        oldW < viewW - E || oldW > viewW + E ? String.format("0.63: %.1f", oldW) : "as 0.63");
                for (int i = 0; i < made.size(); i++) {
                    for (int pic = 1; pic >= 0; pic--) {
                        CardLayout L = one(kinds.get(i), made.get(i), pic == 1, viewW, where);
                        boolean show = false;
                        for (int j : showAt) show |= j == i;
                        if (!show) continue;
                        String[] t = CardLayout.texts(made.get(i)[0], made.get(i)[1], made.get(i)[2]);
                        // 0.63: the same columns, the heading in 1 line
                        int oldCols = CardLayout.cols(Math.min(oldW - 8, 236) - 2 * CardLayout.PAD - (pic == 1 ? CardLayout.IMG + CardLayout.GAP : 0));
                        List<String> was = CardLayout.wrapCols(t[0], oldCols, 1);
                        System.out.printf("  %-36s %s  %s%s%n", kinds.get(i) + (pic == 1 ? ", picture" : ""), L.headLines,
                                L.headTop ? "(across the top) " : "", was.equals(L.headLines) ? "" : "0.63: " + was);
                        if (pv != null && (i == showAt[0] || i == showAt[4] || i == showAt[5] || i == showAt[6])) {
                            pv.write((firstPv ? "" : ",\n") + json(name, W, H, viewW, oldW, kinds.get(i), t, pic == 1, L, was, oldCols));
                            firstPv = false;
                        }
                    }
                }
                // the app's own words cut short here (RA's words can always be longer: not counted)
                for (int i = 0; i < made.size(); i++) {
                    String kind = kinds.get(i);
                    if (kind.startsWith("unlocked") || kind.equals("server error") || kind.startsWith("could not")
                            || kind.contains("refused")) continue;
                    for (int pic = 1; pic >= 0; pic--) {
                        if (pic == 1 && made.get(i)[3] == null && !(kind.contains("complete") || kind.contains("loaded"))) continue;
                        String[] t = CardLayout.texts(made.get(i)[0], made.get(i)[1], made.get(i)[2]);
                        CardLayout L = new CardLayout(t[0], t[1], t[2], pic == 1, viewW);
                        if (!join(L.titleLines).equals(words(t[1])) || !join(L.descLines).equals(words(t[2])))
                            System.out.println("  note: " + kind + (pic == 1 ? ", picture" : "") + ": the app's own words cut: "
                                    + L.titleLines + " " + L.descLines);
                    }
                }
            }
        }
        if (pv != null) { pv.write("\n]\n"); pv.close(); }

        System.out.println();
        for (Map.Entry<String, Integer> e : failsBy.entrySet()) System.out.println("FAILED " + e.getValue() + " x " + e.getKey());
        System.out.println((fails == 0 ? "PASS" : "FAIL") + ": " + (checks - fails) + " of " + checks + " checks");
        System.exit(fails == 0 ? 0 : 1);
    }

    static String q(String s) { return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\""; }
    static String ql(List<String> l) {
        StringBuilder b = new StringBuilder("[");
        for (String s : l) b.append(b.length() > 1 ? "," : "").append(q(s));
        return b.append("]").toString();
    }
    static String json(String screen, int W, int H, float viewW, float oldW, String kind, String[] t, boolean pic,
            CardLayout L, List<String> was, int oldCols) {
        int oldLines = was.size() + CardLayout.wrapCols(t[1], oldCols, 2).size() + CardLayout.wrapCols(t[2], oldCols, 3).size();
        float oldH = 2 * CardLayout.PAD + Math.max(oldLines * CardLayout.STEP - 1, pic ? CardLayout.IMG : 0);
        return "{\"screen\":" + q(screen) + ",\"W\":" + W + ",\"H\":" + H + ",\"viewW\":" + viewW + ",\"oldViewW\":" + oldW
                + ",\"kind\":" + q(kind) + ",\"picture\":" + pic + ",\"w\":" + L.w + ",\"h\":" + L.h
                + ",\"headTop\":" + L.headTop + ",\"headX\":" + L.headX + ",\"textX\":" + L.textX + ",\"imgY\":" + L.imgY
                + ",\"head\":" + ql(L.headLines) + ",\"title\":" + ql(L.titleLines) + ",\"desc\":" + ql(L.descLines)
                + ",\"old\":{\"w\":" + Math.min(oldW - 8, 236) + ",\"h\":" + oldH + ",\"head\":" + ql(was)
                + ",\"title\":" + ql(CardLayout.wrapCols(t[1], oldCols, 2)) + ",\"desc\":" + ql(CardLayout.wrapCols(t[2], oldCols, 3)) + "}}";
    }
}
