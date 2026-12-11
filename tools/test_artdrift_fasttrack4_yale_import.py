#!/usr/bin/env python3
"""Yale source image-rights ingestion: fail-closed tests, no network."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import artdrift_fasttrack4_yale_import as yale


class YaleImageRightsTest(unittest.TestCase):
    def manifest(self, *, rights="Public Domain",
                 image_rights=("No Copyright: You can copy, modify, distribute "
                               "and perform the work, even for commercial purposes, "
                               "all without asking permission. (CC0 1.0)")):
        return {
            "license": yale.CC0, "metadata": [
                {"label": "Title", "value": "A Couple"},
                {"label": "Creator", "value": "Arthur Devis"},
                {"label": "Medium", "value": "Oil on canvas"},
                {"label": "Copyright Statement", "value": rights}],
            "sequences": [{"canvases": [{
                "width": 1200, "height": 900, "metadata": [
                    {"label": "Image Use Rights", "value": image_rights}],
                "images": [{"resource": {"service": {
                    "@id": "https://images.collections.yale.edu/iiif/2/"
                           "ycba:9b063f04-258a-4918-8df8-a6d573443088"}}}]
            }]}]
        }

    def source(self):
        return {"source_id": "oai:tms.ycba.yale.edu:101", "is_painting": True,
                "official_iiif_manifest": (
                    "https://manifests.collections.yale.edu/v2/ycba/obj/101"),
                "source_title_unreviewed": "A Couple",
                "date_display_unreviewed": "between 1750 and 1751"}

    def test_rights_metadata_cc0_not_enough(self):
        x = self.manifest(rights="© Estate of the Artist")
        self.assertTrue(yale.manifest_image(x))
        self.assertNotEqual(yale.metadata_field(x, "Copyright Statement"),
                            "Public Domain")
        x = self.manifest(image_rights="In Copyright: Permission required")
        self.assertIsNone(yale.manifest_image(x))
        x = self.manifest()
        x["license"] = yale.CC0
        self.assertTrue(yale.manifest_image(x).endswith(
            "/full/!480,480/0/default.jpg"))

    def test_any_image_url_outside_yale_is_rejected(self):
        x = self.manifest()
        x["sequences"][0]["canvases"][0]["images"][0]["resource"]["service"]["@id"] = (
            "https://evil.example/iiif/2/ycba:9b063f04-258a-4918-8df8-a6d573443088")
        self.assertIsNone(yale.manifest_image(x))

    def test_6_locales_and_source_facts_preserved(self):
        artwork = {"source_identity": "yale:101", "title": "A Couple",
                   "artist_title": "Arthur Devis", "date_display": "1750",
                   "medium_display": "Oil on canvas", "museum_name": yale.SOURCE}
        pack = yale.six_locales(artwork)
        self.assertEqual(len(pack["locales"]), 6)
        self.assertEqual(pack["sourceFacts"]["medium"], "Oil on canvas")
        self.assertEqual(pack["sourceFacts"]["date"], "1750")

    def test_only_source_photo_with_cc0_and_matching_original_title(self):
        image = self.manifest()
        source = self.source()
        with patch.object(yale,"safe_get",return_value=json.dumps(image).encode()):
            record, raw, evidence = yale.acquire_one(source)
        self.assertIsNone(record)
        self.assertEqual(evidence["status"], "HOLD_SOURCE_IMAGE_ERROR")
        source["source_title_unreviewed"] = "Misattributed Title"
        with patch.object(yale,"safe_get",return_value=json.dumps(image).encode()):
            record, raw, evidence = yale.acquire_one(source)
        self.assertIsNone(record)
        self.assertEqual(evidence["status"], "HOLD_LIDO_IIIF_TITLE_MISMATCH")

    def test_artwork_is_not_published_if_not_painting(self):
        source = self.source()
        source["is_painting"] = False
        record, image, report = yale.acquire_one(source)
        self.assertIsNone(record)
        self.assertEqual(report["status"], "HOLD_NOT_A_SOURCE_PAINTING")


if __name__=="__main__":
    unittest.main()
