package com.rexauto.port;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.widget.FrameLayout;
import android.view.KeyEvent;
import android.graphics.drawable.GradientDrawable;
import static com.rexauto.port.Harbour.*;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.database.Cursor;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileWriter;
import java.io.InputStream;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * The launcher. Knows exactly which game this APK was recompiled for
 * (title + title ID baked in at build time via BuildConfig), so it can tell
 * the user what to drop in and refuse the wrong disc. Takes an ISO or an already-extracted folder, unpacks into the app's own
 * storage (no permissions needed), then offers graphics settings and Play.
 */
public class SetupActivity extends Activity {
    private static final int REQ_PICK_FILE = 1;
    private static final int REQ_PICK_TREE = 2;
    private static final int REQ_PICK_DRIVER = 3;

    private TextView status;
    private ProgressBar progress;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private volatile boolean busy;

    private Harbour h;
    private int page;
    private boolean verified;
    private int revision;
    private static final int GREEN=0xff6df3a6;
    private static final int CORAL=0xffff9587;

    private void result(String message,boolean success){
        int color=success?GREEN:CORAL;
        status.setTextColor(color);
        status.setBackground(h.tile(success?0xed0d392e:0xed471f23,success?0x804ad594:0x80ff8277));
        status.setPadding(h.u(13),h.u(8),h.u(13),h.u(8));
        status.setText((success?"✓    ":"!    ")+message);
    }
    private void checked(String error){
        verified=error==null;
        status.setOnClickListener(null);
        status.setClickable(verified);
        status.setFocusable(verified);
        status.setMinHeight(h.u(43));
        if(verified){
            result(page==0?"Game verified    ›":"Game verified     /     View checks    ›",true);
            status.setOnClickListener(v->verificationDetails());
            status.setContentDescription("Game verified. Show verification details");
            status.setGravity(Gravity.CENTER);
            status.setOnFocusChangeListener((v,focus)->{
                if(verified)v.setBackground(h.tile(0xed0d392e,focus?PAPER:0x804ad594));
            });
        }
        else {
            status.setContentDescription(null);
            result(error,false);
        }
    }
    private void verificationDetails(){
        android.app.Dialog dialog=new android.app.Dialog(this);
        dialog.requestWindowFeature(android.view.Window.FEATURE_NO_TITLE);
        LinearLayout body=h.stack(true);
        int inset=h.u(25);
        body.setPadding(inset,inset,inset,inset);
        body.setBackground(h.tile(INK,0xff315451));
        body.addView(h.type("✓    Game verified",26,GREEN,true));
        h.gap(body,8);
        body.addView(h.type("Xbox 360    /    Disc 76B40B17    /    Version 0.0.0.10",15,MIST,false));
        h.gap(body,22);
        body.addView(h.type("✓    SHA-256 checksum matched",18,GREEN,true));
        h.gap(body,7);
        body.addView(h.type("The installed default.xex matches the supported retail build.",15,PAPER,false));
        h.gap(body,9);
        String sha=GameFiles.RETAIL_SHA256;
        TextView digest=h.type(sha.substring(0,32)+"\n"+sha.substring(32),14,MIST,false);
        digest.setTypeface(Typeface.MONOSPACE);
        digest.setTextIsSelectable(true);
        body.addView(digest);
        h.gap(body,19);
        body.addView(h.type("✓    Core files found",18,GREEN,true));
        h.gap(body,7);
        body.addView(h.type("All 18 required archives and indexes are present and nonempty. The data folder exists. Only default.xex was hashed, so this check does not verify the entire disc image.",15,PAPER,false));
        h.gap(body,20);
        TextView close=h.action("Done",true,dialog::dismiss);
        body.addView(close,-1,h.u(44));
        ScrollView scroll=new ScrollView(this);
        scroll.addView(body);
        dialog.setContentView(scroll);
        dialog.getWindow().setBackgroundDrawableResource(android.R.color.transparent);
        dialog.getWindow().setDimAmount(.73f);
        dialog.getWindow().getDecorView().setSystemUiVisibility(5894);
        dialog.show();
        dialog.getWindow().setLayout(h.u(520),WindowManager.LayoutParams.WRAP_CONTENT);
        close.requestFocus();
    }

    private View defaultAction;
    private static final int EXPORT=41, EDIT_OPTIONS=42;
    private final String[] tabs={"Play","Game files","Display","Drivers","Reports"};

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        immersive();
        h=new Harbour(this);
        crashes=new CrashInbox(this);
        show(GameFiles.hasValidGameRoot(this)?0:1);
        if(GameFiles.hasValidGameRoot(this)){
            int token=revision;
            File xex=new File(GameFiles.configuredGameRoot(this),"default.xex");
            new Thread(()->{
                String error=validate(xex);
                ui.post(()->{
                    if(token!=revision || isDestroyed())return;
                    verified=error==null;
                    if(page<=1)checked(error);
                });
            }).start();
        }
    }

    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(5894);
    }
    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if(focus) immersive();
    }
    @Override public void onBackPressed(){
        if(!busy) {
            if(page!=0 && GameFiles.hasValidGameRoot(this)) show(0);
            else super.onBackPressed();
        }
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e){
        if(busy) return true;
        int k=e.getKeyCode();
        if(k==KeyEvent.KEYCODE_BUTTON_A){
            View focused=getCurrentFocus();
            if(e.getAction()==KeyEvent.ACTION_UP && !e.isCanceled())
                (focused!=null && focused.isClickable()?focused:defaultAction).performClick();
            return true;
        }
        if(k==KeyEvent.KEYCODE_BUTTON_L1||k==KeyEvent.KEYCODE_BUTTON_R1){
            if(e.getAction()==0 && e.getRepeatCount()==0) show((page+(k==KeyEvent.KEYCODE_BUTTON_L1?tabs.length-1:1))%tabs.length);
            return true;
        }
        if(k==KeyEvent.KEYCODE_BUTTON_B){
            if(e.getAction()==1) onBackPressed();
            return true;
        }
        return super.dispatchKeyEvent(e);
    }
    private void refresh(){show(page);}
    private void show(int index){
        if(busy) return;
        flushSave();
        page=index;
        boolean ready=GameFiles.hasValidGameRoot(this);
        FrameLayout frame=new FrameLayout(this);
        ImageView scene=new ImageView(this);
        scene.setImageResource(R.drawable.harbour);
        scene.setScaleType(ImageView.ScaleType.CENTER_CROP);
        frame.addView(scene,-1,-1);
        scene.setForeground(new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
            new int[]{0xef04151c,index==0?0x55041218:0xeb05181f,0x10041218}));
        LinearLayout shell=h.stack(true);
        frame.addView(shell,-1,-1);
        int pad=h.u(44);
        shell.setPadding(pad,h.u(36),pad,h.u(12));
        LinearLayout nav=h.stack(false);
        shell.addView(nav,-1,h.u(46));
        TextView seal=h.type("港",23,PAPER,true);
        seal.setGravity(Gravity.CENTER);
        seal.setBackground(h.tile(0xffb33b26,0xfff18a59));
        nav.addView(seal,h.u(34),h.u(34));
        h.gap(nav,25);
        for(int i=0;i<tabs.length;i++){
            final int tab=i;
            TextView t=h.action(tabs[i],false,()->show(tab));
            t.setTextColor(i==index?AMBER:PAPER);
            t.setBackgroundColor(0x70041720);
            t.setOnFocusChangeListener((v,f)->v.setBackgroundColor(f?0xff28505a:0x70041720));
            LinearLayout item=h.stack(true);
            item.addView(t,-1,h.u(41));
            View bar=new View(this);
            if(i==index) bar.setBackgroundColor(AMBER);
            item.addView(bar,-1,h.u(2));
            nav.addView(item,h.u(i==1?116:94),-1);
        }
        h.grow(nav);
        TextView model=h.type(android.os.Build.MODEL,14,PAPER,true);
        model.setShadowLayer(6,0,2,Color.BLACK);
        nav.addView(model);
        ScrollView scroll=new ScrollView(this);
        scroll.setFillViewport(true);
        shell.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout body=h.stack(true);
        scroll.addView(body);
        body.setPadding(h.u(2),h.u(8),0,h.u(6));
        TextView first;
        if(index==0){
            TextView title=h.type("SLEEPING\nDOGS",81,PAPER,true);
            title.setTypeface(Typeface.create("sans-serif-condensed",Typeface.BOLD_ITALIC));
            title.setLetterSpacing(-0.045f);
            title.setLineSpacing(0,.86f);
            body.addView(title);
            h.gap(body,14);
            int cap=new GraphicsSettings(this).fpsCap();
            body.addView(h.type(ready?"Xbox 360     /     "+(cap==0?"Uncapped":cap+" FPS limit"):"Add your Xbox 360 game to begin",16,MIST,false));
            h.gap(body,20);
            first=h.action(ready?"▶     Start game":"Set up game",true,()->{if(ready) launchGame();else show(1);});
            body.addView(first,h.u(240),h.u(55));
        } else if(index==1){
            if(!ready){
                body.addView(h.type("1   Choose game      /      2   Confirm install      /      3   Verify files",14,SEA,true));
                h.gap(body,18);
            }
            heading(body,ready?"Game installed":"Set up Sleeping Dogs",ready?
                "Xbox 360   /   53510811\nCheck the executable and required game files before playing.":
                "Select your Xbox 360 disc image or folder with default.xex and game data.\nExtract RAR archives first. Use disc 76B40B17, version 0.0.0.10.");
            first=pair(body,ready?"Verify game":"Choose folder",ready?this::verify:this::pickFolder,
                ready?"Remove game":"Choose ISO",ready?this::reset:this::pickFile);
        } else if(index==2){
            first=display(body);
        } else if(index==3){
            first=drivers(body);
        } else {
            body.addView(h.type("Reports",34,PAPER,true));
            h.gap(body,10);
            first=null;
            if(crashes.latest()!=null){
                first=pair(body,"Latest crash",()->crashDialog(true),"View logs",this::showLogsDialog);
                h.gap(body,7);
                body.addView(h.type("Review the summary or open a public GitHub issue.",15,MIST,false));
            }else{
                body.addView(h.type("No crash report saved",16,SEA,true));
            }
            h.gap(body,18);
            body.addView(h.type("Performance    /    "+Session.count(this)+" of 20 saved",18,PAPER,true));
            h.gap(body,6);
            body.addView(h.type("Press Back in game and choose Save report. Exports include your device model.",15,MIST,false));
            h.gap(body,12);
            if(first==null)first=pair(body,"Export reports",this::exportBackup,"View logs",this::showLogsDialog);
            else pair(body,"Export reports",this::exportBackup,"Browse issues",
                ()->openBrowser(Uri.parse(CrashSummary.TRACKER)));
        }
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setMax(1000);
        progress.setVisibility(View.GONE);
        body.addView(progress,h.u(510),h.u(14));
        status=h.type("",15,AMBER,true);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        h.gap(body,10);
        status.setMaxWidth(h.u(index==0?400:550));
        status.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        body.addView(status,-2,-2);
        if(index==2)status.setVisibility(View.GONE);
        if(index<=1 && ready && verified) checked(null);
        LinearLayout footer=h.stack(false);
        footer.setBackgroundColor(0xa504151b);
        footer.setPadding(h.u(12),0,h.u(12),0);
        footer.addView(h.type("L1   /   R1     Switch tabs         A     Select         B     Back",14,PAPER,true));
        h.grow(footer);
        footer.addView(h.type("Back in game opens quick controls",13,MIST,false));
        shell.addView(footer,-1,h.u(38));
        setContentView(frame);
        defaultAction=first;
        first.requestFocus();
    }
    private void heading(LinearLayout p,String title,String detail){
        p.addView(h.type(title,37,PAPER,true));
        h.gap(p,14);
        TextView copy=h.type(detail,16,MIST,false);
        copy.setLineSpacing(h.u(5),1);
        p.addView(copy,h.u(540),-2);
        h.gap(p,24);
    }
    private TextView pair(LinearLayout p,String a,Runnable one,String b,Runnable two){
        LinearLayout row=h.stack(false);
        TextView first=h.action(a,true,one);
        row.addView(first,h.u(202),h.u(51));
        h.gap(row,12);
        row.addView(h.action(b,false,two),h.u(202),h.u(51));
        p.addView(row);
        return first;
    }
    private void verify(){
        revision++;
        status.setTextColor(AMBER);
        status.setBackground(null);
        status.setText("Checking files...");
        setBusy(true);
        new Thread(()->{
            String error=validate(new File(GameFiles.configuredGameRoot(this),"default.xex"));
            ui.post(()->{setBusy(false);checked(error);});
        }).start();
    }
    private void exportBackup(){
        if(Session.count(this)==0){status.setText("Press Back while playing and choose Save report first.");return;}
        startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/json")
            .putExtra(Intent.EXTRA_TITLE,"harbour-reports.json").addCategory(Intent.CATEGORY_OPENABLE),EXPORT);
    }

    private File logsDir() {
        File ext = getExternalFilesDir(null);
        return new File(ext, "logs");
    }

    private File crashFile() { return new File(logsDir(), "crash.txt"); }

    private File gameLog() { return new File(logsDir(), BuildConfig.PROJECT + ".log"); }

    static String tail(File f, int maxChars) {
        if (f == null || !f.isFile()) return "";
        try (java.io.RandomAccessFile raf = new java.io.RandomAccessFile(f, "r")) {
            long len = raf.length();
            long from = Math.max(0, len - maxChars);
            raf.seek(from);
            byte[] buf = new byte[(int) (len - from)];
            raf.readFully(buf);
            return new String(buf, java.nio.charset.StandardCharsets.UTF_8);
        } catch (Exception e) {
            return "";
        }
    }

    private CrashInbox crashes;
    private static final int EXPORT_CRASH=43;

    @Override protected void onResume(){
        super.onResume();
        if(crashes.collect(crashFile())){
            if(page==4)show(4);
            crashDialog(false);
        }
    }

    private void crashDialog(boolean review){
        String report=crashes.latest();
        if(report==null)return;
        android.app.Dialog dialog=new android.app.Dialog(this);
        dialog.requestWindowFeature(android.view.Window.FEATURE_NO_TITLE);
        LinearLayout box=h.stack(true);
        int p=h.u(22);
        box.setPadding(p,p,p,p);
        box.setBackground(h.tile(INK,0xff315451));
        box.addView(h.type("REPORTS     /     SAVED ON DEVICE",13,SEA,true));
        h.gap(box,7);
        box.addView(h.type(review?"Review crash report":"The game closed unexpectedly",25,PAPER,true));
        h.gap(box,10);
        if(review){
            TextView preview=h.type(report,14,PAPER,false);
            preview.setTextIsSelectable(true);
            preview.setTypeface(Typeface.MONOSPACE);
            preview.setPadding(h.u(12),h.u(8),h.u(12),h.u(8));
            preview.setBackground(h.tile(0xff102730,0xff315451));
            ScrollView details=new ScrollView(this);
            details.addView(preview);
            box.addView(details,-1,h.u(128));
            h.gap(box,7);
            box.addView(h.action(crashes.scene().isEmpty()?"Add scene or mission (optional)":"Edit scene or mission",
                false,()->editScene(dialog)),-1,h.u(36));
            h.gap(box,10);
        }
        box.addView(h.type(review?
            "GitHub receives this summary when you open the draft. Issues on wheneverelse/sleeping-droids are public once posted.":
            "Would you like to report this crash on GitHub? Review the summary first or find it later in Reports. Nothing has been sent.",16,MIST,false));
        h.gap(box,16);
        TextView primary=h.action(review?"Open GitHub draft":"Review report",true,()->{
            if(review)openIssue(report);
            else {dialog.dismiss();crashDialog(true);}
        });
        box.addView(primary,-1,h.u(44));
        h.gap(box,8);
        LinearLayout actions=h.stack(false);
        if(review){
            actions.addView(h.action("Copy",false,()->copyText(report)),new LinearLayout.LayoutParams(0,h.u(42),1));
            h.gap(actions,8);
            actions.addView(h.action("Save .txt",false,()->startActivityForResult(
                new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("text/plain")
                    .putExtra(Intent.EXTRA_TITLE,"sleeping-droids-crash.txt")
                    .addCategory(Intent.CATEGORY_OPENABLE),EXPORT_CRASH)),
                new LinearLayout.LayoutParams(0,h.u(42),1));
            h.gap(actions,8);
        }
        actions.addView(h.action(review?"Done":"Later",false,dialog::dismiss),
            new LinearLayout.LayoutParams(0,h.u(42),1));
        box.addView(actions);
        dialog.setContentView(box);
        dialog.getWindow().setBackgroundDrawableResource(android.R.color.transparent);
        dialog.getWindow().setDimAmount(.75f);
        dialog.getWindow().getDecorView().setSystemUiVisibility(5894);
        dialog.show();
        dialog.getWindow().setLayout(h.u(510),WindowManager.LayoutParams.WRAP_CONTENT);
        primary.requestFocus();
    }

    private void editScene(android.app.Dialog review){
        EditText field=new EditText(this);
        field.setSingleLine(true);
        field.setHint("For example, Follow Naz at the docks");
        field.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(96)});
        field.setText(crashes.scene());
        field.setSelection(field.length());
        new AlertDialog.Builder(this).setTitle("Where were you in the game?")
            .setMessage("Add a mission, checkpoint or location. Leave out personal details. Clear the field to remove it.")
            .setView(field).setNegativeButton("Cancel",null)
            .setPositiveButton("Save",(d,w)->{
                crashes.scene(field.getText().toString());
                review.dismiss();
                crashDialog(true);
            }).show();
    }

    private void openIssue(String report){
        Uri draft=Uri.parse(CrashSummary.TRACKER+"/new").buildUpon()
            .appendQueryParameter("title","[Android] "+report.split("\\n",2)[0])
            .appendQueryParameter("body",CrashSummary.draft(report)).build();
        openBrowser(draft);
    }

    private void openBrowser(Uri target){
        try {startActivity(new Intent(Intent.ACTION_VIEW,target));}
        catch(android.content.ActivityNotFoundException e){
            Toast.makeText(this,"No browser available. Copy the summary or save a text file.",Toast.LENGTH_LONG).show();
        }
    }

    private void showLogsDialog() {
        String prev = tail(new File(logsDir(), "crash.prev.txt"), 4000);
        String cur = tail(crashFile(), 4000);
        String log = tail(gameLog(), 6000);
        String prof = tail(new File(logsDir(), "profile.txt"), 5000);
        String text = (cur.isEmpty() ? prev : cur);
        if (!text.isEmpty()) text = "--- last crash ---\n" + text + "\n";
        if (!prof.isEmpty()) text += "--- profile (where CPU time goes) ---\n" + prof + "\n";
        text += "--- " + BuildConfig.PROJECT + ".log (tail) ---\n" + (log.isEmpty() ? "(no log yet)" : log);
        final String all = text;
        TextView tv = new TextView(this);
        tv.setText(all);
        tv.setTextSize(11);
        tv.setTypeface(Typeface.MONOSPACE);
        tv.setTextIsSelectable(true);
        int p = (int) (12 * getResources().getDisplayMetrics().density);
        tv.setPadding(p, p, p, p);
        ScrollView sv = new ScrollView(this);
        sv.addView(tv);
        new AlertDialog.Builder(this)
                .setTitle("Raw logs may contain private paths")
                .setView(sv)
                .setPositiveButton(R.string.share, (d, w) -> shareText(BuildConfig.PROJECT + " log", all))
                .setNeutralButton(R.string.copy, (d, w) -> copyText(all))
                .setNegativeButton(android.R.string.ok, null)
                .show();
    }

    private void shareText(String subject, String text) {
        Intent i = new Intent(Intent.ACTION_SEND);
        i.setType("text/plain");
        i.putExtra(Intent.EXTRA_SUBJECT, subject);
        i.putExtra(Intent.EXTRA_TEXT, text);
        try { startActivity(Intent.createChooser(i, subject)); } catch (Exception e) { copyText(text); }
    }

    private void copyText(String text) {
        android.content.ClipboardManager cm = (android.content.ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        if (cm != null) cm.setPrimaryClip(android.content.ClipData.newPlainText("log", text));
        Toast.makeText(this, R.string.copied, Toast.LENGTH_SHORT).show();
    }

    private void pickFile() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        i.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"application/octet-stream", "application/x-iso9660-image", "*/*"});
        startActivityForResult(i, REQ_PICK_FILE);
    }

    private void pickFolder() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivityForResult(i, REQ_PICK_TREE);
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if(req==EDIT_OPTIONS){
            if(res==RESULT_OK && feedback!=null){
                feedback.setTextColor(GREEN);
                feedback.setText("✓   Runtime options saved");
            }
            return;
        }
        if (res != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if(req==EXPORT_CRASH){
            String report=crashes.latest();
            if(report==null)return;
            new Thread(()->{
                try(java.io.OutputStream out=getContentResolver().openOutputStream(uri,"wt")){
                    out.write(report.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                }catch(Exception e){
                    ui.post(()->Toast.makeText(this,"Could not save report",Toast.LENGTH_LONG).show());
                    return;
                }
                ui.post(()->Toast.makeText(this,"✓  Crash report saved",Toast.LENGTH_SHORT).show());
            }).start();
            return;
        }
        if(req==EXPORT){
            setBusy(true);
            new Thread(()->{
                try{ Session.export(this,uri); ui.post(()->result("Backup saved.",true)); }
                catch(Exception ex){ui.post(()->result("Could not save backup. Choose another location.",false));}
                ui.post(()->setBusy(false));
            }).start();
        } else if(req==REQ_PICK_DRIVER) importDriver(uri);
        else if(!GameFiles.hasValidGameRoot(this)) {
            new AlertDialog.Builder(this).setTitle("Install Sleeping Dogs?")
                .setMessage("Copy the selected game into app storage and check the retail build. Keep this screen open until setup finishes.")
                .setNegativeButton("Cancel",null).setPositiveButton("Install",(d,i)->{
                    if(req==REQ_PICK_FILE) importFile(uri); else importTree(uri);
                }).show();
        }
    }

    @Override public boolean dispatchTouchEvent(android.view.MotionEvent event) {
        return busy || super.dispatchTouchEvent(event);
    }
    private void setBusy(boolean b) {
        busy=b;
        if(b) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        progress.setVisibility(b ? View.VISIBLE : View.GONE);
        progress.setIndeterminate(true);
    }

    private void post(String s) { ui.post(() -> status.setText(s)); }

    private void postProgress(String s, long done, long total) {
        ui.post(() -> {
            progress.setIndeterminate(total <= 0);
            if (total > 0) progress.setProgress((int) (done * 1000 / total));
            status.setText(String.format(Locale.US, "%s  %d / %d MB", s, done >> 20, total >> 20));
        });
    }

    /** Disc image picked with the document picker. */
    private void importFile(Uri uri) {
        setBusy(true);
        String name = displayName(uri);
        post(getString(R.string.status_reading, name));
        new Thread(() -> {
            File dest = staging();
            deleteRecursively(dest);
            try {
                IsoExtractor iso = IsoExtractor.open(getContentResolver(), uri);
                File xex;
                if (iso != null) {
                    dest.mkdirs();
                    xex = iso.extractAll(dest, this::postProgress);
                    iso.close();
                    if (xex == null) throw new Exception(getString(R.string.err_no_xex_in_iso));
                } else if ((xex = importPackage(uri, name, dest)) != null) {
                    // CON/LIVE/PIRS handled
                } else {
                    throw new Exception("Choose the full extracted game folder or an Xbox 360 ISO.");
                }
                finish(xex);
            } catch (Exception e) {
                fail(e.getMessage());
            }
        }, "import").start();
    }

    /**
     * CON / LIVE / PIRS picked as a single file: STFS (XBLA, arcade titles) is
     * unpacked entry by entry; a single-file Games-on-Demand image goes through
     * the GDFX path. A multi-part GoD needs its ".data" folder, so the user is
     * pointed at the folder picker. Returns null when the file is not a package.
     */
    private File importPackage(Uri uri, String name, File dest) throws Exception {
        java.nio.ByteBuffer hdr;
        android.os.ParcelFileDescriptor pfd = getContentResolver().openFileDescriptor(uri, "r");
        if (pfd == null) return null;
        java.nio.channels.FileChannel ch = new java.io.FileInputStream(pfd.getFileDescriptor()).getChannel();
        hdr = StfsExtractor.readHeader(ch);
        if (hdr == null) { ch.close(); pfd.close(); return null; }
        dest.mkdirs();
        if (StfsExtractor.volumeType(hdr) == StfsExtractor.VOLUME_SVOD) {
            ch.close(); pfd.close();
            if (hdr.getInt(0x39D) > 1)
                throw new Exception(getString(R.string.err_god_needs_folder, name));
            StfsExtractor.Found f = new StfsExtractor.Found(uri, name, hdr, null);
            post(getString(R.string.status_reading, name + " (Games on Demand)"));
            IsoExtractor god = StfsExtractor.openSvod(getContentResolver(), f, null);
            try {
                File xex = god.extractAll(dest, this::postProgress);
                if (xex == null) throw new Exception(getString(R.string.err_no_xex_in_iso));
                return xex;
            } finally { god.close(); }
        }
        post(getString(R.string.status_reading, name + " (STFS)"));
        try {
            File xex = new StfsExtractor.Stfs(ch, hdr).extractAll(dest, this::postProgress);
            if (xex == null) throw new Exception(getString(R.string.err_no_xex_in_stfs, name));
            return xex;
        } finally { ch.close(); pfd.close(); }
    }

    /** Already-extracted folder picked with the tree picker: copy it in. */
    private void importTree(Uri tree) {
        setBusy(true);
        post(getString(R.string.status_copying));
        new Thread(() -> {
            File dest = staging();
            deleteRecursively(dest);
            try {
                dest.mkdirs();
                File xex;
                StfsExtractor.Found pkg = StfsExtractor.findInTree(getContentResolver(), tree, DocumentsContract.getTreeDocumentId(tree), 0);
                if (pkg != null && pkg.volumeType() == StfsExtractor.VOLUME_SVOD) {
                    // Games on Demand dump: <id>/<header> + <header>.data/Data0000..
                    post(getString(R.string.status_reading, pkg.name + " (Games on Demand)"));
                    IsoExtractor god = StfsExtractor.openSvod(getContentResolver(), pkg, tree);
                    try { xex = god.extractAll(dest, this::postProgress); } finally { god.close(); }
                    if (xex == null) throw new Exception(getString(R.string.err_no_xex_in_iso));
                } else if (pkg != null) {
                    post(getString(R.string.status_reading, pkg.name + " (STFS)"));
                    android.os.ParcelFileDescriptor pfd = getContentResolver().openFileDescriptor(pkg.headerDoc, "r");
                    java.nio.channels.FileChannel ch = new java.io.FileInputStream(pfd.getFileDescriptor()).getChannel();
                    try { xex = new StfsExtractor.Stfs(ch, pkg.hdr).extractAll(dest, this::postProgress); }
                    finally { ch.close(); pfd.close(); }
                    if (xex == null) throw new Exception(getString(R.string.err_no_xex_in_stfs, pkg.name));
                } else {
                    long[] counter = {0};
                    copyTree(tree, DocumentsContract.getTreeDocumentId(tree), dest, counter, 0);
                    xex = findXex(dest, 0);
                }
                if (xex == null) throw new Exception(getString(R.string.err_no_xex_in_folder));
                finish(xex);
            } catch (Exception e) {
                fail(e.getMessage());
            }
        }, "import-tree").start();
    }

    private void copyTree(Uri tree, String docId, File dest, long[] counter, int depth) throws Exception {
        if (depth > 12) return;
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, docId);
        List<String[]> rows = new ArrayList<>();
        try (Cursor c = getContentResolver().query(children, new String[]{
                DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE}, null, null, null)) {
            while (c != null && c.moveToNext()) rows.add(new String[]{c.getString(0), c.getString(1), c.getString(2)});
        }
        for (String[] r : rows) {
            String name = r[1] == null ? "file" : r[1].replace("/", "_");
            if(name.equals(".")||name.equals("..")) throw new java.io.IOException("Invalid folder name");
            File out = new File(dest, name);
            if (DocumentsContract.Document.MIME_TYPE_DIR.equals(r[2])) {
                out.mkdirs();
                copyTree(tree, r[0], out, counter, depth + 1);
            } else {
                Uri doc = DocumentsContract.buildDocumentUriUsingTree(tree, r[0]);
                try (InputStream in = getContentResolver().openInputStream(doc)) {
                    IsoExtractor.copyStream(in, out);
                }
                counter[0]++;
                post(getString(R.string.status_copied, counter[0], name));
            }
        }
    }

    private static File findXex(File dir, int depth) {
        if (depth > 4) return null;
        File[] kids = dir.listFiles();
        if (kids == null) return null;
        for (File f : kids) if (f.isFile() && f.getName().equalsIgnoreCase("default.xex")) return f;
        for (File f : kids) if (f.isDirectory()) { File x = findXex(f, depth + 1); if (x != null) return x; }
        return null;
    }

    /** Title-ID gate + write game_root.txt. */
    private void finish(File xex) throws Exception {
        String got = GameFiles.xexTitleId(xex);
        String want = BuildConfig.TITLE_ID;
        if (want != null && !want.isEmpty() && !want.equals("00000000") && got != null && !got.equalsIgnoreCase(want)) {
            String other = TitleDb.lookup(this, got);
            throw new Exception(getString(R.string.err_wrong_game,
                    other != null ? other : ("Title ID " + got), BuildConfig.GAME_TITLE, want));
        }
        String error=validate(xex);
        if(error!=null) throw new Exception(error);
        File game=GameFiles.gameDir(this);
        File source=xex.getParentFile();
        if(game.exists() || !source.renameTo(game))
            throw new Exception("Could not install. Check for an existing game folder in app storage.");
        try {
            java.nio.file.Files.write(GameFiles.configFile(this).toPath(),game.getAbsolutePath().getBytes("UTF-8"));
        } catch(Exception e) {
            game.renameTo(source);
            throw e;
        }
        deleteRecursively(staging());
        ui.post(()->{
            setBusy(false);
            verified=true;
            show(0);
            TextView confirmation=h.type("✓    Game verified",24,GREEN,true);
            confirmation.setPadding(h.u(24),h.u(20),h.u(24),0);
            new AlertDialog.Builder(this).setCustomTitle(confirmation)
                .setMessage("Retail executable verified. Press Back while playing for quick controls.")
                .setPositiveButton("Continue",null).show();
        });
    }

    private File staging(){return new File(GameFiles.gameDir(this).getParentFile(),"import.tmp");}

    private String validate(File xex){
        if(!GameFiles.matchesBuild(xex)) return "Use the original disc 76B40B17 (0.0.0.10).";
        for(String base:new String[]{"Game","Global","SeekFreeBoot","UI","Animation","AnimationNIS","Characters","CharactersHD","Vehicles"})
            for(String ext:new String[]{".big",".bix"}){
                File f=new File(xex.getParentFile(),base+ext);
                if(!f.isFile()||f.length()==0) return "Missing "+f.getName()+". Choose the full game folder.";
            }
        return new File(xex.getParentFile(),"data").isDirectory()?null:"Missing data folder.";
    }

    private void fail(String msg) {
        deleteRecursively(staging());
        ui.post(() -> {
            setBusy(false);
            result(msg == null ? getString(R.string.err_generic) : msg,false);
        });
    }

    private String displayName(Uri uri) {
        try (Cursor c = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) return c.getString(0);
        } catch (Exception ignored) { }
        return uri.getLastPathSegment();
    }

    private void reset() {
        new AlertDialog.Builder(this)
                .setMessage(R.string.reset_confirm)
                .setPositiveButton(android.R.string.ok, (d, w) -> {
                    verified=false;
                    revision++;
                    GameFiles.configFile(this).delete();
                    deleteRecursively(GameFiles.gameDir(this));
                    refresh();
                })
                .setNegativeButton(android.R.string.cancel, null)
                .show();
    }

    private static void deleteRecursively(File f) {
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) deleteRecursively(k);
        //noinspection ResultOfMethodCallIgnored
        f.delete();
    }

    // --- graphics settings --------------------------------------------------
    // --- custom GPU driver (Turnip) ----------------------------------------
    private TextView drivers(LinearLayout body){
        GpuDriver gd=new GpuDriver(this);
        List<GpuDriver.Info> packs=gd.installed();
        String selected=gd.selected(),last=DeviceStats.lastDriver(this);
        long total=0;
        for(GpuDriver.Info pack:packs)total+=pack.bytes;
        LinearLayout header=h.stack(false);
        header.addView(h.type("Graphics drivers",29,PAPER,true));
        h.grow(header);
        TextView add=h.action("＋  Import ZIP",true,this::pickDriver);
        header.addView(add,h.u(153),h.u(42));
        h.gap(header,25);
        body.addView(header,-1,h.u(52));
        body.addView(h.type("Choose the Vulkan driver for the next launch. Only this app uses your selection.",15,MIST,false));
        h.gap(body,14);
        driverRow(body,gd,null,selected==null);
        h.gap(body,16);
        LinearLayout sub=h.stack(false);
        sub.addView(h.type("APP STORAGE",13,AMBER,true));
        h.grow(sub);
        sub.addView(h.type(packs.size()+(packs.size()==1?" driver":" drivers")+"    ·    "+sizeText(total),14,PAPER,true));
        body.addView(sub);
        h.gap(body,7);
        if(packs.isEmpty()){
            LinearLayout empty=h.stack(true);
            empty.setPadding(h.u(18),h.u(14),h.u(18),h.u(14));
            empty.setBackground(h.tile(0xd8102630,0x446cb6bc));
            empty.addView(h.type("Your driver library is empty",18,PAPER,true));
            h.gap(empty,4);
            empty.addView(h.type("Import a trusted Adreno driver ZIP. You choose when to use it.",14,MIST,false));
            body.addView(empty);
        }
        for(GpuDriver.Info info:packs){
            driverRow(body,gd,info,info.slug.equals(selected));
            h.gap(body,6);
        }
        h.gap(body,7);
        if(!last.isEmpty())body.addView(h.type("Last launch     "+last,14,MIST,false));
        if(!GpuDriver.isAdreno())body.addView(h.type("Custom drivers require a supported Adreno device.",14,AMBER,false));
        return add;
    }

    private String sizeText(long bytes){
        return String.format(Locale.US,"%.1f MB",bytes/1000000.);
    }

    private void driverRow(LinearLayout body,GpuDriver gd,GpuDriver.Info info,boolean chosen){
        boolean system=info==null;
        String name=system?"System driver":info.name;
        LinearLayout row=h.stack(false);
        row.setPadding(h.u(14),h.u(12),h.u(14),h.u(12));
        row.setBackground(h.tile(chosen?0xf00c302c:0xed0b2029,chosen?0x996df3a6:0x446cb6bc));
        LinearLayout copy=h.stack(true);
        TextView title=h.type(name,19,PAPER,true);
        title.setSingleLine(true);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        copy.addView(title);
        h.gap(copy,4);
        String detail=system?"Built into Android    ·    Compatibility option":
            (info.tested()?"Recommended for FPS on Odin 3":info.vendor+
                (info.version.isEmpty() || name.contains(info.version)?"":"   "+info.version)+"   ·   Unrated")+
                "    ·    "+sizeText(info.bytes);
        if(!system && !info.compatible())detail="Incompatible with this device    ·    "+sizeText(info.bytes);
        TextView caption=h.type(detail,14,MIST,false);
        caption.setMaxLines(2);
        caption.setEllipsize(android.text.TextUtils.TruncateAt.END);
        copy.addView(caption);
        row.addView(copy,new LinearLayout.LayoutParams(0,-2,1));
        h.gap(row,10);
        if(chosen){
            TextView mark=h.type("✓   Next launch",16,GREEN,true);
            mark.setGravity(Gravity.CENTER);
            row.addView(mark,h.u(141),h.u(42));
        }else if(system || info.compatible()){
            row.addView(h.action(system?"Use system":"Use driver",false,()->{
                if(system)changeDriver(gd,null,false);
                else new AlertDialog.Builder(this).setTitle("Use "+name+"?")
                    .setMessage("This driver runs native code inside the game. Only continue if you trust its source. If the game fails to start, switch back to System in Drivers.")
                    .setNegativeButton("Cancel",null).setPositiveButton("Use next launch",(d,w)->changeDriver(gd,info,false)).show();
            }),h.u(141),h.u(42));
        }
        if(!system){
            h.gap(row,8);
            row.addView(h.action("Details",false,()->{
                String build=info.slug.startsWith("pack_") && info.slug.length()>=17?info.slug.substring(5,17):"Legacy import";
                String note=info.tested()?
                    "Recommended for FPS on this device. In a 30 FPS dock test with experimental rendering, this driver averaged 28.7 to 29.0 FPS. System averaged 22.4 FPS. Other scenes and settings may differ.":
                    "This pack has no performance rating for your device.";
                new AlertDialog.Builder(this).setTitle(info.name)
                    .setMessage(info.vendor+(info.version.isEmpty()?"":"   ·   "+info.version)+"   ·   "+sizeText(info.bytes)+
                        "\n"+info.library+"\nPack ID    "+build+"\n\n"+note)
                    .setPositiveButton("Done",null).show();
            }),h.u(88),h.u(42));
            h.gap(row,8);
            TextView remove=h.action("Remove",false,()->new AlertDialog.Builder(this)
                .setTitle("Remove "+name+"?")
                .setMessage("Delete "+sizeText(info.bytes)+" from app storage. Your ZIP stays on the device."+
                    (chosen?" The next launch will use the system driver.":""))
                .setNegativeButton("Cancel",null).setPositiveButton("Remove",(d,w)->changeDriver(gd,info,true)).show());
            remove.setTextColor(CORAL);
            row.addView(remove,h.u(100),h.u(42));
        }
        body.addView(row);
    }

    private void changeDriver(GpuDriver gd,GpuDriver.Info info,boolean remove){
        try{
            if(remove)gd.remove(info);else gd.select(info);
            refresh();
            result(remove?"Driver removed from app storage.":"Driver saved for next launch.",true);
        }catch(Exception e){refresh();result("Could not update the driver. Check app storage.",false);}
    }

    private void pickDriver(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/zip","application/x-zip-compressed","application/octet-stream"});
        startActivityForResult(i,REQ_PICK_DRIVER);
    }

    private void importDriver(Uri uri){
        setBusy(true);
        post("Checking driver pack…");
        new Thread(()->{
            try{
                GpuDriver.Info info=new GpuDriver(this).importZip(getContentResolver(),uri,displayName(uri));
                ui.post(()->{
                    if(isDestroyed())return;
                    setBusy(false);
                    show(3);
                    result(info.name+" imported. Your driver selection is unchanged.",true);
                });
            }catch(Exception e){
                ui.post(()->{
                    if(isDestroyed())return;
                    setBusy(false);
                    show(3);
                    result(e instanceof java.io.IOException && e.getMessage()!=null?e.getMessage():"Unable to read driver ZIP.",false);
                });
            }
        },"import-driver").start();
    }

    private Runnable pendingSave;

    private void flushSave() {
        if (pendingSave != null) {
            ui.removeCallbacks(flush);
            Runnable save = pendingSave;
            pendingSave = null;
            save.run();
        }
    }

    private void saveSoon(Runnable save) {
        ui.removeCallbacks(flush);
        pendingSave = save;
        ui.postDelayed(flush, 450);
    }

    private final Runnable flush = this::flushSave;

    @Override
    protected void onPause() {
        flushSave();
        super.onPause();
    }

    private TextView feedback;
    private TextView display(LinearLayout body){
        GraphicsSettings g=new GraphicsSettings(this);
        LinearLayout heading=h.stack(false);
        heading.addView(h.type("Graphics",31,PAPER,true));
        h.grow(heading);
        feedback=h.type("Autosave on",15,SEA,true);
        feedback.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        heading.addView(feedback);
        body.addView(heading,h.u(700),h.u(42));
        body.addView(h.type("These settings apply at game startup. Press Back for brightness and stats. Tap stats for graphs. Choose a driver in Drivers.",15,PAPER,false));
        h.gap(body,15);
        LinearLayout grid=h.stack(false),left=h.stack(true),right=h.stack(true);
        grid.addView(left,h.u(345),-2);
        h.gap(grid,10);
        grid.addView(right,h.u(345),-2);
        body.addView(grid);
        int[] caps={30,60,0};
        TextView first=choice(left,"Frame limit",new String[]{"30 FPS","60 FPS","Uncapped"},
            g.fpsCap()==30?0:g.fpsCap()==60?1:2,i->g.setFpsCap(caps[i]));
        String[] presets={"performance","balanced","accuracy"};
        choice(left,"Preset",new String[]{"Performance","Balanced","Accuracy"},
            java.util.Arrays.asList(presets).indexOf(g.preset()),i->g.setPreset(presets[i]));
        choice(left,"Internal resolution",new String[]{"1×   720p","2×   1440p","3×   2160p"},
            g.resolutionScale()-1,i->g.setResolutionScale(i+1));
        String[] effects={"bilinear","cas","fsr"};
        choice(left,"Output filter",new String[]{"Bilinear","AMD CAS","AMD FSR"},
            java.util.Arrays.asList(effects).indexOf(g.presentEffect()),i->g.setPresentEffect(effects[i]));
        int[][] modes={{1280,720},{1920,1080},{1024,576},{960,540}};
        int selected=0;
        for(int i=0;i<modes.length;i++) if(modes[i][0]==g.videoWidth())selected=i;
        choice(left,"Game video mode",new String[]{"1280 × 720","1920 × 1080","1024 × 576","960 × 540"},
            selected,i->g.setVideoMode(modes[i][0],modes[i][1]));
        String[] flags={"Off","On"};
        choice(right,"V-Sync",flags,g.vsync()?1:0,i->g.setVsync(i==1));
        choice(right,"Keep aspect ratio",flags,g.letterbox()?1:0,i->g.setLetterbox(i==1));
        String[] orientations={"landscape","portrait","auto"};
        choice(right,"Orientation",new String[]{"Landscape","Portrait","Auto"},
            java.util.Arrays.asList(orientations).indexOf(g.orientation()),i->g.setOrientation(orientations[i]));
        choice(right,"Tolerant mode",flags,g.tolerant()?1:0,i->g.setTolerant(i==1));
        TextView extra=h.action("Advanced runtime options     ›",false,()->{
            flushSave();
            startActivityForResult(new Intent(this,RuntimeOptionsActivity.class),EDIT_OPTIONS);
        });
        right.addView(extra,-1,h.u(48));
        h.gap(right,7);
        return first;
    }

    private void saveDisplay(Runnable write){
        flushSave();
        feedback.setTextColor(AMBER);
        feedback.setText("Saving...");
        saveSoon(()->{
            write.run();
            feedback.setTextColor(GREEN);
            feedback.setText("✓   Settings saved");
        });
    }

    private TextView choice(LinearLayout column,String name,String[] entries,int initial,
                            java.util.function.IntConsumer apply){
        int[] index={Math.max(0,Math.min(entries.length-1,initial))};
        TextView row=h.action("",false,()->{});
        row.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
        row.setTextSize(0,h.u(16));
        row.setPadding(h.u(14),0,h.u(14),0);
        Runnable render=()->{
            android.text.SpannableStringBuilder label=new android.text.SpannableStringBuilder(name);
            label.append("\t").append(entries[index[0]]).append("   ›");
            label.setSpan(new android.text.style.TabStopSpan.Standard(h.u(178)),0,label.length(),0);
            label.setSpan(new android.text.style.ForegroundColorSpan(AMBER),name.length()+1,label.length(),0);
            row.setText(label);
        };
        render.run();
        row.setOnClickListener(v->{
            flushSave();
            android.app.Dialog picker=new android.app.Dialog(this);
            picker.requestWindowFeature(android.view.Window.FEATURE_NO_TITLE);
            LinearLayout panel=h.stack(true);
            int inset=h.u(22);
            panel.setPadding(inset,inset,inset,inset);
            panel.setBackground(h.tile(INK,0xff315451));
            panel.addView(h.type(name,24,PAPER,true));
            h.gap(panel,6);
            panel.addView(h.type(name.equals("Tolerant mode")?"Skip missing functions. Takes effect at startup.":"Applies the next time the game starts.",14,MIST,false));
            for(int i=0;i<entries.length;i++){
                int selected=i;
                h.gap(panel,10);
                TextView option=h.action((i==index[0]?"✓   ":"")+entries[i],i==index[0],()->{
                    picker.dismiss();
                    if(selected==index[0])return;
                    index[0]=selected;
                    render.run();
                    saveDisplay(()->apply.accept(selected));
                });
                panel.addView(option,-1,h.u(49));
                if(i==index[0])option.requestFocus();
            }
            picker.setContentView(panel);
            picker.getWindow().setBackgroundDrawableResource(android.R.color.transparent);
            picker.getWindow().setDimAmount(.7f);
            picker.getWindow().getDecorView().setSystemUiVisibility(5894);
            picker.show();
            picker.getWindow().setLayout(h.u(395),-2);
        });
        column.addView(row,-1,h.u(48));
        h.gap(column,7);
        return row;
    }

    private void launchGame() {
        flushSave();
        revision++;
        File executable = new File(GameFiles.configuredGameRoot(this), "default.xex");
        setBusy(true);
        new Thread(() -> {
            String error=validate(executable);
            ui.post(() -> {
                setBusy(false);
                checked(error);
                if (error==null) startVerifiedGame();
            });
        }).start();
    }

    private void startVerifiedGame() {
        try { new GraphicsSettings(this).write(this); }
        catch (java.io.IOException e) {
            Toast.makeText(this,"Could not write launch settings. Check available storage.",Toast.LENGTH_LONG).show();
            return;
        }
        startActivity(new Intent(this, MainActivity.class).putExtra("launchTime",crashes.launching()));
    }
}
