"""FNG official-source accession, CC0 file rights and real WebP image gates."""
import unittest
from io import BytesIO
from PIL import Image
import artdrift_fng_source_images as s

def source():
    return {"museum_key":"ateneum_helsinki",
            "museum_accession_candidate":"A I 291",
            "source_file_id":"commons:66322414",
            "commons_file_page":"https://commons.wikimedia.org/wiki/File:Painting.jpg",
            "original_image_source_url":"https://upload.wikimedia.org/wikipedia/commons/a/a0/painting.jpg"}
def facts():
    return {"inventory_number":"A I 291",
            "museum_file_claims":[{"commons_file_id":"commons:66322414",
                                   "source_accession":"A I 291",
                                   "museum_key":"ateneum_helsinki"}],
            "archival_object_records":[{"record_index":0,"id_exactly_verified":True,
                    "source_fields":{"title":["Original painting"],"creator":["Larson, Marcus"],
                                     "type":["artwork","maalaus"],"date":["1857"]}}]}
def commons():
    return {"pageid":66322414,"title":"File:Painting.jpg",
            "imageinfo":[{"url":"https://upload.wikimedia.org/wikipedia/commons/a/a0/painting.jpg",
            "thumburl":"https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a0/painting.jpg/480px-painting.jpg",
            "descriptionurl":"https://commons.wikimedia.org/wiki/File:Painting.jpg",
            "extmetadata":{"LicenseShortName":{"value":"CC0"},
                           "Copyrighted":{"value":"False"}}}]}
def bitmap():
    b=BytesIO()
    Image.new("RGB",(480,340),(120,80,40)).save(b,format="JPEG")
    return b.getvalue()

class FNGSourceImageTests(unittest.TestCase):
    def test_exact_archival_source_id_painting_and_artist_death(self):
        v,status=s.official_facts(facts(),source())
        self.assertEqual(status,"ARCHIVE_OBJECT_SOURCE_MATCHED")
        self.assertEqual(v["artist_death"],1864)
        self.assertEqual(v["date"],"1857")
        bad=facts();bad["archival_object_records"][0]["source_fields"]["type"]=["drawing"]
        self.assertIsNone(s.official_facts(bad,source())[0])
    def test_precise_media_license_page_and_allowed_host(self):
        self.assertIsNotNone(s.source_page(commons(),source()))
        fake=commons();fake["imageinfo"][0]["extmetadata"]["LicenseShortName"]["value"]="CC BY-NC 4.0"
        self.assertIsNone(s.source_page(fake,source()))
        fake=commons();fake["imageinfo"][0]["thumburl"]="https://thumb.wikimedia.org.evil.test/painting.jpg"
        self.assertIsNone(s.source_page(fake,source()))
    def test_actual_decoded_webp_and_fingerprints_not_image_guesses(self):
        row,blob,proof=s.one((facts(),source(),commons()),fetch=lambda _:bitmap())
        self.assertEqual(proof["status"],"SOURCE_IMAGE_VALIDATED")
        self.assertEqual(row["museum_source"],"fng")
        self.assertEqual(row["id"],11066322414)
        self.assertLessEqual(len(blob),32000)
        with Image.open(BytesIO(blob)) as p:self.assertEqual(p.format,"WEBP")
        self.assertTrue(row["pixel_manifest_additive"])
    def test_incomplete_artist_rights_and_fake_bytes_hold(self):
        f=facts();f["archival_object_records"][0]["source_fields"]["creator"]=["Living painter"]
        self.assertIsNone(s.one((f,source(),commons()),fetch=lambda _:bitmap())[0])
        self.assertEqual(s.one((facts(),source(),commons()),fetch=lambda _:b"not a photo")[2]["status"],
                         "HOLD_IMAGE_ERROR")

if __name__=="__main__":
    unittest.main()
