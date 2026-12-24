"""Generate I-036's single-layer, four-pixel-wide R16G16B16A16_UINT direct loader."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from generate_texture_loaders import array, fixed_source, read_module


def writes(first, value):
    lines = []
    if first == 0:
        lines.append("%dst = OpLoad %image_type %5134")
    # Each original v4uint holds two pixels, RG then BA in little-endian order.
    for pair in range(2):
        lane = first + pair
        lines.extend([
            f"%x{lane} = OpIAdd %int %23531 %int_{lane}",
            f"%xy{lane} = OpCompositeConstruct %v2int %x{lane} %17598",
            f"%rg{lane} = OpCompositeExtract %uint {value} {pair * 2}",
            f"%ba{lane} = OpCompositeExtract %uint {value} {pair * 2 + 1}",
            f"%r{lane} = OpBitFieldUExtract %uint %rg{lane} %uint_0 %uint_16",
            f"%g{lane} = OpBitFieldUExtract %uint %rg{lane} %uint_16 %uint_16",
            f"%b{lane} = OpBitFieldUExtract %uint %ba{lane} %uint_0 %uint_16",
            f"%a{lane} = OpBitFieldUExtract %uint %ba{lane} %uint_16 %uint_16",
            f"%pixel{lane} = OpCompositeConstruct %v4uint %r{lane} %g{lane} %b{lane} %a{lane}",
            f"OpImageWrite %dst %xy{lane} %pixel{lane}",
        ])
    return "\n".join(lines)


def direct_source(source):
    # IDs below are tied to the exact array digest checked by read_module.
    source = "\n".join(line.strip() for line in source.splitlines()) + "\n"

    def replace(old, new):
        nonlocal source
        if source.count("\n" + old + "\n") != 1:
            raise ValueError(f"unexpected loader instruction: {old}")
        source = source.replace("\n" + old + "\n", "\n" + new + "\n")

    replace("""OpDecorate %_runtimearr_v4uint_0 ArrayStride 16
OpDecorate %_struct_1973 BufferBlock
OpMemberDecorate %_struct_1973 0 NonReadable
OpMemberDecorate %_struct_1973 0 Offset 0""", "")
    replace("""%_runtimearr_v4uint_0 = OpTypeRuntimeArray %v4uint
%_struct_1973 = OpTypeStruct %_runtimearr_v4uint_0
%_ptr_Uniform__struct_1973 = OpTypePointer Uniform %_struct_1973
%5134 = OpVariable %_ptr_Uniform__struct_1973 Uniform""",
            """%image_type = OpTypeImage %uint 2D 0 0 0 2 Rgba16ui
%image_ptr = OpTypePointer UniformConstant %image_type
%5134 = OpVariable %image_ptr UniformConstant""")

    # The original bounds test covers only the first pixel. Reject partial rows.
    replace("%24679 = OpAny %bool %17032", """%outside = OpAny %bool %17032
%width = OpCompositeExtract %uint %22410 0
%tail = OpUMod %uint %width %uint_4
%partial = OpINotEqual %bool %tail %uint_0
%24679 = OpLogicalOr %bool %outside %partial""")

    # Original byte offset = base + (z * height + y) * pitch + (gid.x << 2) * 8.
    # %21685 is that offset / 16, %21686 is the next two packed pixels.
    replace("""%24825 = OpAccessChain %_ptr_Uniform_v4uint %5134 %int_0 %21685
OpStore %24825 %19767""", writes(0, "%19767"))
    replace("""%8053 = OpAccessChain %_ptr_Uniform_v4uint %5134 %int_0 %21686
OpStore %8053 %19769""", writes(2, "%19769"))
    return source


def generate(tools, output):
    def run(tool, *args):
        return subprocess.check_output([tools / f"spirv-{tool}", *args], text=True)

    target = ("--target-env", "vulkan1.0")
    with tempfile.TemporaryDirectory() as directory:
        raw = Path(directory) / "loader.spv"
        source = raw.with_suffix(".spvasm")
        optimized = raw.with_name("optimized.spv")
        raw.write_bytes(read_module(64))
        source.write_text(direct_source(fixed_source(64, run("dis", raw))))
        run("as", *target, source, "-o", raw)
        run("val", *target, raw)
        run("opt", "-O", raw, "-o", optimized)
        run("val", *target, optimized)
        body = array(64, optimized.read_bytes()).replace("harbour_loader64", "harbour_direct64")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("#pragma once\n#include <stdint.h>\n\n" + body + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        generate(args.tools, args.output)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
