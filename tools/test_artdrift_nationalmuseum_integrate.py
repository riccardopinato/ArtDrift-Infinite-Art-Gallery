"""Safe source-to-image import: no accidental publication or missing hashes."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import artdrift_nationalmuseum_integrate as m


class NationalmuseumIntegrationTests(unittest.TestCase):
    def fixture(self,root):
        for path in m.EXISTING:
            file=root/path
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_text("[]\n")
        count=root/m.COUNTS
        count.parent.mkdir(parents=True,exist_ok=True)
        count.write_text("const int fastTrackNationalmuseumNetNewCount = 0;\n"
             "const int fastTrackNationalmuseumNewPinnedCount = 0;\n")
        staged=root/"staged"
        (staged/"thumbs").mkdir(parents=True)
        id=10000019008
        blob=b"RIFF"+b"0000"+b"WEBP"+b"genuine"+b"q"*350
        (staged/"thumbs"/f"nationalmuseum_{id}.webp").write_bytes(blob)
        source={
            "id":id,"museum_source":"nationalmuseum","museum_native_id":"19008",
            "source_identity":"nationalmuseum:19008",
            "museum_name":"Nationalmuseum, Stockholm","title":"Birds",
            "pixel_manifest_additive":True,"artwork_type_title":"Painting",
            "is_public_domain":True,"rights_license":"Public Domain",
            "rights_evidence_url":"https://commons.wikimedia.org/wiki/File:Birds_-_Nationalmuseum_-_19008.tif",
            "remote_museum_url":"https://commons.wikimedia.org/wiki/File:Birds_-_Nationalmuseum_-_19008.tif",
            "remote_preview_url":"https://upload.wikimedia.org/wikipedia/commons/thumb/a/a/bird.jpg",
            "remote_full_url":"https://upload.wikimedia.org/wikipedia/commons/thumb/a/a/bird.jpg",
            "bootstrap_asset":f"assets/museums/thumbs/nationalmuseum_{id}.webp"
        }
        report={
            "schema":"artdrift.nationalmuseum.lido_commons_verified.v1",
            "source_commit":m.SHA,"source_archive_sha256":"a"*64,
            "verified_webp_paintings":1,
            "records":[{
                "source_id":"nationalmuseum:19008",
                "status":"SOURCE_IMAGE_VALIDATED",
                "official_lido_creation_latest_year":1820,
                "official_lido_sha256":"a"*64,
                "image_file_license":"Public Domain",
                "image_license_evidence":source["rights_evidence_url"],
                "commons_pageid":123,
                "webp_sha256":hashlib.sha256(blob).hexdigest()
            }]
        }
        (staged/"nationalmuseum_verified_paintings.json").write_text(json.dumps([source]))
        (staged/"nationalmuseum_source_image_audit.json").write_text(json.dumps(report))
        return staged,source

    def test_exact_pdm_image_hash_admitted(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            staged,record=self.fixture(root)
            output=m.import_verified(root,staged)
            self.assertEqual(output["integrated"],1)
            self.assertEqual(json.loads((root/m.SOURCE).read_text())[0]["id"],record["id"])
            self.assertIn("Count = 1", (root/m.COUNTS).read_text())

    def test_broken_hash_is_never_integrated(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            staged,record=self.fixture(root)
            (staged/"thumbs"/f"nationalmuseum_{record['id']}.webp").write_bytes(b"evil")
            with self.assertRaises(ValueError):
                m.import_verified(root,staged)
            self.assertFalse((root/m.SOURCE).exists())

    def test_museum_record_id_existing_duplicate_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            staged,record=self.fixture(root)
            (root/m.EXISTING[1]).write_text(json.dumps([record]))
            with self.assertRaises(ValueError):
                m.import_verified(root,staged)

if __name__=="__main__":
    unittest.main()
