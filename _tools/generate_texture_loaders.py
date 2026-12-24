"""Generate I-034's two specialized unscaled Vulkan texture loaders."""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from texture_shader_trial import specialize


SDK = Path(__file__).resolve().parents[1] / ".local/runtime/src/graphics/shaders/vulkan_spirv"
# Bits per block -> endian mode, packed flags, SHA-256 of little-endian array bytes.
LOADERS = {
    32: (2, 153, "444ad1c5989010fe123c558b3f28fb6073e8a8b303713c4848399dd04d4255a4"),
    64: (1, 149, "20d4e2703c8ec19065b82b723107a4b31eb229289ab343cf8ce4ec2ee63ea004"),
}


def read_module(bits):
    return read_pinned(f"texture_load_{bits}bpb_cs", LOADERS[bits][2])


def read_pinned(name, digest):
    text = (SDK / f"{name}.h").read_text().split("#endif")[-1]
    match = re.fullmatch(
        rf"\s*const uint32_t {name}\[\] = \{{([^}}]+)\}};\s*", text
    )
    if not match:
        raise ValueError(f"unexpected array declaration for {name}")
    words = match[1].strip().removesuffix(",").split(",")
    if any(not re.fullmatch(r"0x[0-9a-fA-F]{8}", word.strip()) for word in words):
        raise ValueError(f"invalid word in {name}")
    data = struct.pack(f"<{len(words)}I", *(int(word, 16) for word in words))
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{name} SHA-256 mismatch")
    return data


def fixed_source(bits, assembly):
    endian, packed, _ = LOADERS[bits]
    source = specialize(assembly, endian)
    flags = re.findall(r"(?m)^\s*%fixed_flags = OpConstant %uint (\d+)$", source)
    if flags != [str(packed)] or source.count("OpCopyObject %uint %fixed_flags") != 1:
        raise ValueError(f"unexpected packed flags for {bits}bpb")
    return source


def optimize(tools, bits, data):
    def run(tool, *args):
        return subprocess.check_output([tools / f"spirv-{tool}", *args], text=True)

    target = ("--target-env", "vulkan1.0")
    with tempfile.TemporaryDirectory() as directory:
        raw = Path(directory) / "loader.spv"
        source = raw.with_suffix(".spvasm")
        output = raw.with_name("optimized.spv")
        raw.write_bytes(data)
        run("val", *target, raw)
        source.write_text(fixed_source(bits, run("dis", raw)))
        run("as", *target, source, "-o", raw)
        run("val", *target, raw)
        run("opt", "-O", raw, "-o", output)
        run("val", *target, output)
        return output.read_bytes()


def array(bits, data):
    words = [f"0x{word:08x}" for word, in struct.iter_unpack("<I", data)]
    lines = [f"inline constexpr uint32_t harbour_loader{bits}[] = {{"]
    for start in range(0, len(words), 8):
        lines.append("    " + ", ".join(words[start:start + 8]) + ",")
    return "\n".join(lines + ["};"])


def generate(tools, output):
    modules = {bits: read_module(bits) for bits in LOADERS}
    sections = ["#pragma once\n#include <stdint.h>"]
    for bits, data in modules.items():
        sections.append(array(bits, optimize(tools, bits, data)))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(sections) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", type=Path, help="NDK shader-tools directory")
    parser.add_argument("output", type=Path, help="C++ header path")
    args = parser.parse_args()
    try:
        generate(args.tools, args.output)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
