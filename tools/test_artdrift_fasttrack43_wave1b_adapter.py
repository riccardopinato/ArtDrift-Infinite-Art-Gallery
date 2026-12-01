"""Fast Track 4.3 Art Drift consumer: 100 genuine texts and 52 rights HOLD."""
from __future__ import annotations
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).parent))
from artdrift_fasttrack43_wave1b_adapter import (
    BASE_ORIGIN_SHA, prepare, rights_snapshot, walters_normalized,
)

ROOT=Path(__file__).resolve().parents[1]
A=ROOT/"assets/gallery/editorial_walters_6lang.json"
Q=ROOT/"docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json"
P=ROOT/"docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1B_PROVIDER_MEDIA_POLICY_20261201.json"
E=ROOT/"docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1B_OFFICIAL_RESEARCH_20261201.json"

def review_fixture():
    return (json.loads(Q.read_text()),json.loads(P.read_text()),
            json.loads(E.read_text()))

HAS_PINNED_CORE = importlib.util.find_spec("fasttrack43_real_source_pilot") is not None

class Art43Tests(unittest.TestCase):
    @unittest.skipUnless(HAS_PINNED_CORE, "Pinned App Factory Core only available in dedicated Fast Track 4.3 job")
    def test_exact_published_editorial_100x6_staged_only(self):
        rows, rights, report=prepare(A,Q,P,E,source_commit=BASE_ORIGIN_SHA,
                                    variant="baseline")
        self.assertEqual(len(rows),100)
        self.assertEqual(report["editorialLocaleSlots"],600)
        self.assertEqual(report["rightsReviewCandidateCount"],52)
        self.assertEqual(rights["distinctMuseumCount"],16)
        self.assertEqual(rights["appArtworksPublished"],0)
        self.assertFalse(report["runtimePublished"])
        self.assertTrue(all(not r["approvedForRuntime"] for r in rows))

    @unittest.skipUnless(HAS_PINNED_CORE, "Pinned App Factory Core only available in dedicated Fast Track 4.3 job")
    def test_italian_demo_edit_changes_one_source_locale(self):
        data=json.loads(A.read_text())
        old=walters_normalized(data,source_commit=BASE_ORIGIN_SHA,variant="baseline")
        new=walters_normalized(data,source_commit=BASE_ORIGIN_SHA,
                               variant="one-italian-demo-edit")
        changed=[(a["id"],lang) for a,b in zip(old,new)
                 for lang in a["locales"] if a["locales"][lang] != b["locales"][lang]]
        self.assertEqual(len(changed),1)
        self.assertEqual(changed[0][1],"it")
        self.assertFalse(new[0]["approvedForRuntime"])

    def test_52_queue_is_all_hold(self):
        q,p,e=review_fixture()
        original=copy.deepcopy((q,p,e))
        result=rights_snapshot(q,p,e)
        self.assertEqual(result["candidateCount"],52)
        self.assertEqual(result["individualImagesCertified"],0)
        self.assertEqual(len({r["dependencySha256"] for r in result["records"]}),52)
        self.assertTrue(all(r["reviewStatus"].startswith("HOLD")
                            for r in result["records"]))
        self.assertEqual((q,p,e),original)

    def test_mutated_rights_gate_blocks(self):
        q,p,e=review_fixture()
        q["review_items"][0]["individual_photo_commercial_rights_verified"]=True
        with self.assertRaisesRegex(ValueError,"SOURCE_HOLD_PROMOTION"):
            rights_snapshot(q,p,e)
        q,p,e=review_fixture()
        e["records"][0]["individual_photo_license_verified"]=True
        with self.assertRaisesRegex(ValueError,"PRIORITY_REVIEW_IMAGE_NOT_CLEARED"):
            rights_snapshot(q,p,e)

    def test_policy_change_affects_only_matching_museum_hashes(self):
        q,p,e=review_fixture()
        prior=rights_snapshot(q,p,e)
        p["policy_records"][0]["reason"]+=" Additional evidence pending."
        after=rights_snapshot(q,p,e)
        changed={a["wikidataItem"] for a,b in
                 zip(prior["records"],after["records"])
                 if a["dependencySha256"]!=b["dependencySha256"]}
        museum=p["policy_records"][0]["museum"]
        self.assertEqual(changed,{r["wikidataItem"] for r in prior["records"]
                                   if r["museum"]==museum})

    def test_missing_policy_and_fake_origin_rejected(self):
        q,p,e=review_fixture()
        p["policy_records"].pop()
        with self.assertRaisesRegex(ValueError,"DUPLICATE_MUSEUM_POLICY"):
            rights_snapshot(q,p,e)
        with self.assertRaisesRegex(ValueError,"EDITORIAL_BASELINE"):
            walters_normalized(json.loads(A.read_text()),
                               source_commit="0"*40,variant="baseline")

if __name__=="__main__":
    unittest.main()
