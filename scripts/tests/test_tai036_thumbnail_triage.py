import csv
import unittest
from collections import Counter
from pathlib import Path


class TAI036ThumbnailTriageTest(unittest.TestCase):
    def test_all_216_are_provisionally_screened_and_none_approved(self):
        root = Path(__file__).resolve().parents[2]
        path = (root / "research/tai036" /
                "TAI036_216_ASSISTANT_THUMBNAIL_TRIAGE_20261207.csv")
        with path.open(newline="", encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 216)
        unique = {(row["source_key"], row["target_key"]) for row in rows}
        self.assertEqual(len(unique), 216)
        self.assertEqual(len({r["source_key"] for r in rows}), 72)
        frequencies = Counter(r["assistant_thumbnail_triage"] for r in rows)
        self.assertEqual(frequencies, {
            "PROMISING": 29, "POSSIBLE": 92, "EXCLUDE_CANDIDATE": 95
        })
        self.assertTrue(all(
            r["independent_visual_review"] == "NOT_DONE" and
            r["model_license"] == "HOLD" and
            r["artwork_rights"] == "HOLD" and
            r["release_decision"] == "HOLD" and
            r["basis"].strip() and
            "not curator/legal approval" in r["caveat"]
            for r in rows
        ))

    def test_select_known_match_and_reject_known_false_positive(self):
        root = Path(__file__).resolve().parents[2]
        path = (root / "research/tai036" /
                "TAI036_216_ASSISTANT_THUMBNAIL_TRIAGE_20261207.csv")
        with path.open(newline="", encoding="utf-8") as file:
            by_pair = {(r["source_key"], r["target_key"]): r
                       for r in csv.DictReader(file)}
        self.assertEqual(by_pair[("aic:103139", "aic:20701")][
            "assistant_thumbnail_triage"], "PROMISING")
        self.assertEqual(by_pair[("aic:100191", "aic:81545")][
            "assistant_thumbnail_triage"], "PROMISING")
        self.assertEqual(by_pair[("aic:111649", "aic:27992")][
            "assistant_thumbnail_triage"], "EXCLUDE_CANDIDATE")


if __name__ == "__main__":
    unittest.main()
