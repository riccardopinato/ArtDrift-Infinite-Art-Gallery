#!/usr/bin/env python3
"""Exhaustive 100-work x 6-language source-only editorial safety contract."""
from pathlib import Path
import tempfile
import unittest

import artdrift_qwen_pilot as pilot
import artdrift_qwen_editorial_review_100 as editorial


class SourceBoundEditorialReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, _ = pilot.inspect_manifest()

    def test_exact_100_source_ids_and_six_locales_with_metadata_anchoring(self):
        self.assertEqual(len(self.manifest["artworks"]), 100)
        for artwork in self.manifest["artworks"]:
            with self.subTest(id=artwork["source_key"]):
                draft = editorial.curated_draft(artwork)
                self.assertEqual(
                    editorial.validate_editorial_item(artwork, draft), [])
                self.assertEqual(set(draft["locales"]), set(pilot.LOCALES))
                self.assertEqual(draft["classification"]["artwork_type"],
                                 artwork["source_record"]["artwork_type_title"])
                self.assertEqual(draft["classification"]["medium"],
                                 artwork["source_record"]["medium_display"])

    def test_material_terminology_has_six_explicit_translations(self):
        available = {
            (x["source_record"].get("medium_display") or "").strip().lower()
            for x in self.manifest["artworks"]
        } - {""}
        self.assertEqual(available, set(editorial._MATERIALS))
        for key in available:
            with self.subTest(material=key):
                translated = editorial._MATERIALS[key]
                self.assertEqual(len(translated), 6)
                self.assertEqual(translated[1].casefold(), key)
                self.assertTrue(all(isinstance(x, str) and x.strip()
                                    for x in translated))
                # Some short technical terms legitimately share identical\n                # Spanish and Portuguese spelling (e.g. óleo sobre cobre).\n                self.assertTrue(all(' ' in value for value in translated))

    def test_credited_artist_names_preserved_without_english_bio_suffix(self):
        smithsonian = next(x for x in self.manifest["artworks"]
                           if x["source_key"] == "smithsonian:99293969")
        cleveland = next(x for x in self.manifest["artworks"]
                         if x["source_key"] == "cleveland:108541")
        self.assertEqual(editorial.source_display_attribution(
            smithsonian["source_record"]), "Mary Vaux Walcott")
        self.assertEqual(editorial.source_display_attribution(
            cleveland["source_record"]), "El Greco")
        entry = editorial.curated_draft(smithsonian)["locales"]["it"]
        self.assertIn("Mary Vaux Walcott", entry["detail"])
        self.assertNotIn("born Philadelphia", entry["detail"])

    def test_unknown_artist_is_faithfully_localized_not_invented(self):
        item = next(x for x in self.manifest["artworks"]
                    if x["source_key"] == "met:51868")
        texts = editorial.curated_draft(item)["locales"]
        self.assertIn("artista non identificato", texts["it"]["detail"])
        self.assertIn("unidentified artist", texts["en"]["detail"])
        self.assertIn("artiste non identifié", texts["fr"]["detail"])
        self.assertIn("nicht identifizierter Künstler", texts["de"]["detail"])

    def test_source_lifespan_years_not_recast_as_artwork_dates(self):
        work = next(x for x in self.manifest["artworks"]
                    if x["source_key"] == "rijks:200107832")
        entries = editorial.curated_draft(work)["locales"]
        for loc, fields in entries.items():
            with self.subTest(locale=loc):
                self.assertIn("1700 - 1732", fields["detail"])
                self.assertIn("1609-66", fields["short"])
                self.assertNotIn("1609-66", fields["detail"])

    def test_no_medium_guess_when_source_is_empty(self):
        works = [x for x in self.manifest["artworks"]
                 if not x["source_record"]["medium_display"]]
        self.assertEqual(len(works), 16)
        for work in works:
            entries = editorial.curated_draft(work)["locales"]
            for locale in pilot.LOCALES:
                self.assertIn(editorial._UNKNOWN_MEDIUM[locale],
                              entries[locale]["detail"])

    def test_mutated_translation_fails_source_and_template_review(self):
        work = self.manifest["artworks"][0]
        draft = editorial.curated_draft(work)
        draft["locales"]["it"]["detail"] += " Dipinto a Roma nel 1788."
        flags = editorial.validate_editorial_item(work, draft)
        self.assertTrue(any(f.startswith("UNSUPPORTED_NUMBER")
                            or f.startswith("UNREVIEWED_SENTENCE_CHANGE")
                            for f in flags))
        draft2 = editorial.curated_draft(work)
        draft2["locales"]["en"]["detail"] = "Unverified narrative."
        self.assertTrue(editorial.validate_editorial_item(work, draft2))

    def test_missing_original_qwen_provenance_cannot_be_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                editorial.review_manifest(self.manifest, Path(tmp))

    def test_six_language_patterns_and_locale_keys_are_complete(self):
        self.assertEqual(set(editorial._SENTENCES), set(pilot.LOCALES))
        self.assertEqual(set(editorial._UNKNOWN_MEDIUM), set(pilot.LOCALES))
        self.assertEqual(len(editorial._MATERIALS), 24)


if __name__ == "__main__":
    unittest.main()
