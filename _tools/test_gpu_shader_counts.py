import struct
import unittest
from gpu_shader_counts import selected


class ShaderCounts(unittest.TestCase):
    def setUp(self):
        # Synthetic 2-instruction EXEC with one texture fetch from slot 3.
        self.cache = (b"XESH\x20\x20\x12\x19" + struct.pack("<QI", 77, 0x80000009)
                      + struct.pack(">9I",0x12001,0x2000,0,0x300001,0,0,0,0,0))

    def test_pixel(self):
        self.assertEqual(list(selected(self.cache,{77})), [(77,(1,1,{3:1}))])
        self.assertEqual(list(selected(self.cache,{78})), [])

    def test_invalid(self):
        for cache in (self.cache[:-1],self.cache[1:],self.cache+b"x",
                      self.cache[:20]+bytes(36)):
            with self.assertRaises(ValueError):
                list(selected(cache,{77}))
