#!/usr/bin/env python3
"""No inference: test source partitioning, integrity and the aggregation contract."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import artdrift_qwen_actions_batch as runner
import artdrift_qwen_pilot as pilot


class GitHubQwenBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, _ = pilot.inspect_manifest()

    def test_exact_disjoint_25_id_shards(self):
        chunks = [runner.selected(self.manifest, x) for x in range(4)]
        self.assertEqual(list(map(len, chunks)), [25] * 4)
        ids = [row["source_key"] for chunk in chunks for row in chunk]
        self.assertEqual(len(ids), 100)
        self.assertEqual(len(set(ids)), 100)
        self.assertEqual(ids, [x["source_key"] for x in self.manifest["artworks"]])

    def test_invalid_shard_rejected(self):
        for index in (-1, 4, 25):
            with self.assertRaises(ValueError):
                runner.selected(self.manifest, index)

    def test_mock_inference_writes_real_source_linked_results(self):
        def fake_generate(prompt, model, timeout):
            # Explicitly synthetic fixture; never uploaded as generated content.
            row = self.manifest["artworks"][0]["source_record"]
            return {
                "classification": {
                    "artwork_type": row["artwork_type_title"] or "",
                    "medium": row["medium_display"] or "",
                },
                "locales": {locale: {
                    "short": locale + ": source-only artwork details are documented.",
                    "detail": locale + ": draft sourced from museum catalogue metadata only."
                } for locale in pilot.LOCALES},
            }, {"elapsed_ms": 1, "output_tokens": 40}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with patch.object(runner, "healthy", return_value=True), patch.object(
                    pilot, "ollama_generate", side_effect=fake_generate):
                ok = runner.execute(self.manifest, out, shard=0, retries=1)
            self.assertTrue(ok)
            self.assertEqual(len(list((out / "records").glob("*.json"))), 25)
            self.assertEqual(pilot.read_json(out / "report.json")["total_inferred"], 25)
            self.assertEqual(pilot.read_json(out / "report.json")["not_run"], 75)
            self.assertTrue(pilot.read_json(out / "records" /
                (self.manifest["artworks"][0]["source_key"].replace(":", "_") + ".json"))
                ["image_rights_certified"] is False)

    def test_merger_requires_all_four_and_counts_only_actual_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            from_dir = Path(tmp) / "shards"
            out = Path(tmp) / "merged"
            from_dir.mkdir()
            self.assertFalse(runner.merge(self.manifest, from_dir, out))
            summary = pilot.read_json(out / "merged_summary.json")
            self.assertEqual(summary["total_inferred"], 0)
            self.assertFalse(summary["all_100_inferred"])


if __name__ == "__main__":
    unittest.main()
