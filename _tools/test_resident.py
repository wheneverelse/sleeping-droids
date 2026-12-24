from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class Resident(unittest.TestCase):
    @unittest.skipUnless(shutil.which('c++'), 'requires c++')
    def test_mask_and_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'resident.cpp'
            src.write_text(r'''
#include <cassert>
#include <random>
#include <thread>
#include "I-052-resident.h"
int main() {
  HarbourResident state;
  assert(!state.hit(0,0));
  std::mt19937_64 random(52);
  for(unsigned test=0; test<100000; ++test) {
    unsigned i=random()%2048, first=random()%64, last=first+random()%(64-first);
    uint64_t valid=random(), gpu=random()&valid;
    state.publish(i,valid,gpu);
    bool ok=true;
    for(unsigned j=first;j<=last;++j)ok &= ((valid & ~gpu)>>j)&1;
    assert(ok==state.hit(64*i+first,64*i+last));
  }
  state.publish(0,UINT64_MAX,0);
  state.publish(1,UINT64_MAX,0);
  assert(state.hit(0,63) && !state.hit(63,64) && !state.hit(1,0));
  assert(!state.hit(131072,131072));
  state.publish(2047,UINT64_MAX,0);
  assert(state.hit(131071,131071));
  state.reset();
  assert(!state.hit(131071,131071) && !state.hit(0,0));
  state.publish(2,UINT64_MAX,0);
  state.invalidate(2);
  assert(!state.hit(128,128));
  for (int i=0;i<16;++i) {
    state.publish(2,UINT64_MAX,0);
    assert(!state.hit(128,128));
    state.advance();
  }
  state.publish(2,UINT64_MAX,0);
  assert(state.hit(128,191));
  state.advance();
  assert(!state.hit(128,191));
  std::atomic<bool> done{false};
  std::thread writer([&]{
    for(unsigned i=0;i<100000;++i)state.publish(0,UINT64_MAX,1u<<(i%2));
    done.store(true);
  });
  do { assert(!state.hit(0,1)); } while(!done.load());
  writer.join();
}
''')
            binary = Path(tmp)/'resident'
            headers = Path(__file__).resolve().parents[1]/'05-investigations'
            subprocess.run(['c++','-std=c++20','-O2','-pthread','-I',headers,src,'-o',binary],check=True)
            subprocess.run([binary],check=True)
