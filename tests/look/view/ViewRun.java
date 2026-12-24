package com.jack.shantaedual;

import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.opengl.GLSurfaceView;
import android.view.Ui;
import android.view.View;
import android.widget.FrameLayout;
import java.io.File;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.util.HashMap;

/** SCREEN LOOK's Android side on the PC, for screen_look.py's "view" mode: the app's own GameView, LookView, ScreenLook and MainActivity.applyLook over
 *  android.txt's stand-ins. Arguments: libgl.so, a "ROM" with a font (made up, by the test), a folder for the screens as raw RGB, or "-". */
final class ViewRun {
    static int checks, fails;
    static void ck(boolean ok, String what, Object... more) { checks++; if (!ok) { fails++; StringBuilder b = new StringBuilder("FAIL " + what); for (Object o : more) b.append("  ").append(o); System.out.println(b); } }
    static File out;

    /** One phone: the game's pane with GameView in it, and a MainActivity that only has what applyLook uses. */
    static final class Phone {
        final MainActivity app; final HashMap<String, String> prefs = new HashMap<String, String>();
        int W, H; Canvas own;
        Phone(int w, int h, RomGfx gfx, BezelTheme th) throws Exception {
            W = w; H = h;
            java.lang.reflect.Field f = sun.misc.Unsafe.class.getDeclaredField("theUnsafe"); f.setAccessible(true);
            sun.misc.Unsafe u = (sun.misc.Unsafe) f.get(null);
            app = (MainActivity) u.allocateInstance(MainActivity.class);          // no Activity made: its fields are set here
            app.prefs = (SharedPreferences) Proxy.newProxyInstance(ViewRun.class.getClassLoader(), new Class<?>[] { SharedPreferences.class }, new InvocationHandler() {
                public Object invoke(Object p, Method m, Object[] a) { if (!m.getName().equals("getString")) throw new IllegalStateException(m.getName()); String v = prefs.get(a[0]); return v == null ? a[1] : v; } });
            app.gamePane = new FrameLayout(null); app.gamePane.size(w, h);
            app.game = new GameView(null); app.game.gfx = gfx; app.game.host = app; app.game.theme = th;
            app.emu = (MainActivity.Emu) u.allocateInstance(MainActivity.Emu.class); app.emu.stats = "60 FPS";
            app.gamePane.addView(app.game, new FrameLayout.LayoutParams(-1, -1));
        }
        void look(String v) throws Exception { if (v == null) prefs.remove("screen"); else prefs.put("screen", v); Method m = MainActivity.class.getDeclaredMethod("applyLook"); m.setAccessible(true); m.invoke(app); }
        void post(short[] p, int w, int h) { ByteBuffer b = ByteBuffer.allocateDirect(512 * 288 * 2).order(ByteOrder.nativeOrder()); b.asShortBuffer().put(p, 0, w * h); app.game.post(b, w, h, null, 0); }
        void size(int w, int h) { W = w; H = h; app.gamePane.size(w, h); }
        LookView view() { return app.look; }
        boolean shown() { return app.look != null && app.look.getVisibility() == View.VISIBLE; }
        /** One refresh: what's due on the UI thread, GameView drawn again if anything asked for it, the GL thread done. */
        void refresh() { Ui.run(16); if (app.look != null) app.look.settle(); if (app.game.dirty) own = app.game.record(); }
        void refresh(int n) { for (int i = 0; i < n; i++) refresh(); }
        /** The screen: black, the look's surface where the window is open, the views over it. */
        int[] screen() {
            refresh(); int[] s = new int[W * H], g = null;
            for (View v : app.gamePane.children) if (v instanceof GLSurfaceView && v.getVisibility() == View.VISIBLE) {
                if (app.gamePane.indexOfChild(v) > app.gamePane.indexOfChild(app.game)) throw new IllegalStateException("the look is over the game's view");
                g = ((GLSurfaceView) v).shown;
                if (g == null) throw new IllegalStateException("nothing drawn on the look's surface");
            }
            for (int i = 0; i < s.length; i++) s[i] = Canvas.over(own.px[i], g == null ? 0xFF000000 : g[i]);
            return s;
        }
        int[] save(String name) throws Exception {
            int[] s = screen(); if (out == null) return s;
            byte[] b = new byte[s.length * 3]; for (int i = 0; i < s.length; i++) { b[i * 3] = (byte) (s[i] >> 16); b[i * 3 + 1] = (byte) (s[i] >> 8); b[i * 3 + 2] = (byte) s[i]; }
            Files.write(new File(out, name + "." + W + "x" + H + ".rgb").toPath(), b); return s;
        }
    }

    /** Where the picture belongs, by the test's own sums: left, top, right, bottom. */
    static int[] box(int W, int H, int w, int h, boolean stretch, boolean integer) {
        if (stretch) return new int[] { 0, 0, W, H };
        double s = Math.min(W / (double) w, H / (double) h); if (integer && s >= 1) s = Math.floor(s);
        double x = (W - w * s) / 2, y = (H - h * s) / 2;
        return new int[] { (int) Math.floor(x + .5), (int) Math.floor(y + .5), (int) Math.floor(x + w * s + .5), (int) Math.floor(y + h * s + .5) };
    }
    static double lin(int c) { return Math.pow((c & 255) / 255., 2.2); }
    static double light(int[] s, int W, int[] b) { double t = 0; for (int y = b[1]; y < b[3]; y++) for (int x = b[0]; x < b[2]; x++) { int c = s[y * W + x]; t += lin(c >> 16) + lin(c >> 8) + lin(c); } return t / ((b[2] - b[0]) * (double) (b[3] - b[1]) * 3); }
    /** Pixels that differ, inside or outside b. */
    static int differ(int[] p, int[] q, int W, int[] b, boolean inside) { int n = 0; for (int i = 0; i < p.length; i++) { int x = i % W, y = i / W; boolean in = x >= b[0] && x < b[2] && y >= b[1] && y < b[3]; if (in == inside && p[i] != q[i]) n++; } return n; }
    static int differ(int[] p, int[] q) { int n = 0; for (int i = 0; i < p.length; i++) if (p[i] != q[i]) n++; return n; }
    /** Pixels GameView has drawn on inside b: none but the messages', with a look on. */
    static int over(Phone p, int[] b) { int n = 0; for (int y = b[1]; y < b[3]; y++) for (int x = b[0]; x < b[2]; x++) if (p.own.px[y * p.W + x] != 0) n++; return n; }
    static int notBlack(int[] s) { int n = 0; for (int c : s) if ((c & 0xFFFFFF) != 0) n++; return n; }

    /** A made-up picture, another for each n: hills, a sky, a sun, and n in blocks along the top. */
    static short[] pic(int n, int w, int h) {
        short[] p = new short[w * h];
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
            double hill = 90 + 14 * Math.sin((x + n * 3) / 17.) + 8 * Math.sin(x / 5. + n);
            int r = 9 + y / 12, g = 22 + y / 6, b = 28;
            if (y > hill) { r = 6 + (x + y & 3); g = 40 - (int) ((y - hill) / 3); b = 8; }
            if ((x - w * .7) * (x - w * .7) + (y - 34) * (y - 34) < 180) { r = 31; g = 58; b = 14; }
            if (y >= 8 && y < 14 && x >= 8 && x < 8 + 16 * 8 && (x & 7) < 6) { boolean on = (n >> (x - 8) / 8 & 1) != 0; r = on ? 31 : 4; g = on ? 63 : 8; b = on ? 31 : 4; }
            p[y * w + x] = (short) (r << 11 | Math.max(0, g) << 5 | b);
        }
        return p;
    }
    static BezelTheme theme() {
        BezelTheme t = new BezelTheme(); t.block = Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888); t.accent = 0xFF68D0B0; t.shade = 0xFF204858;
        for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) t.block.setPixel(x, y, (x + y) % 16 < 8 ? 0xFF3868A0 : 0xFF487898);
        return t;
    }

    static final String[] LOOKS = { "lcd", "crt", "crtflat" };
    static RomGfx gfx = new RomGfx();

    /** Every look in one shape of screen: against the plain picture, switched in a paused game (nothing posted) and in a running one. */
    static void shape(String name, int W, int H, boolean wide, String aspect, boolean integer) throws Exception {
        Phone p = new Phone(W, H, gfx, theme()); GameView g = p.app.game; g.aspect = aspect; g.integer = integer; g.wideOn = wide;
        p.refresh(); int w = g.wantW, h = g.wantH, b[] = box(W, H, w, h, aspect.equals("stretch"), integer); String t = name + " (" + w + " x " + h + ")";
        ck(notBlack(p.screen()) == 0, t + ": black before the first picture");
        short[] one = pic(1, w, h), two = pic(2, w, h);
        p.look("off"); p.post(one, w, h); int[] plain = p.save(name + " - off");
        ck(p.view() == null && p.app.gamePane.getChildCount() == 1, t + ": Off makes no GL view at all");
        double l = light(plain, W, b); ck(l > .02, t + ": the plain picture is there", l);
        int[] was = null;
        for (String k : LOOKS) {
            p.look(k); int[] s = p.save(name + " - " + k); String u = t + " " + k;
            ck(p.shown() && p.app.gamePane.indexOfChild(p.view()) == 0, u + ": its view is under the game's");
            ck(over(p, b) == 0, u + ": the picture's place is left open", over(p, b));
            ck(differ(s, plain, W, b, false) == 0, u + ": the borders as without it", differ(s, plain, W, b, false));
            double q = light(s, W, b) / l; ck(q > .8 && q < 1.15, u + ": as bright, in a paused game", q);
            ck(was == null || differ(s, was) > W * H / 20, u + ": another picture than the look before"); was = s;
            p.post(one, w, h); int[] r = p.screen(); ck(differ(r, s) == 0, u + ": the same with the game running", differ(r, s));
            p.post(two, w, h); int[] v = p.screen(); ck(differ(v, s, W, b, true) > 100 && differ(v, plain, W, b, false) == 0, u + ": the next picture, the same borders");
            p.look("off"); int[] back = p.screen(); ck(!p.shown() && differ(back, plain) > 100, u + ": off again, its last picture stays");
            p.look(k); p.look("off"); ck(differ(p.screen(), back) == 0, u + ": on and off in a paused game changes nothing", differ(p.screen(), back));
            p.post(one, w, h); int[] a = p.screen(); ck(differ(a, plain) == 0, u + ": the plain picture as before it", differ(a, plain));
        }
    }

    /** What GameView draws over the picture, sharp and unbent, and gone in time with no new pictures coming. */
    static void overlays() throws Exception {
        int W = 1920, H = 1080; Phone p = new Phone(W, H, gfx, theme()); GameView g = p.app.game; p.refresh(); int w = g.wantW, b[] = box(W, H, w, 144, false, false);
        short[] one = pic(5, w, 144); p.post(one, w, 144); p.refresh();
        String[] what = { "SHOW FPS", "a message", "a card" };
        for (int i = 0; i < 3; i++) {
            g.showStats = i == 0; g.invalidate();
            int[][] s = new int[2][]; Canvas on = null;
            for (int k = 0; k < 2; k++) {
                p.look(k == 0 ? "off" : "crt"); p.refresh();
                if (i == 1) g.showOsd("QUICK SAVE");
                if (i == 2) g.showCard("ACHIEVEMENT UNLOCKED: 5 POINTS", "A made-up title", "What the player did to get it, in a line or two of plain words", null);
                s[k] = p.save("over - " + what[i] + (k == 0 ? " - off" : " - crt")); if (k == 1) on = p.own;
                if (i == 1) { g.osdUntil = 0; p.refresh(14); }
                if (i == 2) { p.refresh(4300 / 16); ck(over(p, b) > 0 || k == 0, "a card stays its time", k); p.refresh(500 / 16); }
                if (i > 0) ck(k == 0 ? g.cardNow() == null : over(p, b) == 0, what[i] + " goes with no new picture", k, k == 1 ? over(p, b) : 0);
            }
            int solid = 0, wrong = 0; for (int y = b[1]; y < b[3]; y++) for (int x = b[0]; x < b[2]; x++) { int j = y * W + x; if (on.px[j] >>> 24 == 255) { solid++; if (on.px[j] != s[0][j]) wrong++; } }
            ck(solid > 300 && wrong == 0, what[i] + " is drawn over the look as without it", solid, wrong);
        }
        g.showStats = false;
    }

    /** The readings in the side borders keep up, GameView is drawn for few of the pictures, and none of them is lost on the way. */
    static void running() throws Exception {
        int W = 1920, H = 1080; Phone p = new Phone(W, H, gfx, theme()); GameView g = p.app.game; g.wideOn = false; p.refresh();
        for (int i = 0; i < 0x10000; i++) Native.ram[i] = 0; Native.ram[Gb.GAME_STATE] = 2; Native.ram[Gb.HEARTS] = 12; Native.ram[Gb.MAX_HEARTS] = 12; Native.ram[Gb.LIVES] = 3;
        p.look("lcd"); int b[] = box(W, H, 160, 144, false, false);
        for (int i = 0; i < 12; i++) { p.post(pic(i, 160, 144), 160, 144); p.refresh(); }
        int[] full = p.screen(); int own = g.drawn, gl = p.view().draws;
        for (int i = 0; i < 60; i++) { p.post(pic(i, 160, 144), 160, 144); p.refresh(); }
        ck(p.view().draws - gl == 60, "60 pictures, each drawn once", p.view().draws - gl); ck(g.drawn - own >= 9 && g.drawn - own <= 11, "the borders drawn for every 6th", g.drawn - own);
        ck(differ(p.screen(), full, W, b, false) == 0, "the borders stand still");
        Native.ram[Gb.HEARTS] = 4; for (int i = 0; i < 6; i++) { p.post(pic(i, 160, 144), 160, 144); p.refresh(); }
        ck(differ(p.screen(), full, W, b, false) > 100, "a heart lost shows in the borders within 6 pictures");
        // two pictures between two refreshes (the emulator early, the screen late): both are shown, in order
        p.post(pic(20, 160, 144), 160, 144); p.post(pic(21, 160, 144), 160, 144); gl = p.view().draws; p.refresh(); ck(p.view().draws - gl >= 1, "two at once: drawn");
        int[] two = p.screen(); p.post(pic(21, 160, 144), 160, 144); ck(differ(p.screen(), two, W, b, true) == 0, "two at once: the second stays up");
        // the picture changes width (a menu, a room of one screen): the borders are there with it
        g.wideOn = true; g.invalidate(); p.refresh(); int w = g.wantW; p.post(pic(3, w, 144), w, 144); p.refresh(2); int[] wide = p.screen();
        ck(over(p, box(W, H, w, 144, false, false)) == 0, "a wide picture: no borders on it"); p.post(pic(3, 160, 144), 160, 144); p.refresh(2);
        int[] s = p.screen(); int side = 0; for (int y = 0; y < H; y++) for (int x = 0; x < b[0] - 40; x++) if ((s[y * W + x] & 0xFFFFFF) != 0) side++; ck(side > H * 100, "a narrow one after it: its borders at once", side);
        p.post(pic(3, w, 144), w, 144); p.refresh(2); ck(differ(p.screen(), wide) == 0, "and the wide one again");
        // leaving the game, and the next one
        g.clearFrame(); ck(notBlack(p.screen()) == 0, "leaving the game: black", notBlack(p.screen())); p.post(pic(3, w, 144), w, 144); p.refresh(2); ck(differ(p.screen(), wide) == 0, "the next game's first picture");
        g.clearFrame(); p.look("off"); ck(notBlack(p.screen()) == 0, "off with no game: black"); p.look("lcd"); ck(notBlack(p.screen()) == 0, "on with no game: black"); p.post(pic(3, w, 144), w, 144); p.refresh(2); ck(differ(p.screen(), wide) == 0, "and the first picture then");
    }

    /** What Android does to a view: another window, sleep and wake, another size; and a GPU that won't draw the look. */
    static void system() throws Exception {
        int W = 1240, H = 1080; Phone p = new Phone(W, H, gfx, theme()); GameView g = p.app.game; p.look("crt"); ck(notBlack(p.screen()) == 0, "a look saved from the last time: black until the game starts");
        int w = g.wantW; p.post(pic(9, w, 144), w, 144); int[] s = p.screen(); ck(p.view().contexts == 1 && notBlack(s) > W * H / 3, "then the picture");
        p.view().detached(); p.view().attached(); ck(differ(p.screen(), s) == 0 && p.view().contexts == 1 + 1, "another window (the screens swapped): a new GL context, the same picture", p.view().contexts);
        p.view().onPause(); p.post(pic(10, w, 144), w, 144); p.view().onResume(); p.refresh(2); int[] v = p.screen(); ck(differ(v, s) > 100, "sleep and wake: the newest picture"); p.post(pic(9, w, 144), w, 144); ck(differ(p.screen(), s) == 0, "and the game goes on");
        p.size(960, 640); Phone q = new Phone(960, 640, gfx, theme()); q.look("crt"); q.refresh(); int w2 = q.app.game.wantW; q.post(pic(9, w, 144), w, 144); int[] want = q.screen();
        int[] got = p.screen(); ck(differ(got, want) == 0, "another size (the layout changed), in a paused game: the same picture in its new place", differ(got, want)); ck(p.app.game.wantW == w2, "and a picture that fits asked of the game", p.app.game.wantW, w2);
        q.look("off"); q.view().detached();
        // the GPU refuses: the plain picture, by itself, and for the rest of this run
        Phone n = new Phone(W, H, gfx, theme()); n.refresh(); n.post(pic(9, w, 144), w, 144); int[] plain = n.screen(); n.look("lcd"); n.refresh(); ck(differ(n.screen(), plain) > 1000, "a look on");
        n.view().look.failed = "shader: made up by the test"; n.post(pic(9, w, 144), w, 144); n.refresh(3); ck(!n.shown() && differ(n.screen(), plain) == 0, "a GPU that refuses it: the plain picture comes back", n.shown(), differ(n.screen(), plain));
        n.look("crt"); n.post(pic(11, w, 144), w, 144); n.refresh(2); ck(!n.shown() && differ(n.screen(), plain) > 100 && android.util.Log.last.contains("made up by the test"), "and stays, with the game running");
    }

    /** The emulator's thread at full speed while the looks are switched: nothing stuck, no error, and the last picture is the one that's up. */
    static void threads() throws Exception {
        for (int round = 0; round < 3; round++) {
            final Phone p = new Phone(480, 432, gfx, theme()); final GameView g = p.app.game; p.refresh(); final int w = 160; final short[][] all = new short[16][]; for (int i = 0; i < 16; i++) all[i] = pic(i, w, 144);
            final boolean[] stop = { false }; final int[] n = { 0 }; final Throwable[] bad = { null };
            Thread emu = new Thread("emu") { public void run() { ByteBuffer b = ByteBuffer.allocateDirect(512 * 288 * 2).order(ByteOrder.nativeOrder()); try { while (!stop[0]) { b.clear(); b.asShortBuffer().put(all[n[0] % 16], 0, w * 144); g.post(b, w, 144, null, 0); n[0]++; if (n[0] % 3 == 0) Thread.sleep(1); } } catch (Throwable e) { bad[0] = e; } } };
            emu.start(); long end = System.nanoTime() + 2500000000L; int k = 0;
            while (System.nanoTime() < end) { Ui.run(16); if (g.dirty) p.own = g.record(); if (k++ % 7 == 0) p.look(k % 14 == 1 ? LOOKS[k / 14 % 3] : "off"); if (k % 50 == 49) g.clearFrame(); if (p.view() != null && p.view().error != null) throw new RuntimeException(p.view().error); }
            stop[0] = true; emu.join(10000); ck(!emu.isAlive() && bad[0] == null && n[0] > 300 && k > 100, "threads: " + n[0] + " pictures over " + k + " refreshes", bad[0]);
            String last = round == 0 ? "lcd" : round == 1 ? "off" : "crt"; p.look(last); int m = n[0] % 16; p.post(all[m], w, 144); p.refresh(4); int[] s = p.screen();
            Phone q = new Phone(480, 432, gfx, theme()); q.look(last); q.refresh(); q.post(all[m], w, 144); q.refresh(2); ck(differ(s, q.screen()) == 0, "threads: the last picture is up, " + last, differ(s, q.screen()));
        }
    }

    public static void main(String[] a) throws Exception {
        System.load(a[0]); Ui.thread = Thread.currentThread(); out = a[2].equals("-") ? null : new File(a[2]);
        ck(gfx.load(new File(a[1])) && gfx.ready(), "the made-up font");
        String only = a.length > 3 ? a[3] : "shapes overlays running system threads";
        if (only.contains("shapes")) {
            shape("16x9 wide", 1920, 1080, true, "square", false); shape("16x9", 1920, 1080, false, "square", false); shape("Duo wide", 1240, 1080, true, "square", false);
            shape("4x3 whole pixels", 1240, 1080, false, "square", true); shape("Konkr stretched", 960, 640, false, "stretch", false); shape("upright", 1080, 1240, true, "square", false);
        }
        if (only.contains("overlays")) overlays();
        if (only.contains("running")) running();
        if (only.contains("system")) system();
        if (only.contains("threads")) threads();
        System.out.println("view " + checks + " checks, " + fails + " failed"); System.out.flush(); Runtime.getRuntime().halt(fails > 0 ? 1 : 0);
    }
}
