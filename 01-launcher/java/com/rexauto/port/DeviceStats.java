package com.rexauto.port;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import java.io.*;
import java.util.*;

final class DeviceStats {
    private final List<File> gpu=new ArrayList<>(),cpu=new ArrayList<>();
    private boolean scanned;
    private final Context app;
    private final String requested;
    private String previous="";
    String renderer="Vulkan unavailable";
    String driver="Checking Vulkan",advice="Starting";

    DeviceStats(Context ctx){
        app=ctx;
        requested=new GpuDriver(ctx).selected();
    }
    static String model(){
        return Build.MODEL.replace("Odin3","Odin 3");
    }
    private final ActivityManager.MemoryInfo memory=new ActivityManager.MemoryInfo();
    String ram(){
        app.getSystemService(ActivityManager.class).getMemoryInfo(memory);
        if(memory.totalMem<=0 || memory.availMem<0 || memory.availMem>memory.totalMem)return "RAM N/A";
        long used=memory.totalMem-memory.availMem;
        return String.format(Locale.US,"%.1f/",used/1073741824.)+capacity(memory);
    }
    private static String capacity(ActivityManager.MemoryInfo info){
        // The Portal firmware reports usable memory after hardware reservations.
        long mib=info.totalMem>>20;
        if(GpuDriver.testedModel() && mib>=13312 && mib<=16384)return "16 GB RAM";
        if(Build.VERSION.SDK_INT>=34 && info.advertisedMem>info.totalMem){
            long bytes=info.advertisedMem;
            long gb=Math.round(bytes/1e9),gib=Math.round(bytes/1073741824.);
            return (Math.abs(bytes-gb*1e9)<Math.abs(bytes-gib*1073741824.)?gb:gib)+" GB RAM";
        }
        return String.format(Locale.US,"%.1f GiB RAM",info.totalMem/1073741824.);
    }
    private static String read(File f){
        try(BufferedReader r=new BufferedReader(new FileReader(f),64)){
            String s=r.readLine();
            if(s!=null)return s.trim();
        }catch(IOException|SecurityException ignored){}
        return "";
    }
    private static File last(Context ctx){return new File(ctx.getFilesDir(),"last-vulkan.txt");}
    static String lastDriver(Context ctx){return read(last(ctx));}

    void identify(){
        String s;
        try{s=MainActivity.vulkanIdentity();}catch(UnsatisfiedLinkError unavailable){return;}
        if(s==null || s.equals(previous))return;
        String[] parts=s.split("[|]",5);
        if(parts.length!=5)return;
        previous=s;
        boolean custom=parts[4].equals("1");
        boolean mesa=parts[2].toLowerCase(Locale.ROOT).contains("turnip");
        boolean known=mesa && custom && parts[3].contains("5991551ffb") &&
            (("pack_"+GpuDriver.GUNGNIR).equals(requested) || HarbourBuild.DIAGNOSTIC && requested==null);
        boolean stock=!custom || parts[0].equals("80320048") && parts[3].contains("3967b80d3b");
        String shortName=parts[2].contains("Qualcomm")?"Adreno":parts[2].isEmpty()?parts[1]:parts[2];
        if(known){
            driver="Gungnir 0.04 Alpha";
            advice=GpuDriver.testedModel()?"Recommended for FPS":"Unrated";
        }else if(stock){
            driver="System · "+shortName;
            advice=requested!=null?"Fallback":"System default";
        }else{
            driver=mesa?"Turnip · "+parts[0]:shortName;
            advice="Unrated";
        }
        String chip=parts[1].replaceAll("[^a-zA-Z0-9 ._()-]","").trim();
        String build=parts[0].matches("[0-9a-fA-F]{1,8}")?parts[0]:"NA";
        renderer=chip.substring(0,Math.min(40,chip.length()))+" / "+
            (known?"Gungnir":stock?"System":mesa?"Turnip":"Custom")+" "+build+
            (advice.equals("Fallback")?" fallback":"");
        try(FileWriter out=new FileWriter(last(app))){
            out.write(driver+"   ·   Build 0x"+parts[0]+(advice.equals("Fallback")?"   ·   Fallback":""));
        }catch(IOException ignored){}
    }

    private void scan(){
        scanned=true;
        File[] zones=new File("/sys/class/thermal").listFiles();
        if(zones==null)return;
        for(File d:zones){
            if(!d.getName().startsWith("thermal_zone"))continue;
            String name=read(new File(d,"type")).toLowerCase(Locale.ROOT);
            if(name.matches("gpu(ss)?([-_][0-9]+)*"))gpu.add(new File(d,"temp"));
            if(name.matches("cpu(ss)?([-_][0-9]+)*"))cpu.add(new File(d,"temp"));
        }
    }
    String temperature(boolean graphics){
        if(!scanned)scan();
        int max=-1;
        for(File f:graphics?gpu:cpu){
            try{
                int value=Integer.parseInt(read(f));
                if(value>=1000 && value<=130000)max=Math.max(max,value);
            }catch(NumberFormatException ignored){}
        }
        return max<0?"N/A":Math.round(max/1000f)+"°C";
    }
}
