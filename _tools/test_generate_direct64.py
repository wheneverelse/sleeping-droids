import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

import generate_direct64 as direct
from generate_texture_loaders import SDK, fixed_source, read_module


android = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Library/Android/sdk")
tools = android / "ndk/28.2.13676358/shader-tools/darwin-x86_64"


def disassemble(data):
    return subprocess.check_output([tools / "spirv-dis", "-"], input=data).decode()


class LaneTests(unittest.TestCase):
    def test_unsigned_lane_round_trip(self):
        # Evaluate the emitted extraction instructions on distinct halfwords.
        words = (0xffff8000, 0x7fff0000, 0x0123abcd, 0x80010001)
        for first in (0, 2):
            values = {"%vector": words, "%uint_0": 0, "%uint_16": 16}
            pixels = []
            for line in direct.writes(first, "%vector").splitlines():
                parts = line.split()
                if parts[0] == "OpImageWrite":
                    pixels.extend(values[parts[3]])
                    continue
                result, _, op, kind, *args = parts
                if op == "OpCompositeExtract":
                    values[result] = values[args[0]][int(args[1])]
                elif op == "OpBitFieldUExtract":
                    word, offset, count = (values[arg] for arg in args)
                    values[result] = (word >> offset) & ((1 << count) - 1)
                elif op == "OpCompositeConstruct" and kind == "%v4uint":
                    values[result] = [values[arg] for arg in args]
            self.assertEqual(struct.pack("<8H", *pixels), struct.pack("<4I", *words))

    def test_coordinates(self):
        for first in (0, 2):
            source = direct.writes(first, "%vector")
            for lane in (first, first + 1):
                self.assertIn(f"%x{lane} = OpIAdd %int %23531 %int_{lane}", source)
                self.assertIn(f"%xy{lane} = OpCompositeConstruct %v2int %x{lane} %17598", source)
                self.assertIn(f"OpImageWrite %dst %xy{lane} %pixel{lane}", source)


@unittest.skipUnless((tools / "spirv-dis").is_file() and SDK.is_dir(), "requires pinned SDK and NDK")
class DirectLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = fixed_source(64, disassemble(read_module(64)))
        cls.source = direct.direct_source(cls.original)

    def test_original_offsets_and_values(self):
        for instruction in (
            "%10766 = OpLoad %v3uint %gl_GlobalInvocationID",
            "%2596 = OpConstantComposite %v3uint %uint_2 %uint_0 %uint_0",
            "%21387 = OpShiftLeftLogical %v3uint %10766 %2596",
            "%23478 = OpBitcast %v3int %21387",
            "%23531 = OpCompositeExtract %int %23478 0",
            "%17598 = OpCompositeExtract %int %23478 1",
            "%22810 = OpIMul %int %23531 %int_8",
            "%8258 = OpIAdd %int %22810 %24535",
            "%10898 = OpBitcast %uint %8258",
            "%10084 = OpIAdd %uint %10898 %22411",
            "%21685 = OpShiftRightLogical %uint %10084 %uint_4",
            "%21686 = OpIAdd %uint %21685 %int_1",
        ):
            self.assertIn(instruction, self.original)
        self.assertIn(direct.writes(0, "%19767"), self.source)
        self.assertIn(direct.writes(2, "%19769"), self.source)
        with self.assertRaises(ValueError):
            direct.direct_source(self.original.replace("OpStore %8053 %19769", "OpStore %8053 %19767"))

    def test_width_guard(self):
        self.assertIn("%22410 = OpLoad %v3uint %20156", self.source)
        self.assertIn("""%width = OpCompositeExtract %uint %22410 0
%tail = OpUMod %uint %width %uint_4
%partial = OpINotEqual %bool %tail %uint_0
%24679 = OpLogicalOr %bool %outside %partial
OpSelectionMerge %6586 DontFlatten
OpBranchConditional %24679 %21992 %6586
%21992 = OpLabel
OpBranch %19578""", self.source)

    def test_interface(self):
        def interface(text):
            return [line.strip() for line in text.splitlines() if any(
                marker in line for marker in ("OpEntryPoint", "OpExecutionMode", "PushConstant",
                                               "%_struct_1161", "%4218", "%_struct_1972"))]
        self.assertEqual(interface(self.original), interface(self.source))
        self.assertIn("OpDecorate %5134 DescriptorSet 0", self.source)
        self.assertIn("OpDecorate %5134 Binding 0", self.source)

    def test_cli_optimized_header(self):
        with tempfile.TemporaryDirectory() as directory:
            header = Path(directory) / "nested/generated.h"
            subprocess.run([sys.executable, "-B", direct.__file__, tools, header], check=True)
            text = header.read_text()
        self.assertIn("inline constexpr uint32_t harbour_direct64[]", text)
        words = re.findall(r"0x[0-9a-f]{8}", text)
        data = struct.pack(f"<{len(words)}I", *(int(word, 16) for word in words))
        subprocess.run([tools / "spirv-val", "--target-env", "vulkan1.0", "-"], input=data, check=True)
        asm = disassemble(data)
        self.assertIn("OpTypeImage %uint 2D 0 0 0 2 Rgba16ui", asm)
        self.assertEqual(asm.count("OpImageWrite"), 4)
        self.assertNotIn("OpStore", asm)
        self.assertRegex(asm, r"OpUMod %uint %\w+ %uint_4\b")
        self.assertEqual(asm.count("OpBitFieldUExtract"), 16)
        self.assertIn(' "main" %gl_GlobalInvocationID', asm)


if __name__ == "__main__":
    unittest.main()
