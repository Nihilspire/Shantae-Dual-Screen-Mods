package android.opengl;

import java.nio.Buffer;

/** Android's GLES20, as much of it as ScreenLook uses, on the PC's own GLES 2 (gl.c, Mesa): for tests/look/screen_look.py only, never in the app. */
public final class GLES20 {
    public static final int GL_COMPILE_STATUS = 0x8B81, GL_LINK_STATUS = 0x8B82, GL_VERTEX_SHADER = 0x8B31, GL_FRAGMENT_SHADER = 0x8B30,
        GL_ARRAY_BUFFER = 0x8892, GL_STATIC_DRAW = 0x88E4, GL_FLOAT = 0x1406, GL_TEXTURE0 = 0x84C0, GL_TEXTURE_2D = 0x0DE1,
        GL_TEXTURE_MAG_FILTER = 0x2800, GL_TEXTURE_MIN_FILTER = 0x2801, GL_TEXTURE_WRAP_S = 0x2802, GL_TEXTURE_WRAP_T = 0x2803,
        GL_NEAREST = 0x2600, GL_CLAMP_TO_EDGE = 0x812F, GL_UNPACK_ALIGNMENT = 0x0CF5, GL_RGB = 0x1907, GL_UNSIGNED_SHORT_5_6_5 = 0x8363,
        GL_COLOR_BUFFER_BIT = 0x4000, GL_TRIANGLE_STRIP = 5;

    public static native int glCreateShader(int type);
    public static native void glShaderSource(int s, String src);
    public static native void glCompileShader(int s);
    public static native void glGetShaderiv(int s, int what, int[] out, int at);
    public static native String glGetShaderInfoLog(int s);
    public static native int glCreateProgram();
    public static native void glAttachShader(int p, int s);
    public static native void glBindAttribLocation(int p, int at, String name);
    public static native void glLinkProgram(int p);
    public static native void glGetProgramiv(int p, int what, int[] out, int at);
    public static native String glGetProgramInfoLog(int p);
    public static native void glUseProgram(int p);
    public static native int glGetUniformLocation(int p, String name);
    public static native void glUniform1i(int at, int v);
    public static native void glUniform3f(int at, float a, float b, float c);
    public static native void glUniform4f(int at, float a, float b, float c, float d);
    public static native void glGenBuffers(int n, int[] out, int at);
    public static native void glBindBuffer(int to, int b);
    public static native void glBufferData(int to, int bytes, Buffer data, int how);
    public static native void glEnableVertexAttribArray(int i);
    public static native void glVertexAttribPointer(int i, int n, int type, boolean norm, int stride, int offset);
    public static native void glGenTextures(int n, int[] out, int at);
    public static native void glActiveTexture(int t);
    public static native void glBindTexture(int to, int t);
    public static native void glTexParameteri(int to, int what, int v);
    public static native void glPixelStorei(int what, int v);
    public static native void glTexImage2D(int to, int level, int inner, int w, int h, int border, int format, int type, Buffer px);
    public static native void glTexSubImage2D(int to, int level, int x, int y, int w, int h, int format, int type, Buffer px);
    public static native void glViewport(int x, int y, int w, int h);
    public static native void glClearColor(float r, float g, float b, float a);
    public static native void glClear(int what);
    public static native void glDrawArrays(int how, int first, int n);
    public static native int glGetError();

    /** Not Android's: a W x H surface with a context of its own, the one before thrown away with everything in it. False when there's no GLES 2. */
    public static native boolean start(int w, int h);
    /** Not Android's: a W x H surface for the context there is, as a view gets with a new size. */
    public static native boolean resize(int w, int h);
    /** Not Android's: the surface's pixels, RGBA, the bottom row first. */
    public static native void read(int w, int h, Buffer out);
}
