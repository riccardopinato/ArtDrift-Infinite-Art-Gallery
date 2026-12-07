import unittest
from pathlib import Path

from scripts.tai036_art_image_benchmark import (SAMPLE_IDS, evaluate, load_paintings, visual_neighbor_candidates)


class TAI036ArtBenchmarkTest(unittest.TestCase):
    def test_artwork_cohort_is_real_and_source_bound(self):
        root = Path(__file__).resolve().parents[2]
        items = load_paintings(root)
        self.assertEqual(len(items), 24)
        self.assertEqual(len(set(key for key, _ in items)), len(items))
        self.assertEqual(set(int(key.split(":")[1]) for key, _ in items),
                         set(SAMPLE_IDS))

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

    def test_incomplete_or_too_small_cohort_fails(self):
        with self.assertRaises(ValueError):
            evaluate({"aic:1": [1.0], "aic:2": [0.0]},
                     {"aic:1": [1.0], "aic:2": [0.0]})
        with self.assertRaises(ValueError):
            evaluate({"aic:1": [1.0], "aic:2": [0.0], "aic:3": [-1.0]},
                     {"aic:1": [1.0], "aic:3": [-1.0]})


if __name__ == "__main__":
    unittest.main()
