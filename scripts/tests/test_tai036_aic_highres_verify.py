import json
import unittest
from pathlib import Path

from scripts.tai036_aic_highres_verify import (
    MODEL_SHA256, validate_manifest,
)


class TAI036HighresSourceTest(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        self.shortlist = json.loads((root / "research/tai036" /
            "TAI036_SHORTLIST_29_RESEARCH_ONLY.json").read_text(
                encoding="utf-8"))
        self.catalog = json.loads((root / "assets/gallery/catalog.json").read_text(
            encoding="utf-8"))

    def test_exact_29_original_metadata_ids_and_twenty_unique_pairs(self):
        pairs, items = validate_manifest(self.shortlist, self.catalog)
        self.assertEqual(len(pairs), 29)
        self.assertEqual(len(items), 29)
        self.assertEqual(len({tuple(sorted(pair)) for pair in pairs}), 20)
        self.assertEqual(len(MODEL_SHA256), 64)

    def test_no_promoted_rights_claims(self):
        modified = dict(self.shortlist, release_enabled=True)
        with self.assertRaises(ValueError):
            validate_manifest(modified, self.catalog)
        modified = dict(self.shortlist, model_redistribution="CLEARED")
        with self.assertRaises(ValueError):
            validate_manifest(modified, self.catalog)
        modified = dict(self.shortlist, image_derived_rights="CLEARED")
        with self.assertRaises(ValueError):
            validate_manifest(modified, self.catalog)

    def test_fail_closed_missing_catalog_and_painting_rights(self):
        modified = [dict(x) for x in self.catalog]
        modified[0]["is_public_domain"] = False
        with self.assertRaises(ValueError):
            validate_manifest(self.shortlist, modified[:-40])
        modified = [dict(x) for x in self.catalog]
        for x in modified:
            if x["id"] == 103139:
                x["is_public_domain"] = False
        with self.assertRaises(ValueError):
            validate_manifest(self.shortlist, modified)

    def test_unexpected_pair_count_is_blocked(self):
        modified = json.loads(json.dumps(self.shortlist))
        key = next(iter(modified["neighbors"]))
        modified["neighbors"][key].pop()
        with self.assertRaises(ValueError):
            validate_manifest(modified, self.catalog)


if __name__ == "__main__":
    unittest.main()
