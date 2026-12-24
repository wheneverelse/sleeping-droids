"""Private, byte-matched Vulkan module trial. No shader binaries in source control."""
import argparse
from collections import Counter
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"a9a071effde06a9c","e81e6c22e281a024","7efb5ed4feac42b2","44d5d67fec9a7470","b2d46241bf5bf01a"}


def stats(text):
    ops = Counter(re.findall(r"\b(Op\w+)\b",text))
    return dict(ops=sum(ops.values()),loads=ops["OpLoad"],chains=ops["OpAccessChain"],
                extracts=ops["OpBitFieldUExtract"],branches=ops["OpBranchConditional"],
                samples=sum(v for k,v in ops.items() if k.startswith("OpImageSample")))


def words(data):
    if len(data)<20 or len(data)%4 or data[:4]!=bytes.fromhex("03022307"):
        raise ValueError("invalid SPIR-V")
    return ",\n".join(",".join(hex(x) for x, in struct.iter_unpack("<I",data[i:i+64]))
                       for i in range(0,len(data),64))


def generate(tool_dir, folder):
    header = ["#pragma once", "namespace harbour_shader {",
              "template<class Info> inline void inspect(uint64_t hash,uint64_t mod,Info& info) {"]
    seen = set()
    for path in sorted((folder/"i023").glob("*.spv")):
        if not re.fullmatch("[a-f0-9]{16}-[a-f0-9]{16}",path.stem):
            raise ValueError("unexpected module name")
        key, mod = path.stem.split("-")
        if key not in TARGETS:
            raise ValueError("unexpected shader")
        def verify(p):
            subprocess.run([tool_dir/"spirv-val","--target-env","vulkan1.2","--scalar-block-layout",p],check=True)
            return stats(subprocess.check_output([tool_dir/"spirv-dis",p],text=True))
        before=verify(path)
        out=folder/path.name
        subprocess.run([tool_dir/"spirv-opt","--target-env=vulkan1.2","--scalar-block-layout","-O",
                        "--preserve-bindings",path,"-o",out],check=True)
        after=verify(out)
        print(path.stem, before, after,flush=True)
        if before["samples"] != after["samples"]:
            raise ValueError("sample count changed")
        src,dst=path.read_bytes(),out.read_bytes()
        if src==dst:
            continue
        seen.add(key)
        header.append(f"""  if (hash == 0x{key}ULL && mod == 0x{mod}ULL) {{
    static constexpr uint32_t original[] = {{{words(src)}}};
    static constexpr uint32_t candidate[] = {{{words(dst)}}};
    if (info.codeSize==sizeof(original) && !std::memcmp(info.pCode,original,sizeof(original))) {{
      info.pCode=candidate;
      info.codeSize=sizeof(candidate);
      __android_log_print(ANDROID_LOG_ERROR,"HarbourShader","matched {key}-{mod}");
    }} else __android_log_print(ANDROID_LOG_ERROR,"HarbourShader","skipped {key}-{mod}");
  }}""")
    if not TARGETS.issubset(seen):
        raise ValueError(f"missing candidates {TARGETS-seen}")
    header.extend(["}", "}"])
    (folder/"optimized.h").write_text("\n".join(header)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools",type=Path)
    generate(parser.parse_args().tools,ROOT/".local/shader")
