"""Belvedere inventory and Commons media checks must fail closed."""
import unittest
from artdrift_belvedere_verified_import import OBJECTS, convert, render, secure

class BelvedereImportTests(unittest.TestCase):
    def test_exact_published_inventory_and_expired_artist_copyright(self):
        self.assertEqual({x[0] for x in OBJECTS.values()}, {"912","5434","4402","10500"})
        self.assertTrue(all(x[4]<=1955 for x in OBJECTS.values()))
        self.assertTrue(all(secure(x[5],{"sammlung.belvedere.at"},"/objects/")
                            for x in OBJECTS.values()))

    def test_wrong_file_does_not_pass_museum_match(self):
        for title in OBJECTS:
            with self.assertRaises(ValueError):
                convert(title,{"pageid":123,"title":"File:Different.jpg",
                    "imageinfo":[{"extmetadata":{"LicenseShortName":{"value":"Public domain"}}}]})

    def test_nc_file_is_never_public_domain(self):
        for title in OBJECTS:
            with self.assertRaises(ValueError):
                convert(title,{"pageid":123,"title":title,"imageinfo":[{
                    "extmetadata":{"LicenseShortName":{"value":"CC BY-NC 4.0"},
                                   "Copyrighted":{"value":"True"}}}]})

    def test_non_bitmap_rejected(self):
        with self.assertRaises(Exception):
            render(b"not an image")

    def test_non_commons_hosts_rejected(self):
        self.assertFalse(secure("https://commons.wikimedia.org.attacker.test/wiki/File:x",
                                {"commons.wikimedia.org"},"/wiki/File:"))
        self.assertFalse(secure("http://commons.wikimedia.org/wiki/File:x",
                                {"commons.wikimedia.org"},"/wiki/File:"))

if __name__=="__main__":
    unittest.main()
