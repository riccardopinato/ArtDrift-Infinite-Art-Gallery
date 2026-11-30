"""Detroit import must fail closed on wrong rights, forged source identity or pixels."""
import unittest
from unittest.mock import patch
from io import BytesIO

from artdrift_detroit_verified_import import (
    OBJECTS, convert_one, approved_url, render,
)

class DetroitImportSafety(unittest.TestCase):
    def test_exact_four_official_objects(self):
        self.assertEqual(len(OBJECTS),4)
        self.assertEqual(len({x[0] for x in OBJECTS.values()}),4)
        self.assertTrue(all(x[4]<=1955 for x in OBJECTS.values()))
        self.assertTrue(all(approved_url(x[5],{"dia.org"},"/collection/")
                            for x in OBJECTS.values()))

    def test_category_license_does_not_override_page_identity(self):
        for pageid in OBJECTS:
            with self.assertRaises(ValueError):
                convert_one(pageid,{"pageid":pageid+1,
                    "title":OBJECTS[pageid][-1],
                    "imageinfo":[{"extmetadata":{"LicenseShortName":{"value":"Public domain"}}}]})

    def test_unlicensed_files_are_held_before_download(self):
        pageid=next(iter(OBJECTS))
        page={"pageid":pageid,"title":OBJECTS[pageid][-1],
              "imageinfo":[{"extmetadata":{
                  "LicenseShortName":{"value":"CC BY-NC 4.0"},
                  "Copyrighted":{"value":"True"}}}]}
        with self.assertRaises(ValueError):
            convert_one(pageid,page)

    def test_non_images_not_rendered(self):
        with self.assertRaises(Exception):
            render(b"not an image")

    def test_host_allowlist(self):
        self.assertFalse(approved_url("https://commons.wikimedia.org.evil.test/a",{"commons.wikimedia.org"}))
        self.assertFalse(approved_url("http://commons.wikimedia.org/a",{"commons.wikimedia.org"}))

if __name__=="__main__":
    unittest.main()
