package com.jack.shantaedual;

import android.opengl.GLES20;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

/** HD-2D EFFECTS (0.68): SUN RAYS, GLOW, DEPTH BLUR, LAYER DEPTH and COLOR + VIGNETTE, drawn from the game's own picture and
 *  what each of its pixels is (native/gfxmap.inc: sky, the wall behind, near things, sprites, the status bar). The passes, the
 *  helpers and the easing are Secret of Mana Dual 0.59's; the effects are made again for a game seen from the side: its
 *  shadows lie on the ground, here they fall on the wall behind. Plain OpenGL ES 2, no Android views, so tests/gfx runs this
 *  very class on the PC. Gfx.java has the thread and the surface.
 *
 *  Everything soft is worked out at the game's size or less; only FINAL runs at the screen's. The status bar and the talk
 *  boxes are taken from the picture as they are. Each set of effects has programs of its own with only its own code in them
 *  (#define): one shader holding everything has come out wrong on the Duo's Adreno before (Portrait of Ruin Dual). */
final class GfxRenderer {
    static final int RAYS = 1, GLOW = 2, BLUR = 4, DEPTH = 8, COLOR = 16;
    static final int HEAD = 32 * 4, MAGIC = 0x31474653;
    static final int FIELD = 1, TOWN = 2, NIGHT = 4, OUTSIDE = 8;

    /** The effects on (bits above). */
    int fx;

    private static final String PRE = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\nvarying vec2 vUv;\nuniform vec2 uT;\n";
    private static final String VS = "attribute vec2 aPos;\nvarying vec2 vUv;\nuniform float uFlip;\nvoid main(){ vUv = vec2(aPos.x * .5 + .5, aPos.y * uFlip * .5 + .5); gl_Position = vec4(aPos, 0., 1.); }\n";
    /** What a pixel is: 0 sky, 1 the wall behind, 1.5 scenery kept sharp, 2 near things, 3 a sprite, 4 left alone. */
    private static final String KIND = "uniform sampler2D uC;\nfloat kind(vec2 p){ return floor(texture2D(uC, p).r * 255. / 16. + .5) * .5; }\n";
    private static final String LUM = "float lum(vec3 c){ return dot(c, vec3(.30, .59, .11)); }\n";

    /** Half size: near things and sprites as coverage. */
    private static final String MASK = PRE + KIND +
        "vec4 one(vec2 p){ float k = kind(p); return vec4(k == 2. ? 1. : 0., k == 3. ? 1. : 0., 0., 1.); }\n" +
        "void main(){ vec2 h = uT * .5; gl_FragColor = (one(vUv + vec2(-h.x, -h.y)) + one(vUv + vec2(h.x, -h.y)) + one(vUv + vec2(-h.x, h.y)) + one(vUv + h)) * .25; }\n";

    /** The game's size: the picture less what is left alone (its place empty: alpha 0), with LAYER DEPTH. The light comes from
     *  the upper left, so what stands in front throws its shade down and to the right on the wall behind, never on the sky;
     *  a ledge is lit along its top and darker under it. */
    private static final String SCENE = PRE + KIND + "uniform sampler2D uA;\n#ifdef DEPTH\nuniform sampler2D uM;\nuniform float uD;\n#endif\n" +
        "void main(){ float k = kind(vUv); vec3 c = texture2D(uA, vUv).rgb; if (k == 4.) { gl_FragColor = vec4(0.); return; }\n" +
        "#ifdef DEPTH\n" +
        " if (k == 1. || k == 1.5) { float n = texture2D(uM, vUv - vec2(3.5, 4.) * uT).r, s = texture2D(uM, vUv - vec2(2.5, 2.) * uT).g;\n" +
        "  c *= mix(vec3(1.), vec3(.34, .31, .50), (1. - (1. - .62 * n) * (1. - .50 * s)) * uD); if (k == 1.) c *= mix(vec3(1.), vec3(.93, .94, .98), uD); }\n" +
        " if (k == 2.) { float up = texture2D(uM, vUv - vec2(0., 3.) * uT).r, dn = texture2D(uM, vUv + vec2(0., 3.) * uT).r; c *= 1. + uD * (.16 * smoothstep(.85, .25, up) - .22 * smoothstep(.85, .25, dn)); }\n" +
        "#endif\n gl_FragColor = vec4(c, 1.); }\n";

    /** The game's size: the sky and the wall behind alone, each weighed by being there, for DEPTH BLUR: nothing near runs into it. */
    private static final String BACK = PRE + KIND + "uniform sampler2D uA;\n" +
        "void main(){ float k = kind(vUv); gl_FragColor = k < 1.5 ? vec4(texture2D(uA, vUv).rgb, 1.) : vec4(0.); }\n";

    /** Half the source's size, alpha carried along (what isn't there weighs nothing). */
    private static final String HALF = PRE + "uniform sampler2D uA;\n" +
        "void main(){ vec2 h = uT * .5; gl_FragColor = (texture2D(uA, vUv + vec2(-h.x, -h.y)) + texture2D(uA, vUv + vec2(h.x, -h.y)) + texture2D(uA, vUv + vec2(-h.x, h.y)) + texture2D(uA, vUv + h)) * .25; }\n";
    /** One way of a Gaussian, 9 texels as 5 reads between texels. */
    private static final String SOFT = PRE + "uniform sampler2D uA;\nuniform vec2 uDir;\n" +
        "void main(){ vec2 a = uDir * 1.3846, b = uDir * 3.2308; gl_FragColor = texture2D(uA, vUv) * .22703 + (texture2D(uA, vUv + a) + texture2D(uA, vUv - a)) * .31622 + (texture2D(uA, vUv + b) + texture2D(uA, vUv - b)) * .07027; }\n";

    /** Half size: what shines. Bright against what is round it, so a white wall or a cloud's middle doesn't; sprites most (magic, gems, fire), then lamps and windows; never the sky. uK: how much of the scenery's counts (little by day in the open). */
    private static final String EMIT = PRE + KIND + LUM + "uniform sampler2D uA, uW;\nuniform float uK;\n" +
        "vec3 one(vec2 p, float r){ vec4 c = texture2D(uA, p); float k = kind(p), hi = max(c.r, max(c.g, c.b)), lo = min(c.r, min(c.g, c.b));\n" +
        " float g = k == 3. ? .62 : k == 0. ? 0. : .62 * uK, l = lum(c.rgb) * .55 + hi * .45;\n" +
        " return c.rgb * (smoothstep(.18, .60, l - r * .80) * smoothstep(.50, .86, hi) * (.60 + .40 * (hi - lo) / max(hi, .01)) * g * c.a); }\n" +
        "void main(){ vec2 h = uT * .5; vec4 w = texture2D(uW, vUv); float r = lum(w.rgb) / max(w.a, .05);\n" +
        " gl_FragColor = vec4((one(vUv + vec2(-h.x, -h.y), r) + one(vUv + vec2(h.x, -h.y), r) + one(vUv + vec2(-h.x, h.y), r) + one(vUv + h, r)) * .25, 1.); }\n";

    /** Half size: shafts of light from the upper left, fixed to the place and slowly moving by themselves, thinner where ledges stand in their way. */
    private static final String SHAFT = PRE + "uniform sampler2D uM;\nuniform vec4 uP;\nuniform float uTime;\n" +
        "float hump(float x){ float s = .5 + .5 * sin(x); return s * s * s; }\n" +
        "void main(){ vec2 g = vUv * uP.zw; float open = 0., sum = 0.;\n" +
        " for (int i = 0; i < 10; i++) { float t = float(i) + .5, w = 1. - t * .06; vec2 p = (g - vec2(4., 6.6) * t) / uP.zw; open += w * (p.y < 0. ? 1. : 1. - texture2D(uM, p).r); sum += w; }\n" +
        " open /= sum; float x = (g.x + uP.x) * .855 - (g.y + uP.y) * .518;\n" +
        " float a = hump(x * .0690 + uTime * .11) * .66 + hump(x * .1610 - uTime * .17 + 1.7) * .36 + hump(x * .0310 + uTime * .05 + 4.) * .30;\n" +
        " a *= .55 + .45 * hump(x * .0072 - uTime * .03);\n" +
        " gl_FragColor = vec4(vec3(a * (.15 + .85 * open * open) * (1. - .55 * vUv.y)), 1.); }\n";

    private static final String FINAL = PRE + KIND + LUM +
        "uniform sampler2D uA, uS;\nuniform vec2 uG;\n" +
        "#ifdef BLUR\nuniform sampler2D uB1, uB2;\nuniform float uB;\n#endif\n#ifdef GLOW\nuniform sampler2D uL1, uL2;\nuniform float uL;\n#endif\n#ifdef RAYS\nuniform sampler2D uR;\nuniform vec4 uSun;\n#endif\n#ifdef COLOR\nuniform float uV;\n#endif\n" +
        "void main(){ vec2 p = (floor(vUv * uG) + .5) / uG; float k = kind(p); if (k == 4.) { gl_FragColor = vec4(texture2D(uA, p).rgb, 1.); return; }\n" +
        " vec3 c = texture2D(uS, p).rgb;\n" +
        "#ifdef BLUR\n" +
        // the sky and the wall behind go soft, the sky more; the scene's own shade on the wall is kept
        " if (k < 1.5) { vec4 b1 = texture2D(uB1, vUv), b2 = texture2D(uB2, vUv); vec3 s1 = b1.rgb / max(b1.a, .02), s2 = b2.rgb / max(b2.a, .02);\n" +
        "  c = mix(c, k == 0. ? mix(s1, s2, .6) : mix(s1, s2, .25), uB * smoothstep(.02, .12, b1.a)); }\n" +
        "#endif\n#ifdef RAYS\n" +
        // more in the air behind than on what is near; bright pale places take less, and none reaches white
        " float r = texture2D(uR, vUv).r * uSun.a * (k >= 2. ? .55 : 1.), y0 = lum(c); r *= mix(1., .30, smoothstep(.45, .85, y0)) * smoothstep(.02, .20, y0 + .06);\n" +
        " c *= 1. + .34 * r; c = 1. - (1. - min(c, 1.)) * (1. - uSun.rgb * min(r, 1.) * .26);\n" +
        "#endif\n#ifdef GLOW\n" +
        " vec3 l = (texture2D(uL1, vUv).rgb * .50 + max(texture2D(uL2, vUv).rgb - .02, 0.) * 1.9) * uL; l /= 1. + max(l.r, max(l.g, l.b)); c = 1. - (1. - min(c, 1.)) * (1. - l);\n" +
        "#endif\n#ifdef COLOR\n" +
        " float y = lum(c), hi = max(c.r, max(c.g, c.b)), lo = min(c.r, min(c.g, c.b)); c = clamp(mix(vec3(y), c, 1. + .16 - .13 * smoothstep(.35, .85, hi - lo)), 0., 1.); c = mix(c, c * c * (3. - 2. * c), .28); c *= mix(vec3(.97, .985, 1.05), vec3(1.03, 1.01, .96), y * (1. - smoothstep(.62, .92, y) * .62));\n" +
        " vec2 q = (vUv - .5) * vec2(1.05, 1.); c *= 1. - uV * smoothstep(.16, .56, dot(q, q));\n" +
        "#endif\n gl_FragColor = vec4(clamp(c, 0., 1.), 1.); }\n";

    static final class Target { int tex, fb, w, h; }
    static final class Prog { int id; final java.util.HashMap<String, Integer> u = new java.util.HashMap<String, Integer>(); }

    private final java.util.HashMap<String, Prog> progs = new java.util.HashMap<String, Prog>();
    private Prog cur;
    private int quad, tPic, tCls, W, H;
    private Target mask, maskT, scene, back, half, soft1, soft2, softT, lit, wide, wideT, emit, emitT, glow2, glow2T, ray, rayT;
    private int madeFor;                            // the effects the targets were made for
    private float sunOn, nightOn, outOn, light, day, time;
    private boolean fresh = true;
    private int region = -1, epoch = -1;
    private static final int SEAM = 96;             // a step across no camera makes, fast-forward's either: a town's street going round, or a cut
    private int wasX, wasY, stepX, stepY;           // the last picture's place and the way it went
    private float slipX, slipY;                     // what the place has jumped by here
    private final int[] one = new int[1];

    /** A packet for a picture that came without one: all of it left as it is. It says nothing of the place (-1), so what is known of the light stays. */
    static void plain(ByteBuffer pack, int w, int h) {
        pack.order(ByteOrder.nativeOrder()); pack.clear();
        for (int i = 0; i < HEAD; i += 4) pack.putInt(i, 0);
        pack.putInt(0, MAGIC); pack.putInt(4, w); pack.putInt(8, h); pack.putInt(16, -1);
        for (int i = 0, n = w * h; i < n; i++) pack.put(HEAD + i, (byte) (8 << 4));
    }

    /** A context of ours is current, with nothing made in it yet. */
    void start() {
        progs.clear(); cur = null; none(); madeFor = 0; W = H = 0; fresh = true;
        GLES20.glDisable(GLES20.GL_BLEND); GLES20.glDisable(GLES20.GL_DEPTH_TEST);
        FloatBuffer f = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer(); f.put(new float[] { -1, -1, 1, -1, -1, 1, 1, 1 }).position(0);
        GLES20.glGenBuffers(1, one, 0); quad = one[0];
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, quad); GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, 32, f, GLES20.GL_STATIC_DRAW);
        GLES20.glEnableVertexAttribArray(0); GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, 0);
        tPic = texture(false); tCls = texture(false);
    }

    private static float unit(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }

    /** Draws a frame into the surface, vw x vh: its packet (gfxmap.inc) and its picture, w x h RGB565. dt in seconds. */
    void draw(ByteBuffer pack, ByteBuffer pic, int pw, int ph, int vw, int vh, float dt) {
        pack.order(ByteOrder.nativeOrder());
        int w = pack.getInt(4), h = pack.getInt(8), flags = pack.getInt(12), place = pack.getInt(16), mean = pack.getInt(32);
        if (pack.getInt(0) != MAGIC || w <= 0 || w != pw || h != ph) throw new IllegalStateException("packet " + w + "x" + h + " for " + pw + "x" + ph);
        boolean field = (flags & FIELD) != 0;
        int on = field ? fx : 0;                                             // the title, menus and scenes of another make: as they are

        if (field) {
            // a state loaded (REWIND's steps too): nothing to ease from; a new region is taken at once behind the game's own dark
            if (pack.getInt(28) != epoch) { epoch = pack.getInt(28); fresh = true; }
            if (place != region) { if (region < 0 || mean <= 12) fresh = true; region = place; }
            int px = pack.getInt(20), py = pack.getInt(24);
            if (fresh) slipX = slipY = stepX = stepY = 0;
            else {
                if (Math.abs(px - wasX) > SEAM) slipX += px - wasX - stepX; else stepX = px - wasX;
                if (Math.abs(py - wasY) > SEAM) slipY += py - wasY - stepY; else stepY = py - wasY;
            }
            wasX = px; wasY = py;
            float ease = fresh ? 1 : 1 - (float) Math.exp(-dt * 5), slow = fresh ? 1 : 1 - (float) Math.exp(-dt * 1.2f);
            light += (unit((mean - 14) / 50f) - light) * (fresh ? 1 : 1 - (float) Math.exp(-dt * 14));
            day += (unit((mean - 80) / 80f) - day) * slow;
            boolean out = (flags & OUTSIDE) != 0;
            sunOn += ((out ? 1 : 0) - sunOn) * ease; outOn = sunOn;
            nightOn += (((flags & NIGHT) != 0 ? 1 : 0) - nightOn) * slow;
            fresh = false;
        }
        time += dt; if (time > 628.3185f) time -= 628.3185f;                 // a hundred turns: every rate in SHAFT is so many hundredths, so nothing jumps there
        if (sunOn < .02f) on &= ~RAYS;
        float white = unit((236 - mean) / 24f), gx = wasX - slipX, gy = wasY - slipY;

        size(w, h, on);
        GLES20.glPixelStorei(GLES20.GL_UNPACK_ALIGNMENT, 1);
        pic.position(0); bind(0, tPic);
        boolean same = W == w && H == h;
        if (!same) GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGB, w, h, 0, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, pic);
        else GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, w, h, GLES20.GL_RGB, GLES20.GL_UNSIGNED_SHORT_5_6_5, pic);
        pack.position(HEAD); bind(0, tCls);
        if (!same) GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_LUMINANCE, w, h, 0, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, pack);
        else GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, w, h, GLES20.GL_LUMINANCE, GLES20.GL_UNSIGNED_BYTE, pack);
        pack.position(0); W = w; H = h;

        if ((on & (DEPTH | RAYS)) != 0) {
            use("mask", MASK, 0); tex("uC", 0, tCls); set("uT", 1f / w, 1f / h); into(mask); quad();
            soft(mask, maskT, mask, .8f);
        }
        use("scene", SCENE, on & DEPTH); tex("uC", 0, tCls); tex("uA", 1, tPic); set("uT", 1f / w, 1f / h);
        if ((on & DEPTH) != 0) { tex("uM", 2, mask.tex); set("uD", white); }
        into(scene); quad();
        if ((on & BLUR) != 0) {
            use("back", BACK, 0); tex("uC", 0, tCls); tex("uA", 1, scene.tex); into(back); quad();
            halve(back, half); soft(half, softT, soft1, .38f); soft(soft1, softT, soft2, .85f);
        }
        if ((on & GLOW) != 0) {
            halve(scene, lit); halve(lit, wide); soft(wide, wideT, wide, 1.6f); soft(wide, wideT, wide, 2f);
            use("emit", EMIT, 0); tex("uC", 0, tCls); tex("uA", 1, scene.tex); tex("uW", 2, wide.tex); set("uT", 1f / w, 1f / h); set("uK", 1f - .85f * outOn * (1 - nightOn)); into(emit); quad();
            soft(emit, emitT, emit, 1f);
            halve(emit, glow2); soft(glow2, glow2T, glow2, 1.3f);
        }
        if ((on & RAYS) != 0) {
            use("shaft", SHAFT, 0); tex("uM", 0, mask.tex); set("uP", gx, gy, w, h); set("uTime", time); into(ray); quad();
            soft(ray, rayT, ray, 1f);
        }

        use("final", FINAL, on & (RAYS | GLOW | BLUR | COLOR));
        tex("uC", 0, tCls); tex("uA", 1, tPic); tex("uS", 2, scene.tex); set("uG", w, h);
        if ((on & BLUR) != 0) { tex("uB1", 3, soft1.tex); tex("uB2", 4, soft2.tex); set("uB", .78f); }
        if ((on & GLOW) != 0) { tex("uL1", 5, emit.tex); tex("uL2", 6, glow2.tex); set("uL", 1f - .45f * day); }
        if ((on & RAYS) != 0) {
            tex("uR", 7, ray.tex); float n = nightOn;                          // the sun's warm light by day, the moon's cool and weaker one by night
            set("uSun", 1f - .38f * n, .92f - .18f * n, .68f + .32f * n, sunOn * light * white * (.95f - .40f * n));
        }
        if ((on & COLOR) != 0) set("uV", .34f * (.50f + .50f * day));
        set("uFlip", -1f);
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0); GLES20.glViewport(0, 0, vw, vh);
        quad();
    }

    // ---- the pieces

    private void none() { mask = maskT = scene = back = half = soft1 = soft2 = softT = lit = wide = wideT = emit = emitT = glow2 = glow2T = ray = rayT = null; }
    private void size(int w, int h, int on) {
        boolean same = scene != null && scene.w == w && scene.h == h;
        if (same && (on & ~madeFor) == 0) return;
        if (same) on |= madeFor;
        for (Target t : new Target[] { mask, maskT, scene, back, half, soft1, soft2, softT, lit, wide, wideT, emit, emitT, glow2, glow2T, ray, rayT }) drop(t);
        none();
        int a = (w + 1) / 2, b = (h + 1) / 2, c = (a + 1) / 2, d = (b + 1) / 2;
        scene = make(w, h, false);
        if ((on & (DEPTH | RAYS)) != 0) { mask = make(a, b, true); maskT = make(a, b, true); }
        if ((on & BLUR) != 0) { back = make(w, h, false); half = make(a, b, true); soft1 = make(a, b, true); soft2 = make(a, b, true); softT = make(a, b, true); }
        if ((on & GLOW) != 0) { lit = make(a, b, false); wide = make(c, d, true); wideT = make(c, d, true); emit = make(a, b, true); emitT = make(a, b, true); glow2 = make(c, d, true); glow2T = make(c, d, true); }
        if ((on & RAYS) != 0) { ray = make(a, b, true); rayT = make(a, b, true); }
        madeFor = on;
    }

    private void halve(Target from, Target to) { use("half", HALF, 0); tex("uA", 0, from.tex); set("uT", 1f / from.w, 1f / from.h); into(to); quad(); }
    /** from, softened both ways by s texels a step, into to (which may be from) by way of tmp. */
    private void soft(Target from, Target tmp, Target to, float s) {
        use("soft", SOFT, 0);
        tex("uA", 0, from.tex); set("uDir", s / from.w, 0); into(tmp); quad();
        tex("uA", 0, tmp.tex); set("uDir", 0, s / tmp.h); into(to); quad();
    }

    private int texture(boolean smooth) {
        GLES20.glGenTextures(1, one, 0); int t = one[0], f = smooth ? GLES20.GL_LINEAR : GLES20.GL_NEAREST;
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, t);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, f); GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, f);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE); GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        return t;
    }
    private Target make(int w, int h, boolean smooth) {
        Target t = new Target(); t.w = w; t.h = h; GLES20.glActiveTexture(GLES20.GL_TEXTURE0); t.tex = texture(smooth);
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, w, h, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null);
        GLES20.glGenFramebuffers(1, one, 0); t.fb = one[0];
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fb);
        GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, t.tex, 0);
        int s = GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER);
        if (s != GLES20.GL_FRAMEBUFFER_COMPLETE) throw new RuntimeException("framebuffer " + w + "x" + h + " " + Integer.toHexString(s));
        return t;
    }
    private void drop(Target t) {
        if (t == null) return;
        one[0] = t.tex; GLES20.glDeleteTextures(1, one, 0); one[0] = t.fb; GLES20.glDeleteFramebuffers(1, one, 0);
    }
    private void into(Target t) { GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fb); GLES20.glViewport(0, 0, t.w, t.h); set("uFlip", 1f); }
    private void quad() { GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4); }
    private void bind(int unit, int t) { GLES20.glActiveTexture(GLES20.GL_TEXTURE0 + unit); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, t); }
    private void tex(String name, int unit, int t) { bind(unit, t); GLES20.glUniform1i(at(name), unit); }
    private int at(String n) { Integer v = cur.u.get(n); if (v == null) { v = GLES20.glGetUniformLocation(cur.id, n); cur.u.put(n, v); } return v; }
    private void set(String n, float a) { GLES20.glUniform1f(at(n), a); }
    private void set(String n, float a, float b) { GLES20.glUniform2f(at(n), a, b); }
    private void set(String n, float a, float b, float c, float d) { GLES20.glUniform4f(at(n), a, b, c, d); }

    private void use(String name, String body, int on) {
        String key = name + on; Prog p = progs.get(key);
        if (p == null) {
            StringBuilder s = new StringBuilder();
            if ((on & RAYS) != 0) s.append("#define RAYS\n"); if ((on & GLOW) != 0) s.append("#define GLOW\n"); if ((on & BLUR) != 0) s.append("#define BLUR\n");
            if ((on & DEPTH) != 0) s.append("#define DEPTH\n"); if ((on & COLOR) != 0) s.append("#define COLOR\n");
            p = new Prog(); p.id = GLES20.glCreateProgram();
            GLES20.glAttachShader(p.id, shader(GLES20.GL_VERTEX_SHADER, VS, key)); GLES20.glAttachShader(p.id, shader(GLES20.GL_FRAGMENT_SHADER, s + body, key));
            GLES20.glBindAttribLocation(p.id, 0, "aPos"); GLES20.glLinkProgram(p.id);
            GLES20.glGetProgramiv(p.id, GLES20.GL_LINK_STATUS, one, 0);
            if (one[0] == 0) throw new RuntimeException(key + ": " + GLES20.glGetProgramInfoLog(p.id));
            progs.put(key, p);
        }
        cur = p; GLES20.glUseProgram(p.id);
    }
    private int shader(int type, String text, String key) {
        int s = GLES20.glCreateShader(type); GLES20.glShaderSource(s, text); GLES20.glCompileShader(s);
        GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, one, 0);
        if (one[0] == 0) throw new RuntimeException(key + ": " + GLES20.glGetShaderInfoLog(s));
        return s;
    }
}
