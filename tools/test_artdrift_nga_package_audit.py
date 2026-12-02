"""Synthetic package tests using the real pinned NGA image evidence."""
import tempfile
import unittest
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
            # Each disputed image independently blocks the packaged APK.
            for held in sorted(audit.HOLD_FILENAMES):
                with ZipFile(apk, "a") as z:
                    z.writestr(prefix + "assets/museums/thumbs/" +
                               held, b"cannot-ship")
                with self.assertRaises(AssertionError):
                    audit.check_apk(root, apk)

    def test_source_packs_are_consistent(self):
        root = Path(__file__).resolve().parents[1]
        expected, catalogue, editorial = audit.source_manifest(root)
        self.assertEqual(len(expected), 143)
        self.assertEqual(len(catalogue), 64)
        self.assertEqual(len(editorial), 64)


if __name__ == "__main__":
    unittest.main()
