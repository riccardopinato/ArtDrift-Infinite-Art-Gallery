#!/usr/bin/env python3
"""Offline safety gates for three source research collectors."""
import unittest
from unittest.mock import patch

import artdrift_fasttrack4_deep_collect as collect


class DeepCollectorTest(unittest.TestCase):
    def test_getty_uses_published_last_page_not_initial_people_pages(self):
        index = {"last": {"id": (
            "https://data.getty.edu/museum/collection/activity-stream/page/12345")}}
        self.assertEqual(list(collect.getty_recent_page_numbers(
            index, pages=3)), [12345, 12344, 12343])
        with self.assertRaises(ValueError):
            collect.getty_recent_page_numbers({"last": {
                "id": "https://not-getty.example/page/12345"}})

    def test_stratified_getty_pages_are_bounded_and_cover_several_eras(self):
        index = {"last": {"id": (
            "https://data.getty.edu/museum/collection/activity-stream/page/10000")}}
        pages = collect.getty_recent_page_numbers(index, pages=99)
        self.assertLessEqual(len(pages), 99)
        self.assertEqual(len(pages), len(set(pages)))
        self.assertIn(10000, pages)
        self.assertTrue(any(x < 2000 for x in pages))

    def test_manuscript_folios_capped_and_standalone_preferred(self):
        records = [
          {"source_id": "painting", "source_label": "Irises (Paintings)"},
          {"source_id": "folio-a", "source_label": "Initial B, Ms. Ludwig IV 5 (fol. 10)"},
          {"source_id": "folio-b", "source_label": "Initial C, Ms. Ludwig IV 5 (fol. 11)"},
          {"source_id": "folio-c", "source_label": "Initial D, Ms. Ludwig IV 5 (fol. 12)"},
          {"source_id": "folio-d", "source_label": "Folio, Ms. Ludwig IV 9 (fol. 13)"},
        ]
        rows, evidence = collect.getty_diverse_selection(records, target=5)
        self.assertEqual(rows[0]["source_id"], "painting")
        self.assertEqual(len(rows), 4)
        self.assertEqual(evidence["selected_standalone"], 1)
        self.assertEqual(evidence["selected_manuscript_folios"], 3)

    def test_extract_only_official_getty_object_urls(self):
        uid = "c88b3df0-de91-4f5b-a9ef-7b2b9a6d8abb"
        url = "https://data.getty.edu/museum/collection/object/" + uid
        sample = {"orderedItems": [{"type": "Update", "object": {"id": url}},
                                   {"object": "https://example.com/object/" + uid}]}
        self.assertEqual(collect.source_link_ids(sample), {url})

    def test_getty_cc0_not_inferred_from_object_or_general_text(self):
        self.assertEqual(collect.rights_of_visuals({"subject_to": [
            {"classified_as": [{"id": collect.CC0}]}]}), [])
        visual = {"type": "VisualItem", "id": "https://data.getty.edu/media/image/id",
                  "subject_to": [{"classified_as": [{"id": collect.CC0}]}]}
        # Getty object representation is only a stub: it cannot certify media.
        self.assertEqual(collect.rights_of_visuals({"representation": [visual]}), [])
        self.assertEqual(len(collect.rights_of_visuals(visual)), 1)
        visual["subject_to"] = [{"classified_as": [{
            "id": "https://creativecommons.org/licenses/by/4.0/"}]}]
        self.assertEqual(collect.rights_of_visuals(visual), [])

    def test_commons_license_gate(self):
        good = {"extmetadata": {"LicenseShortName": {"value": "CC0"},
                                "Copyrighted": {"value": "False"}}}
        self.assertTrue(collect.exact_open_license(good))
        self.assertFalse(collect.exact_open_license({"extmetadata": {
            "LicenseShortName": {"value": "CC BY-SA 4.0"},
            "Copyrighted": {"value": "True"}}}))
        self.assertFalse(collect.exact_open_license({}))

    def test_belvedere_response_blocks_unverified_museum_titles(self):
        mocked = {"query": {"pages": {"12": {
            "pageid": 12, "title": "File:sample.jpg",
            "imageinfo": [{"url": "https://upload.wikimedia.org/file.jpg",
                           "extmetadata": {"LicenseShortName": {"value": "CC0"},
                                           "Copyrighted": {"value": "False"}}}]
        }}}}
        with patch.object(collect, "get_json", return_value=(mocked, {"sha256": "a" * 64})):
            result, _ = collect.collect_belvedere(100)
        self.assertEqual(len(result), 1)
        self.assertFalse(result[0]["museum_object_metadata_verified"])
        self.assertEqual(result[0]["status"], "HOLD_OFFICIAL_MUSEUM_OBJECT_AND_IMAGE_REVIEW")

    def test_getty_source_errors_never_approve(self):
        uid = "c88b3df0-de91-4f5b-a9ef-7b2b9a6d8abb"
        url = "https://data.getty.edu/museum/collection/object/" + uid
        with patch.object(collect, "get_json", side_effect=TimeoutError("timeout")):
            result = collect.getty_record(url)
        self.assertEqual(result["status"], "HOLD_SOURCE_ERROR")


if __name__ == "__main__":
    unittest.main()
