"""Nationalmuseum exact source, Commons image and commercial release gates."""
import io
import unittest
from unittest.mock import patch
from PIL import Image

import artdrift_nationalmuseum_acquire as m


def example():
    return {
        "museum_native_id":"19008","museum_name":m.MUSEUM,
        "title":"Birds","artist_title":"Unknown artist",
        "date_display":"c. 1810","creation_latest_year":1810,
        "medium_display":"Oil on canvas",
        "source_lido_sha256":"a"*64,"source_lido_path":"official/Item.xml",
        "museum_work_accession":"NM 2004",
    }


def page(license_="Public Domain"):
    return {"title":"File:Birds - Nationalmuseum - 19008.tif",
            "pageid":101,
            "imageinfo":[{
                "thumburl":"https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/file.tif/480px-file.tif.jpg",
                "url":"https://upload.wikimedia.org/wikipedia/commons/a/ab/file.tif",
                "descriptionurl":"https://commons.wikimedia.org/wiki/File:Birds_-_Nationalmuseum_-_19008.tif",
                "extmetadata":{"LicenseShortName":{"value":license_},
                               "Copyrighted":{"value":"False"}},
            }]}


class NationalmuseumAcquisitionTests(unittest.TestCase):
    def test_strict_source_identity_and_museum_file_license(self):
        found=m.commons_candidate(page(),{"19008":example()})
        self.assertEqual(found["museum_native_id"],"19008")
        self.assertEqual(found["file_license"],"Public Domain")
        self.assertEqual(found["museum_work_accession"],"NM 2004")
        self.assertIsNone(m.commons_candidate(page("CC BY-NC 4.0"),{"19008":example()}))
        self.assertIsNone(m.commons_candidate(page(),{"99999":example()}))

    def test_official_wikimedia_thumbnail_cdn_allowed_but_rogue_host_blocked(self):
        obj=page()
        self.assertIsNotNone(m.commons_candidate(obj,{"19008":example()}))
        obj["imageinfo"][0]["thumburl"]=(
            "https://thumb.wikimedia.org.attacker.invalid/a.jpg")
        self.assertIsNone(m.commons_candidate(obj,{"19008":example()}))

    def test_unrelated_commons_file_names_never_match_source_id(self):
        for name in [
            "File:NM 19008 - Nationalmuseum.tif",
            "File:Birds - Nationalmuseum - 19008a.tif",
            "File:Birds - Nationalmuseum - 99999.tif",
            "File:Nationalmuseum 19008.jpg",
        ]:
            obj=page()
            obj["title"]=name
            self.assertIsNone(m.commons_candidate(obj,{"19008":example()}))

    def test_host_spoofing_and_missing_file_licence_are_rejected(self):
        for key,value in [
           ("thumburl","https://upload.wikimedia.org.evil.test/picture.jpg"),
           ("descriptionurl","https://commons.wikimedia.org.evil.test/wiki/File:Foo.jpg"),
        ]:
            obj=page()
            obj["imageinfo"][0][key]=value
            self.assertIsNone(m.commons_candidate(obj,{"19008":example()}))
        obj=page()
        obj["imageinfo"][0]["thumburl"]=""
        self.assertIsNone(m.commons_candidate(obj,{"19008":example()}))

    def test_parallel_webp_is_real_and_hashed_without_image_fabrication(self):
        b=io.BytesIO()
        Image.new("RGB",(960,700),color=(10,20,30)).save(b,format="JPEG")
        raw=b.getvalue()
        found=m.commons_candidate(page(),{"19008":example()})
        row,blob,audit=m.acquire_one(found,downloader=lambda _:raw)
        self.assertEqual(audit["status"],"SOURCE_IMAGE_VALIDATED")
        self.assertEqual(row["museum_source"],"nationalmuseum")
        self.assertTrue(row["pixel_manifest_additive"])
        self.assertTrue(row["is_public_domain"])
        self.assertEqual(row["id"],10000019008)
        self.assertTrue(blob.startswith(b"RIFF"))
        self.assertLessEqual(len(blob),32000)
        self.assertEqual(row["thumbnail"], {"width":480,"height":350})
        self.assertEqual(audit["original_width"],960)
        self.assertEqual(audit["original_height"],700)
        self.assertEqual(audit["webp_width"],480)
        self.assertEqual(audit["webp_height"],350)

    def test_fake_image_is_not_admitted(self):
        found=m.commons_candidate(page(),{"19008":example()})
        row,blob,info=m.acquire_one(found,downloader=lambda _:b"not an image")
        self.assertIsNone(row)
        self.assertIsNone(blob)
        self.assertEqual(info["status"],"HOLD_IMAGE_ERROR")

    def test_discovery_source_pagination_and_bounded_target(self):
        def fake(_url):
            return {"query":{"pages":{"x":page()}}}
        x,pages=m.discover({"19008":example()},target=100,max_pages=1,fetch=fake)
        self.assertEqual(len(x),1)
        self.assertEqual(len(pages),1)
        self.assertEqual(x[0]["museum_native_id"],"19008")
        with self.assertRaises(ValueError):
            m.discover({"19008":example()},target=101,fetch=fake)

if __name__=="__main__":
    unittest.main()
