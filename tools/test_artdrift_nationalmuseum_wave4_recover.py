"""PDM image provenance checkpoint recovery never trusts stale media licence."""
import json
from pathlib import Path
import tempfile
import unittest

import artdrift_nationalmuseum_wave4_recover as m


class NationalmuseumWave4CheckpointTests(unittest.TestCase):
    def make_checkpoint(self):
        imageid=10_000_087_654
        entry={
            "source_id":"nationalmuseum:87654",
            "status":"SOURCE_IMAGE_VALIDATED",
            "commons_file":"File:Example - Nationalmuseum - 87654.tif",
            "official_lido_creation_latest_year":1860,
            "image_file_license":"Public Domain",
        }
        return {
            "schema":m.RIGHTS_SCHEMA,
            "source_repo_sha":m.SOURCE_SHA,
            "new_source_artwork_records":1,
            "verified_source_keys":["nationalmuseum:87654"],
            "image_sha256_by_id":{str(imageid):"a"*64},
            "source_image_audit":{
                "schema":m.SOURCE_SCHEMA,
                "source_commit":m.SOURCE_SHA,
                "verified_webp_paintings":1,
                "records":[entry],
            },
        }

    def test_strict_checkpoint_source_ids_and_sha(self):
        proof=self.make_checkpoint()
        self.assertEqual(len(m.vetted_checkpoint(proof,set())),1)
        with self.assertRaises(ValueError):
            m.vetted_checkpoint(proof,{"87654"})
        proof["image_sha256_by_id"].clear()
        with self.assertRaises(ValueError):
            m.vetted_checkpoint(proof,set())

    def test_reject_invalid_media_file_and_source_rights(self):
        for invalid in ("CC BY-NC 4.0","Copyrighted",None):
            proof=self.make_checkpoint()
            proof["source_image_audit"]["records"][0]["image_file_license"]=invalid
            with self.assertRaises((ValueError,AttributeError)):
                m.vetted_checkpoint(proof,set())
        proof=self.make_checkpoint()
        proof["source_image_audit"]["records"][0]["commons_file"]="File:Not-original"
        with self.assertRaises(ValueError):
            m.vetted_checkpoint(proof,set())

    def test_source_file_recheck_is_limited_and_explicit(self):
        requested=[]
        def fake(url):
            requested.append(url)
            return {"query":{"pages":{
                "3":{"title":"File:Example - Nationalmuseum - 87654.tif",
                     "pageid":3, "imageinfo":[{}]}
            }}}
        pages=m.source_pages_by_title(
            ["File:Example - Nationalmuseum - 87654.tif"],query=fake)
        self.assertEqual(len(pages),1)
        self.assertEqual(len(requested),1)
        self.assertIn("iiextmetadatafilter",requested[0])
        with self.assertRaises(ValueError):
            m.source_pages_by_title([],query=fake)
        with self.assertRaises(ValueError):
            m.source_pages_by_title(["File:Any"]*101,query=fake)


if __name__=="__main__":
    unittest.main()
