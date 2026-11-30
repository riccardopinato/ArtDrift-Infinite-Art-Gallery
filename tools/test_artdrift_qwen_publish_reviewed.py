#!/usr/bin/env python3
"""Promotion gate tests do not write user-facing sample copy to the app."""
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import tempfile
import unittest

import artdrift_qwen_pilot as pilot
import artdrift_qwen_repair_pass as repair
import artdrift_qwen_publish_reviewed as publisher


class PromotionGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, _ = pilot.inspect_manifest()
        cls.item = cls.manifest["artworks"][0]

    def _decision(self, verdict="APPROVE", source_ok=True, translations_ok=True):
        return {
            "source_key": self.item["source_key"],
            "decision": verdict,
            "reviewer": "Test-only reviewer",
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
            "review_evidence": "docs/TEST_ONLY_NOT_AN_APPROVAL.md",
            "source_fact_checked": source_ok,
            "six_locale_translation_checked": translations_ok,
        }

    def _fixtures(self, folder):
        original = {
            "schema_version": pilot.SCHEMA, "status": "REVIEW_PENDING",
            "source_key": self.item["source_key"],
            "source_fingerprint": pilot.source_fingerprint(self.item),
            "prompt_sha256": hashlib.sha256(
                pilot.prompt_for(self.item).encode("utf-8")).hexdigest(),
            "draft": repair.source_only_template(self.item),
        }
        pilot.atomic_json(pilot.record_path(folder, self.item), original)
        qa_path = folder / "offline_semantic_report.json"
        pilot.atomic_json(qa_path, {
            "mode": "OFFLINE", "recordCount": 100, "comparisonCount": 500,
            "certification": "NOT_CERTIFIED",
            "semanticModelActuallyUsed": False,
        })
        return qa_path

    def test_promotion_rejects_unreviewed_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            qa = self._fixtures(folder)
            decisions = folder / "decisions.json"
            pilot.atomic_json(decisions, [self._decision(
                source_ok=False, translations_ok=True)])
            with self.assertRaises(ValueError):
                publisher.promote(self.manifest, folder, decisions, qa)
            pilot.atomic_json(decisions, [self._decision(verdict="HOLD")])
            with self.assertRaises(ValueError):
                publisher.promote(self.manifest, folder, decisions, qa)

    def test_approved_pack_has_native_id_and_exact_locale_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            qa = self._fixtures(folder)
            decisions = folder / "decisions.json"
            pilot.atomic_json(decisions, [self._decision()])
            result = publisher.promote(self.manifest, folder, decisions, qa)
            self.assertEqual(len(result["records"]), 1)
            self.assertEqual(result["records"][0]["sourceKey"],
                             self.item["source_key"])
            self.assertEqual(set(result["records"][0]["locales"]),
                             set(pilot.LOCALES))
            self.assertEqual(result["reviewMode"], "CURATED_MANUAL")

    def test_semantic_review_is_not_forged_from_missing_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            qa = self._fixtures(folder)
            decisions = folder / "decisions.json"
            pilot.atomic_json(decisions, [self._decision()])
            pilot.atomic_json(qa, {
                "mode": "OFFLINE", "recordCount": 51,
                "comparisonCount": 255,
                "certification": "NOT_CERTIFIED",
                "semanticModelActuallyUsed": False,
            })
            with self.assertRaises(ValueError):
                publisher.promote(self.manifest, folder, decisions, qa)


if __name__ == "__main__":
    unittest.main()
