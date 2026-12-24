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

    def test_vertex_fetches(self):
        from gpu_shader_counts import shader_data, vertex_fetches
        data = struct.pack('>9I', 0x52001,0x2000,0,
                           (2<<30)|(4<<5)|(31<<20)|(1<<25),0,21,
                           0,1<<30,0x7fffff00)
        cache = self.cache[:8] + struct.pack('<QI', 77, 9) + data
        self.assertEqual(list(selected(cache,{77})), [])
        self.assertEqual(list(shader_data(cache,{77},False)), [(77,data)])
        self.assertEqual(list(vertex_fetches(data)),
                         ['full slot=94 stride=21 offset=0 src=r4.z relative=0 predicated=0',
                          'mini offset=-1'])
