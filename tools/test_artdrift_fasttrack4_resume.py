"""Fail-closed tests for immutable Fast Track IA 4.0 source-only ledger."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import artdrift_fasttrack4_resume as f
import artdrift_fasttrack3_massive_research as old


class FastTrack4ResumeTests(unittest.TestCase):
    def fixtures(self, folder: Path, *, bad=False):
        claim_count = 0
        unique = set()
        region_counts = {}
        for shard in range(old.SHARDS):
            entries = []
            for key in old.shard_members(shard):
                i = old.LANES.index(key)
                ident = "commons:12345" if i < 2 else f"commons:{20000+i}"
                if i < 2:
                    ident = "commons:12345"
                candidates = [{
                    "source_id": ident,
                    "file_title": "File:Same.jpg" if i < 2 else f"File:{i}.jpg",
                    "commons_page": "https://commons.wikimedia.org/wiki/File:Same.jpg"
                    if i < 2 else f"https://commons.wikimedia.org/wiki/File:{i}.jpg",
                    "image_url_candidate": "https://upload.wikimedia.org/wikipedia/commons/a/a0/p.jpg",
                    "commons_file_license": "Public domain",
                    "museum_category_evidence": "Category:Paintings",
                    "status": old.SOURCE_ONLY,
                    "commercial_release_approved": False,
                    "museum_object_crosschecked": False,
                    "artwork_copyright_checked": False,
                    "image_pixels_verified": False,
                }]
                if bad and i == 4:
                    candidates[0]["commercial_release_approved"] = True
                entries.append({
                    "museum_key": key, "region": old.region(key),
                    "source_only": True, "app_visible_artworks_added": 0,
                    "source": {
                        "schema": "artdrift.multi_museum.discovery.v1",
                        "museum_key": key, "museum_name_claim": key,
                        "provider": "wikimedia_commons",
                        "source_only": True, "app_visible_artworks_added": 0,
                        "licensed_images_downloaded": 0,
                        "candidate_count": 1, "candidates": candidates,
                    },
                })
                claim_count += 1
                unique.add(ident)
                region_counts[old.region(key)] = region_counts.get(old.region(key), 0) + 1
            doc = {
                "schema": "artdrift.fasttrack3.massive.shard.v1",
                "shard": shard, "museum_keys": old.shard_members(shard),
                "source_only": True, "app_visible_artworks_added": 0,
                "records": entries,
            }
            (folder / f"research_shard_{shard}.json").write_text(json.dumps(doc))
        summary = {
            "schema": "artdrift.fasttrack3.massive.source_only.v1",
            "source_only": True, "artworks_added_to_app": 0,
            "images_downloaded_to_app": 0, "new_museums_integrated": 0,
            "source_file_hypotheses_before_global_dedup": claim_count,
            "distinct_commons_file_hypotheses": len(unique),
            "cross_museum_duplicate_file_ids": 1,
            "region_counts": region_counts,
        }
        return summary

    def test_round_robin_keeps_every_id_once_and_never_admits_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = f.compile_ledger(root, self.fixtures(root))
            self.assertEqual(report["museum_lanes"], 20)
            self.assertEqual(report["source_candidates"], 20)
            self.assertEqual(report["distinct_source_ids"], 19)
            self.assertEqual(report["cross_museum_duplicate_source_ids"], 1)
            self.assertEqual(len(report["candidates"]), 19)
            ids = [x for batch in report["review_batches"] for x in batch["source_ids"]]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(len(ids), 19)
            self.assertEqual(report["app_artworks_integrated"], 0)
            self.assertTrue(all(not r["commercial_release_approved"]
                                for r in report["candidates"]))
            self.assertEqual(len(f.compile_ledger(root, self.fixtures(root))["review_batches"]), 1)

    def test_any_fabricated_rights_approval_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            summary = self.fixtures(root, bad=True)
            with self.assertRaisesRegex(ValueError, "incorrectly marked admissible"):
                f.compile_ledger(root, summary)

    def test_missing_shard_and_stale_summary_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            summary = self.fixtures(root)
            summary["distinct_commons_file_hypotheses"] = 20
            with self.assertRaisesRegex(ValueError, "counts differ"):
                f.compile_ledger(root, summary)
            (root / "research_shard_3.json").unlink()
            with self.assertRaises(FileNotFoundError):
                f.compile_ledger(root, summary)

    def test_external_media_host_rejected_without_fetching(self):
        self.assertFalse(f._public_url("https://evil.example/x", "commons.wikimedia.org", "/wiki/File:"))
        self.assertFalse(f._public_url("http://commons.wikimedia.org/wiki/File:X.jpg",
                                       "commons.wikimedia.org", "/wiki/File:"))


if __name__ == "__main__":
    unittest.main()
