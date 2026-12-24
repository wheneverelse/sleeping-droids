import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import generate_texture_loaders as loaders


class TextureLoaders(unittest.TestCase):
    assembly = """%a = OpVariable %block PushConstant
%fn = OpFunction %void None %type
%b = OpAccessChain %_ptr_PushConstant_uint %a %int_0
%c = OpLoad %uint %b
"""

    def test_packed_words(self):
        for bits, expected in ((32, 153), (64, 149)):
            source = loaders.fixed_source(bits, self.assembly)
            self.assertIn(f"%fixed_flags = OpConstant %uint {expected}\n", source)
            with self.assertRaisesRegex(ValueError, "packed flags"):
                loaders.fixed_source(bits, self.assembly.replace(
                    "%fn =", "%fixed_flags = OpConstant %uint 0\n%fn ="))

    def test_wrong_endian_rejected(self):
        with patch.dict(loaders.LOADERS, {32: (1, 153, "")}):
            with self.assertRaisesRegex(ValueError, "packed flags"):
                loaders.fixed_source(32, self.assembly)

    def test_array_identity(self):
        data = bytes.fromhex("03022307")
        spec = (2, 153, hashlib.sha256(data).hexdigest())
        with tempfile.TemporaryDirectory() as directory, patch.object(
            loaders, "SDK", Path(directory)
        ), patch.dict(loaders.LOADERS, {32: spec}):
            header = loaders.SDK / "texture_load_32bpb_cs.h"
            text = "#if 0\n0xffffffff\n#endif\nconst uint32_t texture_load_32bpb_cs[] = {0x07230203,};"
            header.write_text(text)
            self.assertEqual(loaders.read_module(32), data)
            for changed in ("0x07230202", "0x07230203, 1", "0x072302030"):
                header.write_text(text.replace("0x07230203", changed))
                with self.assertRaises(ValueError):
                    loaders.read_module(32)

    @patch.object(loaders, "read_module", return_value=b"input")
    @patch.object(loaders, "optimize")
    def test_header_and_failed_regeneration(self, optimize, read_module):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested/generated.h"
            optimize.side_effect = [bytes.fromhex("03022307"), bytes.fromhex("78563412")]
            loaders.generate(Path(directory), output)
            text = output.read_text()
            self.assertIn("#include <stdint.h>", text)
            self.assertNotIn("namespace", text)
            for bits, word in ((32, "07230203"), (64, "12345678")):
                self.assertIn(f"inline constexpr uint32_t harbour_loader{bits}[] = {{\n    0x{word},", text)
            optimize.side_effect = [bytes(4), ValueError("invalid module")]
            with self.assertRaises(ValueError):
                loaders.generate(Path(directory), output)
            self.assertEqual(output.read_text(), text)


if __name__ == "__main__":
    unittest.main()
