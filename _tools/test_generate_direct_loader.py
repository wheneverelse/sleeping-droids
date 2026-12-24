import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

import generate_direct_loader as direct
from generate_texture_loaders import SDK, fixed_source, read_module


android = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Library/Android/sdk")
tools = android / "ndk/28.2.13676358/shader-tools/darwin-x86_64"


def disassemble(data):
    return subprocess.check_output([tools / "spirv-dis", "-"], input=data).decode()


class LaneTests(unittest.TestCase):
    def test_packed_pixels(self):
        for first in (0, 4):
            writes = direct.writes(first, "%vector")
            self.assertEqual(writes.count("OpImageWrite"), 4)
            for component in range(4):
                lane = first + component
                self.assertIn(
                    f"%x{lane} = OpIAdd %int %23531 %lane{lane}\n"
                    f"%xy{lane} = OpCompositeConstruct %v2int %x{lane} %17598\n"
                    f"%pixel{lane} = OpCompositeExtract %uint %vector {component}\n"
                    f"OpImageWrite %dst %xy{lane} %pixel{lane}", writes)


@unittest.skipUnless((tools / "spirv-dis").is_file() and SDK.is_dir(), "requires pinned SDK and NDK")
class DirectLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = fixed_source(32, disassemble(read_module(32)))
        cls.source = direct.direct_source(cls.original)

    def test_display_byte_order(self):
        display = direct.display_source(self.original)
        self.assertIn("%fixed_flags = OpConstant %uint 145", display)
        self.assertEqual(display.replace("%uint 145", "%uint 153", 1), self.original)
        with self.assertRaises(ValueError):
            direct.display_source(display)
        with tempfile.TemporaryDirectory() as tmp:
            header = Path(tmp)/"display.h"
            direct.generate(tools,header,display=True)
            self.assertIn("harbour_display32",header.read_text())
            with self.assertRaises(ValueError):
                direct.generate(tools,header,depth=True,display=True)

    def test_original_offsets_and_values(self):
        for instruction in (
            "%10766 = OpLoad %v3uint %gl_GlobalInvocationID",
            "%2603 = OpConstantComposite %v3uint %uint_3 %uint_0 %uint_0",
            "%21387 = OpShiftLeftLogical %v3uint %10766 %2603",
            "%23478 = OpBitcast %v3int %21387",
            "%23531 = OpCompositeExtract %int %23478 0",
            "%17598 = OpCompositeExtract %int %23478 1",
            "%22810 = OpIMul %int %23531 %int_4",
            "%8258 = OpIAdd %int %22810 %24535",
            "%10898 = OpBitcast %uint %8258",
            "%10084 = OpIAdd %uint %10898 %22411",
            "%21685 = OpShiftRightLogical %uint %10084 %uint_4",
            "%21686 = OpIAdd %uint %21685 %int_1",
        ):
            self.assertIn(instruction, self.original)
        self.assertIn(direct.writes(0, "%19767"), self.source)
        self.assertIn(direct.writes(4, "%19769"), self.source)
        with self.assertRaises(ValueError):
            direct.direct_source(self.original.replace("OpStore %8053 %19769", "OpStore %8053 %19767"))

    def test_width_guard(self):
        self.assertIn("%22410 = OpLoad %v3uint %20156", self.source)
        self.assertIn("""%width = OpCompositeExtract %uint %22410 0
%tail = OpUMod %uint %width %uint_8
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

    def test_depth_keeps_converted_words(self):
        asm = fixed_source(32, disassemble(direct.depth_module()))
        depth = direct.direct_source(asm, True)
        for v in ('%12287 = OpBitcast %v4uint %21748','%12288 = OpBitcast %v4uint %21749'):
            self.assertIn(v,depth)
        self.assertIn(direct.writes(0, "%12287"),depth)
        self.assertIn(direct.writes(4, "%12288"),depth)
        with self.assertRaises(ValueError):
            direct.direct_source(asm)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'depth.h'
            direct.generate(tools, path, True)
            self.assertIn("harbour_direct_depth[]",path.read_text())

    def test_cli_optimized_header(self):
        with tempfile.TemporaryDirectory() as directory:
            header = Path(directory) / "nested/generated.h"
            subprocess.run([sys.executable, "-B", direct.__file__, tools, header], check=True)
            text = header.read_text()
        self.assertIn("inline constexpr uint32_t harbour_direct32[]", text)
        words = re.findall(r"0x[0-9a-f]{8}", text)
        data = struct.pack(f"<{len(words)}I", *(int(word, 16) for word in words))
        subprocess.run([tools / "spirv-val", "--target-env", "vulkan1.0", "-"], input=data, check=True)
        asm = disassemble(data)
        self.assertIn("OpTypeImage %uint 2D 0 0 0 2 R32ui", asm)
        self.assertEqual(asm.count("OpImageWrite"), 8)
        self.assertNotIn("OpStore", asm)
        self.assertIn("OpUMod", asm)
        self.assertIn(' "main" %gl_GlobalInvocationID', asm)


if __name__ == "__main__":
    unittest.main()
