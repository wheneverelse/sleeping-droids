"""Check the staged I-005 diff against the local SDK without editing it or building an APK."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / ".local/runtime"
SOURCE = SDK / "src/graphics/vulkan/command_processor.cpp"
PATCH = ROOT / "05-investigations/I-005-readback.patch"
QUERY = ROOT / "05-investigations/I-005-query.patch"


def patched_source(patch):
    source = SOURCE.read_text()
    for hunk in re.split(r"^@@ .*?@@.*?\n", patch.read_text(), flags=re.M)[1:]:
        lines = hunk.splitlines(keepends=True)
        before = "".join(s[1:] for s in lines if s.startswith((" ", "-")))
        after = "".join(s[1:] for s in lines if s.startswith((" ", "+")))
        if source.count(after) == 1 and before not in source:
            continue  # This candidate may already be selected by build.sh.
        if source.count(before) != 1:
            raise ValueError("SDK drift, review I-005")
        source = source.replace(before, after)
    return source


def candidate():
    source = patched_source(PATCH)
    start = source.index("bool VulkanCommandProcessor::IssueDraw_MemexportReadbackFastPath(")
    start = source.index("  const uint32_t write_index", start)
    end = source.index("\n}", start)
    return source[start:end]


# Evaluate the actual changed loop and source selection at compile time.
# Typed byte arrays replace raw Vulkan mappings. C++20 constant expressions
# can't reinterpret a void pointer or invoke the native memcpy.
HARNESS = r"""
using uint8_t = unsigned char;
using uint32_t = unsigned;
using VkDeviceSize = unsigned long long;
constexpr int VK_NULL_HANDLE = 0, VK_SUCCESS = 0, VK_WHOLE_SIZE = -1;
constexpr int VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE = 1;
constexpr int VK_PIPELINE_STAGE_TRANSFER_BIT = 1, VK_PIPELINE_STAGE_HOST_BIT = 2;
constexpr int VK_ACCESS_TRANSFER_WRITE_BIT = 4, VK_ACCESS_HOST_READ_BIT = 8;
#define REXGPU_ERROR(...) ((void)0)
namespace harbour { constexpr bool enabled = false; struct { unsigned misses; } frame; }
struct VkBufferCopy { VkDeviceSize srcOffset, dstOffset, size; };
struct VkMappedMemoryRange { int sType, memory, offset, size; };
namespace draw_util { struct MemExportRange { uint32_t base_address_dwords, size_bytes; }; }
struct Ranges {
    draw_util::MemExportRange r[2] = {{5,4},{1,8}};
    constexpr uint32_t size() const { return 2; }
    constexpr auto begin() const { return r; }
    constexpr auto end() const { return r + 2; }
};
struct Stub {
    enum class Usage { kRead };
    constexpr void Use(Usage) {}
    constexpr int buffer() { return 7; }
    uint8_t bytes[24]{};
    constexpr uint8_t* TranslatePhysical(unsigned offset) { return bytes + offset; }
};
enum Case { Cold, Ready, Late, Short, FailedWait, NotRetired, Lost, Invalid, NoSlot };
struct Run {
    Case mode;
    uint32_t start;
    uint32_t submission_completed_ = 3;
    bool device_lost_ = false;
    int waits = 0, copies = 0, barriers = 0, fallback = 0, invalidated = 0;
    uint32_t requested = 0;
    Stub shared{}, guest{};
    Stub *shared_memory_ = &shared, *memory_ = &guest;
    Ranges memexport_ranges_{};
    VkBufferCopy regions[2]{};
    uint8_t old_bytes[12] = {1,2,3,4,5,6,7,8,9,10,11,12};
    uint8_t new_bytes[12] = {21,22,23,24,25,26,27,28,29,30,31,32};
    struct Slots {
        uint32_t current_index;
        int buffers[2] = {101,102}, memories[2] = {201,202};
        uint8_t* mapped_data[2]{};
        uint32_t sizes[2] = {12,12}, written_size[2] = {12,12}, submission_written[2] = {3,3};
    } readback{start};
    constexpr bool ensure_readback_slot(unsigned i, unsigned n) {
        requested = n;
        return i == start && mode != NoSlot;
    }
    constexpr bool IssueDraw_MemexportReadbackFullPath(unsigned) { ++fallback; return true; }
    constexpr void SubmitBarriers(bool) {}
    constexpr VkBufferCopy* CmdCopyBufferEmplace(int src, int dst, unsigned n) {
        if (src != 7 || dst != readback.buffers[start] || n != 2) throw 1;
        ++copies;
        return regions;
    }
    constexpr void PushBufferMemoryBarrier(int dst,int offset,unsigned size,int a,int b,int c,int d) {
        if (dst != readback.buffers[start] || offset || size != 12 || a!=1 || b!=2 || c!=4 || d!=8)
            throw 2;
        ++barriers;
    }
    constexpr unsigned GetCurrentSubmission() { return 5; }
    constexpr void CheckSubmissionFenceAndDeviceLoss(int) { device_lost_ = mode == Lost; }
    constexpr bool AwaitAllQueueOperationsCompletion() {
        ++waits;
        if (mode == FailedWait) return false;
        if (mode != NotRetired) submission_completed_ = 5;
        return true;
    }
    constexpr int vkInvalidateMappedMemoryRanges(int, int, VkMappedMemoryRange* range) {
        invalidated = range->memory;
        return mode == Invalid ? -1 : VK_SUCCESS;
    }
    constexpr void copy_bytes(uint8_t* dst,const uint8_t* src,unsigned size) {
        for (unsigned i=0; i<size; ++i) dst[i]=src[i];
    }
    constexpr bool run() {
        auto& dfn = *this;
        auto& deferred_command_buffer_ = *this;
        constexpr int device = 1;
        constexpr unsigned total_size = 12;
        readback.mapped_data[start] = new_bytes;
        readback.mapped_data[1-start] = old_bytes;
        if (mode == Cold) readback.mapped_data[1-start] = nullptr;
        if (mode == Short) readback.written_size[1-start] = 4;
        if (mode != Ready && mode != Lost && mode != Short && mode != Cold)
            readback.submission_written[1-start] = 4;
        // BODY
    }
    constexpr bool check() {
        bool ok = run();
        if (mode == NoSlot) return ok && fallback == 1 && !copies && !waits;
        if (requested != 12 || copies != 1 || barriers != 1 || fallback ||
            regions[0].srcOffset != 20 || regions[0].dstOffset || regions[0].size != 4 ||
            regions[1].srcOffset != 4 || regions[1].dstOffset != 4 || regions[1].size != 8)
            return false;
        if (waits != (mode == Ready || mode == Lost ? 0 : 1)) return false;
        if (mode == FailedWait || mode == NotRetired || mode == Lost || mode == Invalid) {
            for (auto b : guest.bytes) if (b != 0) return false;
            return !ok && readback.current_index == start && (mode == Invalid || !invalidated);
        }
        if (!ok || readback.current_index != 1-start ||
            invalidated != readback.memories[mode == Ready ? 1-start : start]) return false;
        auto* expected = mode == Ready ? old_bytes : new_bytes;
        for (unsigned i=0; i<12; ++i)
            if (guest.bytes[i<4 ? 20+i : i] != expected[i]) return false;
        return true;
    }
};
"""


@unittest.skipUnless(SOURCE.exists(), "requires local ReXGlue source")
class OdinReadback(unittest.TestCase):
    def test_patch_matches_sdk(self):
        names = ["src/graphics/command_processor.cpp", "src/graphics/vulkan/command_processor.cpp",
                 "src/graphics/shared_memory.cpp", "src/graphics/vulkan/shared_memory.cpp",
                 "src/graphics/vulkan/deferred_command_buffer.cpp",
                 "src/ui/vulkan/vulkan_presenter.cpp",
                 "include/rex/graphics/vulkan/command_processor.h",
                 "src/graphics/vulkan/render_target_cache.cpp",
                 "src/graphics/pipeline/shader/spirv_translator_fetch.cpp",
                 "src/ui/presenter.cpp", "include/rex/graphics/vulkan/deferred_command_buffer.h",
                 "src/graphics/vulkan/texture_cache.cpp",
                 "include/rex/graphics/vulkan/render_target_cache.h", "src/graphics/vulkan/shader.cpp"]
        perf = ROOT / ".local/host/android/patches/rexglue-sdk-v0.10.0-android-perf.patch"
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as scratch:
            # Keep git apply --include paths relative to this synthetic SDK.
            isolated = dict(os.environ, GIT_CEILING_DIRECTORIES=str(Path(scratch).parent))
            def apply(*args):
                subprocess.run(["git", "apply", "--no-index", *args], cwd=scratch, check=True, env=isolated)

            for name in names:
                path = Path(scratch) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(subprocess.check_output(
                    ["git", "show", "v0.10.0:" + name], cwd=SDK))
            apply(*["--include=" + name for name in names], str(perf))
            apply("--include=src/ui/vulkan/vulkan_presenter.cpp", str(ROOT / "02-recomp/pacing.patch"))
            apply(str(ROOT / "02-recomp/present-default.patch"))
            apply(str(ROOT / "02-recomp/texture-exponent.patch"))
            apply(str(ROOT / "02-recomp/integer-lighting.patch"))
            apply(str(ROOT / "02-recomp/frame-cost.patch"))
            counter = str(ROOT / "02-recomp/present-counter.patch")
            def check_handoff():
                patch = str(ROOT / "02-recomp/handoff.patch")
                apply(patch)
                apply("--reverse", patch)
            apply(counter)
            check_handoff()
            paint = str(ROOT / "05-investigations/I-013-paint.patch")
            apply(paint)
            check_handoff()
            paint_matches = SOURCE.read_bytes() == (Path(scratch) / names[1]).read_bytes()
            apply("--reverse", paint)
            two = str(ROOT / "05-investigations/I-013-two.patch")
            apply(two)
            paint_matches |= SOURCE.read_bytes() == (Path(scratch) / names[1]).read_bytes()
            apply("--reverse", two)
            apply("--reverse", counter)
            vulkan = Path(scratch) / names[1]
            baseline = vulkan.read_text()
            matches = paint_matches or SOURCE.read_text() == baseline
            for patch in (QUERY, PATCH, ROOT / "05-investigations/I-011-gpu.patch", ROOT / "05-investigations/I-009-phases.patch"):
                apply(str(patch))
                matches |= SOURCE.read_text() == vulkan.read_text()
                if patch.name == "I-011-gpu.patch":
                    apply(counter)
                    check_handoff()
                    apply(two)
                    slices = str(ROOT / "05-investigations/I-016-slices.patch")
                    apply(slices)
                    dispatch = str(ROOT / "05-investigations/I-017-dispatch.patch")
                    apply(dispatch)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    passmap = str(ROOT / "05-investigations/I-020-pass.patch")
                    apply(passmap)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    shader = str(ROOT / "05-investigations/I-023-shader.patch")
                    apply(shader)
                    apply("--reverse", shader)
                    area = str(ROOT / "05-investigations/I-021-area.patch")
                    apply(area)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    apply("--reverse", area)
                    apply("--reverse", passmap)
                    group = str(ROOT / "05-investigations/I-019-group.patch")
                    apply(group)
                    apply("--reverse", group)
                    apply("--reverse", dispatch)
                    apply("--reverse", slices)
                    narrow = str(ROOT / "05-investigations/I-014-narrow.patch")
                    apply(narrow)
                    apply("--reverse", narrow)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    apply("--reverse", two)
                    apply("--reverse", counter)
                if patch.name == "I-009-phases.patch":
                    shared = Path(scratch) / names[2]
                    before = shared.read_bytes()
                    width = str(ROOT / "05-investigations/I-009-width.patch")
                    apply(width)
                    apply("--reverse", width)
                    self.assertEqual(shared.read_bytes(), before)
                    def state():
                        return [(Path(scratch)/name).read_bytes() for name in names]

                    phases = state()
                    detail = str(ROOT / "05-investigations/I-010-submit.patch")
                    reset = str(ROOT / "05-investigations/I-010-reset.patch")
                    apply(detail)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    apply(reset)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    apply("--reverse", reset)
                    bind = str(ROOT / "05-investigations/I-010-bind.patch")
                    apply(bind)
                    matches |= SOURCE.read_text() == vulkan.read_text()
                    apply("--reverse", bind)
                    apply("--reverse", detail)
                    self.assertEqual(state(), phases)
                apply("--reverse", str(patch))
                self.assertEqual(vulkan.read_text(), baseline)
            # Exercise descriptor batching without the timing overlay too.
            bind = str(ROOT / "05-investigations/I-010-bind.patch")
            apply(bind)
            matches |= SOURCE.read_text() == vulkan.read_text()
            apply("--reverse", bind)
            self.assertEqual(vulkan.read_text(), baseline)
            self.assertTrue(matches, "local SDK differs from all build variants")
        self.assertIn("source_index", candidate())

    def check_cpp(self, code):
        check = subprocess.run(["clang++", "-std=c++20", "-fsyntax-only", "-x", "c++", "-"],
                               input=code, text=True, capture_output=True)
        self.assertEqual(check.returncode, 0, check.stderr[:1800])

    @unittest.skipUnless(shutil.which("clang++"), "needs Clang for constexpr checks")
    def test_all_query_indices(self):
        source = patched_source(QUERY)
        start = source.index("    const VkDeviceSize atom =", source.index("::EndGuestOcclusionQuery("))
        end = source.index("    if (harbour::enabled) harbour::frame.invalidate_bytes", start)
        math = (SDK / "include/rex/math.h").read_text()
        up = math.index("template <typename T, typename V>\nconstexpr T round_up")
        code = """
using VkDeviceSize = unsigned long long;
using uint64_t = unsigned long long;
struct Device {
    VkDeviceSize nonCoherentAtomSize;
    constexpr Device properties() const { return *this; }
};
namespace std {
constexpr VkDeviceSize min(VkDeviceSize a, VkDeviceSize b) { return a < b ? a : b; }
}
namespace rex {
""" + math[up:math.index("\n}", up)+2] + """
}
constexpr bool validate(VkDeviceSize granularity, VkDeviceSize occlusion_query_readback_memory_size_) {
    Device gpu{granularity};
    const Device* vulkan_device = &gpu;
    for (unsigned host_index = 0; host_index < 8192; ++host_index) {
        struct { VkDeviceSize offset, size; } memory_range{};
""" + source[start:end] + """
        const auto limit = memory_range.offset + memory_range.size;
        if (memory_range.offset % granularity || memory_range.offset > host_index * 8 ||
            limit < (host_index+1)*8 || limit > occlusion_query_readback_memory_size_ ||
            (limit % granularity && limit != occlusion_query_readback_memory_size_) ||
            memory_range.size > (granularity < 8 ? 8 : granularity)) return false;
    }
    return true;
}
"""
        for exponent in range(18):
            code += f"static_assert(validate({1 << exponent},65536));\n"
        code += "static_assert(validate(131072,65539));\n"
        self.check_cpp(code)

    @unittest.skipUnless(shutil.which("clang++"), "needs Clang for constexpr checks")
    def test_slot_selection_and_copy(self):
        body = candidate().replace("VulkanSharedMemory::Usage", "Stub::Usage")
        body = body.replace("reinterpret_cast<const uint8_t*>", "static_cast<const uint8_t*>")
        body = body.replace("std::memcpy", "copy_bytes")
        code = HARNESS.replace("// BODY", body)
        for mode in ("Cold", "Ready", "Late", "Short", "FailedWait", "NotRetired", "Lost",
                     "Invalid", "NoSlot"):
            for start in (0, 1):
                code += f"static_assert(Run{{{mode},{start}}}.check());\n"
        self.check_cpp(code)


if __name__ == "__main__":
    unittest.main()
