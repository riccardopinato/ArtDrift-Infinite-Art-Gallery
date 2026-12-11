"""Fast Track 4.0 file-overlap audit never grants museum or image rights."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import artdrift_fasttrack4_overlap as m


class FastTrack4CatalogOverlapTests(unittest.TestCase):
    def ledger(self):
        names = ["One.jpg", "Two.jpg", "Three.jpg"]
        rows = [{
            "source_id": f"commons:{k+1}",
            "commons_page": f"https://commons.wikimedia.org/wiki/File:{name}",
            "commercial_release_approved": False,
        } for k, name in enumerate(names)]
        return {
            "schema": m.LEDGER_SCHEMA,
            "source_only": True, "app_artworks_integrated": 0,
            "new_museums_integrated": 0, "source_run_id": 46635345428,
            "distinct_source_ids": 3, "candidates": rows,
            "review_batches": [{"source_ids": [x["source_id"] for x in rows]}],
        }

    def test_exact_packed_commons_file_is_excluded_but_other_sources_remain_hold(self):
        docs = {
            "assets/museums/catalog_a.json": [{
                "id": 13, "source_identity": "yale:123",
                "rights_evidence_url": "https://commons.wikimedia.org/wiki/File:One.jpg",
            }],
            "assets/museums/catalog_b.json": [{
                "id": 15, "rights_evidence_url":
                "https://www.museum.example/rights", "remote_museum_url": "",
            }],
        }
        result = m.reconcile(self.ledger(), docs)
        self.assertEqual(result["catalog_file_count"], 2)
        self.assertEqual(result["catalog_entries_scanned"], 2)
        self.assertEqual(result["exact_commons_file_overlap_count"], 1)
        self.assertEqual(result["candidate_files_without_exact_match"], 2)
        self.assertEqual(result["remaining_source_review_batches"][0]["source_ids"],
                         ["commons:2", "commons:3"])
        self.assertEqual(result["app_artworks_integrated"], 0)

    def test_canonical_url_match_respects_file_case_and_unicode_decoding(self):
        self.assertEqual(m.commons_identity("https://commons.wikimedia.org/wiki/File:One%20Pic.jpg"),
                         m.commons_identity("https://commons.wikimedia.org/wiki/File:One_Pic.jpg"))
        self.assertNotEqual(m.commons_identity("https://commons.wikimedia.org/wiki/File:a.jpg"),
                            m.commons_identity("https://commons.wikimedia.org/wiki/File:A.jpg"))
        self.assertIsNone(m.commons_identity("https://evil.example/wiki/File:One.jpg"))
        self.assertIsNone(m.commons_identity("http://commons.wikimedia.org/wiki/File:One.jpg"))

    def test_forged_rights_and_missing_batch_are_rejected(self):
        doc = self.ledger()
        doc["candidates"][0]["commercial_release_approved"] = True
        with self.assertRaisesRegex(ValueError, "incorrectly marked licensed"):
            m.reconcile(doc, {})
        doc = self.ledger()
        doc["review_batches"][0]["source_ids"] = ["commons:1"]
        with self.assertRaisesRegex(ValueError, "Missing or repeated"):
            m.reconcile(doc, {})

    def test_unrecognized_catalog_container_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"catalog.json"
            p.write_text(json.dumps({"unsupported": [1]}))
            with self.assertRaisesRegex(ValueError, "Unknown catalog"):
                m.read_catalog(p)


if __name__ == "__main__":
    unittest.main()
