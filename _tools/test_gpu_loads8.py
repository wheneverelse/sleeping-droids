import unittest
from gpu_loads8 import decode


class Loads8(unittest.TestCase):
    def test_validate(self):
        span = [0]*16
        span[2],span[14],span[15] = 4,1,128
        line = '2,5,7,320,240,6,2,1,0,0,0,128,3,121,1,1'
        self.assertEqual(decode([line],span)[0].age,1)
        for data in ([], [line,line], [line[:-3]], [line.replace('128','129')],
                     [line.replace('121','0')], [line.replace('2,5','5,5')]):
            with self.assertRaises(ValueError):
                decode(data,span)
