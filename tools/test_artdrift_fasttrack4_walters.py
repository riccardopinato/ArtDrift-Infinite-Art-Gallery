#!/usr/bin/env python3
"""Offline tests for official Walters-art/media/creator provenance and six locales."""
import unittest

import artdrift_fasttrack4_walters as w


class WaltersFastTrackTest(unittest.TestCase):
    def row(self):
        return {
            "ObjectID": "425", "Title": "A test painting",
            "DateBeginYear": "1700", "DateEndYear": "1750",
            "DateText": "c. 1730",
            "ObjectName": "painting", "Classification": "Paintings",
            "ResourceURL": "https://purl.thewalters.org/art/37.33",
            "Medium": "oil on canvas", "CreditLine": "Gift of test",
            "Creators": "12", "Dimensions": "60 x 40 cm",
        }

    def test_painting_and_date_need_real_museum_metadata(self):
        row = self.row()
        self.assertTrue(w.painting(row))
        self.assertFalse(w.painting({**row, "ObjectName": "manuscript",
                                    "Classification": "Manuscripts"}))
        self.assertFalse(w.painting({**row, "DateEndYear": "2024"}))
        self.assertFalse(w.painting({**row, "Title": ""}))
        self.assertFalse(w.painting({**row, "ResourceURL":
                                    "https://example.com/art/37.33"}))

    def test_image_whitelist_rejects_host_subdomain_and_unsafe_scheme(self):
        good = "https://art.thewalters.org/images/raw/PS1_11.1_Fnt_DD_T12.jpg"
        self.assertTrue(w.official_image(good))
        self.assertFalse(w.official_image(
            "https://evil.art.thewalters.org/images/raw/file.jpg"))
        self.assertFalse(w.official_image(
            "http://art.thewalters.org/images/raw/file.jpg"))
        self.assertFalse(w.official_image(good + "?download=1"))

    def test_artist_credit_from_source_csv_never_invented(self):
        self.assertEqual(w.artist_credit(self.row(), {"12": "Anne Example"}),
                         "Anne Example")
        self.assertEqual(w.artist_credit(self.row(), {}),
                         "Unidentified artist")

    def test_native_id_and_rights_source_is_immutable(self):
        d = w.metadata_record(
            self.row(),
            "https://art.thewalters.org/images/raw/PS1_11.1_Fnt_DD_T12.jpg",
            {"width": 1200, "height": 800}, {"12": "Anne Example"})
        self.assertEqual(d["id"], 7000000425)
        self.assertEqual(d["museum_native_id"], "425")
        self.assertEqual(d["source_identity"], "walters:425")
        self.assertEqual(d["museum_source"], "walters")
        self.assertEqual(d["rights_license"], "CC0")
        self.assertEqual(d["rights_evidence_url"], w.RIGHTS)
        self.assertEqual(d["bootstrap_asset"],
                         "assets/museums/thumbs/walters_7000000425.webp")

    def test_six_actual_locales_and_optional_medium(self):
        row = self.row()
        texts = w.render_six_locals(row, "Anne Example")
        self.assertEqual(set(texts), set(w.LOCALES))
        self.assertEqual(set(texts["it"]), {"short", "detail"})
        self.assertIn("A test painting", texts["it"]["short"])
        self.assertIn("c. 1730", texts["de"]["detail"])
        self.assertIn("Anne Example", texts["pt"]["short"])
        row["Medium"] = ""
        empty = w.render_six_locals(row, "Unidentified artist")
        self.assertIn("artista non identificato", empty["it"]["short"])
        self.assertIn("Il catalogo non specifica", empty["it"]["detail"])
        self.assertIn("catalogue does not specify", empty["en"]["detail"])


if __name__ == "__main__":
    unittest.main()
