"""Offline integrity tests of 50-museum research artifact consolidation."""
import json
from pathlib import Path
import tempfile
import unittest

import artdrift_museum50_source_reconcile as m


class MuseumReportTests(unittest.TestCase):
    def evidence(self, root, museum, ids, *, approved=False):
        rows = [{
            "source_id": "commons:" + str(n),
            "status": "HOLD_MUSEUM_ID_AND_IMAGE",
            "image_pixels_verified": False,
            "museum_object_crosschecked": False,
            "commercial_release_approved": approved,
        } for n in ids]
        obj = {
            "schema": "artdrift.multi_museum.discovery.v1",
            "museum_key": museum,
            "museum_name_claim": museum,
            "candidate_count": len(rows),
            "app_visible_artworks_added": 0,
            "licensed_images_downloaded": 0,
            "candidates": rows,
        }
        p = root / (museum + "_hold_candidates.json")
        p.write_text(json.dumps(obj))

    def test_duplicates_between_museums_never_expand_unique_work_count(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.evidence(root, "prado_madrid", [10, 11])
            self.evidence(root, "louvre_paris", [10, 12])
            x = m.reconcile(root, require_all=False)
            self.assertEqual(x["total_source_file_candidates_before_cross_museum_dedup"], 4)
            self.assertEqual(x["globally_unique_commons_file_ids"], 3)
            self.assertEqual(x["same_file_in_multiple_museum_categories"], 1)
            self.assertEqual(x["app_visible_artworks_integrated"], 0)

    def test_holds_or_missing_museums_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.evidence(root,"louvre_paris",[10])
            with self.assertRaises(ValueError):
                m.reconcile(root,require_all=True)
            self.evidence(root,"prado_madrid",[11],approved=True)
            with self.assertRaises(ValueError):
                m.reconcile(root,require_all=False)


if __name__=="__main__":
    unittest.main()
