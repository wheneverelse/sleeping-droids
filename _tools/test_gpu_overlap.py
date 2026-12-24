from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class Overlap(unittest.TestCase):
    @unittest.skipUnless(shutil.which('c++'), 'requires c++')
    def test_ranges(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'test.cpp'
            src.write_text(r'''
#include <cassert>
#include <vector>
#include <utility>
#include "I-074-overlap.h"
int main() {
  harbour_overlap::Trial t{};
  auto& r=t.reads;
  assert(r.check(0,4096)==4);
  ++r.draws;
  r.add(4095,2);
  r.add(8192,100,true);
  assert(r.check(0,4096)==1);
  assert(r.check(4096,4096)==1);
  assert(r.check(4097,4095)==0);
  assert(r.check(8192,1)==2);
  assert(r.check(0,12288)==3);
  assert(r.check(0,0)==4);
  assert(r.check(r.limit-1,2)==4);
  using Pages=std::vector<std::pair<unsigned,unsigned>>;
  t.upload(Pages{{0,1},{2,1}},12);
  assert(t.mask==3);
  t.begin();
  t.upload(Pages{{3,1}},12);
  assert(t.mask==0 && t.batches==1);
  t.upload(Pages{{4,1}},12);
  assert(t.mask==4);
  r.clear();
  ++r.draws;
  for(unsigned i=0;i<16;++i)r.add(i*4096,128);
  r.add(4096,64);
  assert(!r.unknown);
  r.add(65536,1);
  assert(r.check(80000,1)==4);
  r.clear();
  ++r.draws;
  r.add(r.limit-1,1);
  assert(r.check(r.limit-1,1)==1);
  r.add(1,UINT64_MAX);
  assert(r.unknown);
}
''')
            binary = Path(tmp)/'test'
            include = Path(__file__).resolve().parents[1]/'05-investigations'
            subprocess.run(['c++','-std=c++17','-I',include,src,'-o',binary],check=True)
            subprocess.run([binary],check=True)


class ScreenCounters(unittest.TestCase):
    def setUp(self):
        self.prefix = ('late=3 0,0,0,0,0,0,0,0,0,0 3,0,0,3,0,0,0,0,3,12288 '
                       '0,0,0,0,0,0,0,0,0,0 ')
        self.log = self.prefix + '3,0,0,1,0,0,2,8192 0,0,0,0,0,0,0,0'

    def test_conservation(self):
        from gpu_overlap import screens
        self.assertEqual(screens(self.log)[3][0]['clear'], 2)
        for bad in ['3,0,0,1,0,0,2,4096', '3,0,0,1,0,0,2,16384',
                    '3,0,0,1,0,0,1,4096', '2,0,0,0,0,0,2,8192',
                    '3,0,0,1,0,0,-2,8192', '3,0,0,1,0,0,2,8193']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                screens(self.prefix + bad + ' 0,0,0,0,0,0,0,0')
        with self.assertRaises(ValueError):
            screens(self.log+'\n'+self.log)

    def test_missing_close(self):
        from gpu_overlap import screens, window
        frames = [[dict(serial=i, uploads=4, frame=1) for i in (1, 2, 3)]]
        self.assertIn('median disjoint=2.0', next(window('dock', frames, screens(self.log))))
        with self.assertRaisesRegex(ValueError, 'missing closing'):
            list(window('dock', frames, {}))
        frames[0][2]['uploads'] = 2
        with self.assertRaisesRegex(ValueError, 'more uploading'):
            list(window('dock', frames, screens(self.log)))

    def test_short_prefix_rejected(self):
        from unittest.mock import patch, MagicMock
        from gpu_overlap import prefix
        folder = MagicMock()
        (folder/'edges.log').read_text.return_value = (
            'serial=3 frame=1 close=1 issue=100\nserial=4 frame=2 close=1 issue=31000000100')
        with patch('gpu_overlap.verified_frames', return_value=[[{'issue': 200} ]]) as parse, \
                patch('gpu_overlap.verify_paths'):
            with self.assertRaisesRegex(ValueError, 'short opening'):
                list(prefix(folder))
            self.assertNotIn('serial=4', parse.call_args.args[0])
