"""MoMA image-candidate rights contract. Purely offline; no image imports.

Run: python3 -m unittest tools/test_moma_wave1_rights.py -v
"""
import json
import unittest
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "data/moma/rights_wave1_20261129.json"


class MoMAWave1RightsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads(FILE.read_text(encoding="utf-8"))

    def test_collection_identity_and_snapshot_accounting(self):
        ledger = self.ledger
        self.assertEqual(ledger["schema_version"], 1)
        self.assertEqual(ledger["publication_default"], "HOLD")
        self.assertEqual(ledger["status_summary"]["moma_metadata_staged_existing"], 253)
        self.assertEqual(ledger["status_summary"]["new_images_published"], 0)
        self.assertEqual(ledger["status_summary"]["under_review"],
                         len(ledger["candidates"]))
        keys = [row["source_key"] for row in ledger["candidates"]]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertGreaterEqual(len(keys), 4)

    def test_every_artwork_source_is_explicit_and_never_automatically_published(self):
        for row in self.ledger["candidates"]:
            with self.subTest(source=row["source_key"]):
                native = row["moma_work_id"]
                self.assertGreater(native, 0)
                self.assertEqual(row["source_key"], f"moma:{native}")
                self.assertEqual(
                    row["moma_page"],
                    f"https://www.moma.org/collection/works/{native}",
                )
                self.assertEqual(row["artwork_type"], "Painting")
                self.assertEqual(row["publication_status"], "HOLD")
                self.assertIs(row["image_bytes_published"], False)
                self.assertIs(row["image_license_not_from_moma_cc0"], True)
                self.assertGreaterEqual(len(row["needs_review"]), 2)
                self.assertTrue(row["commons_rights_claim"])
                self.assertTrue(row["title"].strip())
                self.assertTrue(row["artist"].strip())
                self.assertGreater(row["artist_death_year"], 0)
                self.assertTrue(row["museum_accession"])

    def test_no_moma_website_image_rehosting_or_unapproved_image_urls(self):
        for row in self.ledger["candidates"]:
            with self.subTest(source=row["source_key"]):
                url = urlparse(row["candidate_image_source"])
                self.assertEqual(url.scheme, "https")
                self.assertEqual(url.netloc, "commons.wikimedia.org")
                self.assertTrue(url.path.startswith("/wiki/File:"))
                self.assertFalse(any(key in row for key in (
                    "remote_preview_url", "remote_full_url", "bootstrap_asset",
                    "commercially_approved", "source_provenance_verified",
                    "worldwide_distribution_reviewed",
                )))
                width, height = row["source_pixel_dimensions"]
                self.assertGreater(width, 0)
                self.assertGreater(height, 0)
                self.assertLessEqual(max(width, height), 32768)

    def test_us_public_domain_uncertainty_remains_hold(self):
        uncertain = next(
            row for row in self.ledger["candidates"]
            if row["source_key"] == "moma:35648"
        )
        self.assertIn("US public-domain",
                      " ".join(uncertain["needs_review"]))
        self.assertEqual(uncertain["publication_status"], "HOLD")


if __name__ == "__main__":
    unittest.main()
