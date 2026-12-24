package com.jack.shantaedual;

import android.opengl.GLES20;
import java.io.*;
import java.nio.*;
import java.nio.file.*;

/** Runs the app's own ScreenLook on the PC for screen_look.py, by lines on stdin:
 *  size W H (a new surface and context, as a phone gives one), kind N, stretch 0|1, integer 0|1, put FILE W H (RGB565), draw, shot FILE (RGB, top row
 *  first), clear, off FILE (the picture handed back to GameView when the look goes off). Each answers with a line. */
final class LookRun {
    public static void main(String[] a) throws Exception {
        System.load(a[0]);
        ScreenLook look = new ScreenLook(512 * 288 * 2);
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        int W = 0, H = 0;
        for (String l; (l = in.readLine()) != null; ) {
            String[] p = l.split(" ");
            String say = "ok";
            switch (p[0]) {
                case "size": W = Integer.parseInt(p[1]); H = Integer.parseInt(p[2]);
                    if (!GLES20.start(W, H)) say = "no GLES 2"; else { look.created(); look.sized(W, H); } break;
                case "kind": look.kind = ScreenLook.kindOf(p[1]); break;
                case "stretch": look.stretch = p[1].equals("1"); break;
                case "integer": look.integer = p[1].equals("1"); break;
                case "put": { byte[] b = Files.readAllBytes(Paths.get(p[1])); ByteBuffer d = ByteBuffer.allocateDirect(512 * 288 * 2).order(ByteOrder.nativeOrder()); d.put(b); d.clear();
                    look.put(d, Integer.parseInt(p[2]), Integer.parseInt(p[3])); break; }
                case "draw": say = "more " + look.draw() + " failed " + look.failed + " error " + GLES20.glGetError(); break;
                case "clear": look.clear(); break;
                case "shot": { ByteBuffer o = ByteBuffer.allocateDirect(W * H * 4); GLES20.read(W, H, o); byte[] r = new byte[W * H * 3];
                    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) for (int c = 0; c < 3; c++) r[(y * W + x) * 3 + c] = o.get(((H - 1 - y) * W + x) * 4 + c);
                    Files.write(Paths.get(p[1]), r); break; }
                case "off": { FrameQueue q = new FrameQueue(512 * 288 * 2); look.last(q); FrameQueue.Slot s = q.take();
                    if (s == null) { say = "none"; break; }
                    byte[] b = new byte[s.w * s.h * 2]; s.pic.rewind(); s.pic.get(b); Files.write(Paths.get(p[1]), b); say = s.w + " " + s.h; break; }
                default: say = "what? " + l;
            }
            System.out.println(say); System.out.flush();
        }
    }
}
