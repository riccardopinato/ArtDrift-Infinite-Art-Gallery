"""Rights and provenance gates for 20 independently queried museum candidates."""
import unittest
from urllib.parse import parse_qs, urlsplit

import artdrift_multimuseum_commons_discovery as m


class MuseumBulkDiscoveryTests(unittest.TestCase):
    def _page(self, ident=37, licensed="CC0", copyrighted="False"):
        return {
            "pageid": ident, "title": f"File:Example_{ident}.jpg",
            "imageinfo": [{"url": "https://upload.wikimedia.org/wikipedia/commons/a/a0/example.jpg",
                "descriptionurl": f"https://commons.wikimedia.org/wiki/File:Example_{ident}.jpg",
                "extmetadata": {
                    "LicenseShortName": {"value": licensed},
                    "Copyrighted": {"value": copyrighted},
                    "Artist": {"value": "Source credited artist"}
                }}]
        }

    def test_all_twenty_museums_are_distinct(self):
        self.assertEqual(len(m.MUSEUM_CATEGORIES), 20)
        labels = [x[0] for x in m.MUSEUM_CATEGORIES.values()]
        self.assertEqual(len(set(labels)), 20)
        for key, (label, categories) in m.MUSEUM_CATEGORIES.items():
            self.assertTrue(label)
            self.assertGreaterEqual(len(categories), 1)
            self.assertTrue(all(c.startswith("Category:Paintings") for c in categories))

    def test_accepts_exact_commons_cc0_but_never_publishes(self):
        obj = m.public_file(self._page())
        self.assertEqual(obj["source_id"], "commons:37")
        self.assertTrue(obj["status"].startswith("HOLD_"))
        self.assertFalse(obj["commercial_release_approved"])
        self.assertFalse(obj["museum_object_crosschecked"])
        self.assertFalse(obj["image_pixels_verified"])
        self.assertIsNone(m.public_file(self._page(licensed="CC BY-NC 4.0")))
        self.assertIsNone(m.public_file(self._page(licensed="CC BY-SA 4.0")))
        self.assertIsNone(m.public_file(self._page(copyrighted="True")))

    def test_rejects_host_confusion_and_html(self):
        self.assertFalse(m.safe_https(
            "https://commons.wikimedia.org.evil.test/w/api.php",
            {"commons.wikimedia.org"}))
        self.assertFalse(m.safe_https(
            "http://commons.wikimedia.org/w/api.php",
            {"commons.wikimedia.org"}))
        obj = self._page()
        obj["imageinfo"][0]["url"] = "https://upload.wikimedia.org.evil.test/a.jpg"
        self.assertIsNone(m.public_file(obj))
        obj = self._page()
        obj["imageinfo"][0]["descriptionurl"] = "https://example.test/a.jpg"
        self.assertIsNone(m.public_file(obj))

    def test_large_batch_is_bounded_and_deduplicated(self):
        def fake(url):
            qs = parse_qs(urlsplit(url).query)
            self.assertEqual(qs["action"], ["query"])
            self.assertEqual(qs["gcmtype"], ["file"])
            return ({"query": {"pages": {
                "1": self._page(37), "2": self._page(37),
                "3": self._page(38, "Public Domain")
            }}}, "f" * 64)
        results = m.collect("prado_madrid", target=100, request=fake)
        self.assertEqual(results["candidate_count"], 2)
        self.assertEqual(results["app_visible_artworks_added"], 0)
        self.assertEqual(results["licensed_images_downloaded"], 0)
        self.assertEqual({x["source_id"] for x in results["candidates"]},
                         {"commons:37", "commons:38"})

    def test_api_unavailable_is_a_reported_hold_not_an_empty_certification(self):
        def unavailable(_):
            raise OSError("HTTP 403")
        out = m.collect("uffizi_florence", target=100, request=unavailable)
        self.assertEqual(out["candidate_count"], 0)
        self.assertEqual(out["source_evidence"][0]["result"], "HOLD_SOURCE_ACCESS")

    def test_guards_unknown_names_and_oversized_requests(self):
        for museum, target in [("unknown", 100), ("louvre_paris", 101),
                               ("louvre_paris", 0)]:
            with self.assertRaises(ValueError):
                m.collect(museum, target=target, request=lambda _: ({}, "x"))

if __name__ == "__main__":
    unittest.main()
