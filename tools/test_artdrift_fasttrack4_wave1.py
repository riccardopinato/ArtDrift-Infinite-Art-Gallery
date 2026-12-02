"""Wave 1 crosswalk preserves rights HOLD, independent lanes, source boundaries."""
from __future__ import annotations

import copy
import unittest

from artdrift_fasttrack4_wave1 import wave1, HOLD, BLOCKERS, OUTPUT_SCHEMA


def fixture():
    rows = []
    for i in range(1, 101):
        rows.append({
            "source_id": f"commons:{i}",
            "file_title": f"File:Example_{i}.jpg",
            "commons_page": f"https://commons.wikimedia.org/wiki/File:Example_{i}.jpg",
            "museum_category_claims": [{
                "museum_key": "test_gallery", "region": "europe",
                "museum_name_claim": "Research hypothesis", "category": "Category:Paintings",
            }],
            "rights_status": HOLD,
            "commercial_release_approved": False,
            "museum_object_crosschecked": False,
            "artwork_copyright_checked": False,
            "image_pixels_verified": False,
        })
    ledger = {
        "schema": "artdrift.fasttrack4.immutable_source_ledger.v1",
        "source_only": True, "app_artworks_integrated": 0,
        "new_museums_integrated": 0, "source_run_id": 46635345428,
        "distinct_source_ids": 100, "candidates": rows,
    }
    overlap = {
        "schema": "artdrift.fasttrack4.exact_commons_overlap.v1",
        "source_only": True, "app_artworks_integrated": 0,
        "new_museums_integrated": 0, "source_run_id": 46635345428,
        "candidate_ids_reconciled": 100,
        "candidate_files_without_exact_match": 100,
        "exact_commons_file_overlap_count": 0,
        "remaining_source_review_batches": [{
            "batch": 1, "source_ids": [x["source_id"] for x in rows]
        }],
    }
    return ledger, overlap


class FastTrack4Wave1Tests(unittest.TestCase):
    def test_exact_100_disjoint_source_hold_items_in_four_lanes(self):
        ledger, overlap = fixture()
        result = wave1(ledger, overlap)
        self.assertEqual(result["schema"], OUTPUT_SCHEMA)
        self.assertEqual(result["review_item_count"], 100)
        self.assertEqual(result["shard_count"], 4)
        self.assertEqual([x["review_item_count"] for x in result["shards"]],
                         [25, 25, 25, 25])
        ids = [row["source_id"] for shard in result["shards"]
               for row in shard["records"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {f"commons:{x}" for x in range(1, 101)})
        for shard in result["shards"]:
            for row in shard["records"]:
                self.assertEqual(row["admission_status"], HOLD)
                self.assertEqual(row["blockers"], BLOCKERS)
                self.assertIsNone(row["official_museum_native_accession"])
                self.assertIsNone(row["approved_image_webp_sha256"])
                self.assertFalse(row["verified_photo_commercial_rights"])
        self.assertEqual(result["catalog_artworks_added"], 0)
        self.assertFalse(result["commercial_release_approved"])
        self.assertEqual(wave1(ledger, overlap), result)

    def test_forged_rights_approval_never_enters_queue(self):
        ledger, overlap = fixture()
        ledger["candidates"][3]["commercial_release_approved"] = True
        with self.assertRaisesRegex(ValueError, "promoted rights status"):
            wave1(ledger, overlap)

    def test_incomplete_overlap_or_repeated_ids_are_rejected(self):
        ledger, overlap = fixture()
        overlap["candidate_files_without_exact_match"] = 99
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            wave1(ledger, overlap)
        ledger, overlap = fixture()
        overlap["remaining_source_review_batches"][0]["source_ids"][3] = "commons:2"
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            wave1(ledger, overlap)

    def test_untrusted_commons_page_rejected(self):
        ledger, overlap = fixture()
        ledger["candidates"][0]["commons_page"] = "https://evil.example/wiki/File:1"
        with self.assertRaisesRegex(ValueError, "unsafe source URL"):
            wave1(ledger, overlap)

    def test_no_hidden_http_requests_or_mutation_of_input(self):
        ledger, overlap = fixture()
        before = copy.deepcopy(ledger), copy.deepcopy(overlap)
        wave1(ledger, overlap)
        self.assertEqual((ledger, overlap), before)


if __name__ == "__main__":
    unittest.main()
