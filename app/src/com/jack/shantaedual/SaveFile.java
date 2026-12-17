package com.jack.shantaedual;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.text.SimpleDateFormat;
import java.util.Arrays;
import java.util.Date;
import java.util.Locale;
import java.util.zip.Inflater;

/**
 * IMPORT SAVE and EXPORT SAVE (0.65, Dual Playbook 16; Wario Land 2 Dual 0.20's, after Secret of Mana Dual's import trouble).
 * Plain Java, no Android classes: tests/save runs it on the PC.
 *
 * - **Judge a save the way the game does, never by its empty bytes** (Snes9x fills unused battery RAM with 0x60). Shantae
 *   keeps three files in its 8 KB of battery RAM, at A000, A400 and A800: the save block ($CA70-$CB3B, 204 bytes), then
 *   a 16-bit sum of those bytes, inverted, low byte first. The file screen asks 04:4CA2 about each file and keeps the
 *   answer in its file object (node +$18: 0 for a file it takes); picking a file that fails starts a new game there and
 *   writes over it (0A:4474). The game checks nothing at power-on and writes nothing until a file is picked, so booting
 *   the file (Wario Land 2's way) would take anything. {@link #gameFiles} is that check, and tests/save/verdict.py holds
 *   it against the file screen's answers on the driver. A file is taken when the game would take at least one of its files.
 * - **RetroArch can compress .srm files** (SAVERAM COMPRESSION: RZIP). Version 1 (zlib) is opened here; version 2
 *   (zstd) is named so the player can turn compression off.
 * - **Save states carry the save RAM.** CONTINUE or any state made before the import would put the old save back in
 *   memory, and the next battery write would put it over the imported file. So the import sets the old save and every
 *   state aside together, in one folder (`files/save-backups/<time>`; the newest 3 kept), a safety copy with no menu row.
 * - **Import from the launcher only:** a running game would write its own save over the new one.
 */
final class SaveFile {
    static final int SIZE = 0x2000;           // MBC5 with one 8 KB bank (header $149 = 02), as gambatte and RetroArch write it
    static final int MAX_FOOTER = 64;         // some emulators add a clock footer (48 bytes) even for cartridges without one
    static final int FILES = 3, FILE_AT = 0x400, FILE_LEN = 204;   // A000, A400, A800: $CA70-$CB3B, then the check word
    static final String DEFAULT_NAME = "Shantae (USA).srm";

    /** The file as the core takes it, or why not. */
    static final class Parsed {
        byte[] data;            // SIZE bytes, or null
        int files;              // the game's files in it, bit 0 for file 1
        String error;           // short, in the game's letters: the menu's toast is one line (28 letters at most)
        String note;            // what was done to it ("RZIP", "48 extra bytes left out"), or null
    }

    static Parsed parse(byte[] in) {
        Parsed p = new Parsed();
        if (in == null || in.length == 0) { p.error = "THE FILE IS EMPTY"; return p; }
        byte[] b = in;
        if (isRzip(in)) {
            int v = in[6] & 255;
            if (v != 1) { p.error = "TURN OFF SAVE COMPRESSION"; p.note = "RZIP version " + v + " (zstd)"; return p; }
            try { b = unrzip(in); }
            catch (Exception e) { p.error = "COMPRESSED FILE IS DAMAGED"; return p; }
            p.note = "RZIP";
        }
        if (b.length < SIZE || b.length > SIZE + MAX_FOOTER) { p.error = "NOT A SHANTAE SAVE"; p.note = b.length + " bytes"; return p; }
        if (b.length > SIZE) p.note = (p.note == null ? "" : p.note + ", ") + (b.length - SIZE) + " extra bytes left out";
        byte[] d = Arrays.copyOf(b, SIZE);
        p.files = gameFiles(d);
        if (p.files == 0) { p.error = "NO SHANTAE GAME SAVED IN IT"; return p; }
        p.data = d;
        return p;
    }

    /** The game's own check (04:4CA2, the file screen's): a file is taken when the inverted 16-bit sum of its 204 bytes
     *  is the word after them, low byte first. Bit n set: file n + 1 is taken. */
    static int gameFiles(byte[] d) {
        int mask = 0;
        for (int f = 0; f < FILES; f++) {
            int at = f * FILE_AT, sum = 0;
            if (d.length < at + FILE_LEN + 2) break;
            for (int i = 0; i < FILE_LEN; i++) sum += d[at + i] & 255;
            int want = ~sum & 0xFFFF, have = (d[at + FILE_LEN] & 255) | (d[at + FILE_LEN + 1] & 255) << 8;
            if (want == have) mask |= 1 << f;
        }
        return mask;
    }

    /** "1", "1 AND 3", "1, 2 AND 3": the game's files in a mask. */
    static String fileList(int mask) {
        StringBuilder s = new StringBuilder();
        int n = Integer.bitCount(mask), k = 0;
        for (int f = 0; f < FILES; f++) {
            if ((mask & 1 << f) == 0) continue;
            if (k > 0) s.append(k == n - 1 ? " AND " : ", ");
            s.append(f + 1); k++;
        }
        return s.toString();
    }

    static boolean isRzip(byte[] b) {
        return b.length >= 20 && b[0] == '#' && b[1] == 'R' && b[2] == 'Z' && b[3] == 'I' && b[4] == 'P' && b[5] == 'v' && b[7] == '#';
    }

    /** RetroArch's RZIP: "#RZIPv" version "#", u32 chunk size, u64 total, then (u32 length, zlib stream) chunks. */
    static byte[] unrzip(byte[] b) throws Exception {
        long total = le(b, 12, 8);
        if (total < 0 || total > 16 << 20) throw new Exception("size");
        ByteArrayOutputStream o = new ByteArrayOutputStream((int) total);
        int i = 20;
        byte[] buf = new byte[65536];
        while (i + 4 <= b.length && o.size() < total) {
            int n = (int) le(b, i, 4); i += 4;
            if (n <= 0 || i + n > b.length) throw new Exception("chunk");
            Inflater inf = new Inflater();
            inf.setInput(b, i, n);
            while (!inf.finished()) {
                int k = inf.inflate(buf);
                if (k == 0 && (inf.needsInput() || inf.needsDictionary())) throw new Exception("truncated");
                o.write(buf, 0, k);
            }
            inf.end();
            i += n;
        }
        if (o.size() != total) throw new Exception("total");
        return o.toByteArray();
    }

    private static long le(byte[] b, int at, int n) { long v = 0; for (int k = n - 1; k >= 0; k--) v = v << 8 | (b[at + k] & 255); return v; }

    /** The exported file's name: RetroArch looks for "<the ROM's name>.srm" beside its own saves. */
    static String exportName(String romName) {
        if (romName == null) return DEFAULT_NAME;
        String n = romName.trim();
        int dot = n.lastIndexOf('.');
        if (dot <= 0 || n.contains(":") || n.contains("/")) return DEFAULT_NAME;    // "msf:73883": a picker's id, not a name
        return n.substring(0, dot) + ".srm";
    }

    // ------------------------------------------------------------------ the old save and its states, set aside together

    static final String BACKUPS = "save-backups";

    /** Moves the battery save and every file in stateDir into a new folder under root; returns it (null if nothing). */
    static File setAside(File srm, File stateDir, File root, String why, long now) throws Exception {
        File[] states = stateDir.listFiles();
        boolean any = srm.exists() || (states != null && states.length > 0);
        if (!any) return null;
        File d = new File(root, new SimpleDateFormat("yyyy-MM-dd HH-mm-ss", Locale.US).format(new Date(now)) + " " + why);
        for (int k = 2; d.exists(); k++) d = new File(root, d.getName() + " " + k);
        File ds = new File(d, "states");
        if (!ds.mkdirs()) throw new Exception("no backup folder");
        if (srm.exists()) move(srm, new File(d, srm.getName()));
        if (states != null) for (File f : states) if (f.isFile()) move(f, new File(ds, f.getName()));
        return d;
    }

    /** Keeps the newest n folders. */
    static void prune(File root, int n) {
        File[] ds = root.listFiles();
        if (ds == null || ds.length <= n) return;
        Arrays.sort(ds, new java.util.Comparator<File>() { public int compare(File a, File b) { return b.getName().compareTo(a.getName()); } });
        for (int i = n; i < ds.length; i++) deleteTree(ds[i]);
    }

    /** Writes the save through a temporary file, so a failed write leaves the old one. */
    static void writeSave(File srm, byte[] data) throws Exception {
        File tmp = new File(srm.getPath() + ".tmp");
        FileOutputStream o = new FileOutputStream(tmp);
        o.write(data);
        o.getFD().sync();
        o.close();
        if (!tmp.renameTo(srm)) { srm.delete(); if (!tmp.renameTo(srm)) throw new Exception("rename"); }
    }

    static byte[] readAll(File f, int max) throws Exception {
        FileInputStream in = new FileInputStream(f);
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] buf = new byte[65536]; int n;
        while ((n = in.read(buf)) > 0) { o.write(buf, 0, n); if (o.size() > max) break; }
        in.close();
        return o.toByteArray();
    }

    private static void move(File a, File b) throws Exception {
        if (a.renameTo(b)) return;
        FileInputStream in = new FileInputStream(a); FileOutputStream o = new FileOutputStream(b);
        byte[] buf = new byte[65536]; int n;
        while ((n = in.read(buf)) > 0) o.write(buf, 0, n);
        in.close(); o.close();
        if (!a.delete()) throw new Exception("could not move " + a.getName());
    }

    static void deleteTree(File f) {
        File[] c = f.listFiles();
        if (c != null) for (File x : c) deleteTree(x);
        f.delete();
    }

    /** tests/save/verdict.py: prints each file's verdict ("path mask error") for the driver's comparison. */
    public static void main(String[] args) throws Exception {
        for (String a : args) {
            Parsed p = parse(readAll(new File(a), 1 << 20));
            System.out.println(a + " " + p.files + " " + (p.error == null ? "-" : p.error.replace(' ', '_')));
        }
    }
}
