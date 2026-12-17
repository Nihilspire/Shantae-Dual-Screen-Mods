package com.jack.shantaedual;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.security.MessageDigest;
import java.util.Random;
import java.util.zip.Deflater;

/** tests/save (0.65, Wario Land 2 Dual 0.20's): SaveFile.java, the app's own file, on the PC's JVM. Args: the game's own
 *  new-game save (file 1), a save with files 1-3 (both made by verdict.py on the driver), a work folder. */
public class SaveFileTest {
    static int ok, bad;
    static void check(String what, boolean c) { if (c) ok++; else bad++; System.out.println((c ? "ok   " : "FAIL ") + what); }

    /** RetroArch's RZIP as its rzip_stream writes it: "#RZIPv" + version + "#", u32 chunk size, u64 size, (u32, zlib) chunks. */
    static byte[] rzip(byte[] data, int version, int chunk) {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        o.write('#'); o.write('R'); o.write('Z'); o.write('I'); o.write('P'); o.write('v'); o.write(version); o.write('#');
        le(o, chunk, 4); le(o, data.length, 8);
        for (int at = 0; at < data.length; at += chunk) {
            Deflater d = new Deflater(6);
            d.setInput(data, at, Math.min(chunk, data.length - at)); d.finish();
            byte[] buf = new byte[chunk + 1024]; int n = d.deflate(buf); d.end();
            le(o, n, 4); o.write(buf, 0, n);
        }
        return o.toByteArray();
    }
    static void le(ByteArrayOutputStream o, long v, int n) { for (int i = 0; i < n; i++) o.write((int) (v >> (8 * i)) & 255); }

    static String md5(File f) throws Exception {
        if (!f.exists()) return "none";
        MessageDigest m = MessageDigest.getInstance("MD5"); byte[] d = m.digest(SaveFile.readAll(f, 1 << 24));
        StringBuilder s = new StringBuilder(); for (byte b : d) s.append(String.format("%02x", b)); return s.toString();
    }
    static void put(File f, byte[] b) throws Exception { FileOutputStream o = new FileOutputStream(f); o.write(b); o.close(); }

    public static void main(String[] a) throws Exception {
        byte[] user = SaveFile.readAll(new File(a[0]), 1 << 20), three = SaveFile.readAll(new File(a[1]), 1 << 20);
        File w = new File(a[2]);
        check("the game's own save is 8 KB", user.length == SaveFile.SIZE && three.length == SaveFile.SIZE);

        // parse: sizes, footers, RZIP
        SaveFile.Parsed p = SaveFile.parse(user);
        check("a plain .srm is taken as it is (file 1)", p.error == null && p.note == null && p.files == 1 && java.util.Arrays.equals(p.data, user));
        p = SaveFile.parse(three);
        check("files 1, 2 and 3: " + SaveFile.fileList(p.files), p.error == null && p.files == 7);
        p = SaveFile.parse(new byte[0]);
        check("an empty file: " + p.error, "THE FILE IS EMPTY".equals(p.error));
        p = SaveFile.parse(java.util.Arrays.copyOf(user, 32768));
        check("32 KB (another game's size): " + p.error + " (" + p.note + ")", "NOT A SHANTAE SAVE".equals(p.error) && "32768 bytes".equals(p.note) && p.data == null);
        p = SaveFile.parse(new byte[4096]);
        check("4 KB: refused", "NOT A SHANTAE SAVE".equals(p.error));
        byte[] foot = java.util.Arrays.copyOf(user, SaveFile.SIZE + 48);
        p = SaveFile.parse(foot);
        check("a 48-byte clock footer is left out: " + p.note, p.error == null && java.util.Arrays.equals(p.data, user) && p.note.contains("48 extra"));
        p = SaveFile.parse(java.util.Arrays.copyOf(user, SaveFile.SIZE + 65));
        check("65 extra bytes: refused", p.error != null && p.data == null);
        byte[] rz = rzip(user, 1, 131072);
        p = SaveFile.parse(rz);
        check("RZIP v1 (RetroArch's SAVERAM COMPRESSION), " + rz.length + " bytes, unpacked: " + p.note, p.error == null && java.util.Arrays.equals(p.data, user) && "RZIP".equals(p.note));
        p = SaveFile.parse(rzip(user, 1, 4096));
        check("RZIP v1 in 4 KB chunks", p.error == null && java.util.Arrays.equals(p.data, user));
        p = SaveFile.parse(rzip(foot, 1, 131072));
        check("RZIP v1 with a footer: " + p.note, p.error == null && java.util.Arrays.equals(p.data, user) && "RZIP, 48 extra bytes left out".equals(p.note));
        p = SaveFile.parse(rzip(user, 2, 131072));
        check("RZIP v2 (zstd): " + p.error + " (" + p.note + ")", "TURN OFF SAVE COMPRESSION".equals(p.error) && p.data == null);
        byte[] cut = java.util.Arrays.copyOf(rz, rz.length - 10);
        p = SaveFile.parse(cut);
        check("RZIP cut short: " + p.error, "COMPRESSED FILE IS DAMAGED".equals(p.error));
        byte[] junk = rz.clone(); for (int i = 30; i < 60; i++) junk[i] ^= 0x5A;
        p = SaveFile.parse(junk);
        check("RZIP with damaged data: " + p.error, "COMPRESSED FILE IS DAMAGED".equals(p.error));
        byte[] ff = new byte[SaveFile.SIZE]; java.util.Arrays.fill(ff, (byte) 0xFF);
        p = SaveFile.parse(ff);
        check("never saved (all FF): " + p.error, "NO SHANTAE GAME SAVED IN IT".equals(p.error) && p.data == null);
        byte[] s60 = new byte[SaveFile.SIZE]; java.util.Arrays.fill(s60, (byte) 0x60);
        p = SaveFile.parse(s60);
        check("Snes9x's fill (all 60): refused", "NO SHANTAE GAME SAVED IN IT".equals(p.error));
        p = SaveFile.parse(new byte[SaveFile.SIZE]);
        check("all 00: refused", "NO SHANTAE GAME SAVED IN IT".equals(p.error));

        // the game's check, file by file
        byte[] two = three.clone(); two[0x400 + 17] ^= 0x10;
        check("one byte of file 2 changed: files 1 and 3", SaveFile.gameFiles(two) == 5);
        byte[] word = three.clone(); word[0x800 + 204]++;
        check("file 3's word changed: files 1 and 2", SaveFile.gameFiles(word) == 3);
        byte[] rest = user.clone(); for (int i = 0x1000; i < SaveFile.SIZE; i++) rest[i] = (byte) i;      // past the three files
        check("bytes past the files don't count", SaveFile.gameFiles(rest) == 1);
        check("file lists: 1 / 1 AND 3 / 1, 2 AND 3", SaveFile.fileList(1).equals("1") && SaveFile.fileList(5).equals("1 AND 3") && SaveFile.fileList(7).equals("1, 2 AND 3")
              && SaveFile.fileList(6).equals("2 AND 3"));

        // every message fits the menu's one-line toast (28 letters) and uses only the game's letters (MainActivity's too)
        String[] msgs = { "THE FILE IS EMPTY", "NOT A SHANTAE SAVE", "NO SHANTAE GAME SAVED IN IT", "TURN OFF SAVE COMPRESSION",
                "COMPRESSED FILE IS DAMAGED", "QUIT TO TITLE FIRST", "NO FILE PICKER", "NO SAVED GAME TO EXPORT", "COULD NOT READ FILE",
                "IMPORTED: FILES " + SaveFile.fileList(7), "COULD NOT IMPORT IT", "SAVE EXPORTED", "COULD NOT EXPORT IT",
                "CRASH REPORT NEXT TO THE ROM", "COULD NOT SAVE IT THERE", "NO FOLDER PICKER HERE" };
        boolean fit = true; String worst = "";
        for (String m : msgs) { boolean f = m.length() <= 28 && m.matches("[A-Z0-9 .,/':%!&?\"+()=<>#*-]+"); fit &= f; if (!f) worst += " [" + m + "]"; }
        check("messages fit the toast" + worst, fit);

        // the exported file's name
        check("export name from the ROM's", SaveFile.exportName("Shantae (USA).gbc").equals("Shantae (USA).srm"));
        check("export name: shantae.gbc -> shantae.srm", SaveFile.exportName("shantae.gbc").equals("shantae.srm"));
        check("export name from a picker's id (msf:73883)", SaveFile.exportName("msf:73883").equals(SaveFile.DEFAULT_NAME));
        check("export name with no ROM name", SaveFile.exportName(null).equals(SaveFile.DEFAULT_NAME) && SaveFile.exportName("rom").equals(SaveFile.DEFAULT_NAME));

        // set aside: the save and every state go together (a state holds save RAM)
        SaveFile.deleteTree(w); w.mkdirs();
        File files = new File(w, "files"), states = new File(w, "states"), root = new File(files, SaveFile.BACKUPS);
        files.mkdirs(); states.mkdirs();
        File srm = new File(files, "shantae.srm");
        byte[] old = three.clone();            // "the player's own save"
        put(srm, old);
        String[] names = { "auto.st", "auto.st.ra", "auto.png", "slot1.st", "slot1.png", "slot3.st", "quick.st" };
        Random r = new Random(1);
        for (String n : names) { byte[] b = new byte[1000 + r.nextInt(5000)]; r.nextBytes(b); put(new File(states, n), b); }
        String before = md5(srm); String[] stBefore = new String[names.length];
        for (int i = 0; i < names.length; i++) stBefore[i] = md5(new File(states, names[i]));
        long t0 = 1765200000000L;
        File aside = SaveFile.setAside(srm, states, root, "before import", t0);
        check("set aside into " + aside.getName(), aside != null && aside.getParentFile().equals(root) && aside.getName().endsWith(" before import"));
        check("the old save is gone from its place", !srm.exists());
        String[] left = states.list();
        check("no state left behind (CONTINUE can't bring the old save back)", left != null && left.length == 0);
        boolean same = md5(new File(aside, "shantae.srm")).equals(before);
        for (int i = 0; i < names.length; i++) same &= md5(new File(aside, "states/" + names[i])).equals(stBefore[i]);
        check("the save and all 7 state files kept byte for byte", same);
        SaveFile.writeSave(srm, user);
        check("the imported save written", md5(srm).equals(md5(new File(a[0]))) && !new File(srm.getPath() + ".tmp").exists());
        put(new File(states, "auto.st"), new byte[] { 1, 2, 3 });   // played a little after the import
        File second = SaveFile.setAside(srm, states, root, "before import", t0 + 60000);
        check("a second import keeps the first folder untouched", md5(new File(aside, "shantae.srm")).equals(before)
                && md5(new File(second, "shantae.srm")).equals(md5(new File(a[0]))) && new File(second, "states/auto.st").length() == 3);
        File empty = new File(w, "empty"); new File(empty, "states").mkdirs();
        check("set aside with no save and no states: nothing made", SaveFile.setAside(new File(empty, "shantae.srm"), new File(empty, "states"), new File(empty, "b"), "x", t0) == null && !new File(empty, "b").exists());
        File r2 = new File(w, "prune");
        for (int i = 0; i < 5; i++) { put(srm, user); SaveFile.setAside(srm, states, r2, "before import", t0 + i * 1000L); }
        put(srm, user); File dup = SaveFile.setAside(srm, states, r2, "before import", t0 + 4000L);
        check("same second: a new folder (" + dup.getName() + ")", dup.getName().endsWith(" 2") && r2.list().length == 6);
        SaveFile.prune(r2, 3);
        String[] kept = r2.list(); java.util.Arrays.sort(kept);
        check("prune keeps the newest 3: " + String.join(" | ", kept), kept.length == 3 && kept[2].equals(dup.getName()));

        System.out.println(ok + " ok, " + bad + " failed");
        System.exit(bad == 0 ? 0 : 1);
    }
}
