#!/usr/bin/env python3
"""Source-only tests. No network, Ollama service or paid inference required."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import artdrift_qwen_pilot as pilot


class QwenEditorialPilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.counts = pilot.inspect_manifest()

    def test_exact_pinned_source_sample(self):
        self.assertEqual(len(self.manifest["artworks"]), 100)
        self.assertEqual(tuple(self.counts[s] for s in pilot.SOURCES),
                         pilot.QUOTAS)
        self.assertEqual(len({x["source_key"] for x in self.manifest["artworks"]}), 100)
        self.assertEqual(self.manifest["locales"], list(pilot.LOCALES))

    def test_metadata_and_local_previews_are_current(self):
        # inspect_manifest checks all 100 source rows against current inputs
        # and verifies WebP bytes exist, not merely a plausible URL.
        _, again = pilot.inspect_manifest()
        self.assertEqual(again, self.counts)

    def test_inference_prompt_only_contains_catalog_facts(self):
        row = self.manifest["artworks"][0]
        prompt = pilot.prompt_for(row)
        self.assertIn(row["source_key"], prompt)
        self.assertIn(row["source_record"]["title"], prompt)
        self.assertIn("Do not infer", prompt)
        self.assertNotIn("data:image", prompt)
        self.assertNotIn("remote_preview_url", prompt)
        self.assertEqual(pilot.source_fingerprint(row),
                         pilot.source_fingerprint(copy.deepcopy(row)))

    def good_response(self, row):
        r = row["source_record"]
        # Test fixture only; not a claim that identical synthetic snippets
        # have editorial quality or have undergone semantic review.
        return {
            "classification": {
                "artwork_type": r["artwork_type_title"] or "",
                "medium": r["medium_display"] or "",
            },
            "locales": {
                lang: {
                    "short": "Source-based catalogue note for " + lang + " about the work.",
                    "detail": "A neutral museum catalogue draft in " + lang +
                              " describing the supplied title, artist and the registered museum."
                }
                for lang in pilot.LOCALES
            },
        }

    def test_valid_draft_never_becomes_approved(self):
        work = self.manifest["artworks"][0]
        self.assertEqual(pilot.validate_draft(work, self.good_response(work)), [])

    def test_missing_language_and_classification_drift_fail(self):
        work = self.manifest["artworks"][0]
        bad = self.good_response(work)
        bad["classification"]["artwork_type"] = "Invented classification"
        del bad["locales"]["pt"]
        flags = pilot.validate_draft(work, bad)
        self.assertIn("CLASSIFICATION_SOURCE_MISMATCH", flags)
        self.assertIn("INCOMPLETE_LOCALES", flags)

    def test_unsupported_numbers_and_reused_translations_flagged(self):
        work = self.manifest["artworks"][0]
        bad = self.good_response(work)
        bad["locales"]["it"]["short"] += " The date is 987654321."
        bad["locales"]["fr"]["short"] = bad["locales"]["en"]["short"]
        flags = pilot.validate_draft(work, bad)
        self.assertIn("UNSUPPORTED_NUMBER_it_short", flags)
        self.assertIn("IDENTICAL_TRANSLATION_fr_short", flags)

    def test_report_does_not_invent_performance_or_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = pilot.report(self.manifest, root)
            self.assertEqual(result["not_run"], 100)
            self.assertEqual(result["total_inferred"], 0)
            self.assertIsNone(result["mean_elapsed_ms"])
            self.assertIsNone(result["human_review"]["rejection_rate"])
            self.assertFalse(result["semantic_translation_review_completed"])
            self.assertEqual(result["integrated_into_app"], 0)
            self.assertTrue((root / "report.json").is_file())
            self.assertTrue((root / "metrics.csv").is_file())

    def test_100_records_cannot_be_substituted_or_marked_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = copy.deepcopy(self.manifest)
            manifest["artworks"][0]["source_record"]["artist_title"] = "Not in source"
            path = Path(tmp) / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Metadata drift"):
                pilot.inspect_manifest(path=path)

    def test_shared_semantic_engine_adapter_preserves_five_pairs(self):
        work = self.manifest["artworks"][0]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            prompt = pilot.prompt_for(work)
            import hashlib
            pilot.atomic_json(pilot.record_path(out, work), {
                "schema_version": pilot.SCHEMA,
                "source_key": work["source_key"],
                "source_fingerprint": pilot.source_fingerprint(work),
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                "model": "qwen3:4b",
                "status": "REVIEW_PENDING",
                "draft": self.good_response(work),
                "metrics": {},
            })
            result = pilot.export_semantic_input(self.manifest, out)
            self.assertEqual(len(result["records"]), 1)
            self.assertEqual(len(result["targetLocales"]), 5)
            self.assertEqual(result["sourceLocale"], "en")
            self.assertEqual(result["adapter"], "artdrift_qwen_source_grounded_v1")
            self.assertTrue(result["records"][0]["context"][
                "english_pivot_is_ai_draft_not_verified_source"])
            self.assertTrue((out / "semantic_qa_input.json").is_file())

    def test_generate_rejects_non_qwen_provider_before_network(self):
        with self.assertRaisesRegex(ValueError, "Qwen model required"):
            pilot.ollama_generate("test", "remote-paid-provider", 1)


if __name__ == "__main__":
    unittest.main()
