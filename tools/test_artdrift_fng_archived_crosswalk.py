"""No archived metadata alone can certify commercial image publication."""
import json
from pathlib import Path
import tempfile
import unittest
import artdrift_fng_archived_crosswalk as f

def record(acc, ident):
    return {"museum_accession_candidate":acc,
            "source_file_id":"commons:"+str(ident),
            "status":"HOLD_OFFICIAL_MUSEUM_OBJECT_ID_AUTHOR_COPYRIGHT_AND_IMAGE_PIXELS",
            "commercial_release_approved":False}

class FNGCrosswalk(unittest.TestCase):
    def test_exact_fng_accession_match_not_commercial_approval(self):
        src={"ateneum_helsinki":[record("A II 1444",1)],
             "sinebrychoff_helsinki":[record("A II 782-8",2)]}
        mirror={"response":{"objects":[
            {"id":"m1","inventory_number":"A II 1444","artist":"Painter"},
            {"id":"m2","inventory_number":"A II 782:8","artist":"Painter"}]}}
        report=f.crosswalk(mirror,src)
        self.assertEqual(report["accession_keys_matched"],2)
        self.assertEqual(report["app_visible_artworks_added"],0)
        self.assertFalse(report["image_rights_certified"])
    def test_both_museums_and_hold_required(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for name in sorted(f.MUSEUMS):
                (root/(name+".json")).write_text(json.dumps({
                    "schema":"artdrift.fng_commons_source_only.v1",
                    "museum_key":name,"app_visible_artworks_added":0,
                    "candidates":[record("A II 1444",1)]}))
            self.assertEqual(len(f.candidates(root)),2)
            doc=json.loads((root/"ateneum_helsinki.json").read_text())
            doc["candidates"][0]["commercial_release_approved"]=True
            (root/"ateneum_helsinki.json").write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                f.candidates(root)

if __name__=="__main__":
    unittest.main()
