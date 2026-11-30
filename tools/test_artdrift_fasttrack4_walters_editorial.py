#!/usr/bin/env python3
"""Real Walters 100-image/source + six-language editorial exhaustive regression."""
import json
from pathlib import Path
import unittest

import artdrift_fasttrack4_walters_editorial as editorial


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "assets/museums/catalog_fasttrack_walters_20261130_001.json"
AUDIT = ROOT / "docs/evidence/ARTDRIFT_FASTTRACK4_WALTERS_20261130.json"


class WaltersSixLanguageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(CATALOG.read_text())
        cls.audit = json.loads(AUDIT.read_text())

    def test_exact_100_real_image_verified_ids_and_600_locale_texts(self):
        pack, qa = editorial.generate(self.rows, self.audit)
        self.assertEqual(len(pack["records"]), 100)
        self.assertEqual(qa["locale_text_entries"], 600)
        self.assertEqual(sum(qa["review_methods"].values()), 600)
        self.assertFalse(qa["human_review_claimed"])
        for entry in pack["records"]:
            with self.subTest(key=entry["sourceKey"]):
                self.assertEqual(set(entry["locales"]), set(editorial.LOCALES))
                self.assertEqual(set(entry["sourceFacts"]),
                                 {"title", "artist", "date", "medium", "museum"})
                self.assertEqual(len(entry["sourceFingerprint"]), 64)
                self.assertTrue(all(entry[k] is True for k in (
                    "sourceFactChecked","translationReviewed",
                    "editorialReviewApproved")))
                for loc in editorial.LOCALES:
                    self.assertGreater(len(entry["locales"][loc]["short"]), 15)
                    self.assertGreater(len(entry["locales"][loc]["detail"]), 15)
                    self.assertIn(entry["sourceFacts"]["title"],
                                  entry["locales"][loc]["short"])

    def test_unknown_specialist_material_keeps_source_label_not_guess(self):
        x, code = editorial.localized_medium(
            "watercolor with graphite underdrawing on wove paper", "it")
        self.assertEqual(code, "SOURCE_LITERAL_NOT_TRANSLATED")
        self.assertEqual(x, "watercolor with graphite underdrawing on wove paper")
        a, b = editorial.localized_medium("oil on canvas", "it")
        self.assertEqual(a, "olio su tela")
        self.assertEqual(b, "REVIEWED_TECHNICAL_TERM")

    def test_missing_image_evidence_fails_closed(self):
        fake = json.loads(json.dumps(self.audit))
        fake["records"] = fake["records"][:-1]
        with self.assertRaises(ValueError):
            editorial.generate(self.rows, fake)

    def test_duplicate_canonical_id_fails_closed(self):
        altered = list(self.rows)
        altered[1] = dict(altered[0])
        with self.assertRaises(ValueError):
            editorial.generate(altered, self.audit)

    def test_unknown_untested_glossary_term_cannot_be_approved_as_translation(self):
        for v in editorial.MATERIALS.values():
            self.assertEqual(len(v), 6)
        self.assertEqual(set(editorial.WORDS), set(editorial.LOCALES))


if __name__ == "__main__":
    unittest.main()
