package com.jack.shantaedual;

import android.opengl.GLES20;
import java.io.*;
import java.nio.*;
import java.nio.file.*;

/** Runs GfxRenderer's own code over the driver's frames ("gfxpack FILE": the packet, then the picture as RGB565) and writes its GL calls for replay.html (Secret of Mana Dual's bench).
 *  GfxRun out.jsonl WxH JOB ...     a JOB is NAME:fx:settle:FILE[,FILE...]
 *  Each job's first file is drawn "settle" times (1/60 s each; the slow things ease in), the others once each, as a film; the picture is taken after the last,
 *  or with settle < 0 after every file of a film. One renderer for all jobs, as the app keeps one while the settings change. */
public class GfxRun {
    public static void main(String[] a) throws Exception {
        GLES20.out = new PrintStream(new BufferedOutputStream(new FileOutputStream(a[0]), 1 << 20));
        int vw = Integer.parseInt(a[1].split("x")[0]), vh = Integer.parseInt(a[1].split("x")[1]);
        GfxRenderer r = new GfxRenderer(); r.start();
        for (int i = 2; i < a.length; i++) {
            String[] j = a[i].split(":"); r.fx = Integer.parseInt(j[1]);
            int settle = Integer.parseInt(j[2]); boolean each = settle < 0; settle = Math.abs(settle);
            String[] f = j[3].split(",");
            for (int k = 0; k < f.length; k++) {
                byte[] b = Files.readAllBytes(Paths.get(f[k]));
                ByteBuffer all = ByteBuffer.allocateDirect(b.length).order(ByteOrder.nativeOrder()); all.put(b); all.position(0);
                int w = all.getInt(4), h = all.getInt(8), n = GfxRenderer.HEAD + w * h;
                all.limit(n); ByteBuffer pack = all.slice().order(ByteOrder.nativeOrder()); all.limit(b.length); all.position(n); ByteBuffer pic = all.slice().order(ByteOrder.nativeOrder());
                if (k == 0) pack.putInt(28, 1000 + i); else if (k > 0) pack.putInt(28, 1000 + i);      // each job starts as from a state loaded
                for (int t = 0; t < (k == 0 ? settle : 1); t++) r.draw(pack, pic, w, h, vw, vh, 1 / 60f);
                if (each || k == f.length - 1) GLES20.log("SHOT", each ? j[0] + "_" + k : j[0]);
            }
        }
        GLES20.out.close();
        System.out.println("live GL objects " + GLES20.live);
    }
}
