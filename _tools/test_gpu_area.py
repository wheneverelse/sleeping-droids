"""Exercise the actual render-area methods in isolation from the Android SDK."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("c++"), "requires a C++ compiler")
class RenderArea(unittest.TestCase):
    def test_guest_union(self):
        patch = Path(__file__).resolve().parents[1]/"05-investigations/I-021-area.patch"
        added = "\n".join(line[1:] for line in patch.read_text().splitlines() if line.startswith("+"))
        methods = added[added.index("  void IncludeGuestScissor"):added.index("  size_t guest_begin_")]
        code = """
#include <cassert>
#include <cstdint>
#include <cstddef>
#include <vector>
struct VkRect2D {
  struct { int32_t x,y; } offset;
  struct { uint32_t width,height; } extent;
};
struct ArgsVkBeginRenderPass { VkRect2D render_area; };
enum class Command { kVkEndRenderPass };
struct Test {
  void WriteCommand(Command,int) {}
  size_t guest_begin_=1;
  uint64_t right_=0,bottom_=0;
  std::vector<ArgsVkBeginRenderPass> command_stream_{{},{{{0,0},{1280,720}}}};
""" + methods + """
  void check(unsigned x,unsigned y) {
    CmdVkEndRenderPass();
    assert(!guest_begin_);
    const auto& extent=command_stream_[1].render_area.extent;
    assert(extent.width==x && extent.height==y);
  }
};
int main(){
  Test a;
  a.IncludeGuestScissor({{10,7},{90,33}});
  a.command_stream_.resize(4096);
  a.IncludeGuestScissor({{0,50},{3,30}});
  a.check(128,96);
  Test b;
  b.IncludeGuestScissor({{2,2},{UINT32_MAX,UINT32_MAX}});
  b.check(1280,720);
  Test c;
  c.IncludeGuestScissor({{0,0},{32,32}});
  c.IncludeGuestScissor({{-1,0},{99,99}});
  c.check(1280,720);
  Test d;
  d.check(1280,720);
  Test e;
  e.guest_begin_=0;
  e.IncludeGuestScissor({{0,0},{1,1}});
  e.check(1280,720);
}
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work)/"check"
            subprocess.run(["c++","-std=c++17","-x","c++","-","-o",exe],
                           input=code,text=True,check=True)
            subprocess.run([exe],check=True)
