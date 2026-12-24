import unittest
from gpu_slices import segments, summarize


class GpuSlices(unittest.TestCase):
    def setUp(self):
        self.data = " ".join(f"{i*1000000},{i*256},{i*50},{i*4096},{i},{i*8}" for i in range(1,10))
        self.frames = [[{}, {}, dict(frame=n, serial=n*3, ns=9000000, draws=2304)] for n in (4,5)]

    def test_reconstruct(self):
        spans = segments(self.data, 9000000)
        self.assertEqual(spans[8], (1000000,256,50,4096,1,8))
        summary = summarize(self.frames, "slices=15 "+self.data)
        self.assertIn("ordinary 1 median 9.000", summary)

    def test_invalid(self):
        for data in (self.data.rsplit(" ",1)[0],self.data.replace("512","0"),
                     self.data.replace("9000000","9000001"), self.data.replace(",256,"," ")):
            with self.assertRaises(ValueError):
                segments(data,9000000)
        with self.assertRaises(ValueError):
            summarize(self.frames,"")

    def test_dispatch_groups(self):
        rows = [token + f",{i},{i*64}" + ",0,0"*6
                for i, token in enumerate(self.data.split(), 1)]
        data = " ".join(rows)
        self.assertIn("resolve copy | 9 | 576 | 64 64 64 64 64 64 64 64 64",
                      summarize(self.frames, "slices=15 "+data))
        for bad in (data.replace(",1,64,", ",0,64,"), data.replace(",2,128,", ",2,10,"),
                    data.replace(rows[0], self.data.split()[0])):
            with self.assertRaises(ValueError):
                segments(bad, 9000000)
