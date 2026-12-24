"""I-010 probe and single-pool reset invariants."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from submit_cost import COUNTS, STEPS, read_detail, window
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class SubmitTest(unittest.TestCase):
    def test_records(self):
        line = "HarbourSubmit: end=100 " + " ".join(
            [f"{k}=9,7" for k in STEPS] + [f"{k}=1" for k in COUNTS])
        rows, counts = read_detail(line + "\nHarbourGuest: end=120 frames=32")
        self.assertEqual(counts, [(120, 32)])
        self.assertEqual(rows[100]['reset_cpu'], 7)
        for text in (line+"\n"+line, line.replace("breaks=1", "breaks=0"),
                     line.replace("close=9,7", "close=9"), line.replace("buffers=1", "")):
            with self.assertRaises(ValueError):
                read_detail(text)

    def test_windows(self):
        swaps = [{"end": i*1000, "dt": 1, "seq": i, "uploads": 10, "phases": 1}
                 for i in (2, 3)]
        guest = [(1100, 1), (2500, 2)]
        details = {r["end"]: {"breaks": 8, "mode": 0} for r in swaps}
        gaps = [(1000, 3000, None)]
        with patch("submit_cost.parse", return_value=swaps), (
            patch("submit_cost.read_detail", return_value=(details, guest))
        ):
            self.assertEqual(len(window("", gaps)[0]), 2)
            details[2000]["mode"] = 1
            with self.assertRaisesRegex(ValueError, "mixed"):
                window("", gaps)
            del details[2000]
            with self.assertRaisesRegex(ValueError, "coverage"):
                window("", gaps)
            guest.reverse()
            with self.assertRaisesRegex(ValueError, "guest"):
                window("", gaps)

    @unittest.skipUnless(shutil.which("clang++"), "needs clang++")
    def test_helper(self):
        code = r"""
#include <cassert>
#include <atomic>
using VkCommandPool = int;
using VkDevice = int;
using VkResult = int;
constexpr int VK_SUCCESS = 0;
using PFN_vkResetCommandPool = int (*)(int, int, int);
#include "I-010-reset.h"
std::atomic<int> calls[4];
int reset(int device, int pool, int flags) {
  assert(device == 1 && !flags);
  ++calls[pool];
  return pool == 3 ? -1 : 0;
}
int main() {
  {
    harbour::PoolReset worker;
    assert(worker.Complete(reset,1,1)==0);
    for (int i=0; i<500; ++i) {
      worker.Start(reset,1,1);
      worker.Start(reset,1,2);
      assert(worker.Complete(reset,1,1)==0);
    }
    assert(calls[1]==501 && calls[2]==0);
    worker.Start(reset,1,1);
    assert(worker.Complete(reset,1,2)==0);
    assert(calls[1]==502 && calls[2]==1);
    worker.Start(reset,1,3);
    assert(worker.Complete(reset,1,3)==-1 && calls[3]==1);
    worker.Start(reset,1,2);
  }
  assert(calls[2]==2);
}
"""
        with tempfile.TemporaryDirectory(dir=ROOT/".local") as tmp:
            out = Path(tmp)/"worker"
            subprocess.run(["clang++", "-std=c++20", "-pthread", "-I", str(ROOT/"05-investigations"),
                            "-x", "c++", "-", "-o", str(out)], input=code, text=True, check=True)
            subprocess.run([out], cwd=tmp, timeout=10, check=True)

    @unittest.skipUnless(shutil.which("clang++"), "needs clang++")
    def test_bind_gap(self):
        patch = (ROOT / "05-investigations/I-010-bind.patch").read_text()
        added = [line[1:] for line in patch.splitlines() if line.startswith("+")]
        start = next(i for i, line in enumerate(added) if "constexpr auto vertex" in line)
        code = r"""
#include <cassert>
#include <cstdint>
using VkDescriptorSet = int;
constexpr int VK_NULL_HANDLE = 0, VK_PIPELINE_BIND_POINT_GRAPHICS = 1;
namespace harbour::detail { struct { unsigned mode; } sample; }
struct SpirvShaderTranslator {
  enum { kDescriptorSetTexturesVertex=2, kDescriptorSetConstants=1, kDescriptorSetTexturesPixel=3 };
};
struct Layout {
  int slot;
  int descriptor_set_layout_textures_vertex_ref() { return slot; }
  int GetPipelineLayout() { return 7; }
};
struct Buffer {
  int calls = 0;
  void CmdVkBindDescriptorSets(int bind, int layout, int first, int n, int* sets, int nd, void* offsets) {
    ++calls;
    assert(bind==1 && layout==7 && first==1 && n==3 && !nd && !offsets);
    assert(sets[0]==12 && sets[1]==89 && sets[2]==34);
  }
};
int main(){
  for (unsigned mask=0; mask<16; ++mask) for (int flags=0; flags<32; ++flags) {
    Buffer deferred_command_buffer_;
    unsigned descriptor_sets_remaining=mask;
    harbour::detail::sample.mode=flags&1;
    Layout layout{flags&2 ? 42 : 43};
    auto current_guest_graphics_pipeline_layout_=&layout;
    int descriptor_set_layout_empty_=42, empty_vertex_set_=flags&4 ? 89 : 0;
    int texture_count_vertex=flags&8, sampler_count_vertex=flags&16;
    int current_graphics_descriptor_sets_[]={11,12,23,34};
    // BODY
    bool valid = mask==10 && (flags&30)==6;
#ifdef HARBOUR_SUBMIT
    valid = valid && (flags&1);
#endif
    assert(deferred_command_buffer_.calls==int(valid));
    assert(descriptor_sets_remaining==(valid ? 0 : mask));
    assert(current_graphics_descriptor_sets_[2]==23);
  }
}
"""
        code = code.replace("// BODY", "\n".join(added[start:]))
        with tempfile.TemporaryDirectory(dir=ROOT/".local") as tmp:
            out = Path(tmp)/"bind"
            for flags in ([], ["-DHARBOUR_SUBMIT"]):
                subprocess.run(["clang++", "-std=c++20", *flags, "-x", "c++", "-", "-o", str(out)],
                               input=code, text=True, check=True)
                subprocess.run([out], cwd=tmp, timeout=5, check=True)
