"""Wellcome official museum media rights, source and binary safety tests."""
import unittest
from unittest.mock import patch

from artdrift_wellcome_paintings import safe, license_of, work_year, is_painting, webp, convert

class WellcomeSafetyTests(unittest.TestCase):
    def test_explicit_commercially_compatible_media_license(self):
        for id,expected in [("pdm","Public Domain"),("cc0","CC0")]:
            kind,_=license_of({"thumbnail":{"url":"https://iiif.wellcomecollection.org/image/x/info.json",
              "license":{"id":id}}})
            self.assertEqual(kind,expected)
        for id in ["cc-by-nc","cc-by-nc-nd","copyright-not-cleared",""]:
            self.assertEqual(license_of({"thumbnail":{"license":{"id":id}}})[0],None)

    def test_nonpainting_or_recent_work_held(self):
        self.assertTrue(is_painting({"genres":[{"label":"Paintings"}]}))
        self.assertFalse(is_painting({"genres":[{"label":"Photographs"}]}))
        self.assertEqual(work_year({"production":[{"dates":[{"to":"1820-01-01"}]}]}),1820)
        self.assertIsNone(work_year({"production":[]}))

    def test_url_host_denial(self):
        self.assertFalse(safe("https://iiif.wellcomecollection.org.evil.test/image/a",
                              {"iiif.wellcomecollection.org"}))
        self.assertFalse(safe("http://api.wellcomecollection.org/catalogue/v2/images",
                              {"api.wellcomecollection.org"}))

    def test_fake_or_missing_license_prevents_download(self):
        with patch("artdrift_wellcome_paintings.json_source") as remote:
            with self.assertRaises(ValueError):
                convert({"id":"abcdefgh","source":{"id":"abcdefgh",
                  "title":"Painting"},"thumbnail":{"license":{"id":"cc-by-nc"}}})
            remote.assert_not_called()

    def test_invalid_pixel_data_held(self):
        with self.assertRaises(Exception):
            webp(b"not an image")

if __name__=="__main__":
    unittest.main()
