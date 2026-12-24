"""Generate I-035's single-layer, eight-pixel-wide R32_UINT direct loader."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from generate_texture_loaders import array, fixed_source, read_module, read_pinned


def writes(first, value):
    lines = []
    if first == 0:
        lines.append("%dst = OpLoad %image_type %5134")
    for lane in range(first, first + 4):
        lines.extend([
            f"%x{lane} = OpIAdd %int %23531 %lane{lane}",
            f"%xy{lane} = OpCompositeConstruct %v2int %x{lane} %17598",
            f"%pixel{lane} = OpCompositeExtract %uint {value} {lane - first}",
            f"OpImageWrite %dst %xy{lane} %pixel{lane}",
        ])
    return "\n".join(lines)


def direct_source(source, depth=False):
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
            """%image_type = OpTypeImage %uint 2D 0 0 0 2 R32ui
%image_ptr = OpTypePointer UniformConstant %image_type
%5134 = OpVariable %image_ptr UniformConstant
""" + "\n".join(f"%lane{i} = OpConstant %int {i}" for i in range(8)))

    # The original bounds test covers only the first pixel. Reject partial rows.
    replace("%24679 = OpAny %bool %17032", """%outside = OpAny %bool %17032
%width = OpCompositeExtract %uint %22410 0
%tail = OpUMod %uint %width %uint_8
%partial = OpINotEqual %bool %tail %uint_0
%24679 = OpLogicalOr %bool %outside %partial""")

    # Original byte offset = base + (z * height + y) * pitch + (gid.x << 3) * 4.
    # %21685 is that offset / 16, %21686 is the next four packed pixels.
    stores = ((24121, 12287), (7349, 12288)) if depth else ((24825, 19767), (8053, 19769))
    for half, (pointer, value) in enumerate(stores):
        replace(f"%{pointer} = OpAccessChain %_ptr_Uniform_v4uint %5134 %int_0 %{21685+half}\n"
                f"OpStore %{pointer} %{value}", writes(4*half, f"%{value}"))
    return source


def depth_module():
    return read_pinned("texture_load_depth_unorm_cs",
                       "d6a9040a631b1f18acbcfeae3e3cf9ede7b7aa7fdd279fb364826e5252d0e68a")


def display_source(source):
    # The pinned RGBA loader normally fixes endian 2. The swap source
    # uses endian 0, with the same tiled, unscaled 2D layout.
    old = "%fixed_flags = OpConstant %uint 153"
    if source.count(old) != 1:
        raise ValueError("unexpected RGBA flags")
    return source.replace(old, "%fixed_flags = OpConstant %uint 145")


def generate(tools, output, depth=False, display=False):
    if depth and display:
        raise ValueError("conflicting formats")
    def run(tool, *args):
        return subprocess.check_output([tools / f"spirv-{tool}", *args], text=True)

    target = ("--target-env", "vulkan1.0")
    with tempfile.TemporaryDirectory() as directory:
        raw = Path(directory) / "loader.spv"
        source = raw.with_suffix(".spvasm")
        optimized = raw.with_name("optimized.spv")
        raw.write_bytes(depth_module() if depth else read_module(32))
        fixed = fixed_source(32, run("dis", raw))
        source.write_text(direct_source(display_source(fixed) if display else fixed, depth))
        run("as", *target, source, "-o", raw)
        run("val", *target, raw)
        run("opt", "-O", raw, "-o", optimized)
        run("val", *target, optimized)
        body = array(32, optimized.read_bytes()).replace("harbour_loader32", "harbour_direct32")
    if depth:
        body = body.replace("harbour_direct32", "harbour_direct_depth")
    if display:
        body = body.replace("harbour_direct32", "harbour_display32")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("#pragma once\n#include <stdint.h>\n\n" + body + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--depth",action="store_true")
    parser.add_argument("--display",action="store_true")
    args = parser.parse_args()
    try:
        generate(args.tools, args.output, args.depth, args.display)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
