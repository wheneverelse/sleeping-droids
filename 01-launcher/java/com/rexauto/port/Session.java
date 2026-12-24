package com.rexauto.port;

import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.net.Uri;
import android.os.*;
import java.io.*;
import java.util.*;
import org.json.*;

final class Session implements Runnable {
    private final HandlerThread worker=new HandlerThread("Harbour samples");
    private final Handler queue;
    private final MainActivity app;
    private final ArrayDeque<JSONObject> history=new ArrayDeque<>();
    private long time,frames,cpu,presents;
    private final DeviceStats device;
    private final CrashSample health=new CrashSample();
    private final long launchTime;
    private long nextSample;
    private boolean gpuReadable=true;
    private final int cores=Runtime.getRuntime().availableProcessors();
    Session(MainActivity activity){
        app=activity;
        launchTime=activity.getIntent().getLongExtra("launchTime",0);
        device=new DeviceStats(activity);
        worker.start();
        queue=new Handler(worker.getLooper());
        queue.post(this);
    }
    void close(){worker.quitSafely();}
    private int gpu(){
        if(gpuReadable){
            try(BufferedReader in=new BufferedReader(new FileReader("/sys/class/kgsl/kgsl-3d0/gpu_busy_percentage"))){
                int value=Integer.parseInt(in.readLine().split("%")[0].trim());
                if(value>=0 && value<=100) return value;
            } catch(Exception ignored){gpuReadable=false;}
        }
        return -1;
    }
    private String supply(){
        try{
            Intent state=app.registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if(state==null)return "N/A";
            int plug=state.getIntExtra(BatteryManager.EXTRA_PLUGGED,-1);
            if(plug==BatteryManager.BATTERY_PLUGGED_AC)return "AC";
            if(plug==BatteryManager.BATTERY_PLUGGED_USB)return "USB";
            if(plug!=0)return plug<0?"N/A":"EXT";
            int mv=state.getIntExtra(BatteryManager.EXTRA_VOLTAGE,0);
            int ua=app.getSystemService(BatteryManager.class)
                .getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW);
            if(mv>0 && ua<0 && ua!=Integer.MIN_VALUE)
                return String.format(Locale.US,"%.1fW",-(double)ua*mv/1e9);
        }catch(RuntimeException ignored){}
        return "N/A";
    }
    private static long readHandoff(){
        try{return MainActivity.takeHandoffUs();}catch(UnsatisfiedLinkError unavailable){return -1;}
    }
    private void checkpoint(double rate,int limit,int gpu,int load,String power,long handoff,
                            String gpuTemp,String cpuTemp){
        try{
            android.app.ActivityManager.MemoryInfo info=new android.app.ActivityManager.MemoryInfo();
            app.getSystemService(android.app.ActivityManager.class).getMemoryInfo(info);
            String thermal=Build.VERSION.SDK_INT>=29?
                Integer.toString(app.getSystemService(PowerManager.class).getCurrentThermalStatus()):"NA";
            String system=device.renderer+" / "+cores+" cores / "+Build.SUPPORTED_ABIS[0]
                +"\nRAM "+(info.availMem>>20)+"/"+(info.totalMem>>20)+" MiB available"
                +" / low "+info.lowMemory+" / threshold "+(info.threshold>>20)+" MiB"
                +"\nGPU "+gpuTemp+" / CPU "+cpuTemp+" / thermal "+thermal+" / "+power
                +"\nCap "+(limit==0?"off":CrashSample.metric(limit))+" / frame delay "+
                CrashSample.metric(handoff<0?-1:handoff/1000.)+" ms";
            health.save(app.getFilesDir(),launchTime,System.currentTimeMillis(),system,
                CrashSample.metric(rate)+"  "+CrashSample.metric(gpu)+"  "+load+"  "+(info.availMem>>20));
        }catch(IOException | RuntimeException ignored){ /* Never interrupt gameplay for diagnostics. */ }
    }

    public void run(){
        long now=SystemClock.elapsedRealtime(), used=android.os.Process.getElapsedCpuTime(), count;
        try{count=MainActivity.guestFrames();} catch(UnsatisfiedLinkError unavailable){count=-1;}
        long queued;
        try{queued=MainActivity.presentFrames();}catch(UnsatisfiedLinkError unavailable){queued=-1;}
        final long handoff=readHandoff();
        long elapsed=now-time;
        if(time>0 && elapsed>0){
            double fps=count<0||frames<0||count<frames?-1:1000.0*(count-frames)/elapsed;
            int load=(int)Math.min(100,100*(used-cpu)/(elapsed*cores)),gpu=gpu();
            double rate=queued<0||presents<0||queued<presents?-1:1000.0*(queued-presents)/elapsed;
            int limit=app.effectiveLimit();
            String power=supply();
            try{
                JSONObject item=new JSONObject().put("ms",elapsed).put("fps",fps<0?JSONObject.NULL:fps)
                    .put("handoffMs",handoff<0?JSONObject.NULL:handoff/1000.0)
                    .put("presentFps",rate<0?JSONObject.NULL:rate)
                    .put("cap",limit<0?JSONObject.NULL:limit).put("power",power)
                    .put("cpu",load).put("gpu",gpu<0?JSONObject.NULL:gpu);
                if(history.size()==120)history.removeFirst();
                history.addLast(item);
                device.identify();
                String driver=device.driver,advice=device.advice;
                String ram=app.hud?device.ram():"";
                boolean due=now>=nextSample && launchTime>0;
                String gpuTemp=app.hud||due?device.temperature(true):"";
                String cpuTemp=app.hud||due?device.temperature(false):"";
                if(due){
                    nextSample=now+3000;
                    checkpoint(rate,limit,gpu,load,power,handoff,gpuTemp,cpuTemp);
                }
                app.runOnUiThread(()->app.readout(rate,limit,load,gpu,power,now,handoff,
                    driver,advice,gpuTemp,cpuTemp,ram));
            } catch(JSONException ignored){}
        }
        time=now;frames=count;cpu=used;presents=queued;
        queue.postDelayed(this,1000);
    }

    private static File[] files(Context ctx){
        File[] f=new File(ctx.getFilesDir(),"reports").listFiles((dir,name)->name.endsWith(".json"));
        if(f==null)return new File[0];
        Arrays.sort(f);
        return f;
    }
    static int count(Context ctx){return files(ctx).length;}
    private JSONArray marked;
    private long markedAt;
    void mark(){
        queue.post(()->{
            markedAt=System.currentTimeMillis();
            marked=new JSONArray(history);
        });
    }
    void save(String scene,String symptom){
        queue.post(()->{
            if(marked==null||marked.length()==0){message("Wait for the first sample.");return;}
            try{
                long stamp=markedAt;
                JSONObject report=new JSONObject().put("schema",1).put("time",stamp)
                    .put("model",Build.MODEL).put("android",Build.VERSION.SDK_INT)
                    .put("version",BuildConfig.VERSION_NAME).put("disc","76B40B17")
                    .put("limit",app.effectiveLimit()<0?JSONObject.NULL:app.effectiveLimit()).put("scene",scene)
                    .put("symptom",symptom).put("samples",marked);
                File dir=new File(app.getFilesDir(),"reports");
                dir.mkdirs();
                File tmp=new File(dir,"pending");
                java.nio.file.Files.write(tmp.toPath(),report.toString().getBytes("UTF-8"));
                if(!tmp.renameTo(new File(dir,stamp+".json"))) throw new IOException();
                File[] all=files(app);
                for(int i=0;i<all.length-20;i++)all[i].delete();
                message("Performance report saved locally");
            } catch(Exception e){message("Unable to save report");}
        });
    }
    private void message(String msg){
        app.runOnUiThread(()->android.widget.Toast.makeText(app,msg,0).show());
    }
    static void export(Context ctx,Uri uri)throws Exception{
        JSONArray array=new JSONArray();
        for(File file:files(ctx))array.put(new JSONObject(new String(java.nio.file.Files.readAllBytes(file.toPath()),"UTF-8")));
        try(OutputStream stream=ctx.getContentResolver().openOutputStream(uri,"wt")){
            stream.write(array.toString().getBytes("UTF-8"));
        }
    }
}
