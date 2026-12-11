"""Fast Track 3.0 massive research is strictly non-publishing."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import artdrift_fasttrack3_massive_research as m


class MassiveResearchTests(unittest.TestCase):
    def source(self, key, *, bad=False):
        result = {
            "schema": "artdrift.multi_museum.discovery.v1",
            "museum_key": key,
            "museum_name_claim": m.MUSEUM_CATEGORIES[key][0],
            "provider": "wikimedia_commons",
            "app_visible_artworks_added": 0, "licensed_images_downloaded": 0,
            "candidate_count": 1,
            "source_evidence": [{"status": "SOURCE_RESPONSE"}],
            "candidates": [{
                "source_id": "commons:123456",
                "file_title": "File:Example research candidate.jpg",
                "commons_page": "https://commons.wikimedia.org/wiki/File:Example.jpg",
                "status": "HOLD_MUSEUM_OBJECT_ID_ARTIST_RIGHTS_AND_IMAGE_VALIDATION",
                "commercial_release_approved": False,
                "museum_object_crosschecked": False,
                "artwork_copyright_checked": False,
                "image_pixels_verified": False
            }]
        }
        if bad:
            result["candidates"][0]["commercial_release_approved"] = True
        return result

    def test_exact_20_distinct_lanes_in_five_bounded_shards(self):
        self.assertEqual(len(m.LANES), 20)
        self.assertEqual(m.SHARDS, 5)
        self.assertEqual(len(m.YALE), 1)
        self.assertEqual(len(m.AUSTRALIA), 3)
        self.assertEqual(len(m.EUROPE), 16)
        self.assertEqual(m.TARGET_PER_LANE, 100)
        self.assertEqual(set().union(*(set(m.shard_members(i)) for i in range(5))),
                         set(m.LANES))
        self.assertTrue(all(len(m.shard_members(i)) == 4 for i in range(5)))
        with self.assertRaises(ValueError):
            m.shard_members(5)

    def test_licensed_media_cannot_be_falsely_inferred_from_licenses(self):
        key = m.YALE[0]
        self.assertEqual(
            m.inspect_source(key, fetch=lambda k, **kwargs: self.source(k))["source"]["candidate_count"],1
        )
        with self.assertRaisesRegex(ValueError, "Unlicensed museum source"):
            m.inspect_source(key, fetch=lambda k, **kwargs: self.source(k, bad=True))

    def test_full_parallel_source_report_preserves_all_hold_and_global_dedup(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for shard in range(m.SHARDS):
                m.run_shard(shard, path / f"research_shard_{shard}.json",
                            fetch=lambda key, **kwargs: self.source(key))
            report = m.consolidate(path, path / "report.json")
            self.assertEqual(report["museum_lanes"], 20)
            self.assertEqual(report["max_candidate_ids"], 2000)
            self.assertEqual(report["source_file_hypotheses_before_global_dedup"],20)
            self.assertEqual(report["distinct_commons_file_hypotheses"],1)
            self.assertEqual(report["cross_museum_duplicate_file_ids"],1)
            self.assertEqual(report["artworks_added_to_app"],0)
            self.assertEqual(report["images_downloaded_to_app"],0)
            self.assertEqual(report["new_museums_integrated"],0)
            self.assertEqual(len(report["museum_source_lanes"]),20)
            for entry in report["museum_source_lanes"]:
                self.assertTrue(entry["status"].startswith("HOLD_"))

    def test_corrupted_source_candidate_aborts_consolidation(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            for shard in range(m.SHARDS):
                m.run_shard(shard, path / f"research_shard_{shard}.json",
                            fetch=lambda key, **kwargs: self.source(key))
            first=path / "research_shard_0.json"
            doc=json.loads(first.read_text())
            doc["records"][0]["source"]["candidates"][0]["status"]="APPROVED"
            first.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,"Unverified Commons"):
                m.consolidate(path,path/"report.json")


if __name__ == "__main__":
    unittest.main()
