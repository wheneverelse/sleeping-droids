import unittest
from watch_cost import check, report, FIELDS


def row(width):
    return dict(watchWidth=width,watchEvents=3,watchPages=8,watchCalls=2,
                watchExtra=width)


class WatchCost(unittest.TestCase):
    def test_constant_width(self):
        for width in (0,2,4):
            check([[row(width)]],width)
        for width, data in [(4,[row(4),row(0)]),(1,[row(1)]),(0,[row(0)|dict(watchExtra=1)]),
                            (2,[row(2)|dict(watchCalls=10)]),(2,[row(2)|dict(watchExtra=6)]),
                            (4,[row(4)|dict(watchExtra=0)]),(0,[{}])]:
            with self.assertRaises(ValueError):
                check([data],width)

    def test_same_clock(self):
        base = dict.fromkeys(FIELDS,5)|dict(cluster='6-7',fast=3513,mhz=967,draws=(20,30,40))
        left = [base|dict(offset=i) for i in range(32)]
        right = [r|dict(cpu=4) for r in left]
        def summary():
            return list(report({'dock':left},{'dock':right}))
        self.assertTrue(any('strict=True pairs=32 fasterCPU=32' in s and 'cpu=-1.000' in s for s in summary()))
        for r in right:
            r['fast']=0
        self.assertIn('strict=True pairs=0 insufficient',summary()[-1])

    def test_width_frozen_on_first_use(self):
        import subprocess
        import tempfile
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/'sys').mkdir()
            (d/'sys/system_properties.h').write_text('''
#define PROP_VALUE_MAX 92
#include <cstring>
inline const char* setting = "";
inline int __system_property_get(const char*, char* out) {
  std::strcpy(out, setting);
  return int(std::strlen(out));
}
''')
            (d/'test.cpp').write_text('''
#define HARBOUR_FIXED_GUARD 1
#define HARBOUR_GUARD 1
#define HARBOUR_NEIGHBOURS 1
#define HARBOUR_GUARD_LITE 1
#include "I-048-alias.h"
#include <cstdlib>
int main(int argc, char** argv) {
  setting = argv[1];
  harbour_alias::Group first{};
  setting = first.width ? "0" : "4";
  harbour_alias::Group next{};
  return first.width != unsigned(std::atoi(argv[2])) || next.width != first.width;
}
''')
            subprocess.run(['c++','-std=c++17','-I',tmp,'-I',str(root/'05-investigations'),
                            str(d/'test.cpp'),'-o',str(d/'check')],check=True)
            for value,expected in [('',0),('0',0),('1',0),('2',2),('4',4),('40',0)]:
                subprocess.run([str(d/'check'),value,str(expected)],check=True)
