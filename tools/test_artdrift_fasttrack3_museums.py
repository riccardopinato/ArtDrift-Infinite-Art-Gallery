"""Fast Track 3.0 gallery admission: finite lanes, authentic PD files, no fakes."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
import artdrift_fasttrack3_museums as m


class FastTrack3MuseumSourceTests(unittest.TestCase):
    def make_source(self, key="yale_night_cafe", license_="Public domain"):
        obj = m.SOURCES[key]
        buf = BytesIO()
        Image.new("RGB", (580, 440), (86, 54, 143)).save(buf, "JPEG")
        photo = buf.getvalue()
        title = obj["file"]
        page = {"pageid": 22111, "title": title, "imageinfo": [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/photo.jpg",
            "thumburl": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/photo.jpg/480px-photo.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Photo.jpg",
            "extmetadata": {
                "LicenseShortName": {"value": license_},
                "Copyrighted": {"value": "False"},
            },
        }]}
        def get(url, **opts):
            if "/w/api.php" in url:
                return json.dumps({"query": {"pages": {"1": page}}}).encode()
            return photo
        return obj, page, get

    def test_exact_source_rights_and_real_webp(self):
        obj, page, get = self.make_source()
        record, pixels, evidence = m.source_verified(
            "yale_night_cafe", obj, page, get=get)
        self.assertEqual(record["museum_name"],
                         "Yale University Art Gallery, New Haven")
        self.assertNotEqual(record["museum_name"], "Yale Center for British Art")
        self.assertEqual(record["museum_native_id"], "1961.18.34")
        self.assertEqual(record["source_identity"],
                         "museum3:yale_night_cafe:1961.18.34")
        self.assertEqual(record["id"], m.ROOT_ID + 22111)
        self.assertEqual(evidence["webp_sha256"], hashlib.sha256(pixels).hexdigest())
        self.assertLessEqual(len(pixels), 32000)
        with Image.open(BytesIO(pixels)) as image:
            image.load()
            self.assertEqual(image.format, "WEBP")
            self.assertEqual(image.size,
                             (record["thumbnail"]["width"],
                              record["thumbnail"]["height"]))

    def test_second_wave_exact_yale_monet_cezanne_gauguin_and_khm_source_pairs(self):
        expected = {
          "yale_whispered_words": {
            "native": "1982.111.5",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/26347"
          },
          "yale_paradise_lost": {
            "native": "1971.114",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/9448"
          },
          "yale_monet_boulevard": {
            "native": "1983.7.11",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/25965"
          },
          "yale_monet_port_domois": {
            "native": "1983.7.10",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/25955"
          },
          "yale_monet_giverny_garden": {
            "native": "1983.7.12",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/25976"
          },
          "yale_cezanne_picnic": {
            "native": "1983.7.6",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/25543"
          },
          "yale_cezanne_still_life": {
            "native": "2006.140.2",
            "lane": "yale",
            "official": "https://artgallery.yale.edu/collections/objects/112770"
          },
          "khm_hunters_in_snow": {
            "native": "GG_1838",
            "lane": "europe",
            "official": "https://www.khm.at/en/artworks/jaeger-im-schnee-winter-1511910"
          }
        }
        self.assertEqual(len(expected), 8)
        self.assertEqual(len(m.SOURCES), 10)
        for key, pin in expected.items():
            obj, page, get = self.make_source(key)
            self.assertEqual(obj["native_id"], pin["native"])
            self.assertEqual(obj["lane"], pin["lane"])
            self.assertEqual(obj["official"], pin["official"])
            record, pixels, audit = m.source_verified(key, obj, page, get=get)
            self.assertEqual(record["museum_native_id"], pin["native"])
            self.assertEqual(record["remote_museum_url"], pin["official"])
            self.assertEqual(audit["webp_sha256"], hashlib.sha256(pixels).hexdigest())
            self.assertEqual(record["rights_license"], "Public Domain")
        self.assertEqual({key for key, item in m.SOURCES.items()
                          if item["lane"] == "australia"}, set())

    def test_unlicensed_files_and_bad_hosts_are_rejected(self):
        obj, page, get = self.make_source(license_="CC BY-NC 4.0")
        with self.assertRaisesRegex(ValueError, "NOT_PD"):
            m.source_verified("yale_night_cafe", obj, page, get=get)
        obj, page, get = self.make_source()
        page["imageinfo"][0]["thumburl"] = "https://thumb.wikimedia.org.evil.test/a.jpg"
        with self.assertRaisesRegex(ValueError, "HOST_MISMATCH"):
            m.source_verified("yale_night_cafe", obj, page, get=get)
        obj, page, get = self.make_source()
        page["imageinfo"][0]["descriptionurl"] = "https://commons.wikimedia.org.attacker.test/wiki/File:Foo.jpg"
        with self.assertRaisesRegex(ValueError, "HOST_MISMATCH"):
            m.source_verified("yale_night_cafe", obj, page, get=get)
        obj, page, get = self.make_source()
        page["pageid"] = 0
        with self.assertRaisesRegex(ValueError, "NOT_EXACT"):
            m.source_verified("yale_night_cafe", obj, page, get=get)

    def test_three_lanes_are_disjoint_and_australian_rights_hold(self):
        self.assertEqual(m.LANES, ("yale", "europe", "australia"))
        self.assertEqual(len(set(m.SOURCES)), len(m.SOURCES))
        self.assertEqual({obj["lane"] for obj in m.SOURCES.values()},
                         {"yale", "europe"})
        self.assertEqual(m.MAX_LOGICAL_IDS, 500)
        self.assertEqual(m.MAX_BITMAPS_PER_LANE, 100)
        self.assertEqual(len(m.RESEARCH["australia"]), 3)
        self.assertTrue(all(x["status"].startswith("HOLD_")
                            for x in m.RESEARCH["australia"]))
        with tempfile.TemporaryDirectory() as d:
            n = m.run_lane("australia", Path(d) / "australia")
            self.assertEqual(n, 0)
            result = json.loads((Path(d) / "australia" / "audit.json").read_text())
            self.assertEqual(result["app_integrated_by_lane"], 0)
            self.assertEqual(result["verified_images"], 0)

    def test_staged_catalog_and_proofs_integrate_once_not_twice(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            stage = root / "build"
            (root / "test/support").mkdir(parents=True)
            (root / "test/support/fasttrack_counts.dart").write_text(
                "const int fastTrackMuseum3NetNewCount = 0;\n"
                "const int fastTrackMuseum3PinnedCount = 0;\n")
            _, _, get = self.make_source()
            n = m.run_lane("yale", stage / "yale", get=get)
            self.assertEqual(n, 1)
            _, _, get = self.make_source("khm_peasant_wedding")
            self.assertEqual(m.run_lane("europe", stage / "europe", get=get), 1)
            self.assertEqual(m.run_lane("australia", stage / "australia"), 0)
            # Fake fixtures reuse the same Commons page ID in both lanes:
            # never allow a cross-lane app ID collision to publish.
            with self.assertRaisesRegex(ValueError, "COMPOSITE_ID_COLLISION"):
                m.merge(root, stage)
            eu = stage / "europe" / "catalog.json"
            entry = json.loads(eu.read_text())
            entry[0]["id"] += 1
            eu.write_text(json.dumps(entry))
            with self.assertRaisesRegex(ValueError, "SOURCE_ID_OR_LICENSE"):
                m.merge(root, stage)
            # Valid single-lane import after isolating the invalid EU candidate.
            eu.write_text("[]")
            auditfile = stage / "europe" / "audit.json"
            audit = json.loads(auditfile.read_text())
            audit["records"] = []
            auditfile.write_text(json.dumps(audit))
            self.assertEqual(m.merge(root, stage), 1)
            original_pack = (root / m.PACK).read_bytes()
            original_proof = (root / m.AUDIT).read_bytes()
            self.assertEqual(m.merge(root, stage), 0)
            self.assertEqual(original_pack, (root / m.PACK).read_bytes())
            self.assertEqual(original_proof, (root / m.AUDIT).read_bytes())
            pub = json.loads((root / m.PACK).read_text())
            self.assertEqual(len(pub), 1)
            proof = json.loads((root / m.AUDIT).read_text())
            self.assertEqual(proof["verified_images"], 1)
            self.assertEqual(proof["distinct_museums"], 1)

    def test_corrupted_bitmap_rejected_before_publication(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            stage = root / "build"
            (root / "test/support").mkdir(parents=True)
            (root / "test/support/fasttrack_counts.dart").write_text(
                "const int fastTrackMuseum3NetNewCount = 0;\n"
                "const int fastTrackMuseum3PinnedCount = 0;\n")
            _, _, get = self.make_source()
            m.run_lane("yale", stage / "yale", get=get)
            empty = {"schema": "artdrift.fasttrack3.source_lane.v1",
                     "lane": "europe", "records": [], "held": []}
            for lane in ("europe", "australia"):
                folder = stage / lane
                folder.mkdir(parents=True)
                (folder / "catalog.json").write_text("[]")
                (folder / "audit.json").write_text(json.dumps({**empty, "lane": lane}))
            img = next((stage / "yale" / "thumbs").glob("*.webp"))
            img.write_bytes(b"RIFFfakeWEBP")
            with self.assertRaisesRegex(ValueError, "SHA_OR_SIZE"):
                m.merge(root, stage)
            self.assertFalse((root / m.PACK).exists())


if __name__ == "__main__":
    unittest.main()
