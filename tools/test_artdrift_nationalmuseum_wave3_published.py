"""Published Nationalmuseum wave 3: audited source IDs, actual WebP pixels and SHA256.

This is an offline read-only test. No network, authorizing token, source scraping,
catalog mutation or automatic admission of research-only records is involved.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import unittest

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
MUSEUM = ROOT / "assets/museums"
PACKS = tuple(
    MUSEUM / f"catalog_fasttrack_nationalmuseum_20261130_00{i}.json"
    for i in (1, 2, 3)
)
PROOF = ROOT / "docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE3_SOURCE_IMAGE_RIGHTS_20261130.json"
COUNTS = ROOT / "test/support/fasttrack_counts.dart"
PDM = "https://creativecommons.org/publicdomain/mark/1.0/"


class NationalmuseumWave3PublishedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.second, cls.third = (
            json.loads(f.read_text(encoding="utf-8")) for f in PACKS
        )
        cls.proof = json.loads(PROOF.read_text(encoding="utf-8"))

    def test_wave3_actual_pixels_and_image_sha256(self):
        rows = self.third
        audit = self.proof
        hashes = audit["image_sha256_by_id"]
        self.assertEqual(len(rows), 99)
        self.assertEqual(audit["new_source_artwork_records"], 99)
        self.assertEqual(len(hashes), 99)
        self.assertEqual(audit["source_image_audit"]["verified_webp_paintings"], 99)
        self.assertEqual(audit["source_repo_sha"],
                         audit["source_image_audit"]["source_commit"])
        self.assertIn("per-image PDM", audit["rights"])
        self.assertEqual(
            {str(row["id"]) for row in rows}, set(hashes)
        )
        self.assertEqual(
            {row["source_identity"] for row in rows},
            set(audit["verified_source_keys"])
        )

        for row in rows:
            nid = row["museum_native_id"]
            self.assertTrue(nid.isdecimal())
            self.assertEqual(row["museum_source"], "nationalmuseum")
            self.assertEqual(row["museum_name"], "Nationalmuseum, Stockholm")
            self.assertEqual(row["id"], 10_000_000_000 + int(nid))
            self.assertEqual(row["source_identity"], "nationalmuseum:" + nid)
            self.assertIs(row["is_public_domain"], True)
            self.assertIs(row["pixel_manifest_additive"], True)
            self.assertEqual(row["rights_license"], "Public Domain")
            self.assertEqual(row["image_license_url"], PDM)
            self.assertTrue(
                row["rights_evidence_url"].startswith(
                    "https://commons.wikimedia.org/wiki/File:"
                )
            )
            expected_asset = (
                f"assets/museums/thumbs/nationalmuseum_{row['id']}.webp"
            )
            self.assertEqual(row["bootstrap_asset"], expected_asset)
            path = ROOT / expected_asset
            with self.subTest(id=nid):
                data = path.read_bytes()
                self.assertGreaterEqual(len(data), 250)
                self.assertLessEqual(len(data), 32000)
                self.assertEqual(data[:4], b"RIFF")
                self.assertEqual(data[8:12], b"WEBP")
                self.assertEqual(
                    hashlib.sha256(data).hexdigest(),
                    hashes[str(row["id"])],
                    "Published bitmap bytes do not match independently recorded evidence",
                )
                with Image.open(path) as image:
                    image.load()
                    self.assertEqual(image.format, "WEBP")
                    self.assertEqual(
                        image.size,
                        (row["thumbnail"]["width"], row["thumbnail"]["height"]),
                    )

    def test_unique_across_all_three_waves_and_exact_flutter_counters(self):
        self.assertEqual([len(x) for x in
                          (self.first, self.second, self.third)], [99, 30, 99])
        ids = [row["museum_native_id"] for batch in
               (self.first, self.second, self.third) for row in batch]
        self.assertEqual(len(ids), 228)
        self.assertEqual(len(set(ids)), len(ids))
        counts = COUNTS.read_text(encoding="utf-8")
        for field, expected in (
            ("fastTrackNationalmuseumNetNewCount", 99),
            ("fastTrackNationalmuseumWave2NetNewCount", 30),
            ("fastTrackNationalmuseumWave3NetNewCount", 99),
            ("fastTrackNationalmuseumWave3PinnedCount", 99),
        ):
            self.assertEqual(
                len(re.findall(
                    rf"const int {re.escape(field)} = {expected};", counts
                )), 1
            )


if __name__ == "__main__":
    unittest.main()
