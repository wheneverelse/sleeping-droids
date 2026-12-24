import unittest
from gpu_texture import decode, join


class TextureTest(unittest.TestCase):
    row = "10,1200,704,6,2,1,2,0,0,0,836,4,125,17"
    frames = [[{}, {}, dict(frame=5, serial=45, draws=2240)]]
    gap = "gaps9=45 8,16,1,836,0,1,3,0,210000"

    def test_join(self):
        data = join(self.frames, f"tex9=45,8 {self.row}\n{self.gap}")
        ns, rows = data[1,836,0,1,3][0]
        self.assertEqual((ns,rows[0].cause,rows[0].age), (210000,4,17))

    def test_mismatch(self):
        for row in (self.row.replace(",836,", ",900,"), self.row.replace(",4,125,", ",4,0,"),
                    self.row.replace(",4,125,", ",1,125,"), self.row.replace(",4,125,", ",8,125,")):
            with self.assertRaises(ValueError):
                decode([row],1,836)

    def test_missing_duplicate_unmatched(self):
        line = f"tex9=45,8 {self.row}\n"
        for text in (self.gap, line*2+self.gap, line.replace("45,8","45,0")+self.gap):
            with self.assertRaises(ValueError):
                join(self.frames,text)
