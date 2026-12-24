"""Reject development instrumentation and missing render paths before publication."""
from pathlib import Path
import sys
import zipfile

GPU = "lib/arm64-v8a/librexgpu-xenos.so"
REQUIRED = (b"HarbourRgba", b"HarbourFused", b"HarbourDirect", b"HarbourRenderer")
FORBIDDEN = (b"debug.harbour.", b"HarbourPresent", b"HarbourRoute", b"HarbourCost",
             b"HarbourPlace", b"HarbourGPU", b"HarbourGpu", b"HarbourLinear")


def check(path):
    with zipfile.ZipFile(path) as apk:
        gpu = apk.read(GPU)
        for marker in REQUIRED:
            if marker not in gpu:
                raise ValueError(f"Missing renderer startup marker {marker!r}")
        for name in apk.namelist():
            if name.lower().endswith((".xex", ".big", ".bix", ".bik", ".iso", ".p12", ".jks")):
                raise ValueError(f"Unexpected payload {name}")
            if name.endswith(".so"):
                data = gpu if name == GPU else apk.read(name)
                for marker in FORBIDDEN:
                    if marker in data:
                        raise ValueError(f"Development marker {marker!r} in {name}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
    print("Public renderer package checks passed")
