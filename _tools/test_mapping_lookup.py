"""Run the actual Android single-VMA lookup against synthetic procfs reads."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "02-recomp/maps-lookup.patch"

HARNESS = r"""
#include <algorithm>
#include <cassert>
#include <charconv>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <unistd.h>
struct LinuxMapEntry { uintptr_t start, end; char perms[5]; };
static std::string input;
static size_t pos, step;
static bool closed, failed_open, failed_read;
int open_fake(const char*, int) { pos = 0; closed = false; return failed_open ? -1 : 3; }
void close_fake(int) { closed = true; }
ssize_t read_fake(int, char* buffer, size_t count) {
  if (failed_read) return -1;
  count = std::min({count, step, input.size() - pos});
  std::memcpy(buffer, input.data()+pos, count);
  pos += count;
  return count;
}
#define open open_fake
#define read read_fake
#define close close_fake
// LOOKUP
int main() {
  LinuxMapEntry e{};
  input = "bad header\n1000-2000 r--p 00:00 0 " + std::string(8107,'a') +
          " 2000-3000 rwxp 00:00 0\n3000-5000 rw-s 00:00 0\n"
          "ffffffffffff0000-fffffffffffffff0 ---p 00:00 0\n" + std::string(9999,'x');
  for (size_t size : {1, 2, 7, 16, 47, 48, 49, 255, 4095, 4096}) {
    step = size;
    assert(FindGuestMapping(0x1000,e) && e.end == 0x2000 && !strcmp(e.perms, "r--p"));
    assert(closed && pos < input.size());
    assert(!FindGuestMapping(0x2000,e) && closed);
    assert(FindGuestMapping(0x4fff,e) && e.start == 0x3000 && !strcmp(e.perms,"rw-s"));
    assert(!FindGuestMapping(0x5000,e));
    assert(FindGuestMapping(0xffffffffffff0000ULL,e) && !strcmp(e.perms,"---p"));
  }
  failed_open = true;
  assert(!FindGuestMapping(0x1000,e) && !closed);
  failed_open = false;
  failed_read = true;
  assert(!FindGuestMapping(0x1000,e) && closed);
  failed_read = false;
  input = "0-2000 rw-";
  assert(!FindGuestMapping(1,e) && closed);
}
"""


class LookupTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "requires clang++")
    def test_fragmented_reads_and_boundaries(self):
        lines = [line[1:] for line in PATCH.read_text().splitlines() if line.startswith("+")]
        start = next(i for i, line in enumerate(lines) if line.startswith("static bool FindGuestMapping"))
        body = "\n".join(lines[start:lines.index("}", start) + 1])
        (ROOT / ".local").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp:
            output = str(Path(tmp) / "lookup")
            subprocess.run(["clang++", "-std=c++20", "-x", "c++", "-", "-o", output],
                           text=True, input=HARNESS.replace("// LOOKUP", body), check=True)
            subprocess.run([output], check=True, timeout=5, cwd=tmp)
