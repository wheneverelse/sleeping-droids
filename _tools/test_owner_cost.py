import subprocess
import tempfile
import unittest
from pathlib import Path


class Owner(unittest.TestCase):
    def test_scope_and_clamp(self):
        source=r'''
#include "I-088-owner.h"
#include <cassert>
namespace harbour_owner { State state{}; }
int main() {
  using namespace harbour_owner;
  {
    Scope outer;
    assert(state.stage==1);
    outer.permissions(12);
    assert(state.stage==2);
    { Scope inner; assert(state.stage==1); inner.permissions(2); }
    assert(state.stage==2);
  }
  assert(!state.stage && state.pages==14 && state.callbacks==2);
  for(unsigned i=0;i<64;i++) for(unsigned j=i+2;j<64;j++){
    assert(bucket(i,j,false)==5);
    auto cat=bucket(i,j,true);
    if (i/16!=j/16) assert(cat==4);
    else {
      unsigned distance=j-i-1;
      unsigned lower[]={1,2,4,8},upper[]={1,3,7,14};
      assert(cat<4 && lower[cat]<=distance && distance<=upper[cat]);
    }
  }
  for(unsigned bits=0;bits<65536;++bits) for(unsigned i=0;i<64;i++) {
    unsigned j=i%16;
    bool ok=j>0 && j<15 && !(bits&(1u<<j)) &&
            (bits&(1u<<(j-1))) && (bits&(1u<<(j+1)));
    auto word=uint64_t(bits)<<(i-j);
    assert(bridge(i,i+1,word)==ok);
    assert(!bridge(i,i,word));
  }
  for(unsigned lo=0;lo<128;lo++) for(unsigned hi=lo;hi<128;hi++)
    for(unsigned a=lo&~63u;a<=lo;a++) for(unsigned b=hi;b<=(hi|63u);b++)
      for(unsigned mode=3;mode<=6;mode++){
        unsigned first=a,last=b;
        clamp(mode,lo,hi,first,last);
        assert(first>=a && first<=lo && last>=hi && last<=b);
        if(mode<5) assert(first==a && last==b);
        unsigned mask=mode==6?15:mode==5?31:63;
        assert(first>=(lo&~mask) && last<=(hi|mask));
      }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'test'
            root=Path(__file__).resolve().parents[1]/'05-investigations'
            subprocess.run(['c++','-O2','-std=c++17','-I',str(root),
                            '-x','c++','-','-o',str(target)],input=source,text=True,check=True)
            subprocess.run([str(target)],check=True)

    def test_stage_accounting(self):
        from owner_cost import stage,COUNTERS
        previous={k:10 for k in COUNTERS}
        row=dict(previous,callbacks=15,invHits=2,permHits=7,contended=12,
                 invWait=1000000,permWait=2000000,lockNs=4000000,uploads=3,bytes=55)
        result=stage(previous,row)
        self.assertEqual(result['callbacks'],5)
        self.assertEqual(result['unknown'],3)
        self.assertEqual(result['otherWait'],1)
        with self.assertRaises(ValueError):
            stage(previous,dict(row,bridged=10))
        with self.assertRaises(ValueError):
            stage(previous,dict(row,gapOne=2))
        for bad in (dict(permHits=11),dict(invWait=-1),dict(changes=9),dict(lockNs=1)):
            with self.assertRaises(ValueError):
                stage(previous,dict(row,**bad))

    def test_policy_consistency(self):
        from owner_cost import verify_mode
        for mode in (3,5,6,7,8):
            verify_mode([[dict(pollMode=mode,ownerMode=mode)]],mode)
            with self.assertRaises(ValueError):
                verify_mode([[dict(pollMode=mode,ownerMode=0)]],mode)
        for mode in (7,8):
            with self.assertRaises(ValueError):
                verify_mode([[dict(pollMode=mode)]],mode)
