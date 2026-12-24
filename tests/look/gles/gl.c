/* GLES20.java on the PC's GLES 2, for tests/look/screen_look.py: each call handed straight on, as Android's own does. Mesa, no window. */
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <jni.h>
#include <stdlib.h>
#define F(ret, name) JNIEXPORT ret JNICALL Java_android_opengl_GLES20_##name
#define E JNIEnv *e, jclass k
static void *at(JNIEnv *e, jobject b) {                /* a direct buffer from its position, as Android takes one */
    if (!b) return NULL;
    jclass c = (*e)->GetObjectClass(e, b);
    int p = (*e)->CallIntMethod(e, b, (*e)->GetMethodID(e, c, "position", "()I"));
    char *a = (*e)->GetDirectBufferAddress(e, b);
    if (!a) { (*e)->ThrowNew(e, (*e)->FindClass(e, "java/lang/IllegalArgumentException"), "must be a direct buffer"); return NULL; }
    int size = (*e)->IsInstanceOf(e, b, (*e)->FindClass(e, "java/nio/FloatBuffer")) ? 4 : 1;
    return a + p * size;
}
/* Android throws when a buffer has less left than the call reads */
static int has(JNIEnv *e, jobject b, int bytes) {
    int size = (*e)->IsInstanceOf(e, b, (*e)->FindClass(e, "java/nio/FloatBuffer")) ? 4 : 1;
    int left = (*e)->CallIntMethod(e, b, (*e)->GetMethodID(e, (*e)->GetObjectClass(e, b), "remaining", "()I")) * size;
    if (left >= bytes) return 1;
    (*e)->ThrowNew(e, (*e)->FindClass(e, "java/lang/IllegalArgumentException"), "remaining() < size");
    return 0;
}
static void put(JNIEnv *e, jintArray a, int i, int v) { jint x = v; (*e)->SetIntArrayRegion(e, a, i, 1, &x); }

F(jint, glCreateShader)(E, jint t) { return glCreateShader(t); }
F(void, glShaderSource)(E, jint s, jstring t) { const char *c = (*e)->GetStringUTFChars(e, t, 0); glShaderSource(s, 1, &c, 0); (*e)->ReleaseStringUTFChars(e, t, c); }
F(void, glCompileShader)(E, jint s) { glCompileShader(s); }
F(void, glGetShaderiv)(E, jint s, jint w, jintArray o, jint i) { GLint v = 0; glGetShaderiv(s, w, &v); put(e, o, i, v); }
F(jstring, glGetShaderInfoLog)(E, jint s) { char b[4096] = ""; glGetShaderInfoLog(s, sizeof b, 0, b); return (*e)->NewStringUTF(e, b); }
F(jint, glCreateProgram)(E) { return glCreateProgram(); }
F(void, glAttachShader)(E, jint p, jint s) { glAttachShader(p, s); }
F(void, glBindAttribLocation)(E, jint p, jint i, jstring n) { const char *c = (*e)->GetStringUTFChars(e, n, 0); glBindAttribLocation(p, i, c); (*e)->ReleaseStringUTFChars(e, n, c); }
F(void, glLinkProgram)(E, jint p) { glLinkProgram(p); }
F(void, glGetProgramiv)(E, jint p, jint w, jintArray o, jint i) { GLint v = 0; glGetProgramiv(p, w, &v); put(e, o, i, v); }
F(jstring, glGetProgramInfoLog)(E, jint p) { char b[4096] = ""; glGetProgramInfoLog(p, sizeof b, 0, b); return (*e)->NewStringUTF(e, b); }
F(void, glUseProgram)(E, jint p) { glUseProgram(p); }
F(jint, glGetUniformLocation)(E, jint p, jstring n) { const char *c = (*e)->GetStringUTFChars(e, n, 0); int r = glGetUniformLocation(p, c); (*e)->ReleaseStringUTFChars(e, n, c); return r; }
F(void, glUniform1i)(E, jint a, jint v) { glUniform1i(a, v); }
F(void, glUniform3f)(E, jint a, jfloat x, jfloat y, jfloat z) { glUniform3f(a, x, y, z); }
F(void, glUniform4f)(E, jint a, jfloat x, jfloat y, jfloat z, jfloat w) { glUniform4f(a, x, y, z, w); }
F(void, glGenBuffers)(E, jint n, jintArray o, jint i) { GLuint v = 0; glGenBuffers(1, &v); put(e, o, i, v); }
F(void, glBindBuffer)(E, jint t, jint b) { glBindBuffer(t, b); }
F(void, glBufferData)(E, jint t, jint n, jobject b, jint how) { if (has(e, b, n)) glBufferData(t, n, at(e, b), how); }
F(void, glEnableVertexAttribArray)(E, jint i) { glEnableVertexAttribArray(i); }
F(void, glVertexAttribPointer)(E, jint i, jint n, jint t, jboolean z, jint s, jint o) { glVertexAttribPointer(i, n, t, z, s, (void *)(long)o); }
F(void, glGenTextures)(E, jint n, jintArray o, jint i) { GLuint v = 0; glGenTextures(1, &v); put(e, o, i, v); }
F(void, glActiveTexture)(E, jint t) { glActiveTexture(t); }
F(void, glBindTexture)(E, jint t, jint v) { glBindTexture(t, v); }
F(void, glTexParameteri)(E, jint t, jint w, jint v) { glTexParameteri(t, w, v); }
F(void, glPixelStorei)(E, jint w, jint v) { glPixelStorei(w, v); }
F(void, glTexImage2D)(E, jint t, jint l, jint in, jint w, jint h, jint b, jint f, jint y, jobject px) { if (has(e, px, w * h * 2)) glTexImage2D(t, l, in, w, h, b, f, y, at(e, px)); }
F(void, glTexSubImage2D)(E, jint t, jint l, jint x, jint y, jint w, jint h, jint f, jint z, jobject px) { if (has(e, px, w * h * 2)) glTexSubImage2D(t, l, x, y, w, h, f, z, at(e, px)); }
F(void, glViewport)(E, jint x, jint y, jint w, jint h) { glViewport(x, y, w, h); }
F(void, glClearColor)(E, jfloat r, jfloat g, jfloat b, jfloat a) { glClearColor(r, g, b, a); }
F(void, glClear)(E, jint w) { glClear(w); }
F(void, glDrawArrays)(E, jint h, jint f, jint n) { glDrawArrays(h, f, n); }
F(jint, glGetError)(E) { return glGetError(); }

static EGLDisplay d; static EGLContext c; static EGLSurface s; static EGLConfig cfg;
F(jboolean, start)(E, jint w, jint h) {
    if (!d) {
        PFNEGLGETPLATFORMDISPLAYEXTPROC f = (void *)eglGetProcAddress("eglGetPlatformDisplayEXT");
        d = f ? f(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL) : eglGetDisplay(EGL_DEFAULT_DISPLAY);
        EGLint n = 0, want[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE };
        if (!eglInitialize(d, 0, 0) || !eglBindAPI(EGL_OPENGL_ES_API) || !eglChooseConfig(d, want, &cfg, 1, &n) || n < 1) return 0;
    }
    if (c) { eglMakeCurrent(d, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT); eglDestroyContext(d, c); eglDestroySurface(d, s); }
    EGLint size[] = { EGL_WIDTH, w, EGL_HEIGHT, h, EGL_NONE }, ver[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    s = eglCreatePbufferSurface(d, cfg, size); c = eglCreateContext(d, cfg, EGL_NO_CONTEXT, ver);
    return s && c && eglMakeCurrent(d, s, s, c);
}
F(jboolean, resize)(E, jint w, jint h) {
    EGLint size[] = { EGL_WIDTH, w, EGL_HEIGHT, h, EGL_NONE }; EGLSurface n = eglCreatePbufferSurface(d, cfg, size);
    if (!n || !eglMakeCurrent(d, n, n, c)) return 0;
    eglDestroySurface(d, s); s = n; return 1;
}
F(void, read)(E, jint w, jint h, jobject o) { glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, (*e)->GetDirectBufferAddress(e, o)); }
