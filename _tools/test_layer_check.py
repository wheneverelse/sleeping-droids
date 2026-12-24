import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class LayerCheck(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_exact_pixel_comparison(self):
        source = Path(__file__).resolve().parents[1] / "05-investigations/I-062-test.cpp"
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "layer-check"
            subprocess.run(["c++", "-std=c++17", "-O2", source, "-o", binary], check=True)
            subprocess.run([binary], check=True)

    def test_summary(self):
        from layer_check import summarize
        log = ('HarbourLayers: armed=1\n'
               'HarbourLayers: sample=1 submission=3 object=2 firstMask=2 firstPixels=1 '
               'previous=0 staleMask=0 stalePixels=0\n'
               'HarbourLayers: sample=2 submission=5 object=2 firstMask=0 firstPixels=0 '
               'previous=1 staleMask=32 stalePixels=9')
        self.assertIn('changed 1/2', summarize(log))
        self.assertIn('changed 1/1', summarize(log))
        self.assertIn('no comparable samples', summarize(log.rsplit('\n',1)[0]))
        for bad in ('', 'HarbourLayers: armed=1', log.replace('sample=2','sample=3'),
                    log.replace('object=2 firstMask=0','object=3 firstMask=0'),
                    log.replace('firstMask=2','firstMask=1'),log.replace('Pixels=9','Pixels=20000'),
                    log.replace('submission=5','submission=3'),log+'\nHarbourLayers: readback failed'):
            with self.assertRaises(ValueError):
                summarize(bad)
