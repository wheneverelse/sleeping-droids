"""Inspect a local Harbour APK without loading or installing native code."""
import argparse
import hashlib
from pathlib import Path
import zipfile

BASE = "lib/arm64-v8a/"
HOOKS = ("libmain_hook.so", "libhook_impl.so", "libfile_redirect_hook.so", "libgsl_alloc_hook.so")


PAYLOAD = "libvulkan_freedreno.so"
GUNGNIR_SHA = "6e4b850614ffee0f37a6d97a8b0545b6f387b153c472ee9d12e753159174d05e"


def check_variant(path, lab, managed=False):
    with zipfile.ZipFile(path) as apk:
        names = apk.namelist()
        extras = [n for n in names if n.startswith(BASE) and n[len(BASE):] in
                  (*HOOKS, "libadrenotools.so", PAYLOAD)]
        if managed:
            if inspect_apk(path) or BASE + PAYLOAD in names:
                raise ValueError("managed build needs the loader without a bundled driver")
            return
        if not lab:
            if extras or b"libadrenotools.so" in apk.read(BASE + "libmain.so"):
                raise ValueError("unexpected driver components in system build")
            return
        if inspect_apk(path) or names.count(BASE + PAYLOAD) != 1:
            raise ValueError("incomplete driver experiment")
        if hashlib.sha256(apk.read(BASE + PAYLOAD)).hexdigest() != GUNGNIR_SHA:
            raise ValueError("driver binary differs from the pinned release")


def inspect_apk(path):
    with zipfile.ZipFile(path) as apk:
        sizes = {i.filename: i.file_size for i in apk.infolist()}
        missing = [lib for lib in ("libadrenotools.so", *HOOKS) if not sizes.get(BASE + lib)]
        main = apk.read(BASE + "libmain.so")
        runtime = apk.read(BASE + "librexruntime.so")
        if b"adrenotools_open_libvulkan" not in main:
            missing.append("loader entry in libmain")
        if b"REX_VULKAN_HANDLE" not in main:
            missing.append("driver handle publisher in libmain")
        if b"REX_VULKAN_HANDLE" not in runtime:
            missing.append("driver handle reader in librexruntime")
        return missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--require-loader", action="store_true")
    parser.add_argument("--variant", choices=("system", "driverpass30", "managed"))
    args = parser.parse_args()
    try:
        if args.variant:
            check_variant(args.apk, args.variant == "driverpass30", args.variant == "managed")
            print("Verified package contents for " + args.variant)
            raise SystemExit(0)
        missing = inspect_apk(args.apk)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    if missing:
        print("Custom driver packaging incomplete. Missing " + ", ".join(missing))
        if args.require_loader:
            raise SystemExit(1)
    else:
        print("Loader files and markers present. Confirm the selected Vulkan device driver at runtime.")
