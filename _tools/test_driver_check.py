import io
import unittest
import zipfile

from driver_check import BASE, HOOKS, inspect_apk


class DriverCheck(unittest.TestCase):
    def package(self, enabled, omit=None):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr(BASE + "librexruntime.so", b"REX_VULKAN_HANDLE")
            archive.writestr(BASE + "libmain.so",
                             b"adrenotools_open_libvulkan REX_VULKAN_HANDLE" if enabled else b"system")
            for lib in (*HOOKS, "libadrenotools.so"):
                if lib != omit:
                    archive.writestr(BASE + lib, b"fixture")
        return data

    def test_incomplete(self):
        self.assertIn("loader entry in libmain", inspect_apk(self.package(False)))
        self.assertEqual(inspect_apk(self.package(True, HOOKS[0])), [HOOKS[0]])

    def test_complete_markers(self):
        self.assertFalse(inspect_apk(self.package(True)))

    def test_release_excludes_driver(self):
        from driver_check import check_variant
        with self.assertRaises(ValueError):
            check_variant(self.package(True), False)
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr(BASE + "libmain.so", b"system")
        check_variant(data, False)

    def test_missing_and_changed_payload(self):
        from driver_check import check_variant, PAYLOAD
        data = self.package(True)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            check_variant(data, True)
        with zipfile.ZipFile(data, "a") as archive:
            archive.writestr(BASE + PAYLOAD, b"wrong version")
        with self.assertRaisesRegex(ValueError, "differs"):
            check_variant(data, True)

    def test_managed_loader_without_bundled_payload(self):
        from driver_check import check_variant, PAYLOAD
        apk = self.package(True)
        check_variant(apk, False, managed=True)
        with zipfile.ZipFile(apk, "a") as archive:
            archive.writestr(BASE + PAYLOAD, b"unexpected")
        with self.assertRaises(ValueError):
            check_variant(apk, False, managed=True)
