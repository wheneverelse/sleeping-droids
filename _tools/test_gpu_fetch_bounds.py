from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from gpu_fetch_bounds import decode, window, TARGET

ZERO = '0,0,0,0,0,0,0,0,0,0,0,0,0,0,0'
ONE = '1,0,1,0,0,0,0,0,0,0,0,1,1082130432,0,1'


class FetchBounds(unittest.TestCase):
    def test_intersection_counts(self):
        log = f'fetchbounds=3 {ZERO} {ONE}'
        self.assertEqual(decode(log)[3][1]['clear'], 1)
        for item in [log+'\n'+log, log.replace(ONE, '1,0'), log.replace(ONE, ONE.replace('1,0,1','1,0,0')),
                     log[:-1]+'0', log.replace('1,1082130432','0,1082130432')]:
            with self.assertRaises(ValueError):
                decode(item)

    def test_join(self):
        from gpu_packet import screens, packets
        screen = screens('late=3 0,0,0,0,0,0,0,0,0,0 0,0,0,0,0,0,0,0,0,0 '
                         '1,0,0,1,0,0,0,0,1,4096 0,0,0,0,0,0,0,0 1,0,0,0,0,0,1,4096')
        journal = packets(f'packet=3 0,0,0,0,0,0,0,0,0,0,0 1,0,0,0,0,0,0,0,0,{TARGET:x},1')
        frames = [[dict(frame=1, uploads=1, serial=i) for i in (1,2,3)]]
        with self.assertRaisesRegex(ValueError,'predecessor'):
            list(window('x',frames,screen,journal,{}))
        fetch = decode(f'fetchbounds=3 {ZERO} {ONE}')
        self.assertIn('divisor=4 bias=0 n=1','\n'.join(window('x',frames,screen,journal,fetch)))

    @unittest.skipUnless(shutil.which('c++'), 'requires C++')
    def test_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'test.cpp'
            src.write_text(r'''
#include <cassert>
#include "I-076-fetch.h"
using namespace harbour_fetch;
int main(){
  Draw p{};
  p.a94=0x10000;
  p.a95=0x100000;
  p.simple=true; p.count=16; p.hi=0xffffff;
  p.divisor=0x40800000; // 4
  Draw t=p;
  t.divisor=0x42000000;
  t.bias=0x3f000000;
  for(unsigned n=1;n<=65536;++n) {
    t.count=n;
    unsigned last=0x40000+84*((n+31)/32);
    assert(isolated(t,last,4096));
    assert(!isolated(t,last-1,4096));
    assert(!isolated(t,0x400000+511,4096));
    assert(isolated(t,0x400000+512,4096));
    float i=float(n-1);
    float quotient=(i+0.5f)*(1.0f/32.0f);
    assert(unsigned(quotient)==(n-1)/32);
    assert(i-32*unsigned(quotient)==float((n-1)%32));
  }
  t.count=65537;
  assert(!isolated(t,0,4096));
  t.count=32;
  for(int k=0;k<7;++k){
    auto fail=t;
    switch(k){
      case 0: fail.base=1; break;
      case 1: fail.lo=1; break;
      case 2: fail.hi=30; break;
      case 3: fail.kind=1; break;
      case 4: fail.simple=false; break;
      case 5: fail.bias++; break;
      case 6: fail.divisor--; break;
    }
    assert(!isolated(fail,0,4096));
  }
  auto check=[&](uint64_t dst,uint64_t bytes=1) {
    Histogram h{};
    h.check(p,dst,bytes);
    assert(h.invalid+h.constants+h.overlap94+h.overlap95+h.both+h.clear==1);
    return h;
  };
  assert(check(0x40000-1).clear);
  assert(check(0x40000-1,2).overlap94);
  assert(check(0x40000+84*7).clear);
  assert(check(0x40000+84*7-1).overlap94);
  assert(check(0x400000-128).overlap95);
  assert(check(0x400000-129).clear);
  assert(check(0x40000,0x400000).both);
  p.base=0xffffffff;
  assert(check(0x40000+1000000).overlap94);
  p.hi=15;
  assert(check(0x40000+1000000).clear);
  p.kind=3;
  assert(check(0).invalid);
  p.kind=1;
  assert(check(Histogram::limit-1,2).invalid);
  p.divisor=0x7fc00000;
  assert(check(0).constants);
  p.divisor=0x40400000;
  p.bias=0xbf800000;
  assert(check(0).constants);
  p.bias=0;
  p.a95=0;
  assert(check(0).invalid);
}
''')
            binary = Path(tmp)/'test'
            subprocess.run(['c++','-std=c++17','-I',Path(__file__).resolve().parents[1]/'05-investigations',
                            src,'-o',binary],check=True)
            subprocess.run([binary],check=True)
