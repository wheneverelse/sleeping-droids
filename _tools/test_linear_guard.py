"""Exercise the actual I-025 draw guard without a retail executable or GPU."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

PATCH = Path(__file__).resolve().parents[1]/"05-investigations/I-025-linear.patch"


@unittest.skipUnless(shutil.which("clang++"), "needs clang++")
class LinearGuardTest(unittest.TestCase):
    def test_exact_dispatch_and_fallback(self):
        diff = PATCH.read_text().split("--- a/src/graphics/pipeline/", 1)[0]
        body = "\n".join(line[1:] for line in diff.splitlines()
                         if line.startswith("+") and not line.startswith(("+++", "+#")))
        self.assertIn("GetActiveTextureSwizzledSigns", body)
        program = r"""
#include <cassert>
#include <cstdint>
#define PROP_VALUE_MAX 92
#define ANDROID_LOG_ERROR 6
void __android_log_print(int, const char*, const char*, ...) {}
bool enabled = true;
int __system_property_get(const char*, char* out) {
    out[0] = enabled ? '1' : '0';
    return 1;
}
struct VulkanShader {
    struct VulkanTranslation {
        uint64_t value;
        uint64_t modification() const { return value; }
    } variant{};
    uint64_t hash;
    uint32_t mask;
    uint64_t ucode_data_hash() const { return hash; }
    uint32_t GetUsedTextureMaskAfterTranslation() const { return mask; }
    VulkanTranslation* GetOrCreateTranslation(uint64_t value) {
        variant.value = value;
        return &variant;
    }
};
struct Textures {
    unsigned char signs[32]{};
    unsigned char GetActiveTextureSwizzledSigns(unsigned i) { return signs[i]; }
} textures;
struct Pipelines {
    bool valid = true;
    bool EnsureShadersTranslated(void*, VulkanShader::VulkanTranslation*) { return valid; }
} pipelines;

bool selected(VulkanShader* pixel_shader, uint64_t modification) {
    VulkanShader::VulkanTranslation generic{modification};
    auto* pixel_shader_translation = &generic;
    auto pixel_shader_modification = generic;
    auto* texture_cache_ = &textures;
    auto* pipeline_cache_ = &pipelines;
    void* vertex_shader_translation = nullptr;
    GUARD
    if (pixel_shader_translation == &generic) return false;
    assert(pixel_shader_translation->value == (modification | (UINT64_C(1) << 63)));
    return true;
}
int main() {
    assert(!selected(nullptr, 0));
    for (int i=0; i<2; ++i) {
        VulkanShader shader{};
        shader.hash = i ? 0x7efb5ed4feac42b2ULL : 0xe81e6c22e281a024ULL;
        shader.mask = i ? 0x1ff : 3;
        uint64_t mod = i ? 0x40000000001fULL : 0x400000000001ULL;
        assert(selected(&shader, mod));
        for (unsigned slot=0; slot<32; ++slot) {
            for (unsigned value=1; value<=255; ++value) {
                textures.signs[slot] = value;
                assert(selected(&shader, mod) == !(shader.mask & (1u << slot)));
            }
            textures.signs[slot] = 0;
        }
        enabled = false;
        assert(!selected(&shader, mod));
        enabled = true;
        pipelines.valid = false;
        assert(!selected(&shader, mod));
        pipelines.valid = true;
        assert(selected(&shader, mod));
        assert(!selected(&shader, mod ^ 1));
        shader.mask ^= 1;
        assert(!selected(&shader, mod));
        shader.mask ^= 1;
        shader.hash ^= 1;
        assert(!selected(&shader, mod));
    }
}
""".replace("GUARD", body)
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work)/"guard"
            subprocess.run(["clang++", "-std=c++17", "-x", "c++", "-", "-o", exe],
                           input=program, text=True, check=True)
            subprocess.run([exe], check=True)
