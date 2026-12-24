package com.jack.shantaedual;

import java.nio.ByteBuffer;

/** JNI entry points into libshantaedual.so (libretro-gambatte + glue in native/gbjni.c). */
public final class Native {
    static { System.loadLibrary("shantaedual"); }
    private Native() {}
    public static native int init(String sysDir, String saveDir);
    public static native int load(String romPath);
    public static native void unload();
    public static native void reset();
    public static native double fps();
    public static native double rate();
    /** gambatte_* core option (e.g. gambatte_gb_hwmode = GBA). */
    public static native void setOption(String key, String value);
    public static native void setOverclock(boolean on);
    /** Runs one frame; returns (w << 16 | h) when a new picture was copied into dst. */
    public static native int runFrame(int pad, ByteBuffer dst);
    public static final int WIDE_MAX = 64;
    /** Which core this library holds: 0 gambatte, 1 the static recompilation (native/recomp). */
    public static native int backend();
    /** WIDE VIEW: the size of picture to draw (the world at the original's zoom); runFrame's size follows, except on menus
     *  and one-screen rooms (160 x 144). 160 is off. Gambatte goes to 160 + 2 * WIDE_MAX wide and ignores the height. Between frames,
     *  on the emu thread. */
    public static native void view(int width, int height);
    public static final int PIC_W = 512, PIC_H = 288;
    public static native int audio(short[] out);
    /** CPU view ($0000-$FFFF, current banks), no side effects. */
    public static native int peek(int addr);
    public static native void poke(int addr, int value);
    /** Dev room warp: start the scene the game loads for map id 0x00-0x43 (between frames, on the emu thread). */
    public static native int warp(int map);
    /** "CA70:16,C39D:1" -> hex string of the bytes, in order. Addresses "w3:D042" read WRAM bank 3 directly. */
    public static native String mem(String spec);
    /** VRAM banks 0+1 (0x4000) | BG palettes 64 | OBJ palettes 64 | OAM 160 | LCDC SCY SCX WY WX |
     *  64 displayed colours RGB888 (VIDEO_LEN bytes). Same layout as the extracted *.bin assets. */
    public static native void video(byte[] out);
    public static final int VIDEO_LEN = 0x4125 + 192;
    /** First-start asset extraction into dir (see native/extract.c). Call with the ROM freshly loaded. 0 = OK. */
    public static native int extract(String dir);
    /** 0-100 while extracting, 100 when done, -1 failed / idle. */
    public static native int extractProgress();
    public static native int sramLoad(String path);
    /** Writes the battery save if it changed (or always with force). 1 = written. */
    public static native int sramSave(String path, boolean force);
    public static native int stateSave(String path);
    public static native int stateLoad(String path);

    // REWIND (0.65, native/rewind.c). Not in the recomp alpha's library: MainActivity.rewindAvailable() checks first.
    /** On or off (off frees the history), its budget in MB, a state every n frames. On the emu thread. */
    public static native void rewindSet(boolean on, int mb, int every);
    public static native void rewindEvery(int every);
    /** One step back: 1 stepped, 0 at the oldest, -1 nothing kept. The next runFrame draws it. */
    public static native int rewindStep();
    /** States held, history KB, a state's bytes, last take us, mean us, mean delta bytes, budget MB, on, last step, every. */
    public static native void rewindInfo(int[] out10);

    // HD-2D EFFECTS (0.68, native/gfxmap.inc). Not in the recomp alpha's library: MainActivity.gfxAvailable() checks first.
    /** What each pixel of the picture is, worked out with every picture or not. Between frames, on the emu thread. */
    public static native void gfxSet(boolean on);
    /** That of the last picture runFrame gave, into dst: its bytes, 0 for none. */
    public static native int gfxPack(ByteBuffer dst);

    // Crash reports (0.65, native/crashlog.c, Dual Playbook 15): the native handler writes a native crash's lines to path.
    // Not in the recomp alpha's library (MainActivity catches the missing call).
    public static native void crashInstall(String path);

    // RetroAchievements (0.61, softcore only; native/ra.c and rajni.c, driven by Ra.java). Not in the recomp alpha's
    // library: MainActivity.raAvailable() checks before any is called.
    public static native boolean raInit();
    /** secret: the password (once) or the saved token; both arrays are the caller's to wipe. */
    public static native void raLogin(byte[] user, byte[] secret, boolean isToken);
    public static native void raLogout();
    public static native void raLoad(String romPath);
    public static native void raUnload();
    public static native void raReset();
    public static native void raIdle();
    /** The next request rc_client wants sent, waiting up to waitMs: {id, url, post or null, content type or null}, or null. */
    public static native String[] raNext(int waitMs);
    /** Its answer: the HTTP status (-2 when nothing came back) and the body. */
    public static native void raReply(int id, int status, byte[] body);
    /** The next event (fields split by 0x1F), or null. */
    public static native byte[] raPoll();
    public static native byte[] raUser();
    public static native byte[] raGame();
    /** The set's achievements for the ACHIEVEMENTS page (records split by 0x1E, fields by 0x1F), empty if none. */
    public static native byte[] raList();
    /** rcheevos' own part of the User-Agent ("rcheevos/12.3"). */
    public static native String raUserAgent();
}
