package com.rexauto.port;

import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import java.io.File;

final class CrashInbox {
    private final Context app;
    private final SharedPreferences store;

    CrashInbox(Context context) {
        app = context.getApplicationContext();
        store = app.getSharedPreferences("crash_inbox", Context.MODE_PRIVATE);
    }

    long launching() {
        GraphicsSettings g = new GraphicsSettings(app);
        String pack = new GpuDriver(app).selected();
        String driver = pack == null ? "System" :
            pack.equals("pack_"+GpuDriver.GUNGNIR) ? "Gungnir 0.04 Alpha" : "Custom";
        String requested = "Selected " + driver + " / " + g.resolutionScale() + "x / "
            + (g.fpsCap()==0 ? "Uncapped" : g.fpsCap()+" FPS");
        long started=System.currentTimeMillis();
        store.edit().putLong("started",started)
            .putString("launch",requested).putString("version",version()).commit();
        return started;
    }

    private String version() {
        return BuildConfig.VERSION_NAME + " (" + BuildConfig.VERSION_CODE + ")"
            + (HarbourBuild.DIAGNOSTIC ? " diagnostic" : "");
    }

    String scene(){return store.getString("scene","");}
    void scene(String text){
        String line=text.replaceAll("[\\p{Cc}\\p{Cf}~]"," ").trim();
        store.edit().putString("scene",line.substring(0,Math.min(96,line.length()))).apply();
    }
    String latest() {
        String report=store.getString("latest",null);
        if(report==null || scene().isEmpty())return report;
        int split=report.indexOf('\n');
        return report.substring(0,split)+"\nPlayer scene / "+scene()+report.substring(split);
    }

    private long exited;
    private String exitReason(long since) {
        if (since == 0 || Build.VERSION.SDK_INT < 30) return null;
        try {
            ActivityManager am = app.getSystemService(ActivityManager.class);
            for (ApplicationExitInfo exit : am.getHistoricalProcessExitReasons(null,0,16)) {
                if (exit.getTimestamp() < since ||
                    !(app.getPackageName()+":game").equals(exit.getProcessName())) continue;
                exited=exit.getTimestamp();
                switch (exit.getReason()) {
                    case ApplicationExitInfo.REASON_CRASH: return "Java crash";
                    case ApplicationExitInfo.REASON_CRASH_NATIVE: return "Native crash";
                    case ApplicationExitInfo.REASON_ANR: return "Game stopped responding";
                    case ApplicationExitInfo.REASON_LOW_MEMORY: return "Android low-memory exit";
                    default: return null;
                }
            }
        } catch (RuntimeException unavailable) { /* Native file still works. */ }
        return null;
    }

    boolean collect(File file) {
        long start = store.getLong("started",0);
        long stamp = file.lastModified();
        boolean nativeFile = file.isFile() && file.length()>0 &&
            (stamp != store.getLong("handled",-1) || (start>0 && stamp>=start));
        String reason = nativeFile ? "Native crash" : exitReason(start);
        if (reason == null) return false;
        String raw = nativeFile ? SetupActivity.tail(file,16384) : "";
        String report = CrashSummary.describe(raw,reason,Build.MODEL,Build.VERSION.SDK_INT,
            store.getString("version",version()),store.getString("launch","Launch details unavailable"));
        report+=CrashSample.read(app.getFilesDir(),start,nativeFile?stamp:exited);
        if (!store.edit().putString("latest",report).putLong("handled",stamp)
                .remove("scene").remove("started").remove("launch").remove("version").commit()) return false;
        if (nativeFile) file.renameTo(new File(file.getParentFile(),"crash.prev.txt"));
        return true;
    }
}
