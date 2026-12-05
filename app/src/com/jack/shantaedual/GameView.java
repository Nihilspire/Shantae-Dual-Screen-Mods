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

    GameView(Context c) {
        super(c);
        pix.setFilterBitmap(false);
        pix.setDither(false);
        setBackgroundColor(0xFF000000);
    }

    /** The emulation thread's new picture: px is w x h RGB565. */
    void post(ByteBuffer px, int w, int h) {
        synchronized (lock) { queue.put(px, w, h); }
        postInvalidateOnAnimation();
    }
    void clearFrame() {
        synchronized (lock) { frame = null; queue.clear(); }
        dropCards();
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
    }

    void layoutGame(int w, int h) {
        float W = getWidth(), H = getHeight();
        if (W <= 0 || H <= 0) return;
        if (aspect.equals("stretch")) { dst.set(0, 0, W, H); return; }
        float s = Math.min(W / w, H / (float) h);
        if (integer && s >= 1) s = (float) Math.floor(s);
        float gw = w * s, gh = h * s;
        float x = (W - gw) / 2f, y = (H - gh) / 2f;
        dst.set(Math.round(x), Math.round(y), Math.round(x + gw), Math.round(y + gh));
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
        synchronized (lock) {
            takePending();
            if (queue.waiting()) postInvalidateOnAnimation();   // the next refresh has one to show as well
            f = frame;
            if (f == null) { c.drawColor(0xFF000000); return; }
            src.set(0, 0, f.getWidth(), f.getHeight());
            layoutGame(f.getWidth(), f.getHeight());
            float px = dst.height() / f.getHeight();
            gamePx = px;
            drawBezels(c, px);
            c.drawBitmap(f, src, dst, pix);
        }
        drawStats(c);
        drawCard(c);
        drawOsd(c);
    }

    // RetroAchievements' cards (0.61; Dual Playbook 13, Wario Land 2 Dual 0.14's): an unlock, the set loaded, offline and
    // back, one at a time for CARD_MS, at the top of the picture (Shantae's hearts and gems are at its foot): the launcher's
    // night, see-through, with a thin gold edge, the heading in lilac capitals, the title in the menus' yellow (two lines at
    // most), the description in white (three), in the game's own letters (Ra.plain: what the font has; it has lower case,
    // so RA's words keep theirs). RA's badge, or the game's icon, at the card's left, 32 game pixels (RA's are 64), drawn
    // smooth. Sizes in game pixels. As wide as 236 of them where the view has the room, so on a 160-wide picture (WIDE VIEW
    // off) it reaches over the borders rather than cutting RA's words to 13 letters a line.
    static final long CARD_MS = 4500;
    private final java.util.ArrayDeque<String[]> cards = new java.util.ArrayDeque<String[]>();
    private String[] card;
    private long cardUntil;
    private float gamePx = 1;
    private final Paint cardEdge = new Paint();
    { cardEdge.setStyle(Paint.Style.STROKE); }
    private Bitmap cardImg;
    private final RectF cardImgAt = new RectF();
    private final Paint cardImgPaint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);

    /** Any thread. At most 8 wait; more are dropped. image: a kept picture's path (Ra.imagePath), or null. */
    void showCard(String head, String title, String desc, String image) {
        synchronized (cards) {
            if (cards.size() < 8) cards.add(new String[] { Ra.plain(head).toUpperCase(java.util.Locale.ROOT),
                    Ra.plain(title), Ra.plain(desc), image });
        }
        postInvalidate();
    }
    /** The card showing now (tests), or null. */
    String[] cardNow() { return card != null && android.os.SystemClock.uptimeMillis() < cardUntil ? card : null; }
    /** Leaving the game: cards still waiting aren't shown at the next one. */
    private void dropCards() {
        synchronized (cards) { cards.clear(); }
        card = null;
        cardUntil = 0;
    }

    /** Words to lines of at most n letters (a longer word is cut), at most max lines, the last ending "..." if cut. */
    static java.util.List<String> wrapCols(String s, int n, int max) {
        java.util.List<String> out = new java.util.ArrayList<String>();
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
        if (out.size() > max) {
            java.util.List<String> cut = new java.util.ArrayList<String>(out.subList(0, max));
            String last = cut.get(max - 1);
            if (last.length() + 3 > n) last = last.substring(0, Math.max(0, n - 3)).trim();
            cut.set(max - 1, last + "...");
            return cut;
        }
        return out;
    }

    private void drawCard(Canvas c) {
        long now = android.os.SystemClock.uptimeMillis();
        if (card == null || now >= cardUntil) {
            synchronized (cards) { card = cards.poll(); }
            if (cardImg != null) { cardImg.recycle(); cardImg = null; }
            if (card == null) return;
            cardUntil = now + CARD_MS;
            if (card[3] != null) {   // decoded once per card; a file that won't decode: no picture
                try { cardImg = android.graphics.BitmapFactory.decodeFile(card[3]); } catch (Throwable e) { cardImg = null; }
            }
        }
        postInvalidateDelayed(cardUntil - now + 20);   // gone (or the next one up) even while no frame comes
        if (gfx == null || !gfx.ready() || dst.height() <= 0) return;
        float px = gamePx;                               // one game pixel
        float w = Math.min(getWidth() - 8 * px, 236 * px), pad = 5 * px, step = 9 * px;
        float img = cardImg != null ? 32 * px : 0, gap = cardImg != null ? 5 * px : 0;
        int cols = Math.max(8, (int) ((w - 2 * pad - img - gap) / (8 * px)));
        java.util.List<String> head = wrapCols(card[0], cols, 1), title = wrapCols(card[1], cols, 2), desc = wrapCols(card[2], cols, 3);
        float th = (head.size() + title.size() + desc.size()) * step - px;
        float h = 2 * pad + Math.max(th, img);
        float left = (dst.left + dst.right) / 2f - w / 2f, top = dst.top + 4 * px;
        left = Math.max(4 * px, Math.min(left, getWidth() - 4 * px - w));
        fill.setColor(0xE0180A28);
        c.drawRect(left, top, left + w, top + h, fill);
        cardEdge.setColor(0xFFF8C048);
        cardEdge.setStrokeWidth(Math.max(1f, px));
        c.drawRect(left + px / 2, top + px / 2, left + w - px / 2, top + h - px / 2, cardEdge);
        if (cardImg != null) {
            cardImgAt.set(left + pad, top + pad, left + pad + img, top + pad + img);
            c.drawBitmap(cardImg, null, cardImgAt, cardImgPaint);
        }
        float x = left + pad + img + gap, y = top + pad;
        for (String s : head) { gfx.text(c, s, x, y, px, 0xFFB070E8); y += step; }
        for (String s : title) { gfx.text(c, s, x, y, px, 0xFFF8E070); y += step; }
        for (String s : desc) { gfx.text(c, s, x, y, px, 0xFFF8F0E0); y += step; }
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
        if (hudTick++ % 10 == 0) readHud();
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
