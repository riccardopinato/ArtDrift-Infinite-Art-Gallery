#!/usr/bin/env python3
"""Read-only Art-only Fast Track 4.1 regression vectors."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import artdrift_fasttrack4_delta_adapter as adapter


class ArtAdapterTests(unittest.TestCase):
    def test_exact_100_real_walters_source_ids(self):
        original=(ROOT / "assets/gallery/editorial_walters_6lang.json").read_bytes()
        rows=adapter.records()
        self.assertEqual(len(rows),100)
        self.assertEqual(len({r["id"] for r in rows}),100)
        self.assertEqual(set(rows[0]["locales"]),set(adapter.LANGS))
        self.assertEqual(
            (ROOT / "assets/gallery/editorial_walters_6lang.json").read_bytes(),original)
        self.assertFalse(any(r["approvedForRuntime"] for r in rows))

    def test_source_key_preserved(self):
        row=adapter.records()[0]
        self.assertTrue(row["canonical"]["sourceKey"].startswith("walters:"))
        self.assertEqual(row["rights"]["imageRightsCertifiedByAdapter"], False)

    def test_localized_copy_changes_only_one_digest(self):
        if not (ROOT / 'build/fasttrack4_core/capability/fasttrack4/fasttrack4_engine.py').is_file():
            self.skipTest('Core module is tested by the separately pinned source-only workflow')
        sys.path.insert(0, str(ROOT / "build/fasttrack4_core/capability/fasttrack4"))
        from fasttrack4_engine import inventory,plan
        base=adapter.records()[0]
        modified=copy.deepcopy(base)
        modified["locales"]["fr"]["short"] += " Complément éditorial."
        delta=plan(inventory([base]),inventory([modified]))
        self.assertEqual([x["locale"] for x in delta["affected"]],["fr"])
        self.assertEqual(delta["reused"],5)

    def test_source_fingerprint_change_requires_all_locales_qa(self):
        if not (ROOT / 'build/fasttrack4_core/capability/fasttrack4/fasttrack4_engine.py').is_file():
            self.skipTest('Core module is tested by the separately pinned source-only workflow')
        sys.path.insert(0, str(ROOT / "build/fasttrack4_core/capability/fasttrack4"))
        from fasttrack4_engine import inventory,plan
        before=adapter.records()[0]
        modified=copy.deepcopy(before)
        modified["sourceRevision"]="0"*64
        delta=plan(inventory([before]),inventory([modified]))
        self.assertEqual(len(delta["affected"]),6)
        self.assertEqual({x["reason"] for x in delta["affected"]},
                         {"FACTS_OR_PROVENANCE_CHANGED"})

    def test_invalid_key_fails_closed(self):
        sample=json.loads((ROOT / "assets/gallery/editorial_walters_6lang.json").read_text(
            encoding="utf-8"))["records"][0]
        sample["sourceKey"]="../private"
        with self.assertRaises(ValueError):
            adapter.adapt(sample)


if __name__=="__main__":
    unittest.main()
