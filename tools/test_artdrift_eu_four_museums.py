"""Four European museum official collections and Commons media fail-closed."""
import unittest
from artdrift_eu_four_museums import OBJECTS,OFFICIAL,convert,render,secure

class EuropeanMuseumSourceTests(unittest.TestCase):
    def test_four_distinct_official_inventories(self):
        self.assertEqual(len(OBJECTS),8)
        self.assertEqual(len({x[0] for x in OBJECTS.values()}),5)
        for key,row in OBJECTS.items():
            host,prefix=OFFICIAL[key]
            self.assertTrue(secure(row[6],{host},prefix))
            self.assertLessEqual(row[5],1955)

    def test_wrong_commons_file_never_passes_even_if_museum_claims(self):
        for key in OBJECTS:
            with self.assertRaises(ValueError):
                convert(key,{"pageid":123,"title":"File:Not-the-work.jpg",
                  "imageinfo":[{"extmetadata":{"LicenseShortName":{"value":"Public domain"}}}]})

    def test_no_noncommercial_image_licenses(self):
        for key,source in OBJECTS.items():
            for kind in ("CC BY-NC 4.0","Copyrighted"):
                with self.assertRaises(ValueError):
                    convert(key,{"pageid":123,"title":source[-1],"imageinfo":[{
                      "extmetadata":{"LicenseShortName":{"value":kind},
                                     "Copyrighted":{"value":"True"}}}]})

    def test_replaying_identical_hold_evidence_does_not_change_timestamp_or_bytes(self):
        # Real source retrieval is mocked: 8 configured objects all stay HOLD.
        # This used to rewrite the report and generate endless bot commits.
        import json
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        from artdrift_eu_four_museums import build, AUDIT

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("artdrift_eu_four_museums.source_pages", return_value={}):
                build(root)
                path = root / AUDIT
                first = path.read_bytes()
                report = json.loads(first)
                self.assertEqual(report["verified_paintings"], 0)
                self.assertEqual(len(report["held"]), len(OBJECTS))
                build(root)
                self.assertEqual(path.read_bytes(), first)

    def test_no_bad_hosts_or_unreadable_bitmaps(self):
        self.assertFalse(secure("https://commons.wikimedia.org.attacker.test/wiki/File:fake",
                                {"commons.wikimedia.org"},"/wiki/File:"))
        with self.assertRaises(Exception):
            render(b"unreadable image")

if __name__=="__main__":
    unittest.main()
