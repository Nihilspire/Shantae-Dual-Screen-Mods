package com.jack.shantaedual;

import android.opengl.GLES20;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

/**
 * SCREEN LOOK (0.70; Dual Playbook 05; River King Dual's): the game's side of it. Each finished picture is drawn once through a shader: an LCD's grid, or a CRT's
 * scanlines, with or without curved glass. The menus and the Link screen have the same from assets/link/screen.js. Only while a look is on: off,
 * GameView draws as it always has. Every picture goes through it, the title and the game's menus too.
 * No Android code but GLES20, so tests/look runs this very class on the PC, and on a phone without the app. LookView is the view round it.
 */
final class ScreenLook {
    /** 0 off, 1 LCD grid, 2 CRT with curved glass, 3 CRT, flat (the pref "screen"). */
    volatile int kind;
    volatile boolean stretch, integer;            // GameView's SHAPE and INTEGER SCALE
    /** Why this device can't draw it (GameView's plain picture comes back), or null. */
    volatile String failed;

    static int kindOf(String v) { return "lcd".equals(v) ? 1 : "crt".equals(v) ? 2 : "crtflat".equals(v) ? 3 : 0; }

    private static final String HEAD = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\nvarying vec2 vUv;\n";
    // the picture's first row is its top one, so 0 is up here (screen.js turns its canvas over instead)
    private static final String VS = "attribute vec2 aPos;\nvarying vec2 vUv;\nvoid main(){ vUv = vec2(aPos.x * .5 + .5, .5 - aPos.y * .5); gl_Position = vec4(aPos, 0., 1.); }\n";
    /** screen.js's BODY to the letter, where it's explained (tests/look/screen_look.py compares them). */
    static final String BODY = "uniform sampler2D uA;\nuniform vec4 uS;\nuniform vec3 uK;\n"
            + "vec3 row(vec2 g){ float x = floor(g.x), p = g.x - x - .5, y = (floor(g.y) + .5) / uS.y; vec3 w = exp(-4.3 * vec3((p + 1.) * (p + 1.), p * p, (p - 1.) * (p - 1.)));\n"
            + " vec3 a = texture2D(uA, vec2((x - .5) / uS.x, y)).rgb, b = texture2D(uA, vec2((x + .5) / uS.x, y)).rgb, c = texture2D(uA, vec2((x + 1.5) / uS.x, y)).rgb; return (a * a * w.x + b * b * w.y + c * c * w.z) / (w.x + w.y + w.z); }\n"
            + "vec2 dark(vec2 e){ vec2 m = min(abs(e), vec2(.16667)); return sign(e) * (m - 3. * m * m); }\n"
            + "vec3 beam(vec3 c, float p){ float w = .30 + .22 * sqrt(dot(c, vec3(.3, .59, .11))); return c * exp(-p * p / (w * w)) * (.42 / w); }\n"
            + "void main(){ vec2 c = vUv * 2. - 1., b = c * (1. + uK.y * vec2(.028, .045) * c.yx * c.yx), g = (b * .5 + .5) * uS.xy, f = fract(g); vec3 d;\n"
            + " if (uK.x < 1.5) { d = texture2D(uA, vUv).rgb; d *= d; vec2 h = uS.xy / uS.zw, e = f - h * .5 * clamp((h - .2) * 10., 0., 1.), l; e -= step(.5, e); l = (dark(e + h * .5) - dark(e - h * .5)) / h;\n"
            + "  float k = 17.4 / (1. + 2.9 * h.x * h.x); vec3 s = abs(f.x - vec3(.1667, .5, .8333)); s = min(s, 1. - s); s = sqrt(k / 17.4) * exp(-s * s * k);\n"
            + "  d *= mix(vec3(1.), (.64 + .86 * s) * (1. - .38 * l.x) * (1. - .55 * l.y) * 1.17, uK.z);\n"
            + " } else { vec3 a = row(g); float p = f.y - .5, q = p < 0. ? -1. : 1.; vec3 t = beam(a, p) + beam(row(g + vec2(0., q)), p - q);\n"
            + "  float m = mod(floor(vUv.x * uS.z * .5), 3.); t *= (vec3(.78) + .52 * vec3(m < .5, m > .5 && m < 1.5, m > 1.5)) * 1.41; d = mix(a, t, uK.z);\n"
            + "  d *= 1. - .24 * clamp(dot(c, c) - .6, 0., 1.) * uK.y; vec2 o = abs(b); d *= step(max(o.x, o.y), 1.); }\n"
            + " gl_FragColor = vec4(sqrt(min(d, 1.)), 1.); }\n";

    // Pictures come from the emulation thread and are drawn on the GL one: one a draw, oldest first, as in GameView (FrameQueue)
    private final FrameQueue queue;
    private final ByteBuffer cur;                 // the picture on the screen, kept for a new GL context and for GameView when the look goes off
    private int curW, curH;
    private boolean fresh;                        // cur isn't in the texture yet
    private int prog, uS, uK, tex, texW, texH, W, H;
    private boolean checked;
    private final int[] one = new int[1];

    /** bytes: the largest picture. */
    ScreenLook(int bytes) {
        queue = new FrameQueue(bytes);
        cur = ByteBuffer.allocateDirect(bytes).order(ByteOrder.nativeOrder());
    }

    /** The next picture, w x h RGB565. Any thread. */
    synchronized void put(ByteBuffer px, int w, int h) { queue.put(px, w, h); }
    synchronized void clear() { queue.clear(); curW = curH = 0; }
    /** The newest picture there is into another queue: GameView's, when the look goes off. */
    synchronized void last(FrameQueue to) {
        while (take()) { }
        if (curW > 0) to.put(cur, curW, curH);
        fresh = true;                             // put() has moved cur's position and limit; upload() sets them again
    }
    /** The oldest waiting picture into cur; true when there's another after it. */
    private synchronized boolean take() {
        FrameQueue.Slot s = queue.take();
        if (s == null) return false;
        cur.clear(); s.pic.clear(); s.pic.limit(s.w * s.h * 2); cur.put(s.pic); s.pic.clear();
        curW = s.w; curH = s.h; fresh = true;
        return queue.waiting();
    }

    /** Where a w x h picture goes in a W x H view: left, top, width, height. GameView.layoutGame's too, so what it draws round the picture fits. */
    static int[] place(int W, int H, int w, int h, boolean stretch, boolean integer) {
        if (stretch) return new int[] { 0, 0, W, H };
        float s = Math.min(W / (float) w, H / (float) h);
        if (integer && s >= 1) s = (float) Math.floor(s);
        float gw = w * s, gh = h * s, x = (W - gw) / 2f, y = (H - gh) / 2f;
        int l = Math.round(x), t = Math.round(y);
        return new int[] { l, t, Math.round(x + gw) - l, Math.round(y + gh) - t };
    }
    /** How strong the pattern is with px screen pixels to a game pixel: whole from 3, gone at 1.5, where there's no room for it. */
    static float strength(float px) { return Math.max(0, Math.min(1, (px - 1.5f) / 1.5f)); }

    // ------------------------------------------------------------------ on the GL thread

    /** A new GL context: nothing made in the old one is there any more. */
    void created() { prog = tex = texW = texH = 0; checked = false; synchronized (this) { fresh = true; } }
    void sized(int w, int h) { W = w; H = h; }

    private int shader(int type, String src) {
        int s = GLES20.glCreateShader(type);
        GLES20.glShaderSource(s, src);
        GLES20.glCompileShader(s);
        GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, one, 0);
        if (one[0] == 0) { failed = "shader: " + GLES20.glGetShaderInfoLog(s); return 0; }
        return s;
    }

    private boolean make() {
        if (prog != 0) return true;
        int v = shader(GLES20.GL_VERTEX_SHADER, VS), f = shader(GLES20.GL_FRAGMENT_SHADER, HEAD + BODY);
        if (v == 0 || f == 0) return false;
        int p = GLES20.glCreateProgram();
        GLES20.glAttachShader(p, v);
        GLES20.glAttachShader(p, f);
        GLES20.glBindAttribLocation(p, 0, "aPos");
        GLES20.glLinkProgram(p);
        GLES20.glGetProgramiv(p, GLES20.GL_LINK_STATUS, one, 0);
        if (one[0] == 0) { failed = "link: " + GLES20.glGetProgramInfoLog(p); return false; }
        GLES20.glUseProgram(p);
        GLES20.glUniform1i(GLES20.glGetUniformLocation(p, "uA"), 0);
        uS = GLES20.glGetUniformLocation(p, "uS");
        uK = GLES20.glGetUniformLocation(p, "uK");
        FloatBuffer q = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
        q.put(new float[] { -1, -1, 1, -1, -1, 1, 1, 1 }); q.position(0);
        GLES20.glGenBuffers(1, one, 0);
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, one[0]);
        GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, 32, q, GLES20.GL_STATIC_DRAW);
        GLES20.glEnableVertexAttribArray(0);
        GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, 0);
        GLES20.glGenTextures(1, one, 0);
        tex = one[0];
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_NEAREST);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_NEAREST);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 2);
        prog = p;
        return true;
    }

    /** cur into the texture. */
    private void upload() {
        cur.position(0); cur.limit(curW * curH * 2);
        if (curW == texW && curH == texH) GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, curW, curH, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, cur);
        else GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGB, curW, curH, 0, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, cur);
        texW = curW; texH = curH; fresh = false;
    }

    /** One refresh. True when another picture is waiting for the next. */
    boolean draw() {
        boolean more = take();
        GLES20.glViewport(0, 0, W, H);
        GLES20.glClearColor(0, 0, 0, 1);
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT);
        if (failed != null || W <= 0 || H <= 0) return false;
        int w, h, k = kind;
        synchronized (this) {
            if (curW <= 0 || !make()) return more;
            if (fresh) upload();
            w = curW; h = curH;
        }
        int[] d = place(W, H, w, h, stretch, integer);
        GLES20.glViewport(d[0], H - d[1] - d[3], d[2], d[3]);
        GLES20.glUniform4f(uS, w, h, d[2], d[3]);
        GLES20.glUniform3f(uK, k > 1 ? 2 : 1, k == 2 ? 1 : 0, k == 0 ? 0 : strength(Math.min(d[2] / (float) w, d[3] / (float) h)));
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
        if (!checked) {                           // once a context: a driver that refuses any of it gets the plain picture back
            checked = true;
            int e = GLES20.glGetError();
            if (e != 0) failed = "GL error " + e;
        }
        return more;
    }
}
