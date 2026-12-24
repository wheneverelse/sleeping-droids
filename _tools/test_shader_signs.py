import unittest
from shader_signs import unsigned


class ShaderSignsTest(unittest.TestCase):
    def test_only_sign_loads_and_their_extracts_change(self):
        text = """OpMemberName %XeSystemConstants 17 "texture_swizzled_signs"
%uint_0 = OpConstant %uint 0
%1 = OpAccessChain %_ptr_Uniform_uint %xe_uniform_system_constants %int_17 %int_0 %int_1
%2 = OpLoad %uint %1
%3 = OpBitFieldUExtract %uint %2 %uint_2 %uint_2
%4 = OpLoad %uint %11
%5 = OpBitFieldUExtract %uint %4 %uint_2 %uint_2"""
        self.assertIn("%3 = OpBitFieldUExtract", unsigned(text))
        self.assertEqual(unsigned(text, fold=True).splitlines()[-4:], [
            "%2 = OpCopyObject %uint %uint_0", "%3 = OpCopyObject %uint %uint_0",
            "%4 = OpLoad %uint %11", "%5 = OpBitFieldUExtract %uint %4 %uint_2 %uint_2"])
        with self.assertRaises(ValueError):
            unsigned(text.replace("17", "18"))
