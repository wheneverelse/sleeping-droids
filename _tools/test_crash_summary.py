"""Check the exact public report without reading real crash data."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from test_odin_profile import ROOT, JAVA, JAVAC


@unittest.skipUnless(JAVAC and JAVA, "needs a JDK")
class CrashSummaryTest(unittest.TestCase):
    def test_public_draft(self):
        src = ROOT/"01-launcher/java/com/rexauto/port/CrashSummary.java"
        with tempfile.TemporaryDirectory() as work:
            probe = Path(work)/"Check.java"
            probe.write_text(r'''
package com.rexauto.port;
class Check {
    public static void main(String[] args) throws Exception {
        java.io.File dir=new java.io.File(args[0]);
        CrashSample samples=new CrashSample();
        for(int i=1;i<=5;i++)samples.save(dir,10000,10000+i*3000,"RAM test","row"+i);
        String health=CrashSample.read(dir,10000,27000);
        assert health.contains("2s before exit") && health.contains("row2") && health.contains("row5");
        assert !health.contains("row1");
        assert CrashSample.read(dir,10000,24950).contains("0s before exit");
        assert CrashSample.read(dir,10001,27000).isEmpty();
        assert CrashSample.read(dir,10000,12000).isEmpty();
        assert CrashSample.metric(-1).equals("NA");
        String raw="signal: SIGBUS (bad mapping)\nfault address: 0xabcdef\n"
            +"pc: 0xabcdef  libmain.so+0x101  secret\n"
            +"  #00 0xabcdef  /private/libmain.so+0x99\n"
            +"  #01 0xabcdef  librexsecret.so+0x999\n"
            +"  #02 0xabcdef  librexgpu-xenos.so+0x102  secret\n"
            +"x0-x7: 0xabcdef\n";
        String summary=CrashSummary.describe(raw,"Native crash","Odin3 Portal",35,"1.0","Selected System");
        assert summary.equals("SIGBUS\nAndroid API 35 / Odin3 Portal\nSleeping Droids 1.0\nSelected System\npc: libmain.so+0x101\n#02 librexgpu-xenos.so+0x102") : summary;
        assert CrashSummary.draft(summary).contains(summary);
        assert CrashSummary.TRACKER.equals("https://github.com/wheneverelse/sleeping-droids/issues");
        assert CrashSummary.describe("","Java crash","Phone",33,"1","").startsWith("Java crash\n");
        assert CrashSummary.describe(raw.repeat(40),"Native crash","Phone",33,"1","").split("\n").length==14;
    }
}
''')
            subprocess.run([JAVAC, "-d", work, src, src.parent/"CrashSample.java", probe], check=True)
            subprocess.run([JAVA, "-ea", "-cp", work, "com.rexauto.port.Check", work], check=True)
