package com.jack.shantaedual;

import android.content.Context;
import android.opengl.GLSurfaceView;

import java.nio.ByteBuffer;

import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

/** SCREEN LOOK (0.70): the surface ScreenLook draws the game on, under GameView, which keeps the borders, the readings and the messages. Made the
 *  first time a look is picked, and there only while one is on. */
final class LookView extends GLSurfaceView implements GLSurfaceView.Renderer {
    final ScreenLook look = new ScreenLook(Native.PIC_W * Native.PIC_H * 2);
    private final Runnable failed;
    private boolean told;

    LookView(Context c, Runnable failed) {
        super(c);
        this.failed = failed;
        setEGLContextClientVersion(2);
        setEGLConfigChooser(8, 8, 8, 0, 0, 0);
        setPreserveEGLContextOnPause(true);
        setRenderer(this);
        setRenderMode(RENDERMODE_WHEN_DIRTY);
        setFocusable(false);
    }

    /** On the emulation thread, after a frame. */
    void show(ByteBuffer px, int w, int h) { look.put(px, w, h); requestRender(); }

    @Override public void onSurfaceCreated(GL10 g, EGLConfig c) { look.created(); }
    @Override public void onSurfaceChanged(GL10 g, int w, int h) { look.sized(w, h); }
    @Override public void onDrawFrame(GL10 g) {
        if (look.draw()) requestRender();
        if (look.failed != null && !told) {
            told = true;
            android.util.Log.e("ShantaeDual", "screen look: " + look.failed);
            CrashReport.step("screen look can't be drawn here: " + look.failed);
            post(failed);
        }
    }
}
