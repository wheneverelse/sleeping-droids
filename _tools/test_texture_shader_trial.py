import unittest
from texture_shader_trial import specialize


class TextureShader(unittest.TestCase):
    source = """%a = OpVariable %block PushConstant
%fn = OpFunction %void None %type
%b = OpAccessChain %_ptr_PushConstant_uint %a %int_0
%c = OpLoad %uint %b
%d = OpAccessChain %_ptr_PushConstant_uint %a %int_1
%e = OpLoad %uint %d
"""

    def test_only_layout_word(self):
        for endian, packed in ((1,149), (2,153)):
            candidate = specialize(self.source, endian)
            self.assertIn(f"%fixed_flags = OpConstant %uint {packed}", candidate)
            self.assertIn("%c = OpCopyObject %uint %fixed_flags", candidate)
            self.assertIn("%e = OpLoad %uint %d", candidate)

    def test_unexpected_inputs(self):
        with self.assertRaises(ValueError):
            specialize(self.source,0)
        with self.assertRaises(ValueError):
            specialize(self.source.replace("%int_0","%int_1"),1)
        with self.assertRaises(ValueError):
            specialize(self.source + "%f = OpLoad %uint %b\n",1)
