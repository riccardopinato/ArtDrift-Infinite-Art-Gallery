"""Rights-first policy triage tests: an institution-wide statement is not a photo licence."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parent))
from artdrift_fasttrack4_wave1b_policy import triage

ROOT = Path(__file__).resolve().parents[1]
def fixture():
    queue = json.loads((ROOT / "docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json").read_text())
    policy = json.loads((ROOT / "docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1B_PROVIDER_MEDIA_POLICY_20261201.json").read_text())
    return queue, policy

class PolicyTests(unittest.TestCase):
    def test_exact_fifty_two_all_still_hold(self):
        q,p = fixture()
        result = triage(q,p)
        self.assertEqual(result["reviewed"], 52)
        self.assertEqual(result["distinct_museums"], 16)
        self.assertEqual(result["policy_bucket_counts"],
                         {"MUSEUM_MEDIA_NONCOMMERCIAL_ONLY":20,
                          "MUSEUM_MEDIA_PERMISSION_REVIEW":9,
                          "INDIVIDUAL_OPEN_CONTENT_CHECK":4,
                          "CONDITIONAL_PUBLIC_DOMAIN_REUSE_CHECK":4,
                          "POLICY_NOT_RESEARCHED":15})
        self.assertEqual(result["per_image_reuse_approved"], 0)
        self.assertTrue(all(not r["photo_rights_confirmed_for_this_work"]
                            and r["admission_status"].startswith("HOLD")
                            for r in result["records"]))

    def test_unknown_policy_cannot_be_turned_into_cc0(self):
        q,p = fixture()
        p["policy_records"][0]["state"] = "PUBLICATION_APPROVED"
        with self.assertRaisesRegex(ValueError, "Invalid rights"):
            triage(q,p)

    def test_source_promotion_is_rejected(self):
        q,p = fixture()
        q["review_items"][0]["individual_photo_commercial_rights_verified"] = True
        with self.assertRaisesRegex(ValueError, "modified or auto-approved"):
            triage(q,p)

    def test_policy_duplicate_and_fake_url_rejected(self):
        q,p = fixture()
        p["policy_records"][1]["museum"] = p["policy_records"][0]["museum"]
        with self.assertRaisesRegex(ValueError, "Duplicate museum"):
            triage(q,p)
        q,p = fixture()
        p["policy_records"][0]["source_url"] = "http://example.test"
        with self.assertRaisesRegex(ValueError, "Invalid rights"):
            triage(q,p)

    def test_pure_deterministic(self):
        q,p = fixture()
        frozen=copy.deepcopy((q,p))
        self.assertEqual(triage(q,p),triage(q,p))
        self.assertEqual((q,p),frozen)

if __name__=="__main__":
    unittest.main()
