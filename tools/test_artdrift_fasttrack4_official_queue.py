"""Official review queue is a deterministic blocking queue, never art publication."""
from __future__ import annotations

import copy
import unittest

from artdrift_fasttrack4_official_queue import build_queue, HOLD


def source_fixture():
    commons = {"schema": "artdrift.fasttrack4.wave1.live_source_report.v1",
               "source_only": True, "records_audited": 100, "artworks_added": 0,
               "records": []}
    wiki = {"schema": "artdrift.fasttrack4.wave1.wikidata_crosswalk_hold.v1",
            "source_only": True, "source_file_count": 100,
            "app_artworks_added": 0, "museum_additions": 0, "records": []}
    for i in range(1,101):
        sid=f"commons:{i}"
        commons["records"].append({
            "source_id":sid, "file_title":f"File:Example{i}.jpg",
            "museum_category_claims":[{"museum_key":"museum_hint"}],
        })
        good=i in (1,2,3)
        wiki["records"].append({
            "source_id":sid,"source_only":True,
            "file_triage":"HOLD_RASTER_PD_CLAIM_NEEDS_OFFICIAL_OBJECT_AND_IMAGE_RIGHTS",
            "app_artwork_admitted":False,
            "official_museum_accession_verified":False,
            "commercial_image_rights_verified":False,
            "depicts_wikidata_hypotheses": [{
                "wikidata_item": "Q123" if i in (1,2) else "Q456",
                "title_hint": "A test painting",
                "wikidata_title_hint": "A test painting",
                "has_painting_instance_claim":good,
                "has_inventory_hint":good,"has_collection_hint":good,
                "wikidata_inventory_number_claims":["A.123"],
                "wikidata_collection_claims":["Q789"],
                "wikidata_artist_claims":[],
            }] if good else [],
        })
    return wiki, commons


class ReviewQueueTests(unittest.TestCase):
    def test_same_wikidata_item_merges_multiple_photos_not_artworks(self):
        wiki,commons=source_fixture()
        report=build_queue(wiki,commons)
        self.assertEqual(report["potential_painting_file_mentions"],3)
        self.assertEqual(report["distinct_painting_review_tasks"],2)
        self.assertEqual(report["cross_file_repeated_painting_qids"],1)
        self.assertEqual(report["new_app_artworks_added"],0)
        self.assertEqual(sorted(len(r["source_ids"]) for r in report["review_items"]),[1,2])
        self.assertTrue(all(x["admission_status"] == HOLD and
                            x["official_object_record_url"] is None and
                            x["individual_photo_commercial_rights_verified"] is False
                            for x in report["review_items"]))
        self.assertEqual(report,build_queue(wiki,commons))

    def test_individual_rights_gate_must_not_be_overridden(self):
        wiki,commons=source_fixture()
        wiki["records"][0]["commercial_image_rights_verified"]=True
        with self.assertRaisesRegex(ValueError,"rights gate bypass"):
            build_queue(wiki,commons)

    def test_contradictory_collection_across_photos_fails_closed(self):
        wiki,commons=source_fixture()
        wiki["records"][1]["depicts_wikidata_hypotheses"][0]["wikidata_collection_claims"]=["Q987"]
        with self.assertRaisesRegex(ValueError,"Contradictory"):
            build_queue(wiki,commons)

    def test_no_mutation(self):
        wiki,commons=source_fixture()
        old=copy.deepcopy((wiki,commons))
        build_queue(wiki,commons)
        self.assertEqual((wiki,commons),old)


if __name__ == "__main__":
    unittest.main()
