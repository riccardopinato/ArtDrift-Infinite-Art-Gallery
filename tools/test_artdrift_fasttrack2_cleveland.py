"""Offline Fast Track 2.0 tests: identity, CC0 rights, image quality, duplicates."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artdrift_fasttrack2_cleveland as batch


def sample(native=612345, license="CC0", art_type="Painting", artist="Painter"):
    return {
        "id": native,
        "accession_number": "2019.42",
        "share_license_status": license,
        "record_type": "object",
        "type": art_type,
        "title": "Golden Landscape",
        "creators": [{"description": artist}],
        "creation_date": "c. 1892",
        "is_highlight": True,
        "technique": "oil on canvas",
        "creditline": "Bequest",
        "url": "https://clevelandart.org/art/2019.42",
        "images": {
            "web": {
                "url": "https://openaccess-cdn.clevelandart.org/2019.42/2019.42_web.jpg",
                "width": "800", "height": "650"},
            "print": {
                "url": "https://openaccess-cdn.clevelandart.org/2019.42/2019.42_print.jpg",
                "width": "3200", "height": "2600"},
        },
    }


class FastTrackRights(unittest.TestCase):
    def test_allowed_one_record(self):
        record, reason = batch.normalize(sample())
        self.assertIsNone(reason)
        self.assertEqual(record["id"], 20612345)
        self.assertEqual(record["museum_native_id"], "612345")
        self.assertEqual(record["museum_source"], "cleveland")
        self.assertEqual(record["artwork_type_title"], "Painting")
        self.assertEqual(record["rights_license"], "CC0")
        self.assertEqual(record["rights_evidence_url"],
                         "https://openaccess-api.clevelandart.org/api/artworks/612345")
        self.assertEqual(record["remote_full_url"],
                         "https://openaccess-cdn.clevelandart.org/2019.42/2019.42_print.jpg")
        self.assertNotIn("bootstrap_asset", record)

    def test_reject_licensed_or_copyrighted(self):
        for status in ("Copyrighted", "Other", "CC BY 4.0", None):
            with self.subTest(status=status):
                record, reason = batch.normalize(sample(license=status))
                self.assertIsNone(record)
                self.assertEqual(reason, "rights")

    def test_reject_nonpaintings_and_parts(self):
        self.assertEqual(batch.normalize(sample(art_type="Print"))[1], "type")
        entry = sample()
        entry["record_type"] = "part"
        self.assertEqual(batch.normalize(entry)[1], "subcomponent")

    def test_reject_untrusted_hosts_and_low_resolution(self):
        raw = sample()
        raw["images"]["web"]["url"] = "https://evil.example/painting.jpg"
        self.assertEqual(batch.normalize(raw)[1], "image_host")
        raw = sample()
        raw["images"]["print"]["width"] = 720
        raw["images"]["print"]["height"] = 680
        self.assertEqual(batch.normalize(raw)[1], "quality")

    def test_reject_unidentified_and_missing_source(self):
        self.assertEqual(batch.normalize(sample(artist=""))[1], "metadata")
        raw = sample()
        raw["url"] = "http://clevelandart.org/art/2019.42"
        self.assertEqual(batch.normalize(raw)[1], "source_url")

    def test_round_robin_prevents_source_identity_collision(self):
        lanes = [
            ("landscape", [sample(500100), sample(500200)], "url1"),
            ("color", [sample(500100), sample(500300)], "url2"),
        ]
        selected, stats = batch.select(lanes, set(), target=3)
        flat = [a["id"] for wave in selected for a in wave]
        self.assertEqual(len(flat), 3)
        self.assertEqual(len(set(flat)), 3)
        self.assertEqual(stats["rejected"]["cross_lane_duplicate"], 1)
        self.assertEqual(stats["wave_counts"], [3, 0, 0])

    def test_existing_catalog_is_not_imported_again(self):
        lanes = [("one", [sample(500100), sample(500200)], "url")]
        selected, stats = batch.select(
            lanes, {("cleveland", 20500100)}, target=1)
        self.assertEqual(selected[0][0]["id"], 20500200)
        self.assertEqual(stats["rejected"]["already_in_catalog"], 1)

    def test_strict_safe_url_rules(self):
        for raw in (
            "https://evil.example/test.jpg",
            "http://openaccess-cdn.clevelandart.org/test.jpg",
            "https://user@openaccess-cdn.clevelandart.org/test.jpg",
            "https://openaccess-cdn.clevelandart.org:444/test.jpg",
            "https://openaccess-cdn.clevelandart.org/file.tif",
        ):
            self.assertFalse(batch.valid_https(
                raw, {"openaccess-cdn.clevelandart.org"}, ".jpg"))


if __name__ == "__main__":
    unittest.main()
