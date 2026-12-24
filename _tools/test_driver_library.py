"""Run the actual Android driver store against local test ZIPs without loading code."""
from pathlib import Path
import tempfile
import zipfile
import subprocess
import unittest
from test_odin_profile import ROOT, JAVA, JAVAC

JSON = next((Path.home()/".gradle/caches/modules-2/files-2.1/org.json/json").glob("*/*/json-*.jar"), None)


@unittest.skipUnless(JAVAC and JAVA and JSON, "needs local JDK and Gradle org.json")
class DriverLibrary(unittest.TestCase):
    def test_import_select_remove(self):
        src = ROOT/"01-launcher/java/com/rexauto/port"
        files = {
            "Uri": "package android.net; public class Uri {}",
            "Context": """package android.content; public class Context {
                public java.io.File getFilesDir(){return new java.io.File(".");}
            }""",
            "ContentResolver": """package android.content; public class ContentResolver {
                public String file;
                public java.io.InputStream openInputStream(android.net.Uri uri) throws Exception {
                    return new java.io.FileInputStream(file);
                }
            }""",
            "Build": """package android.os; public class Build {
                public static String MODEL="Odin3 Portal",BOARD="sun",HARDWARE="",SOC_MODEL="",SOC_MANUFACTURER="";
                public static class VERSION { public static int SDK_INT=35; }
            }""",
            "Store": """package com.rexauto.port;
import android.content.*;
public class Store {
    public static void main(String[] args) throws Exception {
        GpuDriver gd=new GpuDriver(new Context());
        ContentResolver cr=new ContentResolver();
        cr.file="one.zip";
        GpuDriver.Info one=gd.importZip(cr,null,"One");
        assert gd.selected()==null && !one.tested();
        gd.select(one);
        assert gd.selected().equals(one.slug);
        for(String file:new String[]{"one.zip","bad.zip","path.zip","duplicate.zip","large.zip"}){
            cr.file=file;
            try{gd.importZip(cr,null,file); throw new AssertionError(file);}
            catch(java.io.IOException expected){}
            assert gd.installed().size()==1 && gd.selected().equals(one.slug);
        }
        cr.file="two.zip";
        GpuDriver.Info two=gd.importZip(cr,null,"Two");
        assert gd.installed().size()==2 && two.name.equals(one.name);
        gd.remove(two);
        assert gd.selected().equals(one.slug);
        gd.remove(one);
        assert gd.installed().isEmpty() && gd.selected()==null;
    }
}"""
        }
        with tempfile.TemporaryDirectory() as folder:
            wd = Path(folder)
            for name, body in files.items():
                (wd/(name+".java")).write_text(body)
            elf = b"\x7fELF\x02\x01"+bytes(10)+b"\x03\x00\xb7\x00"
            for name in ("one","two","bad","path","duplicate","large"):
                with zipfile.ZipFile(wd/(name+".zip"),"w") as archive:
                    lib = "../lib.so" if name=="path" else "lib.so"
                    meta = '{"name":"..","libraryName":"'+lib+'"}'
                    archive.writestr("meta.json", "x"*65537 if name=="large" else meta)
                    archive.writestr("lib.so", bytes(20) if name=="bad" else elf+name.encode())
                    if name=="duplicate":
                        archive.writestr("nested/lib.so",elf)
            subprocess.run([JAVAC,"-cp",JSON,"-d",wd,src/"GpuDriver.java",*wd.glob("*.java")],check=True)
            subprocess.run([JAVA,"-ea","-cp",f"{JSON}:{wd}","com.rexauto.port.Store"],cwd=wd,check=True)
