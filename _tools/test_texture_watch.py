"""Exercise the streaming refresh branch before and after the SDK patch."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class TextureWatch(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "requires a C++ compiler")
    def test_forced_refresh_preserves_live_watch(self):
        path = Path(__file__).resolve().parents[1] / "02-recomp/texture-watch.patch"
        lines = path.read_text().split("@@\n",1)[1].splitlines()
        # Compile both changed blocks against a minimal one-shot watch model.
        def branch(sign):
            return "\n".join(line[1:] for line in lines if line.startswith(sign))

        code = r"""
#include <cassert>
struct Texture {
  bool present[2]{}, stale[2]{};
  unsigned handles[2]{}, watches=0;
  unsigned GetGuestBaseSize() { return present[0]?4096:0; }
  unsigned GetGuestMipsSize() { return present[1]?256:0; }
  bool base_outdated(int) { return stale[0]; }
  bool mips_outdated(int) { return stale[1]; }
  void WatchCallback(int, bool mip) { stale[mip]=true; handles[mip]=0; }
  void commit() {
    for(int i=0;i<2;++i) if(stale[i]){
      stale[i]=false; handles[i]=++watches;
    }
  }
};
void run(bool fixed, bool base, bool mips){
  Texture texture;
  texture.present[0]=texture.stale[0]=base;
  texture.present[1]=texture.stale[1]=mips;
  int global_lock=0;
  for(int n=0;n<10000;++n){
    if(n==5000 && base){
      --texture.watches; // Real invalidation unlinks the old registration.
      texture.WatchCallback(global_lock,false);
    }
    bool base_outdated=texture.stale[0], mips_outdated=texture.stale[1];
    if(fixed){
      FIXED
    }else{
      BEFORE
    }
    assert(base_outdated==base && mips_outdated==mips);
    texture.commit();
  }
  assert(texture.watches==(base+mips)*(fixed?1u:10000u)-(base&&!fixed?1u:0u));
}
int main(){
  for(int mask=0;mask<8;++mask)run(mask&4,mask&2,mask&1);
}
"""
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder)/"watch"
            subprocess.run(["clang++", "-std=c++17", "-x", "c++", "-", "-o", str(exe)],
                           input=code.replace("FIXED", branch("+")).replace("BEFORE", branch("-")),
                           text=True, check=True)
            subprocess.run([exe], check=True)
