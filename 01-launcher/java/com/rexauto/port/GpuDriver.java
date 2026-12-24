package com.rexauto.port;

import android.content.ContentResolver;
import android.content.Context;
import android.net.Uri;
import android.os.Build;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.zip.*;

/** Private per-app library. Only the explicit next-launch choice reaches native code. */
final class GpuDriver {
    static final String GUNGNIR="6e4b850614ffee0f37a6d97a8b0545b6f387b153c472ee9d12e753159174d05e";
    static boolean testedModel(){return Build.MODEL.equalsIgnoreCase("Odin3 Portal");}
    static boolean isAdreno(){
        String soc=Build.VERSION.SDK_INT>=31?Build.SOC_MANUFACTURER+" "+Build.SOC_MODEL:"";
        String hw=(Build.HARDWARE+" "+Build.BOARD+" "+soc).toLowerCase(Locale.ROOT);
        return testedModel() || hw.contains("qcom") || hw.contains("qualcomm") ||
            hw.matches(".*(msm|sm[678]|sdm|kona|lahaina|taro|kalama|pineapple).*");
    }
    static final class Info {
        final String slug,name,library,vendor,version;
        final long bytes;
        final int api;
        Info(File dir,JSONObject meta,String lib){
            slug=dir.getName();
            library=lib;
            name=clean(meta.optString("name",""),"Imported driver");
            vendor=clean(meta.optString("vendor",""),"Vulkan");
            version=clean(meta.optString("packageVersion",meta.optString("driverVersion","")),"");
            api=meta.optInt("minApi",0);
            long total=0;
            File[] files=dir.listFiles();
            if(files!=null)for(File f:files)total+=f.length();
            bytes=total;
        }
        boolean tested(){return testedModel() && slug.equals("pack_"+GUNGNIR);}
        boolean compatible(){return isAdreno() && api<=Build.VERSION.SDK_INT;}
    }
    private final File root,config;
    GpuDriver(Context context){
        root=new File(context.getFilesDir(),"gpu_driver");
        config=new File(root,"driver.txt");
    }
    private static String clean(String s,String fallback){
        String text=s.replaceAll("[\\p{Cc}\\p{Cf}]"," ").trim();
        return text.isEmpty()?fallback:text.substring(0,Math.min(96,text.length()));
    }
    String selected(){
        if(!config.isFile())return null;
        try(BufferedReader in=new BufferedReader(new FileReader(config))){
            String spec=in.readLine();
            if(spec!=null && spec.matches("[a-zA-Z0-9_-][a-zA-Z0-9_.-]*/[a-zA-Z0-9_+.-]+\\.so"))
                return spec.substring(0,spec.indexOf('/'));
        }catch(IOException ignored){}
        return "unavailable";
    }
    List<Info> installed(){
        List<Info> result=new ArrayList<>();
        File[] dirs=root.listFiles();
        if(dirs!=null)for(File dir:dirs){
            if(!dir.isDirectory() || dir.getName().startsWith(".") || dir.getName().equals("tmp"))continue;
            Info info=readMeta(dir);
            if(info!=null)result.add(info);
        }
        result.sort(Comparator.comparing(i->i.name,String.CASE_INSENSITIVE_ORDER));
        return result;
    }
    private Info readMeta(File dir){
        File meta=new File(dir,"meta.json");
        if(!meta.isFile() || meta.length()>65536)return null;
        try{
            JSONObject j=new JSONObject(new String(Files.readAllBytes(meta.toPath()),StandardCharsets.UTF_8));
            String lib=j.optString("libraryName","");
            if(!lib.matches("[a-zA-Z0-9_+.-]+\\.so") || !new File(dir,lib).isFile())return null;
            return new Info(dir,j,lib);
        }catch(Exception e){return null;}
    }
    private static void validate(File so)throws IOException{
        byte[] h=new byte[20];
        try(DataInputStream in=new DataInputStream(new FileInputStream(so))){in.readFully(h);}
        if(h[0]!=127 || h[1]!='E' || h[2]!='L' || h[3]!='F' || h[4]!=2 || h[5]!=1 ||
                h[16]!=3 || h[17]!=0 || (h[18]&255)!=183 || h[19]!=0)
            throw new IOException("Choose a 64-bit ARM Android driver.");
    }
    Info importZip(ContentResolver cr,Uri uri,String displayName)throws Exception{
        Files.createDirectories(root.toPath());
        File tmp=Files.createTempDirectory(root.toPath(),".import-").toFile();
        try{
            TreeMap<String,String> libs=new TreeMap<>();
            byte[] buf=new byte[65536];
            long total=0;
            int entries=0;
            try(InputStream raw=cr.openInputStream(uri);
                ZipInputStream zip=new ZipInputStream(new BufferedInputStream(Objects.requireNonNull(raw)))){
                for(ZipEntry e;(e=zip.getNextEntry())!=null;){
                    if(++entries>128)throw new IOException("Too many files in this ZIP.");
                    String path=e.getName().replace('\\','/');
                    String name=path.substring(path.lastIndexOf('/')+1);
                    boolean meta=name.equals("meta.json");
                    boolean lib=name.matches("[a-zA-Z0-9_+.-]+\\.so");
                    File file=new File(tmp,name);
                    boolean keep=!e.isDirectory() && (meta || lib);
                    if(keep && file.exists())throw new IOException("Duplicate file in this pack.");
                    MessageDigest hash=MessageDigest.getInstance("SHA-256");
                    long size=0;
                    try(OutputStream out=keep?new FileOutputStream(file):null){
                        for(int n;(n=zip.read(buf))!=-1;){
                            size+=n; total+=n;
                            if(total>(512L<<20) || (meta && size>65536))throw new IOException("Driver pack too large.");
                            if(keep){out.write(buf,0,n); hash.update(buf,0,n);}
                        }
                    }
                    if(keep && lib){
                        validate(file);
                        if(!file.setReadOnly())throw new IOException("Unable to protect driver files.");
                        libs.put(name,hex(hash.digest()));
                    }
                }
            }
            if(libs.isEmpty())throw new IOException("No Android driver libraries found.");
            File meta=new File(tmp,"meta.json");
            if(!meta.exists() && libs.size()==1){
                String json=new JSONObject().put("name",displayName).put("libraryName",libs.firstKey()).toString();
                Files.write(meta.toPath(),json.getBytes(StandardCharsets.UTF_8));
            }
            Info info=readMeta(tmp);
            if(info==null)throw new IOException("Check meta.json and the driver library name.");
            String id=libs.size()==1?libs.get(info.library):hex(MessageDigest.getInstance("SHA-256")
                .digest((info.library+libs.toString()).getBytes(StandardCharsets.UTF_8)));
            File dest=new File(root,"pack_"+id);
            if(dest.exists())throw new IOException("This driver is already in your library.");
            Files.move(tmp.toPath(),dest.toPath());
            return readMeta(dest);
        }finally{if(tmp.exists())delete(tmp);}
    }
    private static String hex(byte[] bytes){
        StringBuilder text=new StringBuilder();
        for(byte b:bytes)text.append(String.format(Locale.ROOT,"%02x",b&255));
        return text.toString();
    }
    void select(Info info)throws IOException{
        if(info==null){Files.deleteIfExists(config.toPath());return;}
        if(!info.compatible() || readMeta(new File(root,info.slug))==null)
            throw new IOException("Driver unavailable on this device.");
        Path tmp=Files.createTempFile(root.toPath(),".choice-",null);
        try{
            Files.write(tmp,(info.slug+"/"+info.library).getBytes(StandardCharsets.UTF_8));
            Files.move(tmp,config.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
        }finally{Files.deleteIfExists(tmp);}
    }
    void remove(Info info)throws IOException{
        if(info.slug.equals(selected()))select(null);
        delete(new File(root,info.slug));
    }
    private static void delete(File dir)throws IOException{
        File[] files=dir.listFiles();
        if(files!=null)for(File f:files)Files.delete(f.toPath());
        Files.delete(dir.toPath());
    }
}
