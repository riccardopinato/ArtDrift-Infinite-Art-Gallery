"""Fast Track 3.0 MASSIVO: persistent read-only 99-image Nationalmuseum wave-4 QA.

Verify every published source-native ID, real decoded WebP, SHA-256 and exact
LIDO/Commons file-specific Public Domain evidence. No network, images rewritten,
main deploy or copyright certification implied.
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
PREVIOUS = tuple(MUSEUM / f"catalog_fasttrack_nationalmuseum_20261130_00{i}.json"
                 for i in (1, 2, 3))
WAVE4 = MUSEUM / "catalog_fasttrack_nationalmuseum_20261201_004.json"
EVIDENCE = ROOT / "docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE4_SOURCE_IMAGE_RIGHTS_20261201.json"
COUNTERS = ROOT / "test/support/fasttrack_counts.dart"
PDM = "https://creativecommons.org/publicdomain/mark/1.0/"


class NationalmuseumFourthWavePublishedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.older = [json.loads(p.read_text(encoding="utf-8")) for p in PREVIOUS]
        cls.rows = json.loads(WAVE4.read_text(encoding="utf-8"))
        cls.proof = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_exact_source_rights_per_image_and_all_actual_webp_hashes(self):
        rows, proof = self.rows, self.proof
        self.assertEqual(len(rows), 99)
        hashes = proof["image_sha256_by_id"]
        self.assertEqual(proof["schema"], "artdrift.nationalmuseum.integrated_images.v1")
        self.assertEqual(proof["new_source_artwork_records"], 99)
        self.assertEqual(len(hashes), 99)
        self.assertEqual(len(proof["verified_source_keys"]), 99)
        self.assertEqual(proof["source_image_audit"]["verified_webp_paintings"], 99)
        self.assertEqual(proof["source_repo_sha"], proof["source_image_audit"]["source_commit"])
        self.assertEqual(proof["new_museum_count"], 0)

        audit_by_source = {
            r["source_id"]: r for r in proof["source_image_audit"]["records"]
            if r["status"] == "SOURCE_IMAGE_VALIDATED"
        }
        self.assertEqual(len(audit_by_source), 99)
        expected_ids = set()
        expected_sources = set()
        for work in rows:
            native = work["museum_native_id"]
            self.assertRegex(native, r"^[1-9][0-9]+$")
            identity = "nationalmuseum:" + native
            ident = 10_000_000_000 + int(native)
            self.assertEqual(work["id"], ident)
            self.assertEqual(work["source_identity"], identity)
            self.assertEqual(work["museum_source"], "nationalmuseum")
            self.assertEqual(work["museum_name"], "Nationalmuseum, Stockholm")
            self.assertEqual(work["artwork_type_title"], "Painting")
            self.assertTrue(work["is_public_domain"])
            self.assertTrue(work["pixel_manifest_additive"])
            self.assertEqual(work["rights_license"], "Public Domain")
            self.assertEqual(work["image_license_url"], PDM)
            self.assertEqual(work["remote_museum_url"], work["rights_evidence_url"])
            self.assertTrue(work["rights_evidence_url"].startswith(
                "https://commons.wikimedia.org/wiki/File:"
            ))
            original = audit_by_source[identity]
            self.assertLessEqual(original["official_lido_creation_latest_year"], 1900)
            self.assertRegex(original["official_lido_sha256"], r"^[0-9a-f]{64}$")
            self.assertIn(original["image_file_license"].lower(),
                          ("public domain", "cc0", "cc0 1.0"))
            self.assertEqual(original["image_license_evidence"], work["rights_evidence_url"])
            self.assertEqual(original["webp_sha256"], hashes[str(ident)])
            self.assertEqual(original["webp_bytes"] > 0, True)
            expected_asset = f"assets/museums/thumbs/nationalmuseum_{ident}.webp"
            self.assertEqual(work["bootstrap_asset"], expected_asset)
            binary = (ROOT / expected_asset).read_bytes()
            with self.subTest(id=native):
                self.assertGreaterEqual(len(binary), 250)
                self.assertLessEqual(len(binary), 32000)
                self.assertEqual(binary[:4], b"RIFF")
                self.assertEqual(binary[8:12], b"WEBP")
                self.assertEqual(hashlib.sha256(binary).hexdigest(),
                                 hashes[str(ident)])
                with Image.open(ROOT / expected_asset) as img:
                    img.load()
                    self.assertEqual(img.format, "WEBP")
                    self.assertEqual(img.size,
                        (work["thumbnail"]["width"], work["thumbnail"]["height"]))
                    self.assertTrue(90 <= img.width <= 480)
                    self.assertTrue(90 <= img.height <= 480)
            self.assertNotIn(str(ident), expected_ids)
            self.assertNotIn(identity, expected_sources)
            expected_ids.add(str(ident))
            expected_sources.add(identity)
        self.assertEqual(expected_ids, set(hashes))
        self.assertEqual(expected_sources, set(proof["verified_source_keys"]))

    def test_four_waves_disjoint_and_flutter_totals_dynamic(self):
        self.assertEqual([len(x) for x in self.older], [99, 30, 99])
        self.assertEqual(len(self.rows), 99)
        native = [x["museum_native_id"] for group in
                  (*self.older, self.rows) for x in group]
        self.assertEqual(len(native), 327)
        self.assertEqual(len(set(native)), 327)
        text = COUNTERS.read_text(encoding="utf-8")
        for marker, count in (
            ("fastTrackNationalmuseumNetNewCount", 99),
            ("fastTrackNationalmuseumWave2NetNewCount", 30),
            ("fastTrackNationalmuseumWave3NetNewCount", 99),
            ("fastTrackNationalmuseumWave4NetNewCount", 99),
            ("fastTrackNationalmuseumWave4PinnedCount", 99),
        ):
            self.assertEqual(len(re.findall(
                rf"const int {marker} = {count};", text)), 1)


if __name__ == "__main__":
    unittest.main()
