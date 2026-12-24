"""Exercise the actual public Vulkan predicate and reset all modes on a mismatch."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class PublicProfileTest(unittest.TestCase):
    def test_driver_selection(self):
        root = Path(__file__).resolve().parents[1]
        patch = (root / '02-recomp/public-play.patch').read_text()
        block = patch[patch.index('+    const bool fast ='):patch.index('+    if (frame_current_')]
        code = '\n'.join(line[1:] for line in block.splitlines() if line.startswith('+'))
        source = """
#include <cassert>
#include <cstring>
constexpr unsigned VK_DRIVER_ID_MESA_TURNIP = 18;
struct Device { unsigned driverID, driverVersion; const char* deviceName; };
struct Profile {
    unsigned fused_mode, direct_mode, range_mode, rgba_mode, zplan, zon;
    unsigned depth8_plan, depth8_on, vector_mode;
};
void select_profile(Device props, bool expected) {
    Profile profile;
    std::memset(&profile, 0xff, sizeof(profile));
""" + code + """
    const unsigned plan = expected ? 3 : 0;
    assert(profile.fused_mode == expected && profile.range_mode == expected);
    assert(profile.direct_mode == plan && profile.rgba_mode == expected);
    assert(profile.zplan == plan && profile.zon == expected);
    assert(profile.depth8_plan == plan && profile.depth8_on == expected);
    assert(profile.vector_mode == plan);
}
int main() {
    select_profile({18, 0x6863063, "Turnip Adreno 830"}, true);
    select_profile({8, 0x80320048, "Adreno (TM) 830"}, false);
    select_profile({8, 0x6863063, "Adreno 830"}, false);
    select_profile({18, 0x6863064, "Turnip Adreno 830"}, false);
    select_profile({18, 0x6863063, "Turnip Adreno 740"}, false);
    select_profile({18, 0x6863063, ""}, false);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'profile'
            subprocess.run(['c++', '-std=c++17', '-x', 'c++', '-', '-o', str(exe)],
                           input=source, text=True, check=True)
            subprocess.run([str(exe)], cwd=tmp, check=True)
