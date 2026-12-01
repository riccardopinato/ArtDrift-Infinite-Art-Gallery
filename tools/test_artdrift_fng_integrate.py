"""FNG painting pack no-fabrication, pre-1956 artist & exact WebP SHA tests."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
import artdrift_fng_integrate as f

def sample(root):
    for name in f.EXISTING:
        p=root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text("[]\n")
    count=root/f.COUNTS
    count.parent.mkdir(parents=True,exist_ok=True)
    count.write_text("const int fastTrackFngNetNewCount = 0;\n"
                     "const int fastTrackFngNewPinnedCount = 0;\n")
    staged=root/"staged"
    (staged/"thumbs").mkdir(parents=True)
    ident=11066322414
    source={"id":ident,"image_id":"","museum_source":"fng",
            "museum_native_id":"A I 291","source_identity":"fng:AI291",
            "museum_name":"Ateneum Art Museum, Helsinki",
            "title":"Painting title","artist_title":"Larson, Marcus",
            "date_display":"1857","artwork_type_title":"Painting",
            "is_public_domain":True,"pixel_manifest_additive":True,
            "rights_license":"CC0",
            "rights_evidence_url":"https://commons.wikimedia.org/wiki/File:Painting.jpg",
            "image_license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
            "remote_preview_url":"https://upload.wikimedia.org/wikipedia/commons/a/a0/painting.jpg",
            "remote_full_url":"https://upload.wikimedia.org/wikipedia/commons/a/a0/painting.jpg",
            "remote_museum_url":"https://commons.wikimedia.org/wiki/File:Painting.jpg",
            "bootstrap_asset":f"assets/museums/thumbs/fng_{ident}.webp"}
    b=BytesIO()
    Image.new("RGB",(350,300),(200,180,120)).save(b,format="WEBP")
    data=b.getvalue()
    (staged/"thumbs"/f"fng_{ident}.webp").write_bytes(data)
    proof={
        "source_id":"fng:AI291","status":"SOURCE_IMAGE_VALIDATED",
        "commons_pageid":66322414,
        "author_death_year":1864,"commons_license":"CC0",
        "commons_file_page":"https://commons.wikimedia.org/wiki/File:Painting.jpg",
        "webp_sha256":hashlib.sha256(data).hexdigest()}
    (staged/"fng_real_image_rights.json").write_text(json.dumps({
        "schema":"artdrift.fng.official_archive_commons_images.v1",
        "source_archive_commit":"8648d3ea559f559366cdefa041f933462ff5103c",
        "unique_official_accessions_crosschecked":17,
        "source_file_candidate_count":18,
        "image_verified_paintings":1,
        "app_publication":"HOLD_EXACT_IMAGE_QA_AND_IDENTITY_INTEGRATION",
        "records":[proof]}))
    (staged/"fng_verified_paintings.json").write_text(json.dumps([source]))
    return staged,source

class GenuineFNGIntegration(unittest.TestCase):
    def test_exact_license_source_id_and_original_image_protection(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            staged,record=sample(root)
            output=f.import_fng(root,staged)
            self.assertEqual(output["app_new_works"],1)
            self.assertEqual(output["new_museums"],1)
            self.assertEqual(json.loads((root/f.PACK).read_text())[0]["image_id"],"66322414")
            self.assertIn("Count = 1", (root/f.COUNTS).read_text())
            with self.assertRaises(ValueError):
                f.import_fng(root,staged)
    def test_wrong_artist_death_or_changed_file_sha_never_publishes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            staged,record=sample(root)
            data=json.loads((staged/"fng_real_image_rights.json").read_text())
            data["records"][0]["author_death_year"]=1962
            (staged/"fng_real_image_rights.json").write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                f.import_fng(root,staged)
            self.assertFalse((root/f.PACK).exists())
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            staged,record=sample(root)
            (staged/"thumbs"/"fng_11066322414.webp").write_bytes(b"RIFFfakeWEBP")
            with self.assertRaises(ValueError):
                f.import_fng(root,staged)

if __name__=="__main__":
    unittest.main()
