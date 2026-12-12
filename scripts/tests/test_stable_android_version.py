"""Pure tests for stable APK update version sequencing."""
import unittest

from scripts.stable_android_version import (
    declared_pubspec_code,
    signed_version_code,
)


class StableAndroidVersionTest(unittest.TestCase):
    def test_first_signed_apk_outranks_old_internal_code(self):
        self.assertEqual(signed_version_code("1", "1"), 101001)
        self.assertGreater(signed_version_code("1", "1"), 9)

    def test_new_run_and_rerun_each_advance(self):
        self.assertLess(signed_version_code("7", "1"),
                        signed_version_code("7", "2"))
        self.assertLess(signed_version_code("7", "999"),
                        signed_version_code("8", "1"))

    def test_invalid_run_identifiers_fail_closed(self):
        for run, attempt in (
            (None, "1"), ("", "1"), ("0", "1"),
            ("1", None), ("1", "0"), ("1", ""),
            ("1", "-1"), ("abc", "1"), ("1", "1000"),
            ("2100000", "1"), ("1;echo test", "1"),
        ):
            with self.subTest(run=run, attempt=attempt):
                with self.assertRaises(ValueError):
                    signed_version_code(run, attempt)

    def test_release_pubspec_must_declare_build_number(self):
        self.assertEqual(
            declared_pubspec_code("name: artdrift\nversion: 0.3.6+9\n"),
            9,
        )
        with self.assertRaises(ValueError):
            declared_pubspec_code("name: artdrift\nversion: 0.3.6\n")


if __name__ == "__main__":
    unittest.main()
