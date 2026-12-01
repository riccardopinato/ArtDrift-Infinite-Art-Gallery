#!/usr/bin/env python3
"""Provider-dependent source verification tests; no simulated APPROVED states."""
import tempfile
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import artdrift_fasttrack4_deep_validate as validator


class DetailVerificationTest(unittest.TestCase):
    def test_only_exact_official_belvedere_objects_are_accepted_as_links(self):
        x = {"license_evidence": {"Credit": {"value":
          '<a href="https://digital.belvedere.at/objects/701/aprikosenzweig">source</a>'}}}
        self.assertEqual(validator.official_belvedere_credit(x),
                         "https://digital.belvedere.at/objects/701/aprikosenzweig")
        x["license_evidence"]["Credit"]["value"] = "https://fakebelvedere.at/objects/701"
        self.assertIsNone(validator.official_belvedere_credit(x))

    def test_unreachable_belvedere_record_stays_hold(self):
        x = {"source_id": "commons:123", "license_evidence": {
            "Credit": {"value": "https://digital.belvedere.at/objects/701"}}}
        with patch.object(validator, "urlopen", side_effect=TimeoutError("timeout")):
            result = validator.inspect_belvedere(x)
        self.assertEqual(result["status"], "HOLD_OFFICIAL_OBJECT_UNREACHABLE")

    def test_yale_getrecord_error_is_not_integration(self):
        with patch.object(validator, "fetch", side_effect=TimeoutError("timeout")):
            y = validator.inspect_yale_record({"source_id": "oai:tms.ycba.yale.edu:1000"})
        self.assertEqual(y["status"], "HOLD_OAI_OBJECT_UNAVAILABLE")

    def test_any_unverified_candidate_source_cannot_auto_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed = root / "seed.json"
            seed.write_text(json.dumps({
                "provider": "belvedere", "visible_artworks_integrated": 0,
                "candidates": [],
            }))
            validator.inspect("belvedere", seed, root / "out")
            out = json.loads((root / "out/belvedere_detail_validation.json").read_text())
            self.assertFalse(out["publishing_allowed"])
            self.assertEqual(out["artworks_added_to_app"], 0)
            self.assertEqual(out["publication_gate"], "HOLD_PUBLISH")


if __name__ == "__main__":
    unittest.main()
