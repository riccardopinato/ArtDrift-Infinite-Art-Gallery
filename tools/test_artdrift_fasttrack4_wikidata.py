"""Wikidata crosswalk never grants source rights or a museum accession."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from artdrift_fasttrack4_wikidata import run_shard, consolidate, claim_values


def sample_input():
    rows = []
    for i in range(1,101):
        rows.append({
            "source_id": f"commons:{i}",
            "file_triage": "HOLD_RASTER_PD_CLAIM_NEEDS_OFFICIAL_OBJECT_AND_IMAGE_RIGHTS",
            "mediainfo_hints": {"P180": ["Q12345"] if i in (1, 2) else ["Q45678"]
                                if i==3 else [], "P195": [], "P217": []},
            "admission_status": "HOLD_OFFICIAL_MUSEUM_ACCESSION_ARTIST_RIGHTS_AND_IMAGE_PIXELS",
            "app_artwork_admitted": False, "commercial_reuse_approved": False,
        })
    return {"schema": "artdrift.fasttrack4.wave1.live_source_report.v1",
            "source_only": True, "records_audited": 100,
            "artworks_added": 0, "museums_added": 0, "records": rows}


def mock_fetch(_args):
    return {"entities": {
        "Q12345": {
            "labels": {"en": {"value": "A painting clue"}},
            "claims": {
                "P31": [{"mainsnak": {"snaktype": "value", "datavalue": {
                    "value": {"id": "Q3305213"}}}}],
                "P217": [{"mainsnak": {"snaktype": "value", "datavalue": {
                    "value": "123/45"}}}],
                "P195": [{"mainsnak": {"snaktype": "value", "datavalue": {
                    "value": {"id": "Q999"}}}}],
            },
        },
        "Q45678": {"claims": {}},
    }}, "aa"*32


class WikidataCrosswalkTests(unittest.TestCase):
    def test_artwork_object_claim_stays_unverified(self):
        d = run_shard(sample_input(), 0, get=mock_fetch)
        self.assertEqual(len(d["records"]), 25)
        self.assertEqual(d["queried_wikidata_ids"], 2)
        row = d["records"][0]
        self.assertTrue(row["depicts_wikidata_hypotheses"][0]["has_painting_instance_claim"])
        self.assertTrue(row["depicts_wikidata_hypotheses"][0]["has_inventory_hint"])
        self.assertFalse(row["official_museum_accession_verified"])
        self.assertFalse(row["commercial_image_rights_verified"])
        self.assertEqual(d["app_artworks_added"], 0)

    def test_service_unavailable_marks_individual_hold(self):
        def blocked(_): raise OSError("Unreachable")
        d=run_shard(sample_input(), 0, get=blocked)
        self.assertTrue(d["lookup_failed"])
        self.assertTrue(d["records"][0]["depicts_wikidata_hypotheses"][0]["lookup_status"].startswith("HOLD_"))
        self.assertFalse(d["records"][0]["app_artwork_admitted"])

    def test_cross_shard_repeated_depicts_flagged_not_removed(self):
        src=sample_input()
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            for i in range(4):
                sh=run_shard(src,i,get=mock_fetch)
                (path/f"wikidata_shard_{i}.json").write_text(json.dumps(sh))
            result=consolidate(path,src)
            self.assertEqual(result["source_file_count"], 100)
            self.assertEqual(result["app_artworks_added"], 0)
            self.assertEqual(result["potential_repeated_depicted_items"][0]["source_ids"],
                             ["commons:1","commons:2"])
            broken=json.loads((path/"wikidata_shard_2.json").read_text())
            broken["records"][0]["official_museum_accession_verified"]=True
            (path/"wikidata_shard_2.json").write_text(json.dumps(broken))
            with self.assertRaisesRegex(ValueError, "incorrectly admitted"):
                consolidate(path,src)

    def test_nonqid_museum_claims_rejected(self):
        entity={"claims":{"P195":[{"mainsnak":{"snaktype":"value","datavalue":{"value":"random"}}}]}}
        self.assertEqual(claim_values(entity,"P195"),[])


if __name__=="__main__":
    unittest.main()
