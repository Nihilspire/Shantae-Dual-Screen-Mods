"""mkstub.py outdir - a GLES20 for the desktop that writes every call to a file (GlLog.out), for gfx/replay.html (Aria of Sorrow Dual's bench) to run again in WebGL. The constants are the real ones."""
import os, sys
C = dict(GL_ARRAY_BUFFER=0x8892, GL_BLEND=0x0BE2, GL_CLAMP_TO_EDGE=0x812F, GL_COLOR_ATTACHMENT0=0x8CE0, GL_COLOR_BUFFER_BIT=0x4000, GL_COMPILE_STATUS=0x8B81, GL_DEPTH_TEST=0x0B71, GL_FLOAT=0x1406,
         GL_FRAGMENT_SHADER=0x8B30, GL_FRAMEBUFFER=0x8D40, GL_FRAMEBUFFER_COMPLETE=0x8CD5, GL_LINEAR=0x2601, GL_LINK_STATUS=0x8B82, GL_NEAREST=0x2600, GL_RGBA=0x1908, GL_STATIC_DRAW=0x88E4,
         GL_TEXTURE0=0x84C0, GL_TEXTURE_2D=0x0DE1, GL_TEXTURE_MAG_FILTER=0x2800, GL_TEXTURE_MIN_FILTER=0x2801, GL_TEXTURE_WRAP_S=0x2802, GL_TEXTURE_WRAP_T=0x2803, GL_TRIANGLE_STRIP=5,
         GL_UNPACK_ALIGNMENT=0x0CF5, GL_RGB=0x1907, GL_LUMINANCE=0x1909, GL_UNSIGNED_SHORT_5_6_5=0x8363, GL_UNSIGNED_BYTE=0x1401, GL_VERTEX_SHADER=0x8B31,
         GL_DEPTH_BUFFER_BIT=0x100, GL_DYNAMIC_DRAW=0x88E8, GL_ELEMENT_ARRAY_BUFFER=0x8893, GL_LEQUAL=0x0203, GL_ONE=1, GL_ONE_MINUS_SRC_ALPHA=0x0303, GL_TRIANGLES=4, GL_UNSIGNED_SHORT=0x1403)
VOID = dict(glBlendFunc='int a, int b', glDepthFunc='int a', glDepthMask='boolean a', glDisableVertexAttribArray='int a', glDrawElements='int a, int b, int c, int d', glEnable='int a', glUniformMatrix4fv='int a, int b, boolean c, float[] d, int e', glUniform4fv='int a, int b, float[] c, int d',
            glActiveTexture='int a', glAttachShader='int a, int b', glBindAttribLocation='int a, int b, String c', glBindBuffer='int a, int b', glBindFramebuffer='int a, int b', glBindTexture='int a, int b',
            glClear='int a', glClearColor='float a, float b, float c, float d', glCompileShader='int a', glDisable='int a', glDrawArrays='int a, int b, int c', glEnableVertexAttribArray='int a',
            glFramebufferTexture2D='int a, int b, int c, int d, int e', glLinkProgram='int a', glPixelStorei='int a, int b', glShaderSource='int a, String b', glTexParameteri='int a, int b, int c',
            glUniform1i='int a, int b', glUniform1f='int a, float b', glUniform2f='int a, float b, float c', glUniform3f='int a, float b, float c, float d', glUniform4f='int a, float b, float c, float d, float e',
            glUseProgram='int a', glVertexAttribPointer='int a, int b, int c, boolean d, int e, int f', glViewport='int a, int b, int c, int d', glBufferData='int a, int b, java.nio.Buffer c, int d',
            glTexImage2D='int a, int b, int c, int d, int e, int f, int g, int h, java.nio.Buffer i', glTexSubImage2D='int a, int b, int c, int d, int e, int f, int g, int h, java.nio.Buffer i')
o = sys.argv[1]; J = '''package android.opengl;
import java.io.*; import java.nio.*; import java.util.*;
public final class GLES20 {
 public static PrintStream out; private static int next = 1; public static int live;
 static String s(Object x) { if (x == null) return "null"; if (x instanceof String) return "\\"" + ((String) x).replace("\\\\", "\\\\\\\\").replace("\\"", "\\\\\\"").replace("\\n", "\\\\n") + "\\"";
  if (x instanceof FloatBuffer) { FloatBuffer f = ((FloatBuffer) x).duplicate(); StringBuilder b = new StringBuilder("{\\"f\\":["); while (f.hasRemaining()) b.append(f.get()).append(f.hasRemaining() ? "," : ""); return b + "]}"; }
  if (x instanceof float[]) return s(FloatBuffer.wrap((float[]) x));
  if (x instanceof ShortBuffer) { ShortBuffer f = ((ShortBuffer) x).duplicate(); StringBuilder b = new StringBuilder("{\\"h\\":["); while (f.hasRemaining()) b.append(f.get() & 0xFFFF).append(f.hasRemaining() ? "," : ""); return b + "]}"; }
  if (x instanceof ByteBuffer) { ByteBuffer f = ((ByteBuffer) x).duplicate(); byte[] v = new byte[f.remaining()]; f.get(v); return "{\\"b\\":\\"" + Base64.getEncoder().encodeToString(v) + "\\"}"; } return x.toString(); }
 public static void log(String n, Object... a) { if (out == null) return; StringBuilder b = new StringBuilder("[\\"" + n + "\\""); for (Object x : a) b.append(",").append(s(x)); out.println(b + "]"); }
 static void gen(String n, int k, int[] t, int o) { live += k; for (int i = 0; i < k; i++) { t[o + i] = next++; log(n, t[o + i]); } }
 static void del(String n, int k, int[] t, int o) { live -= k; for (int i = 0; i < k; i++) log(n, t[o + i]); }
 public static void glGenTextures(int n, int[] t, int o) { gen("createTexture", n, t, o); } public static void glGenBuffers(int n, int[] t, int o) { gen("createBuffer", n, t, o); } public static void glGenFramebuffers(int n, int[] t, int o) { gen("createFramebuffer", n, t, o); }
 public static void glDeleteTextures(int n, int[] t, int o) { del("deleteTexture", n, t, o); } public static void glDeleteFramebuffers(int n, int[] t, int o) { del("deleteFramebuffer", n, t, o); }
 public static int glCreateProgram() { log("createProgram", next); return next++; } public static int glCreateShader(int t) { log("createShader", next, t); return next++; }
 public static int glGetUniformLocation(int p, String s) { log("getUniformLocation", next, p, s); return next++; }
 public static void glGetShaderiv(int a, int b, int[] r, int o) { log("getShaderParameter", a, b); r[o] = 1; } public static void glGetProgramiv(int a, int b, int[] r, int o) { log("getProgramParameter", a, b); r[o] = 1; }
 public static String glGetShaderInfoLog(int a) { return ""; } public static String glGetProgramInfoLog(int a) { return ""; } public static int glCheckFramebufferStatus(int a) { log("checkFramebufferStatus", a); return 0x8CD5; }
'''
J += ''.join(' public static final int %s = %d;\n' % kv for kv in C.items())
for n, a in VOID.items():
    chk = ''
    if n == 'glTexSubImage2D': chk = 'if (i.remaining() < e * f * (h == 0x8363 ? 2 : g == 0x1909 ? 1 : 4)) throw new IllegalArgumentException("short upload"); '
    J += ' public static void %s(%s) { %slog("%s", %s); }\n' % (n, a, chk, n[2].lower() + n[3:], ', '.join(x.split()[1] for x in a.split(', ')))
def put(p, t): p = os.path.join(o, p); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write(t)
put('android/opengl/GLES20.java', J + '}\n')
