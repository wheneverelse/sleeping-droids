"""Regression cases for the integer light buffer in I-008."""
from pathlib import Path
import math
import unittest

PATCHES = Path(__file__).resolve().parents[1] / "02-recomp"


def added(patch):
    return "\n".join(line[1:] for line in (PATCHES / patch).read_text().splitlines()
                     if line.startswith("+") and not line.startswith("+++"))


class Lighting(unittest.TestCase):
    def test_texture_exponent_is_not_lod(self):
        shader = added("texture-exponent.patch")
        self.assertIn("fetch_constant_word_0_index + 3", shader)
        self.assertIn("type_int_, result_word_signed", shader)
        self.assertNotIn("type_int_, fetch_constant_word_4_signed", shader)

    def test_integer_conversion_guards(self):
        patch = added("integer-lighting.patch")
        for guard in ("kUnsignedInteger", "k_2_10_10_10_FLOAT", "copy_src_select < 4",
                      "copy_dest_exp_bias == 11", "fetch.num_format", "fetch.exp_adjust == -11",
                      "FetchConstantType::kTexture"):
            self.assertIn(guard, patch)
        self.assertEqual(patch.count("TextureSign::kUnsigned"), 4)
        self.assertIn("dest.copy_dest_exp_bias -= 16", patch)
        self.assertIn("fetch.exp_adjust += 16", patch)

    def test_light_buffer_round_trip(self):
        # Exhaustive 7e3 RGB components including denormals, before filtering.
        recovered = []
        for packed in range(1024):
            exponent, mantissa = divmod(packed, 128)
            value = (math.ldexp(1 + mantissa / 128, exponent - 3)
                     if exponent else mantissa / 512)
            integer = round(value * 2048)
            stored = round(value * 2 ** (11 - 16) * 65535)
            self.assertLessEqual(abs(stored - integer), 1)
            sample = stored / 65535 * 2 ** (16 - 11)
            self.assertAlmostEqual(sample, value, delta=0.5 / 2048 + 1e-8)
            recovered.append(sample)
        self.assertEqual(len(set(recovered)), 1024)
        self.assertEqual(recovered, sorted(recovered))
