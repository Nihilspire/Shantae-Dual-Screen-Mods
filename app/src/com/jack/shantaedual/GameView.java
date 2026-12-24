package com.jack.shantaedual;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.view.View;
import java.nio.ByteBuffer;

/** Draws the Game Boy picture, plus game-themed borders in the space left around it on wide screens. */
final class GameView extends View {
    final Object lock = new Object();
    // The emulation thread only hands over pixels (post). Bitmaps are written here on the UI thread, just before they're
    // drawn: Android's render thread reads a Bitmap on its own schedule, so writing one from the emulation thread could
    // show half a new frame. One picture per draw, oldest first, keeps the steps even while scrolling (FrameQueue).
    private final FrameQueue queue = new FrameQueue(Native.PIC_W * Native.PIC_H * 2);
    private final Bitmap[] frames = new Bitmap[3];
    private int bmpIdx;
    private Bitmap frame;
    boolean wideOn = true;
    final boolean recomp = Native.backend() == 1;
    int viewRows = 144;                 // recomp: rows of world the player asked for (VIEW SIZE)
    volatile int wantW, wantH;          // the picture that fills this view (WIDE VIEW), read by the emulation thread
    String aspect = "square";           // "square" (GB pixels are square, 10:9) or "stretch"
    boolean bezels = true, hud = true, integer = false, showStats = false;
    MainActivity host;
    volatile BezelTheme theme;
    volatile String osd = "";
    volatile long osdUntil;
    RomGfx gfx;

    private final Paint pix = new Paint(), fill = new Paint();
    private final Rect src = new Rect();
    final RectF dst = new RectF();
    private BezelTheme shaderFor;
    private BitmapShader shader;
    private final Matrix m = new Matrix();
    private int hudTick;
    private int hudHearts, hudMax, hudGems, hudLives;
    private boolean hudInGame;
    String hudArea = "", hudClock = "";

    // SCREEN LOOK (0.70): LookView, under this view, draws the picture; this leaves its place open and draws the rest over it. Null while it's off
    private volatile LookView look;
    private volatile int lookW, lookH;      // the size of the picture LookView has, 0 for none
    private int lookTick;

    GameView(Context c) {
        super(c);
        pix.setFilterBitmap(false);
        pix.setDither(false);
        setBackgroundColor(0xFF000000);
    }

    /** The emulation thread's new picture: px is w x h RGB565; pack the core's packet for the HD-2D effects, packN bytes (0: none). */
    void post(ByteBuffer px, int w, int h, ByteBuffer pack, int packN) {
        LookView l = look;
        if (l != null) {                    // only its size, and now and then a new drawing of what lies round it
            l.show(px, w, h);
            if (w != lookW || h != lookH || ++lookTick % 6 == 0) { lookW = w; lookH = h; postInvalidateOnAnimation(); }
            return;
        }
        Gfx g;
        synchronized (lock) { queue.put(px, w, h, pack, packN); g = fx; }
        if (g != null) g.kick(); else postInvalidateOnAnimation();
    }
    void clearFrame() {
        synchronized (lock) { frame = null; queue.clear(); dropShots(); lookW = lookH = 0; }
        LookView l = look;
        if (l != null) { l.look.clear(); l.requestRender(); }
        dropCards();
    }
    /** The screen look's view, or null for the plain drawing (0.70). The picture that's up goes along, so neither starts black in a paused game. */
    void setLook(LookView l) {
        LookView was = look;
        if (l == was) return;
        synchronized (lock) {
            if (l != null) {
                takePending();
                if (frame != null) {
                    int w = frame.getWidth(), h = frame.getHeight();
                    ByteBuffer b = ByteBuffer.allocateDirect(w * h * 2).order(java.nio.ByteOrder.nativeOrder());
                    frame.copyPixelsToBuffer(b);
                    l.look.clear(); l.look.put(b, w, h); lookW = w; lookH = h;
                } else { l.look.clear(); lookW = lookH = 0; }
                queue.clear();
            } else { queue.clear(); frame = null; was.look.last(queue); }
            look = l;
        }
        setBackgroundColor(l != null ? 0 : 0xFF000000);
        invalidate();
    }

    // HD-2D EFFECTS (0.68, Secret of Mana Dual 0.59's way): with one on, Gfx's thread takes the waiting pictures instead of
    // onDraw and hands each back drawn, as a hardware bitmap (a Shot); they are shown one a draw, oldest first, as the queue's are.
    private Gfx fx;                                          // under lock
    private final java.util.ArrayDeque<Gfx.Shot> shots = new java.util.ArrayDeque<Gfx.Shot>();
    private Gfx.Shot shot, shotWas;                          // on the screen; the one before, which the render thread may still read
    /** Why the effects can't run here, or "": Android before 10, or what went wrong (until the app starts again). */
    volatile String fxCant = Gfx.can() ? "" : "NEEDS ANDROID 10";
    private final Paint shotPaint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final Gfx.Host fxHost = new Gfx.Host() {
        public boolean next(Gfx.Frame f) {
            synchronized (lock) {
                FrameQueue.Slot q = queue.take();
                if (q == null) return false;
                f.w = q.w; f.h = q.h;
                q.pic.rewind(); q.pic.limit(q.w * q.h * 2); f.pic.clear(); f.pic.put(q.pic); f.pic.rewind(); q.pic.clear();
                // a packet of another size isn't this picture's: it is drawn as it is
                if (q.packN == GfxRenderer.HEAD + q.w * q.h && q.pack.getInt(4) == q.w && q.pack.getInt(8) == q.h) {
                    q.pack.rewind(); q.pack.limit(q.packN); f.pack.clear(); f.pack.put(q.pack); q.pack.clear(); f.pack.rewind(); f.plainW = 0;
                } else if (f.plainW != q.w || f.plainH != q.h) { GfxRenderer.plain(f.pack, q.w, q.h); f.plainW = q.w; f.plainH = q.h; }
                return true;
            }
        }
        public void place(int pw, int ph, RectF out) { GameView.this.place(pw, ph, out); }
        public void shot(Gfx.Shot s) {
            synchronized (lock) {
                if (fx == null || Thread.currentThread() != fx) { s.close(); return; }   // switched off meanwhile
                shots.add(s);
                while (shots.size() > 2) fx.give(shots.poll());
            }
            postInvalidateOnAnimation();
        }
        public void failed(final String why) {
            synchronized (lock) { if (Thread.currentThread() != fx) return; fxCant = why; fx = null; dropShots(); }
            if (host != null) host.effectsFailed(why);
            postInvalidateOnAnimation();
        }
    };

    /** The effects on (GfxRenderer's bits), 0 for none. UI thread. */
    void effects(int bits) {
        synchronized (lock) {
            if (bits == 0 || !fxCant.isEmpty()) { if (fx != null) { fx.finish(); fx = null; } }   // the last drawn picture stays until the core's next
            else {
                if (fx == null) { fx = new Gfx(fxHost); fx.start(); }
                fx.set(bits);
            }
        }
    }
    /** The time an effects' picture takes, in ms, or -1 with none. */
    float effectsMs() { synchronized (lock) { return fx == null ? -1 : fx.ms; } }

    private void dropShots() {
        for (Gfx.Shot s : shots) giveShot(s);
        shots.clear(); giveShot(shotWas); giveShot(shot); shot = shotWas = null;
    }
    private void giveShot(Gfx.Shot s) { if (s == null) return; if (fx != null) fx.give(s); else s.close(); }
    /** Under lock, on the UI thread: the next drawn picture. */
    private void takeShot() {
        Gfx.Shot s = shots.poll();
        if (s == null) return;
        giveShot(shotWas); shotWas = shot; shot = s;
    }
    /** Under lock, on the UI thread: the next picture into bitmaps the render thread isn't drawing from. */
    private void takePending() {
        FrameQueue.Slot q = queue.take();
        if (q == null) return;
        bmpIdx = (bmpIdx + 1) % 3;
        Bitmap b = frames[bmpIdx];
        if (b == null || b.getWidth() != q.w || b.getHeight() != q.h) b = frames[bmpIdx] = Bitmap.createBitmap(q.w, q.h, Bitmap.Config.RGB_565);
        q.pic.rewind(); b.copyPixelsFromBuffer(q.pic);
        frame = b;
        if (shot != null) dropShots();                      // the effects are off again
    }

    void layoutGame(int w, int h) { place(w, h, dst); }
    /** Where a w x h picture goes in the view, into dst (Gfx's thread asks too, with a RectF of its own). */
    private void place(int w, int h, RectF dst) {
        int W = getWidth(), H = getHeight();
        if (W <= 0 || H <= 0) return;
        int[] d = ScreenLook.place(W, H, w, h, aspect.equals("stretch"), integer);       // the same sums for both ways of drawing (0.70)
        dst.set(d[0], d[1], d[0] + d[2], d[1] + d[3]);
    }

    /** WIDE VIEW: as wide as this view's shape allows at the rows asked for, even, so whole pixels stay centred. */
    private void wantPicture() {
        int W = getWidth(), H = getHeight();
        if (W <= 0 || H <= 0) return;
        int rows = wideOn && recomp ? Math.min(viewRows, Native.PIC_H) : 144;
        int w = wideOn && !aspect.equals("stretch") ? (rows * W / H) & ~1 : 160;
        wantW = Math.max(160, Math.min(Native.PIC_W, w)); wantH = rows;
    }

    @Override protected void onDraw(Canvas c) {
        Bitmap f;
        wantPicture();
        if (look != null) {                 // SCREEN LOOK (0.70): the borders round LookView's picture, and what goes over it, sharp
            int w = lookW, h = lookH;
            if (w == 0 || h == 0) { c.drawColor(0xFF000000); return; }
            layoutGame(w, h);
            float px = dst.height() / h;
            gamePx = aspect.equals("stretch") ? Math.min(px, dst.width() / w) : px;     // the cards' game pixel, as below
            c.save();
            c.clipRect(dst, android.graphics.Region.Op.DIFFERENCE);
            drawBezels(c, px);
            c.restore();
            drawStats(c);
            drawCard(c);
            drawOsd(c);
            return;
        }
        synchronized (lock) {
            if (fx == null) takePending(); else takeShot();
            if (fx == null ? queue.waiting() : !shots.isEmpty()) postInvalidateOnAnimation();   // the next refresh has one to show as well
            f = shot != null ? shot.bmp : frame;
            if (f == null) { c.drawColor(0xFF000000); return; }
            src.set(0, 0, f.getWidth(), f.getHeight());
            int fw = shot != null ? shot.pw : f.getWidth(), fh = shot != null ? shot.ph : f.getHeight();
            layoutGame(fw, fh);
            float px = dst.height() / fh;
            // The cards' game pixel (0.64): STRETCH in a view taller than 10:9 squeezes the picture sideways, so there it's
            // the narrower of the picture's two scales (by its rows alone an upright phone's view was 65 game pixels wide,
            // 5 letters a line). Then every view is 160 game pixels wide or more. (Bezels never draw under STRETCH.)
            gamePx = aspect.equals("stretch") ? Math.min(px, dst.width() / fw) : px;
            drawBezels(c, px);
            c.drawBitmap(f, src, dst, shot == null || src.width() == Math.round(dst.width()) ? pix : shotPaint);
        }
        drawStats(c);
        drawCard(c);
        drawOsd(c);
    }

    // RetroAchievements' cards (0.61; Dual Playbook 13, Wario Land 2 Dual 0.14's): an unlock, the set loaded, offline and
    // back, one at a time for CARD_MS, at the top of the picture (Shantae's hearts and gems are at its foot): the launcher's
    // night, see-through, with a thin gold edge, the heading in lilac capitals (two lines at most beside the picture, 0.64),
    // the title in the menus' yellow (two), the description in white (three), in the game's own letters (Ra.plain: what
    // the font has; it has lower case, so RA's words keep theirs). RA's badge, or the game's icon, at the card's left, 32
    // game pixels (RA's are 64), drawn smooth. Sizes in game pixels. As wide as 236 of them where the view has the room,
    // so on a 160-wide picture (WIDE VIEW off) it reaches over the borders rather than cutting RA's words to 13 letters a
    // line. CardLayout lays it out (where a heading goes on narrower screens: its notes).
    static final long CARD_MS = 4500;
    private final java.util.ArrayDeque<String[]> cards = new java.util.ArrayDeque<String[]>();
    private String[] card;
    private CardLayout cardLayout;   // the card showing, for the view's width now (made again if that changes)
    private long cardUntil;
    private float gamePx = 1;
    private final Paint cardEdge = new Paint();
    { cardEdge.setStyle(Paint.Style.STROKE); }
    private Bitmap cardImg;
    private final RectF cardImgAt = new RectF();
    private final Paint cardImgPaint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);

    /** Any thread. At most 8 wait; more are dropped. image: a kept picture's path (Ra.imagePath), or null. */
    void showCard(String head, String title, String desc, String image) {
        String[] t = CardLayout.texts(head, title, desc);
        synchronized (cards) {
            if (cards.size() < 8) cards.add(new String[] { t[0], t[1], t[2], image });
        }
        postInvalidate();
    }
    /** The card showing now (tests), or null. */
    String[] cardNow() { return card != null && android.os.SystemClock.uptimeMillis() < cardUntil ? card : null; }
    /** Leaving the game: cards still waiting aren't shown at the next one. */
    private void dropCards() {
        synchronized (cards) { cards.clear(); }
        card = null;
        cardLayout = null;
        cardUntil = 0;
    }

    private void drawCard(Canvas c) {
        long now = android.os.SystemClock.uptimeMillis();
        if (card == null || now >= cardUntil) {
            synchronized (cards) { card = cards.poll(); }
            if (cardImg != null) { cardImg.recycle(); cardImg = null; }
            cardLayout = null;
            if (card == null) return;
            cardUntil = now + CARD_MS;
            if (card[3] != null) {   // decoded once per card; a file that won't decode: no picture
                try { cardImg = android.graphics.BitmapFactory.decodeFile(card[3]); } catch (Throwable e) { cardImg = null; }
            }
        }
        postInvalidateDelayed(cardUntil - now + 20);   // gone (or the next one up) even while no frame comes
        if (gfx == null || !gfx.ready() || dst.height() <= 0) return;
        float px = gamePx;                               // one game pixel
        float viewW = getWidth() / px;                   // the view's width in game pixels (160 or more: onDraw)
        CardLayout L = cardLayout;
        if (L == null || L.viewW != viewW) L = cardLayout = new CardLayout(card[0], card[1], card[2], cardImg != null, viewW);
        float w = L.w * px, h = L.h * px, step = CardLayout.STEP * px;
        float m = Math.min(CardLayout.MARGIN * px, (getWidth() - w) / 2f);   // a card widened for its heading: even margins
        float left = (dst.left + dst.right) / 2f - w / 2f, top = dst.top + 4 * px;
        left = Math.max(m, Math.min(left, getWidth() - m - w));
        fill.setColor(0xE0180A28);
        c.drawRect(left, top, left + w, top + h, fill);
        cardEdge.setColor(0xFFF8C048);
        cardEdge.setStrokeWidth(Math.max(1f, px));
        c.drawRect(left + px / 2, top + px / 2, left + w - px / 2, top + h - px / 2, cardEdge);
        if (cardImg != null) {
            float ix = left + CardLayout.PAD * px, iy = top + L.imgY * px, side = CardLayout.IMG * px;
            cardImgAt.set(ix, iy, ix + side, iy + side);
            c.drawBitmap(cardImg, null, cardImgAt, cardImgPaint);
        }
        float x = left + L.headX * px, y = top + CardLayout.PAD * px;
        for (String s : L.headLines) { gfx.text(c, s, x, y, px, 0xFFB070E8); y += step; }
        x = left + L.textX * px;
        for (String s : L.titleLines) { gfx.text(c, s, x, y, px, 0xFFF8E070); y += step; }
        for (String s : L.descLines) { gfx.text(c, s, x, y, px, 0xFFF8F0E0); y += step; }
    }

    private void drawStats(Canvas c) {
        if (showStats && host != null && host.emu != null) {
            float spx = Math.max(1, getHeight() / 240f);
            fill.setColor(0xB0000000);
            String st = host.emu.stats;
            c.drawRect(0, 0, (st.length() * 8 + 4) * spx, 12 * spx, fill);
            if (gfx != null && gfx.ready()) gfx.text(c, st, 2 * spx, 2 * spx, spx, 0xFF98F8B8);
        }
    }

    /** Short message centred near the top of the picture. */
    void showOsd(String text) { osd = text; osdUntil = System.currentTimeMillis() + 1500; postInvalidate(); }
    private void drawOsd(Canvas c) {
        if (System.currentTimeMillis() >= osdUntil || gfx == null || !gfx.ready()) return;
        float spx = Math.max(1, Math.round(getHeight() / 200f));
        String t = osd;
        float tw = (t.length() * 8 + 8) * spx, x = (getWidth() - tw) / 2f, y = dst.top + 12 * spx;
        fill.setColor(0xC0000000);
        c.drawRect(x, y, x + tw, y + 12 * spx, fill);
        gfx.text(c, t, x + 4 * spx, y + 2 * spx, spx, 0xFFF8D068);
        postInvalidateDelayed(200);
    }

    private void drawBezels(Canvas c, float px) {
        c.drawColor(0xFF000000);
        float W = getWidth(), H = getHeight();
        boolean space = dst.left > 2 * px || dst.top > 2 * px;
        if (!bezels || !space) return;
        BezelTheme th = theme;
        if (th != null && th.block != null) {
            if (shaderFor != th) {
                shader = new BitmapShader(th.block, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT);
                shaderFor = th;
            }
            m.reset();
            m.setScale(px, px);
            m.postTranslate(dst.left % (16 * px), dst.top % (16 * px));
            shader.setLocalMatrix(m);
            fill.setShader(shader);
            fill.setFilterBitmap(false);
            c.drawRect(0, 0, W, H, fill);
            fill.setShader(null);
            fill.setColor(0xA0000000);
            c.drawRect(0, 0, W, H, fill);
        }
        int accent = th != null ? th.accent : 0xFFE8A0F8;
        int shade = th != null ? th.shade : 0xFF4A2470;
        fill.setColor(shade);
        c.drawRect(dst.left - 4 * px, dst.top - 4 * px, dst.right + 4 * px, dst.bottom + 4 * px, fill);
        fill.setColor(accent);
        c.drawRect(dst.left - 3 * px, dst.top - 3 * px, dst.right + 3 * px, dst.bottom + 3 * px, fill);
        fill.setColor(0xFF000000);
        c.drawRect(dst.left - 1 * px, dst.top - 1 * px, dst.right + 1 * px, dst.bottom + 1 * px, fill);
        if (hud && gfx != null && gfx.ready() && dst.left > 44 * px) drawHud(c, px, accent);
    }

    /** Compact status in the side borders, used when there is no Link screen. */
    private void drawHud(Canvas c, float px, int accent) {
        if (look != null || hudTick++ % 10 == 0) readHud();     // with a look on this draws every 6th picture only
        if (!hudInGame) return;
        float lw = dst.left / px;                       // border width in GB pixels
        float lx = (dst.left - Math.min(lw - 8, 40) * px) / 2f, y = dst.top + 16 * px;
        int full = hudHearts / 4, max = (hudMax + 3) / 4;
        int perRow = 5;
        for (int i = 0; i < max; i++) {
            float hx = lx + (i % perRow) * 8 * px, hy = y + (i / perRow) * 9 * px;
            boolean on = i < full, part = i == full && hudHearts % 4 != 0;
            gfx.icon(c, on || part ? 0x0D : 0x1D, hx, hy, px, on ? 0xFFF85878 : part ? 0xFFF8A0B0 : 0xFF806878);
        }
        float gy = y + ((max + perRow - 1) / perRow) * 9 * px + 8 * px;
        gfx.icon(c, 0x0B, lx, gy, px, 0xFF78E0F8);
        gfx.text(c, three(hudGems), lx + 10 * px, gy, px, 0xFFF8F8F8);
        gfx.text(c, "x" + hudLives, lx + 10 * px, gy + 12 * px, px, 0xFFF8D068);
        float rx = dst.right + (getWidth() - dst.right) / 2f, room = (getWidth() - dst.right) / px - 4;
        String a = hudArea;
        if (a.length() * 8 > room) { int sp = a.indexOf(' '); if (sp > 0) a = a.substring(0, sp); }
        if (a.length() * 8 <= room) gfx.text(c, a, rx - a.length() * 4 * px, y, px, accent);
        if (!hudClock.isEmpty()) gfx.text(c, hudClock, rx - hudClock.length() * 4 * px, y + 14 * px, px, 0xFFC8C0D8);
    }

    private void readHud() {
        hudInGame = Gb.inGame() || Native.peek(Gb.GAME_STATE) == 5;
        hudHearts = Native.peek(Gb.HEARTS);
        hudMax = Math.min(Native.peek(Gb.MAX_HEARTS), 60);
        hudGems = Math.min(999, Gb.gems());
        hudLives = Math.min(99, Native.peek(Gb.LIVES));
        if (host != null) { hudArea = host.areaName(); hudClock = host.clockText(); }
    }

    private static String three(int v) { return v < 10 ? "00" + v : v < 100 ? "0" + v : String.valueOf(v); }
}
