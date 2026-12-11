"""Offline independent host, ID and PDM-data probe tests."""
import unittest
from unittest.mock import patch
import artdrift_mia_source_probe as mia

class MiaProbeTests(unittest.TestCase):
    def test_artwork_id_to_official_source_path(self):
        self.assertEqual(mia.official_row_url(1218),
                         "https://raw.githubusercontent.com/artsmia/collection/main/objects/1/1218.json")
        self.assertEqual(mia.official_row_url(500),
                         "https://raw.githubusercontent.com/artsmia/collection/main/objects/0/500.json")
        for value in (0,-1,10000000,"1218"):
            with self.assertRaises(ValueError):
                mia.official_row_url(value)
    def test_nonofficial_and_nonhttps_sources_rejected_before_fetch(self):
        for url in ("http://api.artsmia.org/images/1218/medium.jpg",
                    "https://api.artsmia.org.evil.example/images/1218/medium.jpg",
                    "https://user:pass@api.artsmia.org/images/1218/medium.jpg"):
            with self.assertRaises(ValueError):
                mia.fetch(url)
    def test_schema_source_only(self):
        with patch.object(mia,"fetch",side_effect=OSError("upstream unavailable")):
            report=mia.probe()
        self.assertEqual(report["actual_app_artworks_added"],0)
        self.assertEqual(len(report["results"]),8)
        self.assertTrue(all(x["error_type"]=="OSError" for x in report["results"]))

if __name__=="__main__":
    unittest.main()
