"""Offline regression: the modern Commons research lane never approves an image."""
import unittest
from unittest.mock import patch

from artdrift_modern_museum_commons_lanes import (
    acquire_leads, MODERN_NEW_MUSEUM_LANES,
)
from artdrift_multimuseum_commons_discovery import MUSEUM_CATEGORIES

class ModernSourceOnlyTests(unittest.TestCase):
    def test_existing_museum_config_restored_and_zero_publication(self):
        museum = "detroit_art"
        original = MUSEUM_CATEGORIES[museum]
        def fake(url):
            # An empty successful Commons response: no invention of records.
            return {"query": {"pages": {}}}, "a" * 64
        output = acquire_leads(museum, target=10, request=fake)
        self.assertEqual(MUSEUM_CATEGORIES[museum], original)
        self.assertEqual(output["candidate_count"], 0)
        self.assertEqual(output["image_assets_integrated"], 0)
        self.assertEqual(output["app_visible_artworks_added"], 0)
        self.assertEqual(output["modern_period_verified_artwork_count"], 0)

    def test_discovered_file_stays_held_even_if_commons_cc0(self):
        museum = "auckland_gallery"
        fake_file = {
            "pageid": 12345,
            "title": "File:Example painting - museum 1990.1.jpg",
            "imageinfo": [{
                "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/example.jpg",
                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Example_painting.jpg",
                "extmetadata": {
                    "LicenseShortName": {"value": "CC0"},
                    "Copyrighted": {"value": "False"},
                    "Artist": {"value": "Example artist"},
                },
            }],
        }
        def fake(url):
            return {"query": {"pages": {"12345": fake_file}}}, "b" * 64
        output = acquire_leads(museum, target=10, request=fake)
        self.assertEqual(len(output["candidates"]), 1)
        item = output["candidates"][0]
        self.assertFalse(item["creation_year_verified"])
        self.assertFalse(item["current_museum_collection_verified"])
        self.assertFalse(item["underlying_artwork_rights_verified"])
        self.assertFalse(item["commercial_release_approved"])
        self.assertTrue(item["status"].startswith("HOLD_"))

    def test_unapproved_or_unbounded_lane_rejected(self):
        with self.assertRaises(ValueError):
            acquire_leads("cleveland", target=1)
        with self.assertRaises(ValueError):
            acquire_leads(next(iter(MODERN_NEW_MUSEUM_LANES)), target=1000)

if __name__ == "__main__":
    unittest.main()
