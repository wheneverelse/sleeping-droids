import io
import unittest
import zipfile

from public_check import check, GPU, REQUIRED, FORBIDDEN


class PublicCheckTest(unittest.TestCase):
    def apk(self, gpu=REQUIRED, extra=None):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(GPU, b"\0".join(gpu))
            if extra:
                archive.writestr(*extra)
        stream.seek(0)
        return stream

    def test_fixed_renderer(self):
        check(self.apk())

    def test_incomplete_profile(self):
        for marker in REQUIRED:
            with self.subTest(marker=marker), self.assertRaisesRegex(ValueError, "Missing"):
                check(self.apk([item for item in REQUIRED if item != marker]))

    def test_probes_in_runtime(self):
        for marker in FORBIDDEN:
            with self.subTest(marker=marker), self.assertRaisesRegex(ValueError, "Development"):
                check(self.apk(extra=("lib/arm64-v8a/librexruntime.so", marker)))

    def test_private_payload(self):
        for name in ("assets/default.XEX", "game.big", "release.p12"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "payload"):
                check(self.apk(extra=(name, b"test")))
