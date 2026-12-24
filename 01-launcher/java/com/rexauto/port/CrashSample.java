package com.rexauto.port;

import java.io.*;
import java.util.ArrayDeque;
import java.util.Locale;

/** Game process writes one bounded, private checkpoint. Launcher only reads after a crash. */
final class CrashSample {
    private static File file(File dir){return new File(dir,"last-health.bin");}
    private final ArrayDeque<String> recent=new ArrayDeque<>();

    static String metric(double value){
        return value<0 || !Double.isFinite(value) ? "NA" : Long.toString(Math.round(value));
    }

    void save(File dir,long started,long now,String system,String readings) throws IOException {
        if(started<=0)return;
        if(recent.size()==4)recent.removeFirst();
        recent.addLast(String.format(Locale.US,"%ds  %s",Math.max(0,now-started)/1000,readings));
        File temp=new File(dir,"last-health.tmp");
        try(DataOutputStream out=new DataOutputStream(new FileOutputStream(temp))){
            out.writeLong(started);
            out.writeLong(now);
            out.writeUTF(system+"\nElapsed  FPS  GPU%  CPU%  Available MiB\n"+String.join("\n",recent));
        }
        // No fsync on the gameplay path. A process crash leaves the previous complete file.
        if(!temp.renameTo(file(dir)))throw new IOException("Cannot replace health sample");
    }

    static String read(File dir,long started,long ended){
        if(started<=0 || ended+2000<started)return "";
        try(DataInputStream in=new DataInputStream(new FileInputStream(file(dir)))){
            if(in.readLong()!=started)return "";
            long sampled=in.readLong();
            if(sampled<started || sampled>ended+2000)return "";
            String data=in.readUTF();
            if(data.length()>640)return "";
            return "\nLast sample "+(Math.max(0,ended-sampled)/1000)+"s before exit\n"+data;
        }catch(IOException unavailable){return "";}
    }
}
