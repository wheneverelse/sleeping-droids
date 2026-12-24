"""Host checks for the two frame measurement paths."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("clang++"), "requires clang++")
class FrameMetrics(unittest.TestCase):
    def execute(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "metrics"
            subprocess.run(["clang++", "-std=c++20", "-I", str(ROOT / "02-recomp/src"),
                            "-x", "c++", "-", "-o", binary], input=source, text=True, check=True)
            subprocess.run([binary], check=True)

    def test_only_first_claim_of_latest_publication_counts(self):
        self.execute("""
#include "harbour_handoff.h"
#include <cassert>
int main() {
  using namespace harbour_handoff;
  assert(take_mean_us() == -1);
  published[2] = 100;
  published[2] = 200;
  finish(claim(2), 500);
  finish(claim(2), 900);
  finish(500, 1000);
  finish(300, 299);
  finish(1, 10000001);
  assert(take_mean_us() == 400);
  assert(take_mean_us() == -1);
}
""")

    def test_upload_break_is_only_charged_once(self):
        probe = (ROOT / "05-investigations/I-011-gpu.h").read_text()
        work = probe[probe.index("struct Work"):probe.index("struct Slot")]
        self.execute("""
#include <cassert>
#include <cstdint>
using VkRenderPass = int;
constexpr int VK_NULL_HANDLE = 0;
""" + work + """
int main() {
  Work w;
  int a, b;
  w.enter(&a, 1);
  w.draw();
  w.end();
  w.upload(16384, 0);
  w.upload(8192, 1);
  w.enter(&a, 1);
  w.end();
  w.upload(32768, 1);
  w.enter(&b, 1);
  w.end();
  w.upload(4096, 2);
  w.enter(&b, 2);
  assert(w.draws == 1 && w.passes == 3 && w.uploads == 4);
  assert(w.breaks == 3 && w.resumed == 1 && w.tiny == 2 && w.bytes == 61440);
}
""")
