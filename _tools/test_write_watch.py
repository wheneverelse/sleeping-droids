"""Exercise the actual page lookup and recheck in the Harbour patch."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "02-recomp/write-watch.patch"


class WriteWatchTest(unittest.TestCase):
    @unittest.skipUnless((ROOT / ".local/runtime/.git").exists(), "needs prepared SDK")
    def test_clean_replay(self):
        sdk = ROOT / ".local/runtime"
        host = ROOT / ".local/host"
        variants = ROOT / "05-investigations"
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as scratch:
            # Keep git apply --include paths relative to this synthetic SDK.
            isolated = dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(scratch).parent))
            def apply(patch, *options):
                subprocess.run(["git", "apply", "--no-index", *options, str(patch)],
                               cwd=scratch, check=True, env=isolated)

            def extract(repo, version, name):
                path = Path(scratch) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(subprocess.check_output(
                    ["git", "show", version + ":" + name], cwd=repo))
                return path

            names = sorted({line[6:] for line in PATCH.read_text().splitlines()
                            if line.startswith("+++ b/")})
            files = [extract(sdk, "v0.10.0", name) for name in names]
            for suffix in ("", "-android-perf", "-android-quiet"):
                apply(host / f"android/patches/rexglue-sdk-v0.10.0{suffix}.patch",
                      *["--include=" + name for name in names])
            before = [f.read_bytes() for f in files]
            apply(PATCH)
            normal = [f.read_bytes() for f in files]
            pair = variants / "I-007-paired.patch"
            apply(pair)
            apply(pair, "--reverse")
            self.assertEqual(normal, [f.read_bytes() for f in files])
            apply(PATCH, "--reverse")
            self.assertEqual(before, [f.read_bytes() for f in files])

            memory = extract(sdk, "v0.10.0", "src/core/memory_posix.cpp")
            apply(host / "android/patches/rexglue-sdk-v0.10.0-android-perf.patch",
                  "--include=src/core/memory_posix.cpp")
            original = memory.read_bytes()
            maps = variants / "I-009-maps.patch"
            apply(maps)
            apply(maps, "--reverse")
            self.assertEqual(original, memory.read_bytes())

            lookup = ROOT / "02-recomp/maps-lookup.patch"
            switch = variants / "I-009-switch.patch"
            apply(lookup)
            enabled = memory.read_bytes()
            apply(switch)
            apply(switch, "--reverse")
            self.assertEqual(enabled, memory.read_bytes())
            apply(lookup, "--reverse")
            self.assertEqual(original, memory.read_bytes())

            loop = extract(sdk, "v0.10.0", "src/ui/windowed_app_context_sdl.cpp")
            original = loop.read_bytes()
            event_patch = ROOT / "02-recomp/android-event-wait.patch"
            apply(event_patch)
            self.assertIn('SDL_SetHint(SDL_HINT_POLL_SENTINEL, "0")', loop.read_text())
            self.assertIn("SDL_WaitEvent(&event)", loop.read_text())
            apply(event_patch, "--reverse")
            self.assertEqual(original, loop.read_bytes())

            main = extract(host, "dac49b331f2632f0b050f469e35747721300b8b2",
                           "android/app/src/main/cpp/android_main.cpp")
            for name in ("native", "startup-values"):
                apply(ROOT / f"02-recomp/{name}.patch", "--include=" + str(main.relative_to(scratch)))
            original = main.read_bytes()
            for name in ("sample", "cap30"):
                patch = variants / f"I-007-{name}.patch"
                apply(patch)
                if name == "cap30":
                    before_pass = main.read_bytes()
                    alternate = variants / "I-010-pass.patch"
                    apply(alternate)
                    apply(alternate, "--reverse")
                    self.assertEqual(main.read_bytes(), before_pass)
                apply(patch, "--reverse")
                self.assertEqual(original, main.read_bytes())

    @unittest.skipUnless(shutil.which("clang++"), "requires clang++")
    def test_watch_and_recheck(self):
        added = "\n".join(line[1:] for line in PATCH.read_text().splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        lookup = added[added.index("bool IsWriteWatched"):added.index("  mmio_handler_")]
        body = "\n".join(line[1:] for line in PATCH.read_text().splitlines()
                         if line.startswith(("+", " ")))
        guard = body[body.index("bool watched ="):body.index("// The address is not found")]
        source = """
using uint32_t = unsigned;
using uint64_t = unsigned long long;
using size_t = unsigned long;
struct Heap {
  uint32_t heap_base_, heap_size_, system_page_size_, offset, watched;
  constexpr uint32_t host_address_offset() const { return offset; }
  constexpr bool IsHostPageWriteWatched(uint32_t n) const { return n == watched; }
  constexpr """ + lookup + """
};
constexpr Heap alias{0xE0000000, 0x1FD00000, 16384, 4096, 1};
static_assert(!alias.IsWriteWatched(0xDFFFFFFF));
static_assert(!alias.IsWriteWatched(0xE0002FFF));
static_assert(alias.IsWriteWatched(0xE0003000));
static_assert(alias.IsWriteWatched(0xE0006FFF));
static_assert(!alias.IsWriteWatched(0xE0007000));
static_assert(!alias.IsWriteWatched(0xFFD00000));
constexpr Heap plain{0xA0000000, 0x20000000, 4096, 0, 0};
static_assert(plain.IsWriteWatched(0xA0000FFF));
static_assert(!plain.IsWriteWatched(0xA0001000));

namespace memory {
enum class PageAccess { kNoAccess, kReadOnly, kReadWrite };
constexpr size_t page_size() { return 4096; }
constexpr void QueryProtect(PageAccess* p, size_t&, PageAccess& out) { out = *p; }
}
using A = memory::PageAccess;
struct Fault {
  unsigned addr;
  constexpr unsigned fault_address() const { return addr; }
};
constexpr bool check(bool active, unsigned) { return active; }
// true returns immediately to retry the instruction, false runs the callback.
constexpr bool retry(bool is_write, bool active, unsigned addr, A access,
                     bool (*write_watch_check_)(bool, unsigned) = check) {
  Fault fault{addr};
  auto ex = &fault;
  auto fault_host_address = &access;
  auto access_violation_callback_context_ = active;
  unsigned physical_membase_ = 100, fault_guest_virtual_address = addr;
""" + guard + """
  return false;
}
static_assert(!retry(true, true, 99, A::kReadWrite));
static_assert(retry(true, false, 99, A::kReadWrite));
static_assert(retry(true, true, 100, A::kReadWrite));
static_assert(retry(true, true, 99, A::kReadWrite, nullptr));
static_assert(retry(false, true, 99, A::kReadOnly));
static_assert(!retry(false, true, 99, A::kNoAccess));
static_assert(!retry(true, false, 99, A::kReadOnly));
static_assert(!retry(true, true, 99, A::kReadOnly));
"""
        subprocess.run(["clang++", "-std=c++20", "-fsyntax-only", "-x", "c++", "-"],
                       input=source, text=True, check=True)


if __name__ == "__main__":
    unittest.main()
