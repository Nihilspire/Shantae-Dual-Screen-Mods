package com.jack.shantaedual;

import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.view.Display;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.zip.CRC32;

public class MainActivity extends Activity {
    static final String VERSION = "0.71";
    static final String ALPHA = "0.1-alpha";   // the recomp build's own number (tools/build_recomp_apk.sh)
    static String version() { return Native.backend() == 1 ? ALPHA : VERSION; }
    static final int PICK_ROM = 1;

    SharedPreferences prefs;
    File romFile, stateDir, assetDir, sramFile;
    static final int ASSET_VERSION = 3;   // 0.28: the title theme only (menu-art snapshots gone); re-records once, clearing old files
    volatile boolean extracting;
    android.media.MediaPlayer titleMusic;
    boolean titleMusicWanted;
    final RomGfx gfx = new RomGfx();
    final Handler ui = new Handler(Looper.getMainLooper());

    DualLayout root;
    FrameLayout gamePane, linkPane;
    GameView game;
    LookView look;              // SCREEN LOOK (0.70): made the first time one is on
    private boolean lookFailed;
    TouchPadView pad;
    WebView menu, link;
    WebView v3d;                // playtest 3D view (assets/view3d), made the first time it is switched on
    volatile boolean v3dOn;
    volatile String frame3d = "";
    Presentation presentation;
    DisplayManager displays;

    Emu emu;
    volatile boolean started; // a game session exists (launcher closed at least once)
    volatile boolean menuOpen = true;    // volatile since 0.65: the Link page reads it (LinkBridge.paused) off the UI thread
    boolean linkOverlay;
    volatile int keyBits, axisBits, specialBits;
    volatile boolean ffOn;      // fast forward: the Link screen's FF button (0.26), and since 0.65 the FAST FORWARD key and combo, a toggle each
    int rebindTarget = -1;
    final Keymap keys = new Keymap();

    // ------------------------------------------------------------------ lifecycle

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        prefs = getSharedPreferences("shantaedual", MODE_PRIVATE);
        // 0.65 (Dual Playbook 15, Wario Land 2 Dual 0.17's): what went wrong last run. A trail of this run's steps; a Java or
        // native crash writes its own file; the next start makes them a report
        final boolean freshRun = CrashReport.begin(new File(getFilesDir(), "crash"), "start: Shantae Dual " + version()
                + ", pid " + android.os.Process.myPid() + ", Android " + Build.VERSION.RELEASE + " (API " + Build.VERSION.SDK_INT
                + "), " + Build.MANUFACTURER + " " + Build.MODEL);
        if (freshRun) CrashReport.installJavaHandler();
        romFile = new File(getFilesDir(), "rom.gbc");
        assetDir = new File(getFilesDir(), "gameassets");
        assetDir.mkdirs();
        sramFile = new File(getFilesDir(), "shantae.srm");
        File ext = getExternalFilesDir("states");
        stateDir = ext != null ? ext : new File(getFilesDir(), "states");
        stateDir.mkdirs();
        upgradeDefaults();
        keys.load(prefs.getString("keyBinds", ""));
        keys.loadCombos(prefs.getString("comboBinds", ""));
        gfx.load(romFile);

        CrashReport.step("loading the native library");
        try { Native.crashInstall(CrashReport.nativeFile.getAbsolutePath()); }
        catch (Throwable t) { CrashReport.step("no native crash handler in this library (the recomp alpha)"); }
        Native.init(getFilesDir().getAbsolutePath(), getFilesDir().getAbsolutePath());
        CrashReport.step("core started");
        applyCoreOptions();
        Native.setOverclock(prefs.getBoolean("overclock", true));
        rewindApply();

        root = new DualLayout(this);
        gamePane = new FrameLayout(this);
        linkPane = new FrameLayout(this);
        linkPane.setBackgroundColor(0xFF000000);
        game = new GameView(this);
        game.gfx = gfx;
        game.host = this;
        game.setFocusable(true);
        game.setFocusableInTouchMode(true);
        noFocusFrame(game);
        pad = new TouchPadView(this);
        pad.gfx = gfx;
        pad.listener = new TouchPadView.Listener() { public void onMenu() { stepBack(); } };
        menu = web("file:///android_asset/menu/index.html", new Host(), "Host");
        link = web("file:///android_asset/link/index.html", new LinkBridge(), "Native");
        gamePane.addView(game, new FrameLayout.LayoutParams(-1, -1));
        gamePane.addView(pad, new FrameLayout.LayoutParams(-1, -1));
        gamePane.addView(menu, new FrameLayout.LayoutParams(-1, -1));
        linkPane.addView(link, new FrameLayout.LayoutParams(-1, -1));
        panelArrow = new PanelArrow(this);
        noFocusFrame(panelArrow);
        panelArrow.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { setPanel(!panelOpen, true); } });
        root.addView(gamePane);
        root.addView(linkPane);
        root.addView(panelArrow);
        setContentView(root);
        applySettings();

        displays = (DisplayManager) getSystemService(Context.DISPLAY_SERVICE);
        displays.registerDisplayListener(new DisplayManager.DisplayListener() {
            public void onDisplayAdded(int id) { CrashReport.step("display " + id + " added"); updatePresentation(); }
            public void onDisplayRemoved(int id) { CrashReport.step("display " + id + " removed"); updatePresentation(); }
            public void onDisplayChanged(int id) { root.requestLayout(); }
        }, ui);
        updatePresentation();
        // touch pad AUTO, live (0.65, Dual Playbook 05 "Touch pad"): a pad connecting hides it at once, leaving brings it back
        ((android.hardware.input.InputManager) getSystemService(Context.INPUT_SERVICE)).registerInputDeviceListener(
                new android.hardware.input.InputManager.InputDeviceListener() {
                    public void onInputDeviceAdded(int id) { padsChanged(); }
                    public void onInputDeviceRemoved(int id) { padsChanged(); }
                    public void onInputDeviceChanged(int id) { padsChanged(); }
                }, ui);

        emu = new Emu();
        emu.start();
        // RetroAchievements (0.61, softcore only, Dual Playbook 13): the client, and the saved token's login if it's on.
        // Not in the recomp alpha: its library has no ra* calls, so ra stays null there and the menu has no RA rows.
        if (raAvailable()) {
            ra = new Ra(raCore, raStore, raUi, "ShantaeDual/" + VERSION + " (Android " + Build.VERSION.RELEASE + ")");
            ra.images(new File(getFilesDir(), "ra-badges"), Ra.IMAGE_BASE);   // RA's badges and the game's icon, kept
            ra.start();
            ui.post(raTick);
        }
        CrashReport.step("launcher ready: layout " + prefs.getString("layout", "second") + ", "
                + (Native.backend() == 1 ? "recomp" : "gambatte") + " core, " + displays.getDisplays().length + " display(s)");
        if (prefs.getBoolean("skipLauncher", false) && romFile.exists() && new File(stateDir, "auto.st").exists())
            ui.post(new Runnable() { public void run() { startGame(true); } });     // menu art waits for the launcher
        else ensureAssets();
        if (freshRun) checkLastRun();
    }

    // ------------------------------------------------------------------ what went wrong last run (0.65, Dual Playbook 15)
    static final int PICK_REPORT_DIR = 2;
    CrashReport.Report lastReport;

    /** Off the UI thread: the last run's report, if it ended badly; then saved beside the ROM or the player asked. */
    void checkLastRun() {
        new Thread(new Runnable() { public void run() {
            final CrashReport.Report r;
            try { r = CrashCollect.run(MainActivity.this, prefs, romFile); }
            catch (Throwable t) { CrashReport.step("the last run's report failed", t); return; }
            if (r == null) return;
            CrashReport.step("last run's report: " + r.fileName + " (" + r.headline + ")");
            ui.postDelayed(new Runnable() { public void run() { onCrashReport(r); } }, 700);
        } }, "crash-report").start();
    }

    void onCrashReport(CrashReport.Report r) {
        if (isFinishing()) return;
        lastReport = r;
        Uri tree = reportTree();
        if (tree != null) {
            String err = saveBesideRom(tree, r);
            if (err == null) { evalMenu("window.toast&&toast('CRASH REPORT NEXT TO THE ROM')"); return; }
            CrashReport.step("report not saved beside the ROM: " + err);
        }
        showCrashDialog(r);
    }

    void showCrashDialog(final CrashReport.Report r) {
        String where = r.saved != null ? "Android/data/" + getPackageName() + "/files/reports" : "the app's own storage";
        try {
            android.app.AlertDialog d = new android.app.AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                    .setTitle("Shantae Dual closed unexpectedly")
                    .setMessage("Last time, the app stopped: " + r.headline + ".\n\nA report of what went wrong is saved in "
                            + where + ".\n\nSave a copy next to your ROM, where it's easy to find and send? Pick the folder "
                            + "your ROM is in; later reports will go there by themselves.")
                    .setPositiveButton("Save next to ROM", new android.content.DialogInterface.OnClickListener() {
                        public void onClick(android.content.DialogInterface di, int w) { pickReportFolder(); }
                    })
                    .setNegativeButton("Not now", null)
                    .create();
            d.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() {
                public void onDismiss(android.content.DialogInterface di) { immersive(); if (menuOpen) menu.requestFocus(); else game.requestFocus(); }
            });
            d.show();
        } catch (Exception e) { CrashReport.step("crash dialog not shown", e); }
    }

    void pickReportFolder() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        String rom = prefs.getString("romUri", null);
        if (rom != null && Build.VERSION.SDK_INT >= 26) i.putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, Uri.parse(rom));
        try { startActivityForResult(i, PICK_REPORT_DIR); }
        catch (Exception e) {
            CrashReport.step("no folder picker", e);
            evalMenu("window.toast&&toast('NO FOLDER PICKER HERE')");
        }
    }

    /** The folder the player picked for reports, while the app may still write there. */
    Uri reportTree() {
        String s = prefs.getString("reportTree", null);
        if (s == null) return null;
        Uri u = Uri.parse(s);
        for (android.content.UriPermission p : getContentResolver().getPersistedUriPermissions())
            if (p.getUri().equals(u) && p.isWritePermission()) return u;
        prefs.edit().remove("reportTree").apply();
        return null;
    }

    /** Null when written. */
    String saveBesideRom(Uri tree, CrashReport.Report r) {
        try {
            android.content.ContentResolver cr = getContentResolver();
            Uri dir = android.provider.DocumentsContract.buildDocumentUriUsingTree(tree, android.provider.DocumentsContract.getTreeDocumentId(tree));
            Uri f = android.provider.DocumentsContract.createDocument(cr, dir, "text/plain", r.fileName);
            if (f == null) return "the folder refused a new file";
            OutputStream o = cr.openOutputStream(f);
            if (o == null) return "the new file can't be written";
            o.write(r.text.getBytes("UTF-8"));
            o.close();
            CrashReport.step("report saved beside the ROM");
            return null;
        } catch (Exception e) { return e.toString(); }
    }

    /** Android frames the view that gets key focus while it isn't in touch mode (this theme: a thin green line), and the frame stays until the
     *  focus moves on. The game keeps the focus for good, so the line stayed round the whole screen until the app was restarted. */
    private static void noFocusFrame(View v) {
        if (Build.VERSION.SDK_INT >= 26) v.setDefaultFocusHighlightEnabled(false);
    }

    private WebView web(String url, Object bridge, String name) {
        WebView w = new WebView(this);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        w.setBackgroundColor(0xFF000000);
        w.setWebViewClient(new WebViewClient());
        w.setWebChromeClient(new WebChromeClient() {
            int errs;
            @Override public boolean onConsoleMessage(android.webkit.ConsoleMessage m) {      // 0.65: page errors in the crash trail
                if (m.messageLevel() == android.webkit.ConsoleMessage.MessageLevel.ERROR && errs++ < 30)
                    CrashReport.step("page error: " + m.message() + " (" + m.sourceId() + ":" + m.lineNumber() + ")");
                return false;
            }
        });
        w.setVerticalScrollBarEnabled(false);
        w.setFocusable(false);                    // controller focus lock: taps never move key focus here
        w.setFocusableInTouchMode(false);
        noFocusFrame(w);
        w.setHorizontalScrollBarEnabled(false);
        w.addJavascriptInterface(bridge, name);
        w.loadUrl(url);
        return w;
    }

    @Override protected void onResume() {
        super.onResume();
        if (look != null) look.onResume();
        CrashReport.step(CrashReport.FG);
        resumed = true;
        immersive();
        if (started && !menuOpen) emu.setPaused(false);
        if (menuOpen && !started) evalMenu("window.musicStart&&musicStart()");
        if (!started && !extracting && !assetsReady()) ensureAssets();
    }

    @Override protected void onPause() {
        super.onPause();
        if (look != null) look.onPause();
        CrashReport.step(CrashReport.BG);
        resumed = false;
        letGo();                                   // a key's up may never come
        emu.setPaused(true);
        evalMenu("window.musicStop&&musicStop()");
        if (started) emu.call(new Runnable() { public void run() { saveSlot("auto"); saveSram(true); } }, 1500);
        playTitleMusic(false);
    }

    @Override protected void onDestroy() {
        CrashReport.step(CrashReport.CLOSED);
        if (presentation != null) presentation.dismiss();
        if (titleMusic != null) { titleMusic.release(); titleMusic = null; }
        emu.quit();
        game.effects(0);
        super.onDestroy();
    }

    @Override public void onWindowFocusChanged(boolean f) {
        super.onWindowFocusChanged(f);
        if (f) { immersive(); (menuOpen ? menu : game).requestFocus(); }
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        root.requestLayout();
        evalLink("window.onLayout&&onLayout()");
    }

    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    // ------------------------------------------------------------------ game control

    void startGame(final boolean cont) {
        CrashReport.step((cont ? "CONTINUE" : "START GAME") + " pressed" + (!romFile.exists() ? " (no ROM)" : extracting ? " (still recording)" : ""));
        if (!romFile.exists() || extracting) return;
        playTitleMusic(false);
        emu.call(new Runnable() { public void run() {
            CrashReport.step("loading the ROM");
            int lr = Native.load(romFile.getAbsolutePath());
            CrashReport.step("ROM loaded: " + (lr == 0 ? "ok" : "FAILED " + lr));
            if (lr != 0) return;
            CrashReport.step("battery save: " + Native.sramLoad(sramFile.getAbsolutePath()));   // the game's own battery save
            emu.newSession();
            devUsed = codeHearts || codeGems;
            File auto = new File(stateDir, "auto.st");
            if (cont && auto.exists()) CrashReport.step("CONTINUE's state loaded: " + Native.stateLoad(auto.getAbsolutePath()));
            CrashReport.step("game running, waiting for its first picture");
        } }, 4000);
        started = true;
        // RetroAchievements (0.61): logged in and the set asked for; a game from the title starts its progress again, a state
        // brings back its own as it loads (gbjni.c, "<state>.ra")
        if (ra != null) ra.gameStart(romFile.getAbsolutePath(), romKey(), !(cont && new File(stateDir, "auto.st").exists()), "");
        closeMenu();
        evalLink("window.onSession&&onSession()");
    }

    void openMenu() {
        if (menuOpen) return;
        CrashReport.step("pause menu opened");
        dropFull();                 // the end card's signing field is above the menu (0.67), and so is the panel
        setPanel(false, false);
        letGo();                    // 0.65: nothing stays held (REWIND, the COMBO KEY) under the menu
        emu.setPaused(true);
        menuOpen = true;
        syncPanel();
        menu.setVisibility(View.VISIBLE);
        menu.requestFocus();
        evalMenu("window.show&&show('pause')");
    }

    void closeMenu() {
        CrashReport.step("menu closed");
        menuOpen = false;
        menu.setVisibility(View.GONE);
        evalMenu("window.musicStop&&musicStop()");
        game.requestFocus();
        if (started) { emu.setPaused(false); if (ra != null) ra.resumed(); }
        syncPanel();
    }

    // ------------------------------------------------------------------ SINGLE SCREEN (0.42, after Xenogears Dual's panel)
    // The game fills the window and WIDE VIEW fills its sides. Link's page sits just past the right edge, still running, so its map and
    // bestiary keep up; the arrow slides it in over the game. The game keeps running under it, and its controller input stays with the game.
    PanelArrow panelArrow;
    boolean panelOpen;
    private float panelT;                       // 0 shut .. 1 open
    private android.animation.ValueAnimator panelAnim;

    boolean singleScreen() { return prefs.getString("layout", "second").equals("single"); }

    /** 0.65 (Dual Playbook 05, Wario Land 2 Dual 0.21's): the panel is the small signed end card (link.js setCompact),
     *  a box at the right edge beside the arrow (DualLayout, PanelGeom.compactW/H), not the full panel. */
    volatile boolean panelCompact;

    void setPanelCompact(boolean on) {
        boolean v = on && singleScreen() && panelOpen;
        if (panelCompact == v && !panelFull) return;
        panelCompact = v;
        panelFull = false;                         // SAVE on the signing field: from the whole screen to the box in one step (0.67)
        CrashReport.step("end card " + (v ? "small (signed)" : "full size"));
        syncPanel();
        root.requestLayout();
    }

    /** 0.67 (Dual Playbook 05 "Tap to sign: the field fills the screen", after Portrait of Ruin Dual 0.57-0.59): while the end
     *  card's signing field is open the Link page has the whole of the screen it's on (DualLayout), in every layout; the game
     *  and the credits run on under it. The page asks (link.js setFull). Its flag is set on a second display too, where the page
     *  already fills the screen, so that Back folds the field there as well. */
    volatile boolean panelFull;

    void setPanelFull(boolean on) {
        if (on && !started) return;                // the launcher: a card kept past its ending is signed in the page's own place, beside the menu
        if (on && (menuOpen || !linkVisibleSomewhere())) { evalLink("window.onPadShut&&onPadShut()"); return; }   // the menu or a shut panel came first
        if (panelFull == on) return;
        panelFull = on;
        CrashReport.step("end card's signing field " + (on ? "open" : "shut"));
        if (on && singleScreen()) {                // tapped while the panel was still sliding in
            if (panelAnim != null) { panelAnim.cancel(); panelAnim = null; }
            panelT = 1;
        }
        syncPanel();
        root.requestLayout();
    }

    /** The app folds the signing field: the page shows the card again, the ink kept (link.js onPadShut). */
    void dropFull() {
        if (!panelFull) return;
        panelFull = false;
        CrashReport.step("end card's signing field folded by the app");
        syncPanel();
        root.requestLayout();
        evalLink("window.onPadShut&&onPadShut()");
    }

    /** From DualLayout, after a layout pass: the screen the signing field was on has gone (a display unplugged, a Duo no longer
     *  spanned). Posted, as it asks for another pass. */
    final Runnable foldGone = new Runnable() { public void run() { if (panelFull && !linkVisibleSomewhere()) dropFull(); } };

    /** Back, PAUSE MENU, SELECT + START and the touch pad's menu circle in play, one step a press (0.67, the playbook's): the
     *  signing field folds, then Link over the game goes, then the panel shuts, then the pause menu opens. */
    void stepBack() {
        if (panelFull) dropFull();
        else if (linkOverlay) { linkOverlay = false; root.requestLayout(); setHud(); }
        else if (panelOpen) setPanel(false, true);
        else openMenu();
    }

    void setPanel(boolean open, boolean animate) {
        if (open && (!singleScreen() || !started || menuOpen || panelFull)) return;
        if (!open && (panelCompact || panelFull && singleScreen())) {   // the small card's box, or the signing field: gone at once, no slide
            boolean box = panelCompact;
            panelCompact = panelFull = false;
            animate = false;
            root.requestLayout();
            if (box) evalLink("window.onPanelShut&&onPanelShut()");      // shutting the small card's panel shuts the card
        }
        // 0.67: the page hears of each change. Shut, the signing field folds with the ink kept; opened again during the ending, a
        // card that was closed is back
        if (panelOpen != open) evalLink("window.onPanel&&onPanel(" + open + ")");
        panelOpen = open;
        setHud();
        if (panelAnim != null) { panelAnim.cancel(); panelAnim = null; }
        if (!animate) { panelT = open ? 1 : 0; syncPanel(); return; }
        panelAnim = android.animation.ValueAnimator.ofFloat(panelT, open ? 1 : 0);
        panelAnim.setDuration(260);
        panelAnim.setInterpolator(new android.view.animation.DecelerateInterpolator());
        panelAnim.addUpdateListener(new android.animation.ValueAnimator.AnimatorUpdateListener() {
            public void onAnimationUpdate(android.animation.ValueAnimator a) { panelT = (Float) a.getAnimatedValue(); syncPanel(); }
        });
        panelAnim.start();
    }

    /** Puts the panel and arrow where panelT says, and shows the arrow only in play. */
    void syncPanel() {
        if (panelArrow == null || root == null) return;
        if (!singleScreen()) {
            panelCompact = false;                   // another layout: the card is full size on its screen (link.js resize)
            panelOpen = false; panelT = 0;
            linkPane.setTranslationX(0); panelArrow.setTranslationX(0);
            if (panelArrow.getVisibility() != View.GONE) panelArrow.setVisibility(View.GONE);
            return;
        }
        int pw = root.panelW;
        linkPane.setTranslationX(pw * (1 - panelT));
        panelArrow.setTranslationX(-pw * panelT);
        panelArrow.setOpen(panelT);
        int vis = started && !menuOpen && !panelFull ? View.VISIBLE : View.GONE;
        if (panelArrow.getVisibility() != vis) panelArrow.setVisibility(vis);
    }

    void quitToLauncher() {
        CrashReport.step("quit to the launcher");
        boolean was = started;
        started = false;          // stop frames and RAM reads first, then save and unload between frames
        ffOn = false;             // 0.65: the next game starts at normal speed
        letGo();
        if (ra != null) ra.gameOver();
        setPanel(false, false);
        if (was) emu.call(new Runnable() { public void run() { saveSlot("auto"); saveSram(true); Native.unload(); } }, 3000);
        game.clearFrame();
        game.invalidate();
        evalMenu("window.show&&show('launcher')");
        ensureAssets();                                  // after a GBA mode / colour change made while playing
    }

    /** Runs on the emulation thread. The picture is the game's last frame (never the menu or the Link page: those aren't in
     *  the core's picture), written beside the state under the same name. 0.60 (Dual Playbook 12-save-states.md): if none can
     *  be made the save still stands and an old picture goes, so the card shows the dimmed logo instead of another moment. */
    boolean saveSlot(String name) {
        int r = Native.stateSave(new File(stateDir, name + ".st").getAbsolutePath());
        Bitmap f = emu.lastFrame();
        File png = new File(stateDir, name + ".png");
        if (r == 0) {
            boolean wrote = false;
            if (f != null) {
                try {
                    FileOutputStream o = new FileOutputStream(png);
                    wrote = f.compress(Bitmap.CompressFormat.PNG, 100, o);
                    o.close();
                } catch (Exception ignored) {}
            }
            if (!wrote) png.delete();
        }
        return r == 0;
    }

    /** Slot screenshot as a data: URL for the menu and the Link screen ("" when there is none). */
    String slotThumb(int slot) {
        File f = new File(stateDir, "slot" + slot + ".png");
        if (!f.exists()) return "";
        try {
            byte[] b = new byte[(int) f.length()];
            InputStream in = new java.io.FileInputStream(f); int n = 0; while (n < b.length) n += in.read(b, n, b.length - n); in.close();
            return "data:image/png;base64," + Base64.encodeToString(b, Base64.NO_WRAP);
        } catch (Exception e) { return ""; }
    }

    void applySettings() {
        game.aspect = prefs.getString("aspect", "square");
        game.bezels = prefs.getBoolean("bezels", true);
        game.wideOn = prefs.getBoolean("wideView", true);
        game.viewRows = parseInt(prefs.getString("viewRows", "144"), 144);
        game.integer = prefs.getBoolean("integer", false);
        game.showStats = prefs.getBoolean("stats", false);
        loadCodes();
        apply3d();
        applyEffects();
        applyLook();
        pad.opacity = prefs.getInt("padOpacity", 70);
        updatePadVisibility();
        root.requestLayout();
        game.invalidate();
    }

    /** PLAYTEST CODES > 3D VIEW: a transparent WebView between the game picture and the touch pad. It draws only while
     *  the screen is a level room and hides itself otherwise, so the 2D game shows through. */
    void apply3d() {
        boolean on = prefs.getBoolean("devUnlock", false) && prefs.getBoolean("view3d", false);
        if (on && v3d == null) {
            v3d = web("file:///android_asset/view3d/index.html", new View3dBridge(), "V3");
            v3d.setBackgroundColor(0);
            gamePane.addView(v3d, gamePane.indexOfChild(game) + 1, new FrameLayout.LayoutParams(-1, -1));      // the look's view may be under the game's
        }
        if (on && !v3dOn) frame3d = "";
        v3dOn = on;
        if (on) devUsed = true;
        if (v3d != null) {
            v3d.setVisibility(on ? View.VISIBLE : View.GONE);
            if (on) v3d.onResume(); else v3d.onPause();
        }
    }

    /** SCREEN LOOK (0.70, SETTINGS > DISPLAY; Dual Playbook 05): "off", "lcd", "crt" (curved) or "crtflat", over the game, the menus and
     *  the Link screen together. The pages' is in assets/link/screen.js. Off, the game is drawn as it always was; a device that can't
     *  draw a look gets that too. */
    String screenSet() { return prefs.getString("screen", "off"); }
    private void applyLook() {
        int kind = lookFailed ? 0 : ScreenLook.kindOf(screenSet());
        if (kind != 0 && look == null) {
            try {
                look = new LookView(this, new Runnable() { public void run() { lookFailed = true; applyLook(); } });
                gamePane.addView(look, 0, new FrameLayout.LayoutParams(-1, -1));
            } catch (RuntimeException e) { look = null; lookFailed = true; return; }
        }
        if (look == null) return;
        look.look.kind = kind;
        look.look.stretch = game.aspect.equals("stretch");
        look.look.integer = game.integer;
        game.setLook(kind != 0 ? look : null);
        int v = kind != 0 ? View.VISIBLE : View.GONE;
        if (look.getVisibility() != v) look.setVisibility(v);
        if (kind != 0) look.requestRender();
    }

    /** HD-2D EFFECTS are benched since 0.70 (the user, Dec 24 2026: "Let's bench the HD-2D"): no menu row, no thread, no map made in
     *  the core, and a switch left on by 0.68 or 0.69 does nothing. Their code stays parked (Gfx, GfxRenderer, native/gfxmap.inc,
     *  menu.js's 'gfx' page, tests/gfx). To take them up again: true here, -DSD_GFX back on native/Makefile's android line, and a way for
     *  them and SCREEN LOOK to be on together (GameView.post gives a look the plain picture). */
    static final boolean HD2D = false;
    // HD-2D EFFECTS (0.68; Dual Playbook 05, from Secret of Mana Dual 0.59), under PLAYTEST CODES: each its own switch, all off
    // at first, and off while the codes are hidden or the 3D VIEW draws over the picture
    static final String[] GFX_KEYS = { "gfxRays", "gfxGlow", "gfxBlur", "gfxDepth", "gfxColor" };
    static final int[] GFX_BITS = { GfxRenderer.RAYS, GfxRenderer.GLOW, GfxRenderer.BLUR, GfxRenderer.DEPTH, GfxRenderer.COLOR };
    volatile boolean gfxWant;              // an effect is on: the frame loop has the core tell what each pixel is
    private Boolean gfxOk;
    private int gfxAsked;
    /** They need gfxmap.inc, which the recomp alpha's library hasn't (as rewindAvailable). Asked once, before the first use. */
    boolean gfxAvailable() {
        if (!HD2D) return false;
        if (gfxOk == null) {
            boolean ok;
            try { Native.gfxSet(false); ok = true; } catch (Throwable t) { ok = false; }
            gfxOk = ok;
        }
        return gfxOk;
    }
    void applyEffects() {
        if (!gfxAvailable()) return;
        int bits = 0;
        if (prefs.getBoolean("devUnlock", false) && !v3dOn && game.fxCant.isEmpty())
            for (int i = 0; i < GFX_KEYS.length; i++) if (prefs.getBoolean(GFX_KEYS[i], false)) bits |= GFX_BITS[i];
        game.effects(bits);
        if (bits == gfxAsked) return;
        if ((bits != 0) != (gfxAsked != 0)) CrashReport.step("HD-2D effects " + (bits != 0 ? "on" : "off"));
        gfxAsked = bits;
        gfxWant = bits != 0;
    }
    /** GameView, any thread: the effects ended by themselves. */
    void effectsFailed(final String why) {
        ui.post(new Runnable() { public void run() {
            CrashReport.step("HD-2D effects stopped: " + why);
            applyEffects();
            if (menuOpen) evalMenu("window.refresh&&refresh()");
        } });
    }

    /** Touch pad AUTO (0.65, Dual Playbook 05 "Touch pad", as River King Dual 0.23): shown only while no controller is
     *  connected. A handheld's own buttons count (the Retroid Pocket Duo's report SOURCE_GAMEPAD | SOURCE_JOYSTICK). 0.1-0.64
     *  hid it at the first gamepad press and never brought it back. */
    void updatePadVisibility() {
        String mode = prefs.getString("touch", "auto");
        boolean show = mode.equals("on") || (mode.equals("auto") && !controllerConnected());
        int v = show ? View.VISIBLE : View.GONE;
        if (pad.getVisibility() != v) pad.setVisibility(v);
    }

    static boolean controllerConnected() {
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d == null || d.isVirtual()) continue;
            int s = d.getSources();
            if ((s & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (s & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK) return true;
        }
        return false;
    }

    /** A controller connected, left or changed: the pad follows at once, and an open menu's CONTROLS page says so. */
    void padsChanged() {
        updatePadVisibility();
        if (menuOpen) evalMenu("window.refresh&&refresh()");
    }

    /** Prefs keep whatever was ever set, so a changed default reaches an old install only through here (once each, by
     *  version). 1 (0.65): the touch pad's AUTO (Vagrant Story Dual's migrateTouchPrefs): an explicit OFF stays OFF,
     *  anything else becomes AUTO. */
    void upgradeDefaults() {
        int v = prefs.getInt("defaultsVer", 0);
        if (v >= 1) return;
        SharedPreferences.Editor ed = prefs.edit();
        if (!"off".equals(prefs.getString("touch", "auto"))) ed.putString("touch", "auto");
        ed.putInt("defaultsVer", 1).apply();
    }

    /** REWIND's history budget (native/rewind.c): about 16 MB of deltas; measured in tests/rewind/rewind.sh. */
    static final int REWIND_MB = 16;
    /** REWIND is gambatte's (native/rewind.c). The recomp alpha shares this Java but its library has no rewind: false there
     *  (as raAvailable). Asked once, after the library has loaded. */
    private Boolean rewindOk;
    boolean rewindAvailable() {
        if (rewindOk == null) {
            boolean ok;
            try { Native.rewindEvery(1); ok = true; } catch (Throwable t) { ok = false; }
            rewindOk = ok;
        }
        return rewindOk;
    }
    /** SETTINGS > GAMEPLAY > REWIND on or off; off frees the history. On the emulation thread once it runs (rewind.c is
     *  only ever touched there), at the start before it does. */
    void rewindApply() {
        if (!rewindAvailable()) return;
        final boolean on = prefs.getBoolean("rewind", true);
        Runnable r = new Runnable() { public void run() { Native.rewindSet(on, REWIND_MB, 1); } };
        if (emu == null) r.run(); else emu.call(r, 0);
    }

    static final int SLOTS = 4;

    /** Core options from settings. GBA MODE and the colour setting go to Gambatte; GBA MODE needs a restart. */
    void applyCoreOptions() {
        Native.setOption("gambatte_gb_hwmode", prefs.getBoolean("gbaMode", true) ? "GBA" : "GBC");
        Native.setOption("gambatte_gbc_color_correction", prefs.getString("color", "lcd").equals("lcd") ? "GBC only" : "disabled");
        // ALL SPRITES (0.17): draw sprites past the hardware's 10 per line (gambatte-dual.patch, ppu.cpp)
        Native.setOption("dual_sprite_limit", prefs.getBoolean("allSprites", true) ? "off" : "on");
        if (Native.backend() == 1) {                     // the recomp's changes to the game, on as upstream has them (menu: RECOMP)
            for (String k : RC_TOGGLES) Native.setOption("recomp_" + k, prefs.getBoolean("rc_" + k, true) ? "1" : "0");
            Native.setOption("recomp_whip", prefs.getString("rc_whip", "1"));
            Native.setOption("recomp_text_speed", prefs.getString("rc_text_speed", "10"));
        }
    }
    static final String[] RC_TOGGLES = { "input_lag", "smooth_moves", "air_speed", "fast_crawl", "smooth_forms", "easy_dance", "quick_steps", "safe_transform" };
    static int parseInt(String s, int or) { try { return Integer.parseInt(s); } catch (NumberFormatException e) { return or; } }

    // ------------------------------------------------------------------ playtest codes (hidden, Konami code)
    volatile boolean codeHearts, codeGems, devUsed;

    /** Runs on the emulation thread after every frame while an always-on code is enabled. */
    void applyCodes() {
        if (!Gb.inGame()) return;
        if (codeHearts) Native.poke(Gb.HEARTS, Native.peek(Gb.MAX_HEARTS));
        if (codeGems && Gb.gems() < 999) { Native.poke(Gb.GEMS, 999 & 255); Native.poke(Gb.GEMS + 1, 999 >> 8); }
    }

    void loadCodes() {
        boolean unlocked = prefs.getBoolean("devUnlock", false);
        codeHearts = unlocked && prefs.getBoolean("codeHearts", false);
        codeGems = unlocked && prefs.getBoolean("codeGems", false);
        if (codeHearts || codeGems) devUsed = true;
    }

    /** One-shot playtest actions. Returns a short message for the menu. */
    String devAction(final String what) {
        if (!started) return "START A GAME FIRST";
        devUsed = true;
        final String[] msg = { "DONE" };
        if (what.startsWith("warp:")) {                     // dev room warp: the game's own map-start dispatcher
            final int map = Integer.parseInt(what.substring(5), 16);
            final int[] r = { -1 };
            emu.call(new Runnable() { public void run() { r[0] = Native.warp(map); } }, 1000);
            evalLink("window.onDev&&onDev()");
            return r[0] == 0 ? "WARPED" : "NO GAME";
        }
        emu.call(new Runnable() { public void run() {
            switch (what) {
                case "items":       // 10 of every consumable, 999 gems
                    for (int i = 0; i < 12; i++) Native.poke(Gb.ITEMS + i, 10);
                    Native.poke(Gb.GEMS, 999 & 255); Native.poke(Gb.GEMS + 1, 999 >> 8);
                    msg[0] = "ITEMS + GEMS"; break;
                case "dances":      // every dance, stone and talisman (Tinkerbat only in GBA mode)
                    Native.poke(Gb.DANCES, 0xFF);
                    Native.poke(Gb.DANCES2, Native.peek(Gb.DANCES2) | (prefs.getBoolean("gbaMode", true) ? 0x07 : 0x03));
                    Native.poke(Gb.STONES, Native.peek(Gb.STONES) | 0xF0);
                    Native.poke(Gb.TALISMANS, Native.peek(Gb.TALISMANS) | 0xF0);
                    msg[0] = "ALL DANCES"; break;
                case "refill":
                    Native.poke(Gb.HEARTS, Native.peek(Gb.MAX_HEARTS));
                    msg[0] = "HEARTS FULL"; break;
                case "hearts":      // +1 heart (max 7 heart holders on top of the starting 3)
                    int mx = Math.min(10 * 4, Native.peek(Gb.MAX_HEARTS) + 4);
                    Native.poke(Gb.MAX_HEARTS, mx); Native.poke(Gb.HEARTS, mx);
                    msg[0] = "MAX HEARTS " + (mx / 4); break;
                case "squids":
                    Native.poke(Gb.SQUIDS, Math.min(20, Native.peek(Gb.SQUIDS) + 4));
                    msg[0] = "SQUIDS " + Native.peek(Gb.SQUIDS); break;
                case "lives":
                    Native.poke(Gb.LIVES, 9); msg[0] = "LIVES 9"; break;
            }
        } }, 1000);
        evalLink("window.onDev&&onDev()");
        return msg[0];
    }

    void setHud() {
        boolean h = !linkVisibleSomewhere();
        game.hud = h;
    }

    boolean linkVisibleSomewhere() {
        return presentation != null || root.split != 0 || root.side || linkOverlay || panelOpen;
    }

    // ------------------------------------------------------------------ second display (presentation)

    void updatePresentation() {
        Display target = null;
        if (prefs.getBoolean("useExternal", true) && !singleScreen()) {
            Display mine = getWindowManager().getDefaultDisplay();
            for (Display d : displays.getDisplays(DisplayManager.DISPLAY_CATEGORY_PRESENTATION))
                if (d.getDisplayId() != mine.getDisplayId()) { target = d; break; }
        }
        if (presentation != null && (target == null || presentation.getDisplay().getDisplayId() != target.getDisplayId())) {
            ((ViewGroup) link.getParent()).removeView(link);
            presentation.dismiss();
            presentation = null;
            linkPane.addView(link, new FrameLayout.LayoutParams(-1, -1));
        }
        if (target != null && presentation == null) {
            try {
                presentation = new LinkPresentation(this, target);
                // Controller focus lock: the Link display's window can be touched but never takes input focus,
                // so tapping it doesn't steal the controller from the game (Android moves focus to the last
                // touched display otherwise).
                presentation.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
                ((ViewGroup) link.getParent()).removeView(link);
                FrameLayout box = new FrameLayout(presentation.getContext());
                box.setBackgroundColor(0xFF000000);
                box.addView(link, new FrameLayout.LayoutParams(-1, -1));
                presentation.setContentView(box);
                presentation.show();
            } catch (Exception e) {
                presentation = null;
                if (link.getParent() == null) linkPane.addView(link, new FrameLayout.LayoutParams(-1, -1));
            }
        }
        root.requestLayout();
        setHud();
    }

    /** Presentation that hands any key or stick input it receives straight back to the game. */
    final class LinkPresentation extends Presentation {
        LinkPresentation(Context c, Display d) { super(c, d); }
        @Override public boolean dispatchKeyEvent(KeyEvent e) { return MainActivity.this.dispatchKeyEvent(e); }
        @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
            return (e.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK
                    ? MainActivity.this.dispatchGenericMotionEvent(e) : super.dispatchGenericMotionEvent(e);
        }
    }

    // ------------------------------------------------------------------ input
    // 0.65 (Dual Playbook 05 "Remapping" and "Combos", River King Dual 0.23's code): every function remappable (Keymap), BACK
    // never bound, the L3 combos, FAST FORWARD a toggle with its words on the game, REWIND held, QUICK SAVE and QUICK LOAD say
    // what they did, triggers read as axes counting as the L2 and R2 keys.

    /** The key just bound: its release and repeats are swallowed, and a second press within 250 ms (a pad sending a trigger
     *  as a key and as an axis) too, so it doesn't also work the menu. */
    int swallowCode = -1;
    long swallowUntil;
    /** One-shot functions (menu, panel, quick save and load, fast): the last press, for the 250 ms rule. */
    final long[] shotAt = new long[Keymap.COUNT];

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int code = e.getKeyCode();
        if (code == KeyEvent.KEYCODE_VOLUME_UP || code == KeyEvent.KEYCODE_VOLUME_DOWN || code == KeyEvent.KEYCODE_VOLUME_MUTE)
            return super.dispatchKeyEvent(e);
        boolean down = e.getAction() == KeyEvent.ACTION_DOWN;
        if (code == swallowCode) {
            // held on after binding, its repeats mustn't work the menu either
            if (!down) { swallowCode = -1; return true; }
            if (e.getRepeatCount() > 0 || android.os.SystemClock.uptimeMillis() < swallowUntil) return true;
            swallowCode = -1;
        }
        if (rebindTarget >= 0 && menuOpen) {
            // the next key pressed is the row's; BACK (and Esc) cancel. The OK press that asked ends here too.
            if (down && e.getRepeatCount() == 0) {
                if (code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_ESCAPE) {
                    rebindTarget = -1;
                    swallow(code);
                    evalMenu("window.onRebind&&onRebind(-1)");
                } else capture(code);
            }
            return true;
        }
        if (comboKey(code, down, e.getRepeatCount())) return true;
        int f = keys.function(code);
        if (menuOpen) {
            if (!down) return true;
            String nav = null;
            if (f == Keymap.UP) nav = "up"; else if (f == Keymap.DOWN) nav = "down";
            else if (f == Keymap.LEFT) nav = "left"; else if (f == Keymap.RIGHT) nav = "right";
            else if (f == Keymap.A || f == Keymap.START || code == KeyEvent.KEYCODE_ENTER || code == KeyEvent.KEYCODE_DPAD_CENTER) nav = "ok";
            else if (f == Keymap.B || f == Keymap.MENU || code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_ESCAPE) nav = "back";
            // 0.67: held, A and B count once (a held Back folded the card's field, shut the panel, then opened and left this
            // menu; a held A answered SURE? by itself). A direction goes on
            if (nav != null && e.getRepeatCount() > 0 && (nav.equals("ok") || nav.equals("back"))) return true;
            if (nav != null) { evalMenu("window.pad&&pad('" + nav + "')"); return true; }
            return code == KeyEvent.KEYCODE_BACK || super.dispatchKeyEvent(e);
        }
        if (code == KeyEvent.KEYCODE_BACK) {   // never bound: one step a press (stepBack), so a held one takes one
            if (down && e.getRepeatCount() == 0) stepBack();
            return true;
        }
        if (f < 0) return super.dispatchKeyEvent(e);
        act(f, down, e.getRepeatCount());
        return true;
    }

    void swallow(int code) { swallowCode = code; swallowUntil = android.os.SystemClock.uptimeMillis() + 250; }

    /** The key pressed while CONTROLLER BUTTONS waits: bound, saved, the page told (onRebind(-2): refused, a combo's key
     *  the same as the COMBO KEY). */
    void capture(int code) {
        int row = rebindTarget;
        rebindTarget = -1;
        if (row < 0) return;
        swallow(code);
        boolean ok = keys.assignRow(code, row);
        prefs.edit().putString("keyBinds", keys.save()).putString("comboBinds", keys.saveCombos()).apply();
        keyBits = 0; specialBits = 0;
        evalMenu("window.onRebind&&onRebind(" + (ok ? row : -2) + ")");
    }

    /** A function's key went down or up, in play. The Game Boy's buttons and the turbos are held; REWIND is held; the rest
     *  act once a press. */
    void act(int f, boolean down, int repeat) {
        int bit = f >= 0 && f < Gb.BUTTON_BITS.length ? Gb.BUTTON_BITS[f] : 0;
        int special = f == Keymap.TURBO_B ? 1 : f == Keymap.TURBO_A ? 2 : 0;
        if (bit != 0 || special != 0) {
            if (down) { keyBits |= bit; specialBits |= special; } else { keyBits &= ~bit; specialBits &= ~special; }
            return;
        }
        if (f == Keymap.REWIND) {
            if (repeat != 0 || down == rwKey) return;
            rwKey = down;
            if (down) rewindStart();
            return;
        }
        if (!down || repeat != 0) return;
        // a pad may send a trigger as a key and as an axis for one press: a second within 250 ms is that
        long t = android.os.SystemClock.uptimeMillis();
        if (t - shotAt[f] < 250) return;
        shotAt[f] = t;
        switch (f) {
            case Keymap.MENU: stepBack(); break;
            case Keymap.PANEL: setPanel(!panelOpen, true); break;
            case Keymap.FAST: toggleFast(); break;
            case Keymap.SAVE: quickSave(); break;
            case Keymap.LOAD: quickLoad(); break;
            default:
        }
    }

    /** QUICK SAVE and QUICK LOAD: their own hidden quick.st, never a slot, and never asking; since 0.65 they say what they did. */
    void quickSave() {
        if (!started) return;
        emu.call(new Runnable() { public void run() { game.showOsd(saveSlot("quick") ? "QUICK SAVED" : "SAVE FAILED"); } }, 0);
    }
    void quickLoad() {
        if (!started) return;
        emu.call(new Runnable() { public void run() {
            File f = new File(stateDir, "quick.st");
            game.showOsd(!f.exists() ? "NO QUICK SAVE YET" : Native.stateLoad(f.getAbsolutePath()) == 0 ? "QUICK LOADED" : "LOAD FAILED");
        } }, 0);
    }

    // Combos: while the COMBO KEY is held, a combo's key does the combo instead of its own job, until it's let go. The
    // COMBO KEY's own job (L3 has none by default) is done when it's let go with no combo made; one that is a Game Boy
    // button goes to the game as ever. Only in play: in the menu a combo's key or the COMBO KEY let go only ends what it began.
    boolean ckHeld, ckUsed;
    final java.util.HashSet<Integer> comboDown = new java.util.HashSet<Integer>();
    /** The last time each combo was made: a pad may send a trigger as a key and as an axis for one press. */
    final long[] comboAt = new long[Keymap.COMBO_NAMES.length];

    /** A key or trigger went down or up, out of a rebind: true if the combos took it. */
    boolean comboKey(int code, boolean down, int repeat) {
        if (!down && comboDown.remove(code)) {                // a combo's key let go: it did only its combo
            if (keys.comboOf(code) == Keymap.C_REWIND) rwCombo = false;
            return true;
        }
        int ck = keys.comboKey();
        if (menuOpen) {
            if (!down && code == ck) { ckHeld = false; rwCombo = false; }
            return false;
        }
        if (code == ck) {
            int f = keys.function(code);
            boolean gbKey = Keymap.gameButton(f);
            if (down) {
                if (repeat == 0) { ckHeld = true; ckUsed = false; }
                return !gbKey;                // a Game Boy button goes to the game; any other job waits for the release
            }
            boolean tap = ckHeld && !ckUsed;
            ckHeld = false;
            rwCombo = false;                  // REWIND's combo ends with either key
            if (gbKey) return false;
            // its own job, as a press of it would do (REWIND is held, so it has none done on a release)
            if (tap && f >= 0 && f != Keymap.REWIND) { act(f, true, 0); act(f, false, 0); }
            return true;
        }
        if (ckHeld && down) {
            int c = keys.comboOf(code);
            if (c >= 0) {
                if (repeat == 0) { ckUsed = true; comboDown.add(code); combo(c); }
                return true;
            }
        }
        return false;
    }

    /** A combo made (Keymap.C_*). Slot 1 is the SAVE STATES page's first card, saved over without asking. */
    void combo(int c) {
        // REWIND is held: quick taps to go back a little must each count
        if (c == Keymap.C_REWIND) { if (started) { rwCombo = true; rewindStart(); } return; }
        long t = android.os.SystemClock.uptimeMillis();
        if (t - comboAt[c] < 250) return;
        comboAt[c] = t;
        if (!started) return;
        if (c == Keymap.C_FAST) toggleFast();
        else if (c == Keymap.C_SAVE1) emu.call(new Runnable() { public void run() { game.showOsd(saveSlot("slot1") ? "SAVED TO SLOT 1" : "SAVE FAILED"); } }, 0);
        else if (c == Keymap.C_LOAD1) emu.call(new Runnable() { public void run() {
            File f = new File(stateDir, "slot1.st");
            game.showOsd(!f.exists() ? "SLOT 1 IS EMPTY" : Native.stateLoad(f.getAbsolutePath()) == 0 ? "LOADED SLOT 1" : "LOAD FAILED");
        } }, 0);
    }

    /** Fast forward on or off (Dual Playbook 05, default binding 11: "A toggle: each press turns it on or off, with an OSD").
     *  x3, sound off. 0.26-0.64 held it on the FAST key; the Link page's FF button toggled it then too, and still does. */
    void toggleFast() { setFast(!ffOn); }
    void setFast(boolean on) {
        if (!started || on == ffOn) return;
        ffOn = on;
        game.showOsd(on ? "FAST FORWARD" : "NORMAL SPEED");
        evalLink("window.draw&&draw()");          // the Link page's FF button shows it at once
    }

    // REWIND (0.65, native/rewind.c): held by its key (CONTROLLER BUTTONS, none at first) or its combo (L3 & X). While
    // held, each frame goes one state back with no buttons and no sound; play goes on from there when it's let go.
    volatile boolean rwKey, rwCombo;

    boolean rewindOn() { return prefs.getBoolean("rewind", true) && rewindAvailable(); }
    boolean rewinding() { return (rwKey || rwCombo) && started && !menuOpen && rewindOn(); }
    void rewindStart() { if (started) game.showOsd(rewindOn() ? "REWIND" : "REWIND IS OFF"); }

    /** The menu opening and onPause let go of everything held (a key's up may never come). */
    void letGo() {
        ckHeld = false; rwKey = false; rwCombo = false; comboDown.clear();
        keyBits = 0; specialBits = 0; axisBits = 0;
    }

    private int lastNav;
    boolean l2, r2;

    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if ((e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK || e.getAction() != MotionEvent.ACTION_MOVE)
            return super.dispatchGenericMotionEvent(e);
        float x = e.getAxisValue(MotionEvent.AXIS_HAT_X), y = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
        float sx = e.getAxisValue(MotionEvent.AXIS_X), sy = e.getAxisValue(MotionEvent.AXIS_Y);
        if (Math.abs(sx) > Math.abs(x)) x = sx;
        if (Math.abs(sy) > Math.abs(y)) y = sy;
        int b = 0;
        if (x < -0.5f) b |= Gb.LEFT; else if (x > 0.5f) b |= Gb.RIGHT;
        if (y < -0.5f) b |= Gb.UP; else if (y > 0.5f) b |= Gb.DOWN;
        if (menuOpen) {
            if (b != lastNav && b != 0) {
                String nav = (b & Gb.UP) != 0 ? "up" : (b & Gb.DOWN) != 0 ? "down" : (b & Gb.LEFT) != 0 ? "left" : "right";
                evalMenu("window.pad&&pad('" + nav + "')");
            }
            lastNav = b;
            axisBits = 0;
        } else axisBits = b;
        // Most pads report L2 and R2 as axes: they do what the L2 and R2 keys are bound to (QUICK SAVE and QUICK LOAD by
        // default), the combos first (L3 & L2 loads slot 1). 0.1-0.64 read only the keys, so those pads had neither.
        boolean nl2 = Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE)) > 0.5f;
        boolean nr2 = Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS)) > 0.5f;
        if (rebindTarget >= 0 && menuOpen) {
            if (nl2 && !l2) capture(KeyEvent.KEYCODE_BUTTON_L2);
            else if (nr2 && !r2) capture(KeyEvent.KEYCODE_BUTTON_R2);
        } else if (!menuOpen) {
            if (nl2 != l2) trigger(KeyEvent.KEYCODE_BUTTON_L2, nl2);
            if (nr2 != r2) trigger(KeyEvent.KEYCODE_BUTTON_R2, nr2);
        } else {
            // in the menu a trigger let go still ends a combo it made, or the COMBO KEY's hold
            if (l2 && !nl2) comboKey(KeyEvent.KEYCODE_BUTTON_L2, false, 0);
            if (r2 && !nr2) comboKey(KeyEvent.KEYCODE_BUTTON_R2, false, 0);
        }
        l2 = nl2; r2 = nr2;
        return true;
    }

    /** A trigger read as an axis went down or up: as its key would (the combos first). */
    void trigger(int code, boolean down) {
        if (comboKey(code, down, 0)) return;
        int f = keys.function(code);
        if (f >= 0) act(f, down, 0);
    }

    static final Keymap.Namer KEY_NAMER = new Keymap.Namer() {
        public String name(int code) { return KeyEvent.keyCodeToString(code).replace("KEYCODE_", "").replace('_', ' '); }
    };

    // ------------------------------------------------------------------ JS helpers

    void evalMenu(final String js) { ui.post(new Runnable() { public void run() { menu.evaluateJavascript(js, null); } }); }
    void evalLink(final String js) { ui.post(new Runnable() { public void run() { link.evaluateJavascript(js, null); } }); }

    String romB64(int off, int len) {
        byte[] r = gfx.rom;
        if (r == null || off < 0 || off + len > r.length) return "";
        return Base64.encodeToString(r, off, len, Base64.NO_WRAP);
    }

    JSONObject romInfo() throws Exception {
        JSONObject o = new JSONObject();
        o.put("present", romFile.exists());
        if (romFile.exists() && gfx.rom != null) {
            CRC32 crc = new CRC32();
            crc.update(gfx.rom, 0, gfx.rom.length);
            o.put("ok", crc.getValue() == Gb.ROM_CRC);
            o.put("crc", Long.toHexString(crc.getValue()));
            o.put("name", prefs.getString("romName", "rom.gbc"));
            o.put("title", new String(gfx.rom, 0x134, 11, "ISO-8859-1").trim());
        }
        return o;
    }

    // ------------------------------------------------------------------ ROM picking

    /** A picked file is Shantae: the title in its header (Gb.isShantae). Its CRC may differ (the launcher says UNKNOWN ROM). */

    /** The picked file's own name (OpenableColumns), not the picker's id (Wario Land 2 Dual 0.18 kept "msf:73883" from
     *  some pickers). */
    String displayName(Uri u) {
        try {
            android.database.Cursor c = getContentResolver().query(u, new String[] { android.provider.OpenableColumns.DISPLAY_NAME }, null, null, null);
            if (c != null) {
                try { if (c.moveToFirst()) { String n = c.getString(0); if (n != null && n.length() > 0) return n; } }
                finally { c.close(); }
            }
        } catch (Exception ignored) {}
        String name = u.getLastPathSegment();
        if (name != null && name.contains("/")) name = name.substring(name.lastIndexOf('/') + 1);
        return name;
    }

    void pickRom() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        try { startActivityForResult(i, PICK_ROM); } catch (Exception e) {
            Intent g = new Intent(Intent.ACTION_GET_CONTENT); g.setType("*/*"); g.addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(g, PICK_ROM);
        }
    }

    // ------------------------------------------------------------------ IMPORT SAVE / EXPORT SAVE (0.65, SaveFile.java)
    static final int PICK_IMPORT = 3, PICK_EXPORT = 4;
    volatile boolean importing;
    byte[] importData;          // holds a game the game's file check takes, waiting for the player's yes
    String importWhat;
    int importFiles;

    void toastMenu(String m) { evalMenu("window.toast&&toast('" + m + "')"); }
    File backupRoot() { return new File(getFilesDir(), SaveFile.BACKUPS); }

    void pickImport() {
        if (started) { toastMenu("QUIT TO TITLE FIRST"); return; }
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        try { startActivityForResult(i, PICK_IMPORT); } catch (Exception e) { toastMenu("NO FILE PICKER"); }
    }

    /** Off the UI thread: the save as it is now (a running game's written out first), and only when it holds a game, since an
     *  empty one exported over a good one elsewhere would lose it. Then the picker for where it goes. */
    void pickExport() {
        new Thread(new Runnable() { public void run() {
            if (started) emu.call(new Runnable() { public void run() { saveSram(true); } }, 3000);    // what's in play now
            int files = 0;
            try { if (sramFile.exists()) files = SaveFile.gameFiles(SaveFile.readAll(sramFile, SaveFile.SIZE + SaveFile.MAX_FOOTER)); }
            catch (Exception e) { CrashReport.step("export: the save could not be read", e); }
            if (files == 0) { toastMenu("NO SAVED GAME TO EXPORT"); return; }
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("application/octet-stream");
                i.putExtra(Intent.EXTRA_TITLE, SaveFile.exportName(prefs.getString("romName", null)));
                try { startActivityForResult(i, PICK_EXPORT); } catch (Exception e) { toastMenu("NO FILE PICKER"); }
            } });
        } }, "export").start();
    }

    /** The picked file: read, unpacked if RetroArch compressed it, then the game's own file check (SaveFile.gameFiles).
     *  Off the UI thread. */
    void importPicked(final Uri u) {
        importing = true;
        new Thread(new Runnable() { public void run() {
            String err, what;
            SaveFile.Parsed p = null;
            try {
                InputStream in = getContentResolver().openInputStream(u);
                java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[65536]; int n;
                while ((n = in.read(buf)) > 0) { o.write(buf, 0, n); if (o.size() > (1 << 20)) break; }
                in.close();
                p = SaveFile.parse(o.toByteArray());
                err = p.error;
                what = displayName(u) + ": " + o.size() + " bytes" + (p.note != null ? ", " + p.note : "")
                        + (p.files != 0 ? ", files " + SaveFile.fileList(p.files) : "");
            } catch (Exception e) { err = "COULD NOT READ FILE"; what = String.valueOf(e); }
            CrashReport.step("import: " + what + ": " + (err == null ? "the game takes it" : err));
            final String fErr = err, fWhat = what; final SaveFile.Parsed fp = p;
            ui.post(new Runnable() { public void run() {
                importing = false;
                if (fErr != null) { toastMenu(fErr); return; }
                if (started) { toastMenu("QUIT TO TITLE FIRST"); return; }
                importData = fp.data; importFiles = fp.files; importWhat = fWhat;
                evalMenu("window.importAsk&&importAsk()");
            } });
        } }, "import").start();
    }

    /** The player said yes: the old save and every state go aside together (a state carries save RAM), then the file. */
    void importConfirm() {
        final byte[] data = importData; importData = null;
        if (data == null || started) return;
        try {
            File aside = SaveFile.setAside(sramFile, stateDir, backupRoot(), "before import", System.currentTimeMillis());
            SaveFile.writeSave(sramFile, data);
            SaveFile.prune(backupRoot(), 3);
            CrashReport.step("save imported (" + importWhat + "); old save and states set aside: " + (aside == null ? "none" : aside.getName()));
            toastMenu("IMPORTED: FILE" + (Integer.bitCount(importFiles) > 1 ? "S " : " ") + SaveFile.fileList(importFiles));
        } catch (Exception e) {
            CrashReport.step("import failed", e);
            toastMenu("COULD NOT IMPORT IT");
        }
        evalMenu("window.refresh&&refresh()");
    }

    void exportTo(final Uri u) {
        new Thread(new Runnable() { public void run() {
            String msg;
            try {
                if (started) emu.call(new Runnable() { public void run() { saveSram(true); } }, 3000);   // what's in play now
                byte[] b = SaveFile.readAll(sramFile, SaveFile.SIZE + SaveFile.MAX_FOOTER);
                OutputStream o = getContentResolver().openOutputStream(u, "w");
                if (o == null) throw new Exception("no output stream");
                o.write(b); o.close();
                msg = "SAVE EXPORTED";
                CrashReport.step("save exported: " + b.length + " bytes, files " + SaveFile.fileList(SaveFile.gameFiles(b)) + ", as " + displayName(u));
            } catch (Exception e) { msg = "COULD NOT EXPORT IT"; CrashReport.step("export failed", e); }
            toastMenu(msg);
        } }, "export").start();
    }

    void saveFileResult(int req, int res, Intent data) {
        if (res != RESULT_OK || data == null || data.getData() == null) {
            CrashReport.step((req == PICK_IMPORT ? "import" : "export") + ": no file picked");
            return;
        }
        if (req == PICK_IMPORT) importPicked(data.getData()); else exportTo(data.getData());
    }

    @Override protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req == PICK_REPORT_DIR) {          // 0.65: the folder for crash reports (the ROM's), kept for later ones
            if (res != RESULT_OK || data == null || data.getData() == null) { CrashReport.step("report folder not picked"); return; }
            Uri tree = data.getData();
            try {
                getContentResolver().takePersistableUriPermission(tree, Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                prefs.edit().putString("reportTree", tree.toString()).apply();
            } catch (Exception e) { CrashReport.step("report folder not kept", e); }
            String err = lastReport != null ? saveBesideRom(tree, lastReport) : null;
            if (err != null) CrashReport.step("report not saved beside the ROM: " + err);
            evalMenu("window.toast&&toast('" + (err == null ? "CRASH REPORT NEXT TO THE ROM" : "COULD NOT SAVE IT THERE") + "')");
            return;
        }
        if (req == PICK_IMPORT || req == PICK_EXPORT) { saveFileResult(req, res, data); return; }
        if (req != PICK_ROM || res != RESULT_OK || data == null || data.getData() == null) { evalMenu("window.refresh&&refresh()"); return; }
        Uri u = data.getData();
        try {
            InputStream in = getContentResolver().openInputStream(u);
            File tmp = new File(getFilesDir(), "rom.tmp");
            OutputStream out = new FileOutputStream(tmp);
            byte[] buf = new byte[65536]; int n, total = 0;
            while ((n = in.read(buf)) > 0) { out.write(buf, 0, n); total += n; }
            in.close(); out.close();
            if (total < 0x8000 || total > 0x800000) { tmp.delete(); evalMenu("window.toast&&toast('NOT A GAME BOY ROM')"); return; }
            // 0.65 (Dual Playbook 02 "A wrong ROM never replaces a good one", after Mario 2 Dual): a file that isn't Shantae
            // (its header's title) is refused and the ROM in use stays; 0.1-0.64 put it in and the launcher said UNKNOWN ROM
            if (!Gb.isThisGame(tmp)) { tmp.delete(); evalMenu("window.toast&&toast('NOT SHANTAE (USA)')"); evalMenu("window.refresh&&refresh()"); return; }
            tmp.renameTo(romFile);
            CrashReport.step("ROM picked: " + total + " bytes");
            String name = displayName(u);
            // the ROM's place (0.65): the crash report's SAVE NEXT TO ROM starts its folder picker there
            prefs.edit().putString("romName", name == null ? "rom.gbc" : name).putString("romUri", u.toString()).apply();
            gfx.load(romFile);
            pad.invalidate();
            ensureAssets();
            evalLink("window.onRom&&onRom()");
        } catch (Exception e) {
            evalMenu("window.toast&&toast('COULD NOT READ FILE')");
        }
        evalMenu("window.refresh&&refresh()");
    }

    // ------------------------------------------------------------------ the signed end cards (0.67, Portrait of Ruin Dual 0.54's)
    // The Link page keeps them (its own storage, sd.hall) and hands them over ready to draw, at each SAVE and as it starts
    // (LinkBridge.saveCards); the menus' SIGNED CARDS page draws them (Host.cards). One file, files/cards.json.
    private final Object cardsLock = new Object();
    private String cardsJson;                  // null until read
    private int cardsCount;

    String cards() {
        synchronized (cardsLock) {
            if (cardsJson == null) {
                String t = "[]";
                File f = new File(getFilesDir(), "cards.json");
                if (f.exists()) try {
                    byte[] b = new byte[(int) f.length()];
                    java.io.DataInputStream in = new java.io.DataInputStream(new java.io.FileInputStream(f));
                    try { in.readFully(b); } finally { in.close(); }
                    t = new String(b, "UTF-8");
                } catch (Exception e) { CrashReport.step("signed cards not read", e); }
                takeCards(t);
            }
            return cardsJson;
        }
    }
    int cardCount() { synchronized (cardsLock) { cards(); return cardsCount; } }
    /** Takes a list of cards; anything else counts as none. */
    private void takeCards(String t) {
        try { cardsCount = new JSONArray(t).length(); cardsJson = t; }
        catch (Exception e) { cardsCount = 0; cardsJson = "[]"; }
    }
    /** The page's list, whole. A write that fails leaves the old file and shows the new list until the app closes; the page
     *  hands it over again at its next start. */
    void keepCards(String t) {
        synchronized (cardsLock) {
            if (t == null || t.equals(cards())) return;
            try { new JSONArray(t); } catch (Exception e) { return; }
            takeCards(t);
            File f = new File(getFilesDir(), "cards.json"), tmp = new File(getFilesDir(), "cards.json.tmp");
            try {
                FileOutputStream o = new FileOutputStream(tmp);
                try { o.write(t.getBytes("UTF-8")); } finally { o.close(); }
                if (!tmp.renameTo(f)) throw new java.io.IOException("not renamed");
                CrashReport.step("signed cards kept: " + cardsCount);
            } catch (Exception e) { tmp.delete(); CrashReport.step("signed cards not written", e); }
        }
        evalMenu("window.refresh&&refresh()");     // the first one brings the menus' SIGNED CARDS row
    }

    // ------------------------------------------------------------------ bridges

    /** Bridge for the launcher / pause menu page (assets/menu). */
    final class Host {
        @JavascriptInterface public String info() {
            try {
                JSONObject o = new JSONObject();
                o.put("version", version());
                o.put("recomp", Native.backend() == 1);
                o.put("mode", started ? "pause" : "launcher");
                o.put("rom", romInfo());
                o.put("auto", new File(stateDir, "auto.st").exists());
                o.put("extracting", extracting);
                o.put("extractPct", extracting ? Native.extractProgress() : -1);
                o.put("assets", assetsReady());
                o.put("controller", controllerConnected());                 // which way TOUCH PAD's AUTO went (0.65)
                o.put("rewindOk", rewindAvailable());                       // the recomp alpha has no REWIND
                JSONObject s = new JSONObject();
                s.put("aspect", prefs.getString("aspect", "square"));
                s.put("bezels", prefs.getBoolean("bezels", true));
                s.put("wideView", prefs.getBoolean("wideView", true));
                s.put("viewRows", prefs.getString("viewRows", "144"));
                for (String k : RC_TOGGLES) s.put("rc_" + k, prefs.getBoolean("rc_" + k, true));
                s.put("rc_whip", prefs.getString("rc_whip", "1"));
                s.put("rc_text_speed", prefs.getString("rc_text_speed", "10"));
                s.put("integer", prefs.getBoolean("integer", false));
                s.put("screen", screenSet());
                s.put("touch", prefs.getString("touch", "auto"));
                s.put("rewind", prefs.getBoolean("rewind", true));
                s.put("padOpacity", prefs.getInt("padOpacity", 70));
                s.put("split", prefs.getString("split", "auto"));
                s.put("swap", prefs.getBoolean("swap", false));
                s.put("gap", prefs.getInt("gap", 0));
                s.put("side", prefs.getBoolean("side", false));
                s.put("useExternal", prefs.getBoolean("useExternal", true));
                s.put("layout", prefs.getString("layout", "second"));
                s.put("linkButtons", prefs.getInt("linkButtons", 100));
                s.put("skipLauncher", prefs.getBoolean("skipLauncher", false));
                s.put("audio", prefs.getBoolean("audio", true));
                s.put("overclock", prefs.getBoolean("overclock", true));
                s.put("music", prefs.getBoolean("music", true));
                s.put("musicSrc", prefs.getString("musicSrc", "game"));
                s.put("stats", prefs.getBoolean("stats", false));
                s.put("gbaMode", prefs.getBoolean("gbaMode", true));
                s.put("color", prefs.getString("color", "lcd"));
                s.put("allSprites", prefs.getBoolean("allSprites", true));
                s.put("devUnlock", prefs.getBoolean("devUnlock", false));
                s.put("codeHearts", prefs.getBoolean("codeHearts", false));
                s.put("codeGems", prefs.getBoolean("codeGems", false));
                s.put("view3d", prefs.getBoolean("view3d", false));
                s.put("cam3d", prefs.getString("cam3d", "FLAT"));
                if (HD2D) for (String k : GFX_KEYS) s.put(k, prefs.getBoolean(k, false));
                o.put("gfxOk", gfxAvailable());                             // HD-2D EFFECTS (0.68): benched in 0.70, so no row; never in the recomp alpha
                o.put("gfxCant", game == null ? "" : game.fxCant);
                o.put("settings", s);
                o.put("devUsed", devUsed);
                o.put("screens", root.describe());
                o.put("linkShown", linkVisibleSomewhere());
                JSONArray slots = new JSONArray();
                for (int i = 1; i <= SLOTS; i++) {
                    File f = new File(stateDir, "slot" + i + ".st");
                    JSONObject sl = new JSONObject();
                    sl.put("n", i);
                    sl.put("time", f.exists() ? f.lastModified() : 0);
                    slots.put(sl);
                }
                o.put("slots", slots);
                o.put("cards", cardCount());                              // SIGNED CARDS' row (0.67)
                if (ra != null) o.put("ra", raJson());                    // 0.61; none in the recomp alpha
                return o.toString();
            } catch (Exception e) { return "{}"; }
        }
        /** The game's font + HUD icons: 128 GB 2bpp tiles (char c = tile c; 0x00-0x1F icons), decompressed from the ROM. */
        @JavascriptInterface public String font() { return gfx.ready() ? Base64.encodeToString(gfx.tiles, Gb.FONT_BASE, 0x800, Base64.NO_WRAP) : ""; }
        @JavascriptInterface public String rom(int off, int len) { return romB64(off, len); }
        @JavascriptInterface public void pickRom() { ui.post(new Runnable() { public void run() { MainActivity.this.pickRom(); } }); }
        @JavascriptInterface public void start(final boolean cont) { ui.post(new Runnable() { public void run() { startGame(cont); } }); }
        @JavascriptInterface public void resume() { ui.post(new Runnable() { public void run() { if (started) closeMenu(); } }); }
        @JavascriptInterface public void reset() {
            emu.call(new Runnable() { public void run() { Native.reset(); } }, 1000);
            ui.post(new Runnable() { public void run() { closeMenu(); } });
        }
        @JavascriptInterface public boolean save(final int slot) {
            final boolean[] ok = { false };
            emu.call(new Runnable() { public void run() { ok[0] = saveSlot("slot" + slot); } }, 3000);
            return ok[0];
        }
        /** SAVE STATES' second tap on LOAD (0.60): the menu closes and the game says LOADED SLOT n. From the launcher it starts
         *  the game from that slot. */
        @JavascriptInterface public boolean load(final int slot) {
            final File f = new File(stateDir, "slot" + slot + ".st");
            if (!f.exists()) return false;
            final boolean[] ok = { false };
            if (!started) {
                ui.post(new Runnable() { public void run() {
                    startGame(false);
                    emu.call(new Runnable() { public void run() {
                        final boolean done = Native.stateLoad(f.getAbsolutePath()) == 0;
                        ui.post(new Runnable() { public void run() { game.showOsd(done ? "LOADED SLOT " + slot : "LOAD FAILED"); } });
                    } }, 3000);
                } });
                return true;
            }
            emu.call(new Runnable() { public void run() { ok[0] = Native.stateLoad(f.getAbsolutePath()) == 0; } }, 3000);
            if (ok[0]) ui.post(new Runnable() { public void run() { closeMenu(); game.showOsd("LOADED SLOT " + slot); } });
            return ok[0];
        }
        @JavascriptInterface public String thumb(int slot) { return slotThumb(slot); }
        /** SIGNED CARDS (0.67): the Link page's list, the newest first: [{at, date, clock, dev, rows: [[label, value, tone]...],
         *  s: strokes, or png: the picture a card signed before 0.67 has}]. */
        @JavascriptInterface public String cards() { return MainActivity.this.cards(); }
        @JavascriptInterface public void quit() { ui.post(new Runnable() { public void run() { quitToLauncher(); } }); }
        // IMPORT SAVE / EXPORT SAVE (0.65): not in the recomp alpha, whose menu hides the rows (info.recomp)
        @JavascriptInterface public void importSave() { ui.post(new Runnable() { public void run() { if (!importing) pickImport(); } }); }
        @JavascriptInterface public void importConfirm() { ui.post(new Runnable() { public void run() { MainActivity.this.importConfirm(); } }); }
        @JavascriptInterface public void importCancel() { ui.post(new Runnable() { public void run() { importData = null; CrashReport.step("import: not taken"); } }); }
        @JavascriptInterface public void exportSave() { ui.post(new Runnable() { public void run() { pickExport(); } }); }
        @JavascriptInterface public void exit() { ui.post(new Runnable() { public void run() { finish(); } }); }
        @JavascriptInterface public void set(final String k, final String v) {
            ui.post(new Runnable() { public void run() {
                SharedPreferences.Editor ed = prefs.edit();
                if (v.equals("true") || v.equals("false")) ed.putBoolean(k, v.equals("true"));
                else if (k.equals("padOpacity") || k.equals("gap") || k.equals("linkButtons")) ed.putInt(k, Integer.parseInt(v));
                else ed.putString(k, v);
                ed.apply();
                if (k.equals("color") || k.equals("gbaMode") || k.equals("allSprites") || k.startsWith("rc_")) applyCoreOptions();
                if ((k.equals("color") || k.equals("gbaMode")) && !started) ensureAssets();
                if (k.equals("overclock")) Native.setOverclock(v.equals("true"));
                if (k.equals("rewind")) rewindApply();       // 0.65: off frees the history, on the emulation thread
                if (k.equals("useExternal") || k.equals("layout")) updatePresentation();
                if (k.equals("layout")) setPanel(false, false);
                if (k.equals("screen")) { CrashReport.step("screen look " + v); evalLink("window.onScreen&&onScreen(" + JSONObject.quote(v) + ")"); }      // 0.70
                if (k.equals("linkButtons")) link.evaluateJavascript("window.onLayout && onLayout()", null);   // the page lays itself out again
                applySettings();
                setHud();
            } });
        }
        /** CONTROLLER BUTTONS' rows (0.65: Keymap, the functions then COMBOS). */
        @JavascriptInterface public String binds() { return keys.describe(Gb.BUTTON_NAMES, KEY_NAMER); }
        // SETTINGS > RETROACHIEVEMENTS (0.61): on or off, the app's own login box (the password never comes to the page),
        // log out; the ACHIEVEMENTS page's list (Ra.achievementsJson), or "null"
        @JavascriptInterface public void raOn(final boolean on) { ui.post(new Runnable() { public void run() { if (ra != null) ra.setOn(on); } }); }
        @JavascriptInterface public void raLogin() { ui.post(new Runnable() { public void run() { if (ra != null) showRaLogin(); } }); }
        @JavascriptInterface public void raLogout() { ui.post(new Runnable() { public void run() { if (ra != null) ra.logout(); } }); }
        @JavascriptInterface public String raList() { return ra == null ? "null" : ra.achievementsJson(); }
        @JavascriptInterface public boolean titleMusic(final boolean on) {
            final boolean have = new File(assetDir, "title.wav").exists() && !extracting;
            ui.post(new Runnable() { public void run() { playTitleMusic(on && have); } });
            return have;
        }
        @JavascriptInterface public void extractAgain() {
            ui.post(new Runnable() { public void run() { prefs.edit().remove("assetKey").apply(); ensureAssets(); } });
        }
        @JavascriptInterface public String dev(String what) { return prefs.getBoolean("devUnlock", false) ? devAction(what) : "LOCKED"; }
        @JavascriptInterface public void rebind(int row) { rebindTarget = row >= 0 && row < Keymap.ROWS ? row : -1; }
        @JavascriptInterface public void cancelRebind() { rebindTarget = -1; }
        /** RESET TO DEFAULT: every function's and combo's keys. */
        @JavascriptInterface public void resetBinds() {
            keys.defaults();
            prefs.edit().remove("keyBinds").remove("comboBinds").apply();
        }
        @JavascriptInterface public void showLink(final boolean on) {
            ui.post(new Runnable() { public void run() {
                if (singleScreen()) {
                    if (on) closeMenu();
                    setPanel(on, true);
                    return;
                }
                linkOverlay = on;
                root.requestLayout();
                setHud();
                if (on) closeMenu();
            } });
        }
    }

    /** Bridge for the Link page (assets/link). Same idea as the Link apps' window.Native, answered from emulator RAM. */
    final class LinkBridge {
        @JavascriptInterface public String version() { return MainActivity.version(); }
        @JavascriptInterface public boolean dual() { return true; }
        @JavascriptInterface public boolean running() { return started && Native.peek(0) >= 0; }
        /** 0.65: the pause menu is over a running game. The page then keeps its last view at 40% (Dual Playbook 05,
         *  "Quiet screen": paused isn't quiet). */
        @JavascriptInterface public boolean paused() { return started && menuOpen; }
        @JavascriptInterface public String mem(String spec) { return started ? Native.mem(spec) : ""; }
        @JavascriptInterface public String pal() { return started ? emu.palHex : ""; }
        /** The game's font tiles, as Host.font(). */
        @JavascriptInterface public String font() { return gfx.ready() ? Base64.encodeToString(gfx.tiles, Gb.FONT_BASE, 0x800, Base64.NO_WRAP) : ""; }
        @JavascriptInterface public String rom(int off, int len) { return romB64(off, len); }
        @JavascriptInterface public boolean overlay() { return linkOverlay; }
        /** SINGLE SCREEN: the page is in the slide-in panel. */
        @JavascriptInterface public boolean panelOn() { return singleScreen(); }
        /** SCREENS > LINK BUTTONS (0.48): the page's tabs, gear, dance rows and small buttons at 100, 150 or 200%. */
        @JavascriptInterface public int buttons() { return prefs.getInt("linkButtons", 100); }
        /** DISPLAY > SCREEN LOOK, as the page loads; a change comes through onScreen (0.70). */
        @JavascriptInterface public String screen() { return screenSet(); }
        @JavascriptInterface public void panel(final boolean open) {
            ui.post(new Runnable() { public void run() { setPanel(open, true); } });
        }
        /** 0.65, SINGLE SCREEN: the signed end card in a small box (true) or the full panel again (false). */
        @JavascriptInterface public void panelCompact(final boolean on) {
            ui.post(new Runnable() { public void run() { setPanelCompact(on); } });
        }
        /** 0.67: the end card's signing field is open (true): the page wants the whole of the screen it's on until it shuts. */
        @JavascriptInterface public void panelFull(final boolean on) {
            ui.post(new Runnable() { public void run() { setPanelFull(on); } });
        }
        /** 0.67: the signed cards for the menus, and the ones the app already has. */
        @JavascriptInterface public void saveCards(String json) { keepCards(json); }
        @JavascriptInterface public String signedCards() { return cards(); }
        @JavascriptInterface public void close() {
            ui.post(new Runnable() { public void run() { linkOverlay = false; root.requestLayout(); setHud(); } });
        }
        @JavascriptInterface public boolean devUsed() { return devUsed; }
        /** Fast-forward (0.26): -1 reads it, 0 off, 1 on, 2 toggles. Returns the new state. About 3x, sound off. 0.65: through
         *  setFast, so the game screen says FAST FORWARD or NORMAL SPEED as for the key and the combo. */
        @JavascriptInterface public boolean ff(int mode) {
            if (mode == 0) setFast(false); else if (mode == 1) setFast(true); else if (mode == 2) setFast(!ffOn);
            return ffOn;
        }
        /** Save state slots 1-4, same files as the pause menu's SAVE/LOAD STATE. */
        @JavascriptInterface public String slots() {
            try {
                JSONArray a = new JSONArray();
                for (int i = 1; i <= SLOTS; i++) {
                    File f = new File(stateDir, "slot" + i + ".st");
                    JSONObject o = new JSONObject(); o.put("n", i); o.put("time", f.exists() ? f.lastModified() : 0); a.put(o);
                }
                return a.toString();
            } catch (Exception e) { return "[]"; }
        }
        @JavascriptInterface public boolean saveSlot(final int n) {
            if (!started || n < 1 || n > SLOTS) return false;
            final boolean[] ok = { false };
            emu.call(new Runnable() { public void run() { ok[0] = MainActivity.this.saveSlot("slot" + n); } }, 3000);
            return ok[0];
        }
        @JavascriptInterface public String thumb(int n) { return slotThumb(n); }
        @JavascriptInterface public boolean loadSlot(final int n) {
            final File f = new File(stateDir, "slot" + n + ".st");
            if (!started || !f.exists()) return false;
            final boolean[] ok = { false };
            emu.call(new Runnable() { public void run() { ok[0] = Native.stateLoad(f.getAbsolutePath()) == 0; } }, 3000);
            if (ok[0]) ui.post(new Runnable() { public void run() { game.showOsd("LOADED SLOT " + n); } });   // 0.60: on the game too
            return ok[0];
        }
        /** Video snapshot (VRAM, palettes, OAM, LCD registers), refreshed 6 times a second while playing. */
        @JavascriptInterface public String video() { return started ? emu.videoB64 : ""; }
        /** Plays an input sequence ("bits:frames,bits:frames,...", libretro joypad bits) on top of the player's input. */
        @JavascriptInterface public void input(String seq) { if (started) emu.queueInput(seq); }
        @JavascriptInterface public boolean gbaMode() { return prefs.getBoolean("gbaMode", true); }
        /** Equips item i (0-11) the way the game's own inventory does ($CA84). Only while playing. */
        @JavascriptInterface public boolean equip(final int i) {
            if (!started || i < 0 || i > 11) return false;
            final boolean[] ok = { false };
            emu.call(new Runnable() { public void run() {
                if (Gb.inGame() && Native.peek(Gb.ITEMS + i) > 0) { Native.poke(Gb.EQUIPPED, i); ok[0] = true; }
            } }, 500);
            return ok[0];
        }
        @JavascriptInterface public void menu() { ui.post(new Runnable() { public void run() { if (started) openMenu(); } }); }
    }

    /** Bridge for the 3D view (assets/view3d). */
    final class View3dBridge {
        /** "seq|RAM hex|video base64" for the newest frame, or "" when the page already has it. */
        @JavascriptInterface public String frame(int seen) {
            String f = frame3d;
            return !started || f.isEmpty() || f.startsWith(seen + "|") ? "" : f;
        }
        @JavascriptInterface public String rom(int off, int len) { return romB64(off, len); }
        @JavascriptInterface public String cam() { return prefs.getString("cam3d", "FLAT"); }
        @JavascriptInterface public void setCam(String name) { prefs.edit().putString("cam3d", name).apply(); }
    }

    // ------------------------------------------------------------------ emulation thread

    final class Emu extends Thread {
        private final Object pauseLock = new Object();
        private volatile boolean paused = true, quit;
        private final ConcurrentLinkedQueue<Runnable> jobs = new ConcurrentLinkedQueue<Runnable>();
        private int fw, fh;
        private final ByteBuffer px = ByteBuffer.allocateDirect(Native.PIC_W * Native.PIC_H * 2).order(ByteOrder.nativeOrder());
        private int viewW, viewH;
        private final short[] samples = new short[16384];
        private AudioOut audio;
        private boolean firstPic;           // the crash trail's "first picture" waits for this session's first frame
        final VSync vsync = new VSync();
        volatile String stats = "";
        private final byte[] video = new byte[Native.VIDEO_LEN], video3d = new byte[Native.VIDEO_LEN];
        private int seq3d;
        volatile String palHex = "", videoB64 = "";
        /** Scripted input from the Link page (tap-to-dance): pairs of {bits, frames}. */
        private final ConcurrentLinkedQueue<int[]> inputQ = new ConcurrentLinkedQueue<int[]>();
        private int[] inputCur;
        private final DanceBeat beat = new DanceBeat();          // the beat the player's own Select started (0.54)
        private boolean comboHeld, selHeld;
        private long frame;
        private boolean rwFast, rwWas;                  // REWIND (0.65): fast's state taking, and the OSD's last words and frame
        private String rwMsg = "";
        private long rwMsgAt;
        private int lastArea = -1, themeSamples;
        private final java.util.HashMap<Integer, BezelTheme> areaThemes = new java.util.HashMap<Integer, BezelTheme>(),
                candidates = new java.util.HashMap<Integer, BezelTheme>();
        private final java.util.HashMap<Integer, Integer> tally = new java.util.HashMap<Integer, Integer>();

        Emu() { super("emu"); }

        void setPaused(boolean p) {
            paused = p;
            if (p) vsync.stop(); else vsync.start();
            final AudioOut a = audio;
            if (a != null) { if (p) a.pause(); else { a.resync(); a.play(); } }
            synchronized (pauseLock) { pauseLock.notifyAll(); }
        }

        void quit() { quit = true; setPaused(true); }

        /** A dance from the page. Queued on this thread between frames, so DanceBeat can join a beat the player's own Select started
         *  on the right frame; one at a time, as on the 3DS. */
        void queueInput(String seq) {
            final List<int[]> steps = new ArrayList<int[]>();
            for (String part : seq.split(",")) {
                String[] kv = part.trim().split(":");
                if (kv.length != 2) continue;
                try { steps.add(new int[] { Integer.parseInt(kv[0]), Math.max(1, Math.min(600, Integer.parseInt(kv[1]))) }); }
                catch (NumberFormatException ignored) {}
            }
            if (steps.isEmpty()) return;
            call(new Runnable() { public void run() {
                if ((inputCur != null && inputCur[1] > 0) || !inputQ.isEmpty()) return;     // a dance still playing
                inputQ.addAll(beat.join(steps, frame, beat.on() ? cel() : 0));
            } }, 0);
        }

        /** Node 0's cel bank: Shantae's pose (42 and 43 dancing). */
        private int cel() {
            try { return Integer.parseInt(Native.mem("w3:D02E:1"), 16); } catch (NumberFormatException e) { return 0; }
        }

        private long where() {
            return DanceBeat.where(Native.peek(Gb.MAP), Native.peek(0xCB43) | Native.peek(0xCB44) << 8, Native.peek(0xCB45) | Native.peek(0xCB46) << 8);
        }

        private int scripted() {
            if (inputCur == null || inputCur[1] <= 0) inputCur = inputQ.poll();
            if (inputCur == null) return 0;
            inputCur[1]--;
            return inputCur[0];
        }

        /** Runs r on this thread between frames, waiting up to timeoutMs for it to finish. */
        void call(final Runnable r, long timeoutMs) {
            final Object done = new Object();
            final boolean[] fin = { false };
            jobs.add(new Runnable() { public void run() {
                try { r.run(); } finally { synchronized (done) { fin[0] = true; done.notifyAll(); } }
            } });
            synchronized (pauseLock) { pauseLock.notifyAll(); }
            if (timeoutMs <= 0 || Thread.currentThread() == this) return;
            long end = System.currentTimeMillis() + timeoutMs;
            synchronized (done) {
                while (!fin[0]) {
                    long left = end - System.currentTimeMillis();
                    if (left <= 0) break;
                    try { done.wait(left); } catch (InterruptedException e) { break; }
                }
            }
        }

        void newSession() {
            frame = 0; lastArea = -1;
            game.theme = null;
            double rate = Native.rate();
            if (audio != null) { audio.release(); audio = null; }
            CrashReport.step("starting the sound at " + Math.round(rate) + " Hz");
            try {
                audio = new AudioOut((int) Math.round(rate > 0 ? rate : 48000));
                if (!paused) audio.play();
            } catch (RuntimeException e) { CrashReport.step("the sound did not start", e); throw e; }
            firstPic = true;
        }

        /** The picture just run, for a save slot's thumbnail. On the emulation thread. 0.60: the whole frame in the game's own
         *  shape, 16:9 with WIDE VIEW on (the cards fit it without cropping); 0.37-0.59 kept only its 160x144 middle. */
        Bitmap lastFrame() {
            if (fw == 0) return null;
            Bitmap b = Bitmap.createBitmap(fw, fh, Bitmap.Config.RGB_565);
            px.clear(); px.limit(fw * fh * 2); b.copyPixelsFromBuffer(px); px.clear();
            return b;
        }

        /*
         * Pacing: one emulated frame per display refresh (or per N refreshes on 120/144 Hz screens) when the
         * display is within 2% of the NES rate, so every frame is shown exactly once. Otherwise (e.g. 90 Hz) an
         * accumulator decides how many frames to run on each refresh. Audio is resampled to follow (AudioOut).
         * Without vsync ticks (window hidden) it falls back to a timer.
         */
        @Override public void run() {
            long seen = 0, next = System.nanoTime(), statT = System.nanoTime();
            double acc = 0;
            int statFrames = 0, vsyncsSinceRun = 0;
            while (!quit) {
                Runnable j;
                while ((j = jobs.poll()) != null) j.run();
                if (paused || !started) {
                    synchronized (pauseLock) {
                        if ((paused || !started) && jobs.isEmpty() && !quit) {
                            try { pauseLock.wait(200); } catch (InterruptedException ignored) {}
                        }
                    }
                    seen = vsync.count(); next = System.nanoTime(); acc = 0;
                    continue;
                }
                double coreFps = Native.fps(); if (coreFps <= 0) coreFps = 60.0988;
                double hz = vsync.hz();
                int runs;
                double effFps;
                long v = vsync.waitAfter(seen, 50);
                if (v < 0) {                                    // no vsync: timer pacing
                    next += (long) (1e9 / coreFps);
                    long wait = next - System.nanoTime();
                    if (wait > 0) { try { Thread.sleep(wait / 1000000, (int) (wait % 1000000)); } catch (InterruptedException ignored) {} }
                    else if (wait < -100000000) next = System.nanoTime();
                    runs = 1; effFps = coreFps;
                } else {
                    long ticks = Math.min(v - seen, 4);
                    seen = v;
                    next = System.nanoTime();
                    int m = (int) Math.round(hz / coreFps);
                    if (m >= 1 && Math.abs(hz / m - coreFps) / coreFps < 0.02) {
                        vsyncsSinceRun += ticks;
                        runs = vsyncsSinceRun / m;              // normally 1; 2 after a missed refresh
                        vsyncsSinceRun -= runs * m;
                        effFps = hz / m;
                    } else {
                        acc += ticks * coreFps / hz;
                        runs = (int) acc; acc -= runs;
                        effFps = coreFps;
                    }
                    if (runs > 2) runs = 2;
                }
                if (runs == 0) continue;
                boolean rew = rewinding();
                boolean fast = !rew && ffOn;
                if (fast) runs *= 3;
                if (rew != rwWas) {
                    rwWas = rew; rwMsg = "";
                    // the Link page hears a rewind's start and end, not each step (porting-log: "Tell the companion page a
                    // rewind's start and end"): it reads the RAM again when it ends
                    evalLink("window.onRewind&&onRewind(" + rew + ")");
                }
                boolean audioOn = prefs.getBoolean("audio", true);
                int r = 0;
                if (game.wantW > 0 && (game.wantW != viewW || game.wantH != viewH)) {
                    viewW = game.wantW; viewH = game.wantH;
                    Native.view(viewW, viewH);
                }
                if (gfxWant != gfxPacks) { gfxPacks = gfxWant; Native.gfxSet(gfxPacks); }     // HD-2D EFFECTS (0.68)
                // REWIND: while fast, a state every third frame, so a refresh's three frames take one
                if (fast != rwFast && rewindAvailable()) { rwFast = fast; Native.rewindEvery(fast ? 3 : 1); }
                for (int i = 0; i < runs; i++) {
                    if (rew) {                                  // a step back (rewind.c), drawn by a frame with no buttons
                        int s = Native.rewindStep();
                        if (s < 0) break;                       // nothing kept yet (just loaded)
                        int rr = Native.runFrame(0, px);
                        if (rr != 0) r = rr;
                        frame++;
                        Native.audio(samples);                  // no sound going back
                        String m = s == 0 ? "NO FURTHER BACK" : "REWIND";
                        if (!m.equals(rwMsg) || frame - rwMsgAt >= 60) { rwMsg = m; rwMsgAt = frame; game.showOsd(m); }
                        continue;
                    }
                    int turbo = ((frame >> 1) & 1) == 0 ? 0 : ((specialBits & 1) != 0 ? Gb.B : 0) | ((specialBits & 2) != 0 ? Gb.A : 0);
                    int held = keyBits | axisBits | pad.bits;
                    // SELECT alone starts a dance in play: the Link screen pops its dance list up (0.15)
                    boolean sel = (held & Gb.SELECT) != 0 && (held & Gb.START) == 0;
                    boolean selPress = sel && !selHeld && Native.peek(Gb.GAME_STATE) == 2;
                    if (selPress) evalLink("window.onSelect&&onSelect()");
                    selHeld = sel;
                    // SELECT+START opens the pause menu, as Back does: a step a press (the game itself has no use for the pair)
                    if ((held & (Gb.SELECT | Gb.START)) == (Gb.SELECT | Gb.START)) {
                        if (!comboHeld) { comboHeld = true; ui.post(new Runnable() { public void run() { if (!menuOpen) stepBack(); } }); }
                        held &= ~(Gb.SELECT | Gb.START);
                    } else if ((held & (Gb.SELECT | Gb.START)) == 0) comboHeld = false;
                    if (comboHeld) held &= ~(Gb.SELECT | Gb.START);
                    if (beat.on()) beat.check(held | turbo, where());     // she moved or pressed something: the beat is over
                    if (selPress && !comboHeld) beat.select(frame, where(), cel());
                    int rr = Native.runFrame(held | turbo | scripted(), px);
                    if (codeHearts || codeGems) applyCodes();
                    if (rr != 0) r = rr;
                    frame++;
                    int n = Native.audio(samples);
                    if (!fast && audioOn && audio != null) audio.write(samples, n, coreFps / effFps);
                    if (frame % 10 == 0) sampleTheme();
                    if (frame % 600 == 0) saveSram(false);
                }
                if (r != 0) publish(r >> 16, r & 0xFFFF);
                if (v3dOn && r != 0) feed3d();
                statFrames += runs;
                long now = System.nanoTime();
                if (now - statT >= 1000000000L) {
                    stats = String.format("%.1f FPS  %.0f HZ  AUD %d%%", statFrames * 1e9 / (now - statT), hz,
                            audio != null ? (int) (audio.fill * 100) : 0);
                    float gm = game.effectsMs();                // the effects' own time a picture, on their own thread (0.68)
                    if (gm >= 0) stats += String.format("  GFX %.1f", gm);
                    statFrames = 0; statT = now;
                    if (game.showStats) game.postInvalidate();
                }
            }
            if (audio != null) audio.release();
            vsync.stop();
        }

        private void publish(int w, int h) {
            if (firstPic) {                       // 0.65: the crash trail's first picture of a session
                firstPic = false;
                CrashReport.step("first picture " + w + " x " + h + " in a " + game.getWidth() + " x " + game.getHeight() + " view");
            }
            fw = w; fh = h;
            game.post(px, w, h, gfxPack, gfxPacks ? Native.gfxPack(gfxPack) : 0);
        }
        private final ByteBuffer gfxPack = HD2D ? ByteBuffer.allocateDirect(Gfx.PACK_BYTES).order(ByteOrder.nativeOrder()) : null;   // the last picture's packet (0.68)
        private boolean gfxPacks;

        /** The 3D view's frame: room/camera/Shantae RAM (view3d.js poll()) and the video snapshot, taken as the picture
         *  just drawn ends (before the game's vblank work changes scroll, sprites or VRAM). */
        private void feed3d() {
            Native.video(video3d);
            frame3d = (++seq3d) + "|" + Native.mem("C9E9:22,FFDF:1,CB43:4,C39D:1") + "|" + Base64.encodeToString(video3d, Base64.NO_WRAP);
        }

        private void sampleTheme() {
            Native.video(video);
            StringBuilder sb = new StringBuilder(256);
            for (int i = 0; i < 128; i++) sb.append(String.format("%02x", video[0x4000 + i] & 255));
            palHex = sb.toString();
            videoB64 = Base64.encodeToString(video, Base64.NO_WRAP);     // every 10 frames: the Link map follows fades and new rooms
            if (!Gb.inGame()) return;
            int area = areaKey();
            // One border theme per area (and time of day): sample the first few seconds in an area, lock in the most
            // frequent pick and reuse it whenever the player returns, so the border doesn't flicker between screens.
            BezelTheme locked = areaThemes.get(area);
            if (locked != null) { showTheme(locked); return; }
            if (area != lastArea) { lastArea = area; tally.clear(); candidates.clear(); themeSamples = 0; }
            BezelTheme t = BezelTheme.build(video, area);
            if (t == null) return;
            Integer n = tally.get(t.key);
            tally.put(t.key, n == null ? 1 : n + 1);
            if (!candidates.containsKey(t.key)) candidates.put(t.key, t);
            BezelTheme cur = game.theme;
            if (cur == null || cur.area != area) showTheme(t);
            if (++themeSamples >= 12) {
                int bestKey = t.key, bestN = -1;
                for (java.util.Map.Entry<Integer, Integer> e : tally.entrySet())
                    if (e.getValue() > bestN) { bestN = e.getValue(); bestKey = e.getKey(); }
                BezelTheme best = candidates.get(bestKey);
                areaThemes.put(area, best);
                showTheme(best);
            }
        }

        private void showTheme(BezelTheme t) {
            if (game.theme == t) return;
            game.theme = t;
            game.postInvalidate();
        }
    }

    static String md5(byte[] b) {
        try {
            MessageDigest d = MessageDigest.getInstance("MD5");
            StringBuilder sb = new StringBuilder();
            for (byte x : d.digest(b)) sb.append(String.format("%02x", x & 255));
            return sb.toString();
        } catch (Exception e) { return ""; }
    }

    Rect hingeRect() { return root.hinge; }

    // ------------------------------------------------------------------ battery save (the game's own saves)

    /** Runs on the emulation thread. */
    void saveSram(boolean force) { if (started || force) Native.sramSave(sramFile.getAbsolutePath(), force); }

    // ------------------------------------------------------------------ first-start asset extraction

    /** What the extracted title theme depends on: the ROM. */
    String assetKey() {
        long crc = 0;
        if (gfx.rom != null) { CRC32 c = new CRC32(); c.update(gfx.rom, 0, gfx.rom.length); crc = c.getValue(); }
        return ASSET_VERSION + ":" + Long.toHexString(crc);
    }

    boolean assetsReady() {
        return romFile.exists() && new File(assetDir, "title.wav").exists() && assetKey().equals(prefs.getString("assetKey", ""));
    }

    /** Powers the game on with no one watching (native/extract.c) and records the title theme for the launcher.
     *  Nothing from the game ships in the APK; this is the player's own ROM, run once. Never touches the player's
     *  save RAM. 0.28: the menu-art snapshots (0.2-0.27) are no longer taken. */
    void ensureAssets() {
        if (extracting || started || !romFile.exists() || gfx.rom == null || assetsReady()) return;
        if (!Gb.isShantae(gfx.rom)) return;
        extracting = true;
        final String key = assetKey();
        evalMenu("window.refresh&&refresh()");
        CrashReport.step("first-start recording of the title music from the ROM");
        emu.call(new Runnable() { public void run() {
            int r = -1;
            try {
                for (File f : assetDir.listFiles()) f.delete();
                applyCoreOptions();
                Native.setOverclock(false);                     // the route's timings are for the original speed
                if (Native.load(romFile.getAbsolutePath()) == 0) {
                    r = Native.extract(assetDir.getAbsolutePath());
                    Native.unload();
                }
            } finally {
                CrashReport.step("first-start recording: " + (r == 0 ? "ok" : "FAILED " + r));
                Native.setOverclock(prefs.getBoolean("overclock", true));
                if (r == 0) prefs.edit().putString("assetKey", key).apply();
                extracting = false;
                final boolean ok = r == 0;
                ui.post(new Runnable() { public void run() {
                    evalMenu("window.onAssets&&onAssets(" + ok + ")");
                    evalLink("window.onAssets&&onAssets()");
                } });
            }
        } }, 0);
        ui.postDelayed(new Runnable() { public void run() {
            if (!extracting) return;
            evalMenu("window.onExtract&&onExtract(" + Native.extractProgress() + ")");
            ui.postDelayed(this, 150);
        } }, 150);
    }

    /** The game's own title theme (extracted), on the launcher only. Ends, pauses 2 s, starts again. */
    void playTitleMusic(boolean on) {
        titleMusicWanted = on;
        if (!on) { if (titleMusic != null) { try { titleMusic.pause(); } catch (Exception ignored) {} } return; }
        File wav = new File(assetDir, "title.wav");
        if (!wav.exists() || extracting) return;
        try {
            if (titleMusic == null) {
                titleMusic = new android.media.MediaPlayer();
                titleMusic.setDataSource(wav.getAbsolutePath());
                titleMusic.setVolume(0.6f, 0.6f);
                titleMusic.prepare();
                titleMusic.setOnCompletionListener(new android.media.MediaPlayer.OnCompletionListener() {
                    public void onCompletion(final android.media.MediaPlayer mp) {
                        ui.postDelayed(new Runnable() { public void run() {
                            if (titleMusicWanted && titleMusic == mp && !started) { mp.seekTo(0); mp.start(); }
                        } }, 2000);
                    }
                });
            }
            if (!titleMusic.isPlaying()) titleMusic.start();
        } catch (Exception e) { if (titleMusic != null) titleMusic.release(); titleMusic = null; }
    }

    /** Key for border themes: map/area plus day/night. */
    int areaKey() { return Gb.area() * 2 + (Gb.night() ? 1 : 0); }
    String areaName() { return Gb.areaName(); }
    String clockText() { return Gb.clockText(); }

    // ------------------------------------------------------------------ RetroAchievements (0.61, softcore only)
    // Secret of Mana Dual 0.34's and Wario Land 2 Dual 0.14's way (Dual Playbook 13): Ra.java drives native/ra.c (the login,
    // the set at each game, the network, the messages); this gives it the native calls, the preferences, the messages and
    // the login box. The frames are runFrame's own (gbjni.c), and progress goes beside each state there.

    Ra ra;
    /** The Activity is in front (rc_client's pings and retries run from raTick while not in play). */
    volatile boolean resumed;

    /** The library has the ra* calls: the gambatte build does, the recomp alpha's (native/recomp) doesn't. */
    static boolean raAvailable() {
        try { Native.raUserAgent(); return true; } catch (Throwable e) { return false; }
    }

    /** The ROM in play: the Dual takes one ROM, so its file is enough (a new pick gets a new time), and a set isn't
     *  fetched again for the same file. */
    String romKey() { return romFile.length() + ":" + romFile.lastModified(); }

    final Ra.Core raCore = new Ra.Core() {
        public boolean init() { return Native.raInit(); }
        public void login(byte[] u, byte[] s, boolean token) { Native.raLogin(u, s, token); }
        public void logout() { Native.raLogout(); }
        public void load(String rom) { Native.raLoad(rom); }
        public void unload() { Native.raUnload(); }
        public void reset() { Native.raReset(); }
        public void idle() { Native.raIdle(); }
        public String[] next(int ms) { return Native.raNext(ms); }
        public void reply(int id, int status, byte[] body) { Native.raReply(id, status, body); }
        public byte[] poll() { return Native.raPoll(); }
        public byte[] user() { return Native.raUser(); }
        public byte[] game() { return Native.raGame(); }
        public byte[] list() { return Native.raList(); }
        public String agentClause() { return Native.raUserAgent(); }
    };

    final Ra.Store raStore = new Ra.Store() {
        public boolean flag(String k) { return prefs.getBoolean(k, false); }
        public void flag(String k, boolean v) { prefs.edit().putBoolean(k, v).apply(); }
        public String str(String k) { return prefs.getString(k, null); }
        public void str(String k, String v) {
            if (v == null) prefs.edit().remove(k).apply(); else prefs.edit().putString(k, v).apply();
        }
    };

    final Ra.Ui raUi = new Ra.Ui() {
        /** Cards over the game: only while a game runs (the menu says the rest). */
        public void card(String head, String title, String desc, String image) { if (started) game.showCard(head, title, desc, image); }
        public void say(String m) { evalMenu("window.say&&say(" + JSONObject.quote(Ra.plain(m)) + ")"); }
        public void refresh() { evalMenu("window.refresh&&refresh()"); }
    };

    /** Five times a second, the events as messages; once a second rc_client's pings and retries while no frames run
     *  (the menu, paused, the launcher, the app behind another). */
    int raTicks;
    final Runnable raTick = new Runnable() { public void run() {
        ra.pump();
        if (++raTicks % 5 == 0 && !(started && !menuOpen && resumed)) ra.idle();
        ui.postDelayed(this, 200);
    } };

    android.app.AlertDialog raDialog;

    /** SETTINGS > RETROACHIEVEMENTS > LOG IN: the player's RetroAchievements.org name and password, typed here (the
     *  password field never reaches the menu page). The password goes to Ra.login once and the field is cleared. */
    void showRaLogin() {
        if (raDialog != null) return;
        float dp = getResources().getDisplayMetrics().density;
        int padPx = (int) (20 * dp);
        android.widget.LinearLayout box = new android.widget.LinearLayout(this);
        box.setOrientation(android.widget.LinearLayout.VERTICAL);
        box.setPadding(padPx, padPx / 2, padPx, 0);
        android.widget.TextView note = new android.widget.TextView(this);
        note.setText("Your RetroAchievements.org account. The password is sent once, to retroachievements.org, and "
                + "not kept: the app keeps the login token it gets back. Softcore only.");
        note.setPadding(0, 0, 0, padPx / 2);
        final android.widget.EditText name = new android.widget.EditText(this);
        name.setHint("User name");
        name.setSingleLine(true);
        name.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        if (Build.VERSION.SDK_INT >= 26) name.setAutofillHints(View.AUTOFILL_HINT_USERNAME);
        name.setText(ra.savedName());
        final android.widget.EditText pass = new android.widget.EditText(this);
        pass.setHint("Password");
        pass.setSingleLine(true);
        pass.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        if (Build.VERSION.SDK_INT >= 26) pass.setAutofillHints(View.AUTOFILL_HINT_PASSWORD);
        box.addView(note);
        box.addView(name);
        box.addView(pass);
        final android.app.AlertDialog d = new android.app.AlertDialog.Builder(this,
                android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("RetroAchievements")
                .setView(box)
                .setPositiveButton("Log in", null)
                .setNegativeButton("Cancel", null)
                .create();
        d.setOnShowListener(new android.content.DialogInterface.OnShowListener() {
            public void onShow(android.content.DialogInterface di) {
                d.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener(new View.OnClickListener() {
                    public void onClick(View v) {
                        String n = name.getText().toString().trim();
                        android.text.Editable e = pass.getText();
                        if (n.isEmpty() || e.length() == 0) return;
                        char[] pw = new char[e.length()];
                        e.getChars(0, e.length(), pw, 0);
                        e.clear();
                        ra.login(n, pw);   // wipes pw
                        d.dismiss();
                    }
                });
                (name.length() == 0 ? name : pass).requestFocus();
            }
        });
        d.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() {
            public void onDismiss(android.content.DialogInterface di) {
                pass.getText().clear();
                raDialog = null;
                immersive();
                if (menuOpen) menu.requestFocus();
            }
        });
        d.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE);
        raDialog = d;
        d.show();
    }

    /** The menu's view of RetroAchievements (Host.info's "ra"), its text in the game's letters (Ra.plain). Any thread. */
    JSONObject raJson() throws Exception {
        JSONObject r = new JSONObject();
        if (ra == null) return r;
        r.put("on", ra.on());
        String[] u = ra.userInfo();
        r.put("user", u != null ? Ra.plain(u[0]) : "");
        r.put("points", u != null ? u[1] : "");
        r.put("saved", Ra.plain(ra.savedName()));
        r.put("state", ra.user == Ra.USER_LOGGING_IN ? "busy" : ra.user == Ra.USER_FAILED ? "failed"
                : ra.user == Ra.USER_IN ? "in" : "none");
        r.put("err", Ra.plain(ra.userErr));
        String[] g = ra.gameInfo();
        if (g != null) { r.put("game", Ra.plain(g[0])); r.put("unlocked", g[1]); r.put("total", g[2]); }
        r.put("loading", ra.game == Ra.GAME_LOADING);
        r.put("noSet", ra.game == Ra.GAME_NO_SET);
        r.put("gameErr", ra.game == Ra.GAME_FAILED ? Ra.plain(ra.gameErr) : "");
        return r;
    }
}
