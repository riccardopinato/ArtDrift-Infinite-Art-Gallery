"""Synthetic package tests using the real pinned NGA image evidence."""
import tempfile
import unittest
import shutil
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
import artdrift_nga_package_audit as audit


class NgaPackageGate(unittest.TestCase):
    def test_release_apk_checksums_and_fails_if_hold_is_packaged(self):
        root = Path(__file__).resolve().parents[1]
        files, _, _ = audit.source_manifest(root)
        self.assertEqual(len(files), 143)
        with tempfile.TemporaryDirectory() as d:
            apk = Path(d) / "fixture.apk"
            prefix = "assets/flutter_assets/"
            with ZipFile(apk, "w", compression=ZIP_STORED) as z:
                for path in files:
                    z.write(root / path, prefix + path)
                z.write(root / audit.CATALOG, prefix + audit.CATALOG)
                z.write(root / audit.EDITORIAL, prefix + audit.EDITORIAL)
            validated = audit.check_apk(root, apk)
            self.assertEqual(validated["held_webps_in_package"], 0)
            self.assertEqual(validated["source_verified_nGA_webps"], 143)
            # Each disputed file is tested independently against a clean APK.
            self.assertEqual(len(audit.HOLD_FILENAMES), 7)
            self.assertIn("ngamodern_18000195681.webp", audit.HOLD_FILENAMES)
            for held in sorted(audit.HOLD_FILENAMES):
                injected = Path(d) / ("held_" + held + ".apk")
                shutil.copyfile(apk, injected)
                with ZipFile(injected, "a") as z:
                    z.writestr(prefix + "assets/museums/thumbs/" +
                               held, b"cannot-ship")
                with self.subTest(held=held):
                    with self.assertRaises(AssertionError):
                        audit.check_apk(root, injected)

    def test_source_packs_are_consistent(self):
        root = Path(__file__).resolve().parents[1]
        expected, catalogue, editorial = audit.source_manifest(root)
        self.assertEqual(len(expected), 143)
        self.assertEqual(len(catalogue), 64)
        self.assertEqual(len(editorial), 64)


if __name__ == "__main__":
    unittest.main()
