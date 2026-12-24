package com.rexauto.port;

import android.content.Intent;
import android.widget.*;
import android.view.*;
import static com.rexauto.port.Harbour.*;
import android.net.Uri;
import android.os.Bundle;
import android.view.InputDevice;
import android.view.KeyEvent;
import org.libsdl.app.SDLControllerManager;
import android.os.ParcelFileDescriptor;

import com.rexauto.port.gamepad.PadSettings;
import com.rexauto.port.gamepad.VirtualPadView;

import org.libsdl.app.SDLActivity;

/** SDL3 activity hosting the recompiled game (SDL is linked statically into libmain.so). */
public class MainActivity extends SDLActivity {
    private VirtualPadView mGamepad;

    // Android remappers can emit gamepad keys without a joystick device ID.
    // Route them through the built-in pad so they reach the same XInput slot.
    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        if(event.getKeyCode()==KeyEvent.KEYCODE_BACK){
            if(event.getAction()==KeyEvent.ACTION_UP)onBackPressed();
            return true;
        }
        if (event.getDeviceId() <= 0 && event.isFromSource(InputDevice.SOURCE_GAMEPAD)
                && event.getAction() != KeyEvent.ACTION_MULTIPLE) {
            for (int id : InputDevice.getDeviceIds()) {
                InputDevice device = InputDevice.getDevice(id);
                if (device == null || !device.supportsSource(InputDevice.SOURCE_GAMEPAD)
                        || !device.supportsSource(InputDevice.SOURCE_JOYSTICK)) continue;
                if (event.getAction() == KeyEvent.ACTION_DOWN) {
                    return SDLControllerManager.onNativePadDown(id, event.getKeyCode());
                }
                return SDLControllerManager.onNativePadUp(id, event.getKeyCode());
            }
        }
        return super.dispatchKeyEvent(event);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        if (!GameFiles.hasValidGameRoot(this)) {
            startActivity(new Intent(this, SetupActivity.class));
            finish();
            return;
        }
        super.onCreate(savedInstanceState);
        applyOrientation();
        Harbour theme=new Harbour(this);
        overlay=new FramePanel(this);
        hud=BuildConfig.DEBUG || HarbourBuild.DIAGNOSTIC;
        overlay.showStats(hud);
        FrameLayout.LayoutParams panel=new FrameLayout.LayoutParams(
            theme.u(218),theme.u(42),Gravity.TOP|Gravity.LEFT);
        panel.setMargins(theme.u(12),theme.u(12),0,0);
        addContentView(overlay,panel);
        FrameLayout.LayoutParams chart=new FrameLayout.LayoutParams(
            theme.u(214),theme.u(125),Gravity.TOP|Gravity.RIGHT);
        chart.setMargins(0,theme.u(12),theme.u(12),0);
        addContentView(overlay.graphs,chart);
        session=new Session(this);
        // Ask the OS for the sustained (thermally stable) clock profile instead of
        // the burst-then-throttle default, and never dim while playing.
        android.view.Window w = getWindow();
        w.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (android.os.Build.VERSION.SDK_INT >= 24) w.setSustainedPerformanceMode(true);
        if (android.os.Build.VERSION.SDK_INT >= 31) {
            android.view.WindowManager.LayoutParams lp = w.getAttributes();
            lp.preferredRefreshRate = 0;
            w.setAttributes(lp);
        }
        if (PadSettings.get(this).enabled()) {
            mGamepad = VirtualPadView.install(this);
        }
    }

    /** Orientation chosen in the launcher (Graphics dialog); landscape by default. */
    private void applyOrientation() {
        String o = new GraphicsSettings(this).orientation();
        int req;
        switch (o) {
            case "portrait": req = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT; break;
            case "auto": req = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_FULL_USER; break;
            default: req = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE;
        }
        setRequestedOrientation(req);
    }

    @Override
    protected void onPause() {
        if (mGamepad != null) mGamepad.onHostPause();
        super.onPause();
    }

    @Override
    protected String[] getLibraries() {
        return new String[]{"main"};
    }

    public static ParcelFileDescriptor openContentFd(String uri, String mode) {
        SDLActivity self = mSingleton;
        if (self == null || uri == null) return null;
        try {
            return self.getContentResolver().openFileDescriptor(Uri.parse(uri), mode == null ? "r" : mode);
        } catch (Exception e) {
            return null;
        }
    }
    static native long guestFrames();
    private Session session;
    private android.app.Dialog menu;
    static native long presentFrames();
    static native long takeHandoffUs();
    private FramePanel overlay;
    private TextView[] stats;
    int effectiveLimit(){
        try{
            if(startupReady())return Integer.parseInt(detected("env.HARBOUR_PRESENT_HZ"));
        }catch(NumberFormatException | UnsatisfiedLinkError ignored){}
        return -1;
    }
    volatile boolean hud;
    static native String vulkanIdentity();
    private int brightness=-1;

    void readout(double fps,int limit,int cpu,int gpu,String power,long now,long handoff,
                 String driver,String advice,String gpuTemp,String cpuTemp,String ram){
        overlay.details(driver,advice,gpuTemp,cpuTemp,ram);
        overlay.update(fps,limit,cpu,gpu,power,now,handoff);
        if(stats!=null)overlay.populate(stats);
    }

    @Override public void onBackPressed(){
        if(session==null || isFinishing())return;
        if(menu!=null && menu.isShowing()){menu.dismiss();return;}
        Harbour h=new Harbour(this);
        menu=new android.app.Dialog(this,android.R.style.Theme_Material_NoActionBar_Fullscreen);
        LinearLayout box=h.stack(true);
        int pad=h.u(22);
        box.setPadding(pad,pad,pad,pad);
        android.graphics.drawable.GradientDrawable surface=h.tile(0xfa10181c,0x55ffdb90);
        surface.setCornerRadius(h.u(16));
        box.setBackground(surface);
        LinearLayout title=h.stack(false);
        title.addView(h.type("Quick controls",27,PAPER,true));
        h.grow(title);
        title.addView(h.type("Game may keep running",13,MIST,false));
        box.addView(title);
        h.gap(box,14);
        LinearLayout metrics=h.stack(false);
        metrics.setBackground(h.tile(0xff1a2529,0x22ffffff));
        String[] names={"FPS","CAP","GPU","CPU","POWER"};
        int[] colours={PAPER,AMBER,AMBER,SEA,MIST};
        stats=new TextView[names.length];
        for(int i=0;i<names.length;i++){
            LinearLayout cell=h.stack(true);
            cell.setGravity(Gravity.CENTER);
            TextView name=h.type(names[i],12,colours[i],true);
            name.setGravity(Gravity.CENTER);
            cell.addView(name);
            h.gap(cell,2);
            stats[i]=h.type("",20,PAPER,true);
            stats[i].setGravity(Gravity.CENTER);
            cell.addView(stats[i]);
            metrics.addView(cell,new LinearLayout.LayoutParams(0,h.u(64),1));
        }
        overlay.populate(stats);
        box.addView(metrics);
        h.gap(box,12);
        LinearLayout row=h.stack(false);
        TextView resume=h.action("Resume",true,()->menu.dismiss());
        row.addView(resume,new LinearLayout.LayoutParams(0,h.u(45),1));
        h.gap(row,8);
        TextView toggle=h.action(hud?"Hide stats":"Show stats",false,()->{});
        toggle.setOnClickListener(v->{
            hud=!hud;
            if(hud)overlay.enableGraphs();
            toggle.setText(hud?"Hide stats":"Show stats");
        });
        row.addView(toggle,new LinearLayout.LayoutParams(0,h.u(45),1));
        h.gap(row,8);
        row.addView(h.action("Save report",false,this::report),new LinearLayout.LayoutParams(0,h.u(45),1));
        box.addView(row);
        h.gap(box,8);
        box.addView(h.type("Reports save diagnostics only. They do not save game progress.",13,MIST,false));
        h.gap(box,12);
        LinearLayout light=h.stack(false);
        light.addView(h.type("Brightness",16,PAPER,true));
        SeekBar slider=new SeekBar(this);
        slider.setMin(5);
        slider.setProgress(brightness<0?android.provider.Settings.System.getInt(getContentResolver(),"screen_brightness",128)*100/255:brightness);
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onStartTrackingTouch(SeekBar s){}
            public void onStopTrackingTouch(SeekBar s){}
            public void onProgressChanged(SeekBar s,int n,boolean user){
                if(!user)return;
                brightness=n;
                for(Window w:new Window[]{getWindow(),menu.getWindow()}){
                    WindowManager.LayoutParams lp=w.getAttributes();
                    lp.screenBrightness=n/100f;
                    w.setAttributes(lp);
                }
            }
        });
        slider.setProgressTintList(android.content.res.ColorStateList.valueOf(AMBER));
        slider.setThumbTintList(android.content.res.ColorStateList.valueOf(AMBER));
        light.addView(slider,new LinearLayout.LayoutParams(0,h.u(44),1));
        box.addView(light);
        h.gap(box,12);
        String limit=detected("env.HARBOUR_PRESENT_HZ");
        String scale=detected("draw_resolution_scale_x");
        String cap=limit==null?"N/A":limit.equals("0")?"Uncapped":limit+" FPS";
        String label="Runtime options        "+cap+"   ·   "+(scale==null?"N/A":scale+"×")+"     ›";
        box.addView(h.action(label,false,this::showDetected),-1,h.u(44));
        h.gap(box,10);
        box.addView(h.type("Set the frame limit in Display before launch. The default is 30 FPS.",13,MIST,false));
        h.gap(box,14);
        box.addView(h.action("Return to launcher",false,()->
            new android.app.AlertDialog.Builder(this).setTitle("Close the game?")
                .setMessage("Unsaved progress will be lost.")
                .setNegativeButton("Cancel",null)
                .setPositiveButton("Close game",(d,i)->{menu.dismiss();finish();}).show()),-1,h.u(44));
        ScrollView scroll=new ScrollView(this);
        scroll.addView(box);
        menu.setContentView(scroll);
        Window w=menu.getWindow();
        w.setBackgroundDrawableResource(android.R.color.transparent);
        w.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
        w.setDimAmount(.45f);
        w.getDecorView().setSystemUiVisibility(5894);
        overlay.showStats(false);
        menu.setOnDismissListener(d->{
            stats=null;
            overlay.showStats(hud);
        });
        menu.setOnKeyListener((d,k,e)->{
            if(k!=KeyEvent.KEYCODE_BUTTON_B)return false;
            if(e.getAction()==1)d.dismiss();
            return true;
        });
        menu.show();
        w.getAttributes().x=h.u(14);
        w.setLayout(h.u(480),WindowManager.LayoutParams.WRAP_CONTENT);
        resume.requestFocus();
    }

    private static native boolean startupReady();
    private static native byte[] startupValue(String key);

    private String detected(String key){
        byte[] bytes=startupValue(key);
        return bytes==null?null:new String(bytes,java.nio.charset.StandardCharsets.UTF_8);
    }

    private void showDetected(){
        Harbour h=new Harbour(this);
        android.app.Dialog dialog=new android.app.Dialog(this);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout page=h.stack(true);
        int inset=h.u(20);
        page.setPadding(inset,inset,inset,inset);
        page.setBackground(h.tile(INK,0xff315451));
        LinearLayout head=h.stack(false);
        head.addView(h.type("Detected at startup",24,PAPER,true));
        h.grow(head);
        head.addView(h.action("Done",true,dialog::dismiss),h.u(108),h.u(42));
        page.addView(head,-1,h.u(48));
        page.addView(h.type("Native settings after initialization. Change these in Display before launching.",15,MIST,false));
        page.addView(h.type("Vulkan   ·   "+overlay.driver+"     Change in Drivers before launch.",14,SEA,true));
        h.gap(page,12);
        ScrollView scroll=new ScrollView(this);
        LinearLayout rows=h.stack(true);
        scroll.addView(rows);
        page.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        GraphicsSettings settings=new GraphicsSettings(this);
        java.util.Map<String,String> overrides=settings.overrides();
        java.util.Map<String,String> defaults=settings.asCvars();
        for(String key:overrides.keySet())defaults.remove(key);
        if(!startupReady()){
            rows.addView(h.type("Game still starting. Reopen this panel after startup.",16,AMBER,false));
        }else{
            if(!overrides.isEmpty())appendValues(h,rows,"Your overrides",overrides);
            appendValues(h,rows,"Launch settings",defaults);
        }
        dialog.setContentView(page);
        Window window=dialog.getWindow();
        window.setBackgroundDrawableResource(android.R.color.transparent);
        window.setDimAmount(.7f);
        window.getDecorView().setSystemUiVisibility(5894);
        dialog.show();
        window.setLayout(h.u(716),h.u(440));
    }

    private void appendValues(Harbour h,LinearLayout rows,String title,java.util.Map<String,String> entries){
        rows.addView(h.type(title,17,AMBER,true),-1,h.u(40));
        for(java.util.Map.Entry<String,String> e:entries.entrySet()){
            String actual=detected(e.getKey());
            boolean match=e.getValue().equals(actual);
            LinearLayout row=h.stack(false);
            row.setBackground(h.tile(0xff102730,0xff1c363d));
            int pad=h.u(10);
            row.setPadding(pad,pad,pad,pad);
            TextView key=h.type(e.getKey(),14,PAPER,false);
            key.setTypeface(android.graphics.Typeface.MONOSPACE);
            row.addView(key,new LinearLayout.LayoutParams(0,-2,1));
            String value=match?"✓   "+actual:(actual==null?"Not detected":"Read   "+actual)+"\nRequested   "+e.getValue();
            TextView result=h.type(value,15,match?SEA:AMBER,true);
            result.setGravity(Gravity.END);
            row.addView(result,h.u(216),-2);
            rows.addView(row,-1,-2);
            h.gap(rows,4);
        }
    }

    private void report(){
        session.mark();
        String[] scenes={"Startup","Main menu","Follow Naz","Free roam","Cutscene","Other"};
        String[] issues={"Slow frames","Lighting","Textures","Input","Other"};
        new android.app.AlertDialog.Builder(this).setTitle("Where did it happen?")
            .setItems(scenes,(d,i)->new android.app.AlertDialog.Builder(this)
                .setTitle("What went wrong?")
                .setItems(issues,(dialog,j)->new android.app.AlertDialog.Builder(this)
                    .setTitle("Save performance report?")
                    .setMessage(scenes[i]+" / "+issues[j]+"\n\nStores recent FPS, GPU, CPU and frame delay samples and device details locally. Game progress is unchanged.")
                    .setNegativeButton("Cancel",null)
                    .setPositiveButton("Save report",(confirm,button)->session.save(scenes[i],issues[j]))
                    .show()).show()).show();
    }
    @Override protected void onDestroy(){
        if(menu!=null)menu.dismiss();
        if(session!=null)session.close();
        super.onDestroy();
        // The native runtime holds process-wide state. Only terminate the isolated game.
        if(isFinishing() && android.app.Application.getProcessName().endsWith(":game"))
            android.os.Process.killProcess(android.os.Process.myPid());
    }
}
