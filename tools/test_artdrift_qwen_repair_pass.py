#!/usr/bin/env python3
"""Offline tests: these never claim source/translation semantic certification."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import artdrift_qwen_pilot as pilot
import artdrift_qwen_repair_pass as repair


class QwenRepairTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, _ = pilot.inspect_manifest()
        cls.first = cls.manifest["artworks"][0]

    def test_safe_metadata_templates_are_valid_for_all_100(self):
        for item in self.manifest["artworks"]:
            with self.subTest(id=item["source_key"]):
                draft = repair.source_only_template(item)
                self.assertEqual(pilot.validate_draft(item, draft), [])
                self.assertEqual(set(draft["locales"]), set(pilot.LOCALES))
                self.assertEqual(draft["classification"]["artwork_type"],
                                 item["source_record"]["artwork_type_title"])
                self.assertEqual(draft["classification"]["medium"],
                                 item["source_record"]["medium_display"])

    def test_repair_prompt_has_literal_source_with_no_prior_invented_copy(self):
        item = self.first
        prompt = repair.repair_prompt(item, ["UNSUPPORTED_NUMBER_es_short"], attempt=1)
        self.assertIn(item["source_record"]["title"], prompt)
        self.assertIn(item["source_record"]["date_display"], prompt)
        self.assertIn("UNSUPPORTED_NUMBER_es_short", prompt)
        self.assertNotIn("DO NOT REPEAT THIS UNSUPPORTED STRING", prompt)

    def test_model_repair_pass_does_not_change_source_metadata(self):
        item = self.first
        draft = repair.source_only_template(item)
        malicious = dict(draft)
        malicious["classification"] = {"artwork_type": "Imaginary fresco",
                                       "medium": "unverified gold leaf"}
        old = {"schema_version": pilot.SCHEMA, "status": "HOLD",
               "draft": {"classification": {}, "locales": {}}}
        with patch.object(pilot, "ollama_generate", return_value=(malicious, {"elapsed_ms": 5})):
            result = repair.repair_record(item, old, ["CLASSIFICATION_SOURCE_MISMATCH"],
                                          retries=1)
        self.assertEqual(result["repair"]["method"], "QWEN_REGENERATED")
        self.assertEqual(result["draft"]["classification"],
                         draft["classification"])
        self.assertEqual(result["status"], "REVIEW_PENDING")
        self.assertFalse(result["editorial_semantic_verified"])
        self.assertFalse(result["integrated_into_app"])

    def test_bad_model_output_triggers_honestly_named_metadata_fallback(self):
        item = self.first
        old = {"schema_version": pilot.SCHEMA, "status": "HOLD",
               "draft": {"classification": {}, "locales": {}}}
        with patch.object(pilot, "ollama_generate", side_effect=ValueError("broken response")):
            result = repair.repair_record(item, old, ["INVALID_TOP_LEVEL_SCHEMA"],
                                          retries=1)
        self.assertEqual(result["repair"]["method"], "SOURCE_METADATA_TEMPLATE_NOT_QWEN")
        self.assertEqual(result["status"], "REVIEW_PENDING")
        self.assertEqual(len(result["repair"]["attempt_problems"]), 1)

    def test_seed_status_and_prompt_provenance_are_fail_closed(self):
        item = self.first
        source_draft = repair.source_only_template(item)
        original = {
            "source_key": item["source_key"],
            "schema_version": pilot.SCHEMA,
            "source_fingerprint": pilot.source_fingerprint(item),
            "prompt_sha256": hashlib.sha256(
                pilot.prompt_for(item).encode("utf-8")).hexdigest(),
            "model": repair.MODEL,
            "draft": source_draft,
            "status": "REVIEW_PENDING",
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            pilot.atomic_json(pilot.record_path(out, item), original)
            _, flags = repair.trusted_original(item, out)
            self.assertEqual(flags, [])
            original["prompt_sha256"] = "tampered"
            pilot.atomic_json(pilot.record_path(out, item), original)
            with self.assertRaises(ValueError):
                repair.trusted_original(item, out)


if __name__ == "__main__":
    unittest.main()
