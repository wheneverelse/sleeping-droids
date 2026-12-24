from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class VertexAhead(unittest.TestCase):
    @unittest.skipUnless(shutil.which('c++'), 'requires c++')
    def test_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'bounds.cpp'
            src.write_text(r'''
#include <cassert>
#include "I-051-ahead.h"
using harbour_ahead::length;
int main() {
  constexpr unsigned limit=1u<<29;
  assert(length(limit,0)==0);
  assert(length(limit-4,8)==8);
  assert(length(0,0xffffffffu)==0xffffffffu);
  assert(length(0xffffffffu,4)==4);
  for(unsigned end=1;end<=65536;++end) {
    for(unsigned base=0;base<limit;base+=limit-65536) {
      const auto start=base+end-1;
      const auto size=length(start,1);
      const auto page_end=(start+4096)&~4095u;
      assert(size>=1 && start+size<=base+65536);
      assert(start+size<=page_end+32768);
      if(page_end==base+65536)assert(size==1);
      else assert(start+size>page_end && (start+size)%4096==0);
    }
  }
}
''')
            binary = Path(tmp)/'bounds'
            headers = Path(__file__).resolve().parents[1]/'05-investigations'
            subprocess.run(['c++','-std=c++17','-I',headers,src,'-o',binary],check=True)
            subprocess.run([binary],check=True)
