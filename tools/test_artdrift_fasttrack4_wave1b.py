#!/usr/bin/env python3
"""Wave 1-B rights and source-identity regression tests (no external network)."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artdrift_fasttrack4_wave1b as gate

ROOT = Path(__file__).resolve().parents[1]

def original():
    queue = json.loads((ROOT / "docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json").read_text())
    evidence = json.loads((ROOT / "docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1B_OFFICIAL_RESEARCH_20261201.json").read_text())
    return queue, evidence

class Wave1BTests(unittest.TestCase):
    def test_real_priority_source_overlay_is_five_of_fifty_two(self):
        queue, evidence = original()
        result = gate.review(queue, evidence)
        self.assertEqual(result["wave1_candidates"], 52)
        self.assertEqual(result["priority_records_reviewed"], 5)
        self.assertEqual(result["first_party_object_records_confirmed"], 3)
        self.assertEqual(result["research_webps_staged_rights_hold"], 1)
        self.assertEqual(result["individual_photo_rights_confirmed"], 0)
        self.assertEqual(result["unreviewed_candidates"], 47)
        self.assertEqual(result["new_app_artworks"], 0)
        self.assertFalse(result["publication_authorized"])

    def test_does_not_mutate_source_or_review(self):
        queue, evidence = original()
        frozen = copy.deepcopy((queue, evidence))
        gate.review(queue, evidence)
        self.assertEqual((queue, evidence), frozen)

    def test_commons_image_claim_cannot_be_an_individual_permission(self):
        queue, evidence = original()
        row = next(r for r in evidence["records"] if r["wikidata_item"] == "Q77954853")
        self.assertTrue(row["commons_uploader_claim_url"])
        row["individual_photo_license_verified"] = True
        with self.assertRaisesRegex(ValueError, "cannot be forged"):
            gate.review(queue, evidence)

    def test_cannot_invent_missing_genuine_photo_bytes(self):
        queue, evidence = original()
        evidence["records"][0]["decoded_webp_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "cannot be forged"):
            gate.review(queue, evidence)

    def test_yale_object_confirmation_cannot_use_commons_url(self):
        queue, evidence = original()
        row = next(r for r in evidence["records"] if r["wikidata_item"] == "Q49182319")
        row["official_object_record_url"] = "https://commons.wikimedia.org/wiki/File:fake.jpg"
        with self.assertRaisesRegex(ValueError, "Unproven official"):
            gate.review(queue, evidence)

    def test_fake_native_accession_and_duplicate_rejected(self):
        queue, evidence = original()
        evidence["records"][0]["provisional_accession"] = "BAD"
        with self.assertRaisesRegex(ValueError, "exact museum object"):
            gate.review(queue, evidence)
        queue, evidence = original()
        evidence["records"][1]["wikidata_item"] = evidence["records"][0]["wikidata_item"]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            gate.review(queue, evidence)

    def test_source_queue_cannot_be_promoted(self):
        queue, evidence = original()
        queue["review_items"][0]["individual_photo_commercial_rights_verified"] = True
        with self.assertRaisesRegex(ValueError, "immutable HOLD"):
            gate.review(queue, evidence)

if __name__ == "__main__":
    unittest.main()
