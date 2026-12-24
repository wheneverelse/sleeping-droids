"""Exercise the actual preset and override code with local Android stubs."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
JDK = Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home/bin")
JAVAC = JDK/"javac" if (JDK/"javac").exists() else shutil.which("javac")
JAVA = JDK/"java" if (JDK/"java").exists() else shutil.which("java")


@unittest.skipUnless(JAVAC and JAVA, "needs a JDK")
class ProfileTest(unittest.TestCase):
    def test_preset_and_overrides(self):
        src = ROOT/"01-launcher/java/com/rexauto/port"
        files = {
            "Build": "package android.os; public class Build { public static String MODEL; }",
            "ActivityManager": """package android.app;
public class ActivityManager {
  public static long ram = 14500L;
  public static class MemoryInfo { public long totalMem = ram << 20; }
  public void getMemoryInfo(MemoryInfo info) {}
}""",
            "Context": """package android.content;
public class Context {
  public static final int MODE_PRIVATE = 0;
  public android.app.ActivityManager getSystemService(Class<?> type) {
    return new android.app.ActivityManager();
  }
  private final SharedPreferences saved = new SharedPreferences();
  public SharedPreferences getSharedPreferences(String name, int mode) {
    return saved;
  }
}""",
            "SharedPreferences": """package android.content;
public class SharedPreferences {
  private final java.util.Map<String,String> p = new java.util.HashMap<>();
  public int getInt(String k, int v) { return Integer.parseInt(p.getOrDefault(k, ""+v)); }
  public boolean getBoolean(String k, boolean v) { return v; }
  public String getString(String k, String v) { return p.getOrDefault(k,v); }
  public SharedPreferences edit() { return this; }
  public SharedPreferences putInt(String k, int v) { return putString(k, ""+v); }
  public SharedPreferences putBoolean(String k, boolean v) { throw new AssertionError(); }
  public SharedPreferences putString(String k, String v) { p.put(k,v); return this; }
  public void apply() {}
}""",
            "Profile": """package com.rexauto.port;
import android.content.Context;
class GameFiles {
  static java.io.File settingsFile(Context context) { return new java.io.File("settings.txt"); }
}
public class Profile {
  static String flag = "vulkan_dynamic_rendering";
  public static void main(String[] args) throws Exception {
    for (long ram : new long[]{8192, 13311, 13312, 14500}) {
    android.app.ActivityManager.ram = ram;
    for (String model : new String[]{"Odin3 Portal", "Odin 3", "Odin2", "Other"}) {
      android.os.Build.MODEL = model;
      Context context = new Context();
      GraphicsSettings s = new GraphicsSettings(context);
      boolean target = ram>=13312 && (model.startsWith("Odin3") || model.equals("Odin 3"));
      assert "true".equals(s.asCvars().get(flag));
      assert "768".equals(s.asCvars().get("texture_cache_memory_limit_soft")) == target;
      assert "30".equals(s.asCvars().get("env.HARBOUR_PRESENT_HZ"));
      assert s.fpsCap()==30 && s.extra().isEmpty();
      for (int cap : new int[]{60,0,30}) {
        s.setFpsCap(cap);
        GraphicsSettings reopened = new GraphicsSettings(context);
        assert reopened.fpsCap()==cap;
        assert Integer.toString(cap).equals(reopened.asCvars().get("env.HARBOUR_PRESENT_HZ"));
      }
      s.setPreset("performance");
      assert "true".equals(s.asCvars().get(flag));
      s.setPreset("accuracy");
      assert !s.asCvars().containsKey(flag);
      s.setPreset("balanced");
      s.setExtra(flag+"=true");
      s.write(context);
      assert java.nio.file.Files.readAllLines(GameFiles.settingsFile(context).toPath())
          .contains(flag+"=true");
      s.setExtra(flag+"=false");
      assert "false".equals(s.asCvars().get(flag));
    }
    }
  }
}""",
        }
        (ROOT/".local").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".local") as tmp:
            for name, code in files.items():
                (Path(tmp)/(name+".java")).write_text(code)
            subprocess.run([JAVAC, "-d", tmp, src/"DeviceProfile.java", src/"GraphicsSettings.java",
                            *Path(tmp).glob("*.java")], cwd=tmp, check=True)
            subprocess.run([JAVA, "-ea", "-cp", tmp, "com.rexauto.port.Profile"], cwd=tmp, check=True)
