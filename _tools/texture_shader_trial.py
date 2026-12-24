"""Offline Vulkan 1.0 trial for the pinned SDK's unscaled tiled 2D loaders."""
from pathlib import Path
import argparse
import re
import struct
import subprocess
import tempfile


def specialize(text, endian):
    if endian not in (1, 2):
        raise ValueError("unexpected byte order")
    # Require the known load constant layout. Keep dimensions and pitches dynamic.
    ptr, = re.findall(r"(%\w+) = OpVariable %\w+ PushConstant", text)
    access, = re.findall(r"(%\w+) = OpAccessChain %_ptr_PushConstant_uint " + ptr + r" %int_0\b", text)
    load = "OpLoad %uint " + access
    if text.count(load) != 1 or text.count("OpFunction ") != 1:
        raise ValueError("unexpected loader")
    flags = 1 | (endian << 2) | (1 << 4) | (1 << 7)
    text = text.replace(load, "OpCopyObject %uint %fixed_flags")
    return re.sub(r"(?m)^(\s*%\w+ = OpFunction )", f"%fixed_flags = OpConstant %uint {flags}\n" + r"\1", text)


def trial(ndk, header, endian):
    def run(tool, *args):
        return subprocess.check_output([ndk / ("spirv-"+tool), *args], text=True)
    words = [int(x,16) for x in re.findall(r"0x[0-9a-fA-F]{8}",header.read_text().split("#endif")[-1])]
    with tempfile.TemporaryDirectory() as temp:
        raw = Path(temp)/"loader.spv"
        source = Path(temp)/"trial.spvasm"
        out = Path(temp)/"opt.spv"
        raw.write_bytes(struct.pack(f"<{len(words)}I", *words))
        text = run("dis",raw)
        for label in ("generic", "specialized"):
            if label == "specialized":
                source.write_text(specialize(text,endian))
                run("as","--target-env","vulkan1.0",source,"-o",raw)
            run("val","--target-env","vulkan1.0",raw)
            run("opt","-O",raw,"-o",out)
            run("val","--target-env","vulkan1.0",out)
            asm = run("dis",out)
            print(header.stem, label, out.stat().st_size, "bytes",
                  asm.count("OpBranchConditional"), "branches",
                  len(re.findall(r"OpBitwise|OpShift",asm)), "bitwise/shift")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools",type=Path)
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[1]/".local/runtime/src/graphics/shaders/vulkan_spirv"
    for bits,endian in ((32,2),(64,1)):
        trial(args.tools, base/f"texture_load_{bits}bpb_cs.h",endian)
