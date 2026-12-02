package com.jack.shantaedual;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.List;

/** See dancebeattest.py. Each line in: "frames seq cel event...". Events: "S<at>:<len>:<cel>" the player holds Select from frame at
 *  for len frames, with Shantae in cel bank cel (hex) when it goes in; "M<at>" from frame at she's somewhere else. The page's dance
 *  seq is queued before frame `frames`, her cel bank then being cel (hex), as MainActivity's frame loop and queueInput do it. Each
 *  line out: the steps that would play. */
public class DanceBeatTest {
    public static void main(String[] a) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = in.readLine()) != null; ) {
            String[] w = line.trim().split("\\s+");
            if (w.length < 3) continue;
            int frames = Integer.parseInt(w[0]), celJoin = Integer.parseInt(w[2], 16), movedAt = -1;
            List<int[]> sels = new ArrayList<int[]>();
            for (int i = 3; i < w.length; i++) {
                if (w[i].startsWith("S")) { String[] p = w[i].substring(1).split(":"); sels.add(new int[] { Integer.parseInt(p[0]), Integer.parseInt(p[1]), Integer.parseInt(p[2], 16) }); }
                else if (w[i].startsWith("M")) movedAt = Integer.parseInt(w[i].substring(1));
            }
            DanceBeat beat = new DanceBeat();
            boolean selHeld = false;
            for (int f = 0; f < frames; f++) {                 // MainActivity.Emu.run, one frame
                int held = 0, cel = 0x45;
                for (int[] s : sels) if (f >= s[0] && f < s[0] + s[1]) { held = DanceBeat.SELECT; cel = s[2]; }
                long where = DanceBeat.where(0x14, 100, movedAt >= 0 && f >= movedAt ? 120 : 200);
                boolean sel = (held & DanceBeat.SELECT) != 0, selPress = sel && !selHeld;
                selHeld = sel;
                if (beat.on()) beat.check(held, where);
                if (selPress) beat.select(f, where, cel);
            }
            List<int[]> steps = new ArrayList<int[]>();
            for (String p : w[1].split(",")) { String[] kv = p.split(":"); steps.add(new int[] { Integer.parseInt(kv[0]), Integer.parseInt(kv[1]) }); }
            StringBuilder out = new StringBuilder();
            for (int[] s : beat.join(steps, frames, celJoin)) out.append(out.length() > 0 ? "," : "").append(s[0]).append(':').append(s[1]);
            System.out.println(out);
        }
    }
}
