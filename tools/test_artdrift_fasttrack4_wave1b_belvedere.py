"""Belvedere official metadata can confirm object identity, never auto-grant media CC0."""
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parent))
import artdrift_fasttrack4_wave1b_belvedere as probe

ROOT=Path(__file__).resolve().parents[1]
class BelvedereTests(unittest.TestCase):
    def test_cc0_policy_not_per_image_rights(self):
        html='<html>Washerwomen on the Nile inventory 6051 Creative Commons CC0 download</html>'
        row=probe.evidence(html,"6051","Washerwomen on the Nile")
        self.assertTrue(row["inventory_token_present"])
        self.assertTrue(row["cc0_token_in_page"])
        self.assertFalse(row["individual_CC0_image_rights_verified"])
        self.assertFalse(row["image_downloaded"])

    def test_cannot_infer_identity_from_unguarded_policy(self):
        row=probe.evidence('<html>CC0 for some works</html>',"6051","Washerwomen on the Nile")
        self.assertFalse(row["inventory_token_present"])
        self.assertFalse(row["any_candidate_title_present"])

    def test_both_candidates_are_source_only(self):
        queue=json.loads((ROOT/"docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json").read_text())
        with patch.object(probe,"get",return_value=(b'<html>Washerwomen on the Nile 6051 CC0</html>',
                                                   "https://sammlung.belvedere.at/objects/4801")):
            out=probe.run(queue)
        self.assertEqual(out["official_hypotheses_probed"],2)
        self.assertEqual(out["licensed_photographs"],0)
        self.assertEqual(out["app_artworks_added"],0)
        self.assertTrue(all(not r["individual_CC0_image_rights_verified"] for r in out["results"]))

    def test_wrong_work_accession_blocks(self):
        queue=json.loads((ROOT/"docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json").read_text())
        next(r for r in queue["review_items"] if r["wikidata_item"]=="Q28005530")["inventory_number_hints"]=["OTHER"]
        with self.assertRaisesRegex(ValueError,"Incorrect accession"):
            probe.run(queue)

if __name__=="__main__":
    unittest.main()
