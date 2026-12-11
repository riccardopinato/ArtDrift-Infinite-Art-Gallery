"""Finnish museum Commons source file permissions are discovery HOLD only."""
import unittest
import artdrift_finnish_museums_probe as m

def entry(name="File:Example - A II 1444 - Finnish National Gallery.jpg",license_="CC0"):
    return {"title":name,"pageid":123,"imageinfo":[{
        "descriptionurl":"https://commons.wikimedia.org/wiki/File:Example_-_A_II_1444_-_Finnish_National_Gallery.jpg",
        "thumburl":"https://thumb.wikimedia.org/wikipedia/commons/thumb/a/b/file.jpg/480px-file.jpg",
        "url":"https://upload.wikimedia.org/wikipedia/commons/a/b/file.jpg",
        "extmetadata":{"LicenseShortName":{"value":license_},
                       "Copyrighted":{"value":"False"}}}]}

class SourceRights(unittest.TestCase):
    def test_strict_museum_file_identity_and_license(self):
        obj=m.candidate(entry(),"Ateneum","ateneum_helsinki")
        self.assertEqual(obj["museum_accession_candidate"],"A II 1444")
        self.assertFalse(obj["commercial_release_approved"])
        self.assertFalse(obj["museum_record_verified"])
        self.assertIsNone(m.candidate(entry(license_="CC BY-NC 4.0"),"Ateneum","ateneum_helsinki"))
        self.assertIsNone(m.candidate(entry(name="File:No_museum_source.jpg"),"Ateneum","ateneum_helsinki"))
    def test_accession_extension_and_file_rights_are_exact(self):
        for suffix in ('jpg', 'jpeg', 'png'):
            obj=m.candidate(entry(name='File:Painting - A II 1444 - Finnish National Gallery.'+suffix),
                            'Ateneum','ateneum_helsinki')
            self.assertIsNotNone(obj)
            self.assertEqual(obj['museum_accession_candidate'],'A II 1444')
        self.assertIsNone(m.candidate(entry(name='File:Painting - A II 1444 - Finnish National Galleryxjpg'),
                                      'Ateneum','ateneum_helsinki'))

    def test_untrusted_web_images_never_become_source_candidates(self):
        e=entry()
        e["imageinfo"][0]["thumburl"]="https://thumb.wikimedia.org.attacker.test/evil.jpg"
        self.assertIsNone(m.candidate(e,"Ateneum","ateneum_helsinki"))
    def test_a_real_bounded_two_museum_matrix(self):
        self.assertEqual(len(m.MUSEUMS),2)
        def fake(_url):
            return {"query":{"pages":{"one":entry()}}}
        x=m.gather("sinebrychoff_helsinki",pages=1,request=fake)
        self.assertEqual(x["license_matched_file_candidates"],1)
        self.assertEqual(x["app_visible_artworks_added"],0)
        self.assertTrue(x["candidates"][0]["status"].startswith("HOLD_"))
        with self.assertRaises(ValueError):
            m.gather("ateneum_helsinki",target=101,request=fake)

if __name__=="__main__":
    unittest.main()
