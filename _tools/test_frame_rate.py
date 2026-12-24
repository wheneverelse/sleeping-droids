"""Check the label independently of Android and production frame counters."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from test_odin_profile import ROOT, JAVA, JAVAC


@unittest.skipUnless(JAVAC and JAVA, "needs a JDK")
class FrameRateTest(unittest.TestCase):
    def test_cap_window(self):
        src = ROOT/"01-launcher/java/com/rexauto/port/FrameRate.java"
        with tempfile.TemporaryDirectory() as work:
            probe = Path(work)/"Check.java"
            probe.write_text("""
package com.rexauto.port;
class Check {
    public static void main(String[] args) {
        assert FrameRate.label(29.8,30).equals("30");
        for (double rate : new double[]{29.9,30,30.1,30.9})
            assert FrameRate.label(rate,30).equals("30");
        assert FrameRate.label(31,30).equals("31");
        assert FrameRate.label(29.9,0).equals("30");
        assert FrameRate.label(29.9,60).equals("30");
        assert FrameRate.label(59.9,60).equals("60");
        assert FrameRate.label(29.4,30).equals("29");
        assert FrameRate.label(30.9,0).equals("31");
        assert FrameRate.label(24.9,30).equals("25");
        assert FrameRate.label(0,30).equals("0");
        assert FrameRate.label(-1,30).equals("N/A");
        assert FrameRate.label(Double.NaN,30).equals("N/A");
    }
}
""")
            subprocess.run([JAVAC, "-d", work, src, probe], check=True)
            subprocess.run([JAVA, "-ea", "-cp", work, "com.rexauto.port.Check"], check=True)
