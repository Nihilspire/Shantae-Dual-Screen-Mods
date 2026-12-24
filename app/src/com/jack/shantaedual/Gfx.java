package com.jack.shantaedual;

import android.graphics.Bitmap;
import android.graphics.PixelFormat;
import android.graphics.RectF;
import android.hardware.HardwareBuffer;
import android.media.Image;
import android.media.ImageReader;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES20;
import android.os.Build;
import android.util.Log;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.ConcurrentLinkedQueue;

/** HD-2D EFFECTS (0.68): the thread that draws them (GfxRenderer), Secret of Mana Dual 0.59's. It takes GameView's waiting
 *  pictures, oldest first, draws each into an ImageReader's surface at the size it has on the screen, and hands it back as a
 *  hardware bitmap, which GameView draws where its own would be: the borders, the cards and the messages stay as they are. It
 *  runs only while an effect is on; with all of them off GameView draws the core's picture as it always has. Anything that
 *  goes wrong ends it, and GameView draws the core's picture again. Android 10 on (Bitmap.wrapHardwareBuffer). */
final class Gfx extends Thread {
    /** Tallest picture drawn; a taller screen gets it enlarged. */
    static final int MAX_H = 1440, IMAGES = 6;

    /** A finished picture: pw x ph as the core gave it (GameView.layoutGame's). */
    static final class Shot {
        Bitmap bmp; Image img; HardwareBuffer buf; int pw, ph;
        void close() {
            try { img.close(); } catch (RuntimeException e) { /* its reader went first */ }
            buf.close();
            bmp.recycle();                         // 60 a second: not left to the collector
        }
    }
    interface Host {
        /** The oldest waiting picture copied into into, or false when none waits. */
        boolean next(Frame into);
        /** Where a pw x ph picture goes on the screen. */
        void place(int pw, int ph, RectF out);
        /** A finished picture (this thread). */
        void shot(Shot s);
        /** This thread. It can't go on: why. */
        void failed(String why);
    }
    static final class Frame {
        final ByteBuffer pic = ByteBuffer.allocateDirect(Native.PIC_W * Native.PIC_H * 2).order(ByteOrder.nativeOrder());
        final ByteBuffer pack = ByteBuffer.allocateDirect(PACK_BYTES).order(ByteOrder.nativeOrder());
        int w, h, plainW, plainH;                  // plain: pack holds GfxRenderer.plain's for this size
    }
    /** The core's packet at its largest (native/gfxmap.inc): 32 ints and a byte a game pixel. */
    static final int PACK_BYTES = GfxRenderer.HEAD + Native.PIC_W * Native.PIC_H;

    static boolean can() { return Build.VERSION.SDK_INT >= 29; }

    private final Host host;
    private final ConcurrentLinkedQueue<Shot> back = new ConcurrentLinkedQueue<Shot>();
    private final GfxRenderer r = new GfxRenderer();
    private final Frame f = new Frame();
    private final RectF at = new RectF();
    // under this
    private int fx;
    private boolean kick, stop;

    private EGLDisplay dpy = EGL14.EGL_NO_DISPLAY;
    private EGLContext ctx = EGL14.EGL_NO_CONTEXT;
    private EGLSurface surf = EGL14.EGL_NO_SURFACE;
    private EGLConfig cfg;
    private ImageReader reader;
    private int sw, sh;
    /** The time a picture takes here, in ms, for the FPS readout. */
    volatile float ms;

    Gfx(Host host) { super("gfx"); this.host = host; }

    synchronized void set(int fx) { this.fx = fx; }
    /** A picture waits. Any thread. */
    synchronized void kick() { kick = true; notify(); }
    /** The view is done with it. */
    void give(Shot s) { if (isAlive()) back.add(s); else s.close(); }
    synchronized void finish() { stop = true; notify(); }

    @Override public void run() {
        android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_DISPLAY);
        try { loop(); } catch (Throwable e) {
            Log.e("ShantaeDual", "effects stopped", e);
            host.failed(e.getMessage() == null ? e.toString() : e.getMessage());
        }
        try { end(); } catch (Throwable e) { Log.e("ShantaeDual", "effects' end", e); }
    }

    private void loop() {
        context();
        long last = 0;
        for (;;) {
            synchronized (this) {
                while (!kick && !stop) try { wait(); } catch (InterruptedException e) { return; }
                if (stop) return;
                kick = false;
                r.fx = fx;
            }
            while (host.next(f)) {
                for (Shot s; (s = back.poll()) != null; ) s.close();
                host.place(f.w, f.h, at);
                int w = Math.round(at.width()), h = Math.round(at.height());
                if (w <= 0 || h <= 0) continue;
                if (h > MAX_H) { w = Math.round(w * (float) MAX_H / h); h = MAX_H; }
                size(w, h);
                long t0 = System.nanoTime();
                float dt = last == 0 ? 0.016f : Math.min(0.1f, (t0 - last) / 1e9f);
                last = t0;
                r.draw(f.pack, f.pic, f.w, f.h, w, h, dt);
                GLES20.glFinish();                  // the bitmap's reader doesn't wait for the drawing: it has to be done
                if (!EGL14.eglSwapBuffers(dpy, surf)) throw new RuntimeException("eglSwapBuffers " + EGL14.eglGetError());
                Image img = null;
                for (int i = 0; i < 12 && img == null; i++) {
                    img = reader.acquireNextImage();
                    if (img == null) android.os.SystemClock.sleep(1);
                }
                if (img == null) continue;
                Shot s = new Shot();
                s.img = img; s.pw = f.w; s.ph = f.h;
                s.buf = img.getHardwareBuffer();
                s.bmp = s.buf == null ? null : Bitmap.wrapHardwareBuffer(s.buf, null);
                if (s.bmp == null) throw new RuntimeException("the picture can't be shown");
                ms += ((System.nanoTime() - t0) / 1e6f - ms) * 0.05f;
                host.shot(s);
                synchronized (this) { if (stop) return; }
            }
        }
    }

    private void context() {
        dpy = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
        int[] v = new int[2];
        if (!EGL14.eglInitialize(dpy, v, 0, v, 1)) throw new RuntimeException("eglInitialize " + EGL14.eglGetError());
        int[] want = { EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, EGL14.EGL_SURFACE_TYPE, EGL14.EGL_WINDOW_BIT,
            EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8, EGL14.EGL_ALPHA_SIZE, 8, EGL14.EGL_NONE };
        EGLConfig[] c = new EGLConfig[1];
        if (!EGL14.eglChooseConfig(dpy, want, 0, c, 0, 1, v, 0) || v[0] < 1) throw new RuntimeException("no OpenGL ES 2 on this device");
        cfg = c[0];
        ctx = EGL14.eglCreateContext(dpy, cfg, EGL14.EGL_NO_CONTEXT, new int[] { EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE }, 0);
        if (ctx == null || ctx.equals(EGL14.EGL_NO_CONTEXT)) throw new RuntimeException("no OpenGL ES 2 context " + EGL14.eglGetError());
    }

    /** The surface at this size. */
    private void size(int w, int h) {
        if (reader != null && sw == w && sh == h) return;
        boolean first = reader == null;
        drop();
        reader = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, IMAGES,
            HardwareBuffer.USAGE_GPU_SAMPLED_IMAGE | HardwareBuffer.USAGE_GPU_COLOR_OUTPUT);
        surf = EGL14.eglCreateWindowSurface(dpy, cfg, reader.getSurface(), new int[] { EGL14.EGL_NONE }, 0);
        if (surf == null || surf.equals(EGL14.EGL_NO_SURFACE)) throw new RuntimeException("eglCreateWindowSurface " + EGL14.eglGetError());
        if (!EGL14.eglMakeCurrent(dpy, surf, surf, ctx)) throw new RuntimeException("eglMakeCurrent " + EGL14.eglGetError());
        sw = w; sh = h;
        if (first) r.start();
    }

    /** The surface and its reader; a picture still on the screen keeps its own buffer. */
    private void drop() {
        if (dpy.equals(EGL14.EGL_NO_DISPLAY)) return;
        EGL14.eglMakeCurrent(dpy, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
        if (!surf.equals(EGL14.EGL_NO_SURFACE)) EGL14.eglDestroySurface(dpy, surf);
        surf = EGL14.EGL_NO_SURFACE;
        if (reader != null) reader.close();
        reader = null;
    }

    private void end() {
        drop();
        if (!ctx.equals(EGL14.EGL_NO_CONTEXT)) EGL14.eglDestroyContext(dpy, ctx);
        ctx = EGL14.EGL_NO_CONTEXT;
        for (Shot s; (s = back.poll()) != null; ) s.close();
        EGL14.eglReleaseThread();
    }
}
