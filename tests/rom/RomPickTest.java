package com.jack.shantaedual;

import java.io.*;
import java.nio.file.*;
import java.util.Arrays;

/** The picked file's check (Gb.isThisGame), on files as the picker leaves them. */
public class RomPickTest {
    static int n, bad;
    static void ck(boolean ok, String what) { n++; if (!ok) bad++; System.out.println((ok ? "ok   " : "FAIL ") + what); }
    static boolean pick(String dir, byte[] b) throws Exception {
        File f = new File(dir, "pick.tmp"); Files.write(f.toPath(), b); return Gb.isThisGame(f);
    }
    public static void main(String[] a) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(a[0]));
        ck(Gb.isThisGame(new File(a[0])), "Shantae (USA) is taken");
        ck(pick(a[1], Arrays.copyOf(rom, 0x150)), "its header alone is enough (0x150 bytes)");
        ck(!pick(a[1], Arrays.copyOf(rom, 0x14F)), "a file shorter than the header is refused");
        ck(!pick(a[1], new byte[0]), "an empty file is refused");
        ck(!pick(a[1], new byte[0x8000]), "a blank file is refused");
        byte[] o = rom.clone(); o[0x134] = 'M';
        ck(!pick(a[1], o), "another game's title is refused");
        ck(!Gb.isThisGame(new File(a[1], "none.gbc")), "a missing file is refused");
        System.out.println(n + " checks, " + bad + " failed");
        System.exit(bad == 0 ? 0 : 1);
    }
}
