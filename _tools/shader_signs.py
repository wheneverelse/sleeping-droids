"""Estimate static shader branching with unsigned textures. Never emit a game module."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from shader_trial import stats


def unsigned(text, fold=False):
    if 'OpMemberName %XeSystemConstants 17 "texture_swizzled_signs"' not in text:
        raise ValueError("unexpected translator layout")
    pointers = set(re.findall(
        r"(%\w+) = OpAccessChain %_ptr_Uniform_uint %xe_uniform_system_constants %int_17 %int_\d+ %int_\d+$",
        text, re.M))
    if not pointers or "%uint_0 = OpConstant %uint 0" not in text:
        raise ValueError("missing sign words or zero")
    def replace(match):
        if match[1] in pointers:
            return "OpCopyObject %uint %uint_0"
        return match[0]
    result = re.sub(r"OpLoad %uint (%\w+)$", replace, text, flags=re.M)
    if result == text:
        raise ValueError("no matching sign loads")
    if fold:
        # Extracting any valid bit range from a zero word also yields zero.
        zeros = set(re.findall(r"(%\w+) = OpCopyObject %uint %uint_0$", result, re.M))
        zeros -= set(re.findall(r"(%\w+) = OpCopyObject %uint %uint_0$", text, re.M))
        result = re.sub(r"OpBitFieldUExtract %uint (%\w+) %uint_\d+ %uint_\d+$",
                        lambda m: "OpCopyObject %uint %uint_0" if m[1] in zeros else m[0],
                        result, flags=re.M)
    return result


def compare(path):
    text = subprocess.check_output(["spirv-dis", path], text=True)
    with tempfile.TemporaryDirectory() as work:
        source, result = Path(work)/"input.spv", Path(work)/"output.spv"
        for code in (text, unsigned(text), unsigned(text, fold=True)):
            subprocess.run(["spirv-as", "--target-env", "spv1.5", "-o", source],
                           input=code, text=True, check=True)
            subprocess.run(["spirv-opt", "--target-env=vulkan1.2", "--scalar-block-layout",
                            "-O", "--preserve-bindings", source, "-o", result], check=True)
            subprocess.run(["spirv-val", "--target-env", "vulkan1.2", "--scalar-block-layout",
                            result], check=True)
            yield stats(subprocess.check_output(["spirv-dis", result], text=True))


if __name__ == "__main__":
    for module in sys.argv[1:]:
        print(Path(module).stem[:4], *compare(module))
