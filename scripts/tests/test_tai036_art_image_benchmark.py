import csv
import tempfile
import unittest
from pathlib import Path

from scripts.tai036_art_image_benchmark import (SAMPLE_IDS, evaluate, load_paintings, visual_neighbor_candidates, same_artist_proxy, write_review_sheet)


class TAI036ArtBenchmarkTest(unittest.TestCase):
    def test_artwork_cohort_is_real_and_source_bound(self):
        root = Path(__file__).resolve().parents[2]
        items = load_paintings(root)
        self.assertEqual(len(items), 72)
        self.assertEqual(len(set(key for key, _ in items)), len(items))
        self.assertTrue(set(SAMPLE_IDS).issubset(
            set(int(key.split(":")[1]) for key, _ in items)))

    def test_identity_retrieval_and_hard_negative_metrics(self):
        orig = {"aic:1": [1.0, 0.0], "aic:2": [0.0, 1.0],
                "aic:3": [-1.0, 0.0]}
        augmented = dict(orig)
        report = evaluate(orig, augmented)
        self.assertEqual(report["recall_at_1"], 1.0)
        self.assertEqual(report["recall_at_5"], 1.0)
        self.assertEqual(report["positive_beats_hardest_negative"], 3)
        self.assertEqual(report["sample_count"], 3)

    def test_swapped_identity_does_not_pass_rank_one(self):
        orig = {"aic:1": [1.0, 0.0], "aic:2": [0.0, 1.0],
                "aic:3": [-1.0, 0.0]}
        augmented = {"aic:1": orig["aic:2"], "aic:2": orig["aic:1"],
                     "aic:3": orig["aic:3"]}
        report = evaluate(orig, augmented)
        self.assertEqual(report["recall_at_1"], round(1 / 3, 4))
        self.assertEqual(report["positive_beats_hardest_negative"], 1)

    def test_candidates_exclude_self_sort_by_cosine_and_are_bounded(self):
        embeddings = {"aic:1": [1.0, 0.0], "aic:2": [0.8, 0.6],
                      "aic:3": [0.0, 1.0], "aic:4": [-1.0, 0.0]}
        candidates = visual_neighbor_candidates(embeddings, limit=2)
        self.assertEqual([x["catalog_key"] for x in candidates["aic:1"]],
                         ["aic:2", "aic:3"])
        for key, ranked in candidates.items():
            self.assertLessEqual(len(ranked), 2)
            self.assertTrue(all(x["catalog_key"] != key for x in ranked))
        with self.assertRaises(ValueError):
            visual_neighbor_candidates(embeddings, limit=0)

    def test_same_artist_proxy_reports_non_claimed_metadata_agreement(self):
        originals = {
            "aic:1": [1.0, 0.0],
            "aic:2": [0.95, 0.05],
            "aic:3": [0.0, 1.0],
            "aic:4": [-1.0, 0.0],
        }
        records = [
            {"id": 1, "artist_title": "A"},
            {"id": 2, "artist_title": "A"},
            {"id": 3, "artist_title": "B"},
            {"id": 4, "artist_title": "C"},
        ]
        result = same_artist_proxy(originals, records, topk=2)
        self.assertEqual(result["eligible_repeated_artist_queries"], 2)
        self.assertEqual(result["distinct_eligible_artists"], 1)
        self.assertEqual(result["top1_same_artist_rate"], 1.0)
        self.assertEqual(result["top2_contains_same_artist_rate"], 1.0)
        self.assertEqual(result["uniform_random_top1_same_artist_baseline"], 0.3333)
        self.assertIn("proxy", result["interpretation"])

    def test_review_sheet_is_metadata_only_and_explicitly_unreviewed(self):
        candidates = {
            "aic:1": [{"catalog_key": "aic:2", "cosine": 0.3}],
            "aic:2": [{"catalog_key": "aic:1", "cosine": 0.3}],
        }
        records = [
            {"id": 1, "title": "Painting A", "artist_title": "Artist A"},
            {"id": 2, "title": "Painting B", "artist_title": "Artist B"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "review.csv"
            write_review_sheet(output, candidates, records)
            with output.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["status"] == "UNREVIEWED" for row in rows))
        self.assertTrue(all(row["visual_similarity_review"] == ""
                            and row["reviewer"] == "" for row in rows))
        self.assertEqual(rows[0]["source_title"], "Painting A")

    def test_incomplete_or_too_small_cohort_fails(self):
        with self.assertRaises(ValueError):
            evaluate({"aic:1": [1.0], "aic:2": [0.0]},
                     {"aic:1": [1.0], "aic:2": [0.0]})
        with self.assertRaises(ValueError):
            evaluate({"aic:1": [1.0], "aic:2": [0.0], "aic:3": [-1.0]},
                     {"aic:1": [1.0], "aic:3": [-1.0]})


if __name__ == "__main__":
    unittest.main()
