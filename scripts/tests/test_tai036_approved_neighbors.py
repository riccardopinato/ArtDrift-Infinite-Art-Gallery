import csv
import tempfile
import unittest
from pathlib import Path

from tools.tai036_build_approved_neighbors import (
    CANDIDATE_COLUMNS, MODEL_SHA256, build_index, load_csv
)


def make_rows():
    records = []
    for source in range(1, 73):
        for rank in range(1, 4):
            target = ((source + rank - 1) % 72) + 1
            assert target != source
            row = dict.fromkeys(CANDIDATE_COLUMNS, "")
            row.update({
                "source_key": f"aic:{source}",
                "target_key": f"aic:{target}",
                "rank": str(rank),
                "cosine": "0.410000",
                "source_title": f"Source {source}",
                "target_title": f"Target {target}",
                "source_artist": "A",
                "target_artist": "B",
                "same_artist": "false",
                "shared_title_tokens": "",
                "metadata_support": "NO_METADATA_CORROBORATION",
                "visual_review": "NOT_VISUALLY_REVIEWED",
                "model_redistribution": "HOLD",
                "image_rights_gate": "UNVERIFIED",
                "decision": "HOLD",
            })
            records.append(row)
    return records


class ApprovedCompactIndexTest(unittest.TestCase):
    def setUp(self):
        self.screen = make_rows()
        self.review = [r.copy() for r in self.screen]
        for row in self.review:
            row.update({
                "visual_review": "REJECT",
                "reviewer": "Human Reviewer",
                "review_evidence": "https://example.org/review/session-1",
                "decision": "REJECT",
            })
        self.review[0].update({
            "visual_review": "STRONG",
            "model_redistribution": "CLEARED",
            "image_rights_gate": "CLEARED",
            "decision": "APPROVE",
        })
        self.model = {
            "model_id": "TAI-036",
            "model_sha256": MODEL_SHA256,
            "redistribution_approved": True,
            "license_evidence_url": "https://example.org/model-license",
            "reviewer": "Legal Reviewer",
            "review_reference": "MODEL-LEGAL-123",
        }
        def cleared():
            return dict(commercially_approved=True,
                        provenance_verified=True,
                        worldwide_distribution_reviewed=True,
                        derived_index_approved=True,
                        rights_evidence_url="https://example.org/image",
                        rights_reviewer="Rights Reviewer",
                        rights_review_reference="ART-123")
        self.rights = {"schema_version": 1, "artworks": {
            "aic:1": cleared(), "aic:2": cleared(),
        }}

    def test_current_research_is_blocked_even_if_source_metadata_supports(self):
        with self.assertRaisesRegex(ValueError, "review decision"):
            build_index(self.screen, self.screen, self.model, self.rights)

    def test_rejects_missing_human_evidence(self):
        self.review[0]["reviewer"] = ""
        with self.assertRaisesRegex(ValueError, "review provenance"):
            build_index(self.screen, self.review, self.model, self.rights)

    def test_rejects_model_redistribution_hold(self):
        self.model["redistribution_approved"] = False
        with self.assertRaisesRegex(ValueError, "distribution rights HOLD"):
            build_index(self.screen, self.review, self.model, self.rights)

    def test_rejects_image_and_derived_rights_hold(self):
        self.rights["artworks"]["aic:2"]["derived_index_approved"] = False
        with self.assertRaisesRegex(ValueError, "rights HOLD"):
            build_index(self.screen, self.review, self.model, self.rights)

    def test_rejects_incomplete_216_review(self):
        with self.assertRaisesRegex(ValueError, "diverge"):
            build_index(self.screen, self.review[:-1], self.model, self.rights)

    def test_rejects_metadata_tampering(self):
        self.review[0]["cosine"] = "0.999999"
        with self.assertRaisesRegex(ValueError, "Research row changed"):
            build_index(self.screen, self.review, self.model, self.rights)

    def test_explicit_and_documented_approval_produces_tiny_index(self):
        result = build_index(self.screen, self.review, self.model, self.rights)
        self.assertEqual(result["approved_pair_count"], 1)
        self.assertEqual(result["reviewed_pair_count"], 216)
        self.assertEqual(result["neighbors"], {"aic:1": [["aic:2", 4100]]})
        self.assertEqual(result["model_sha256"], MODEL_SHA256)

    def test_real_216_pair_screen_is_entirely_blocked(self):
        path = (Path(__file__).resolve().parents[2] /
                "research/tai036/TAI036_216_PAIR_METADATA_SCREEN_20261207.csv")
        rows = load_csv(path)
        self.assertEqual(len(rows), 216)
        self.assertEqual(len({r["source_key"] for r in rows}), 72)
        self.assertTrue(all(r["decision"] == "HOLD"
                            and r["visual_review"] == "NOT_VISUALLY_REVIEWED"
                            and r["model_redistribution"] == "HOLD"
                            for r in rows))
        with self.assertRaisesRegex(ValueError, "review decision"):
            build_index(rows, rows, self.model, self.rights)

    def test_csv_schema_and_group_count_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "screen.csv"
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=CANDIDATE_COLUMNS)
                writer.writeheader()
                writer.writerows(self.screen)
            rows = load_csv(path)
            self.assertEqual(len(rows), 216)
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=CANDIDATE_COLUMNS)
                writer.writeheader()
                writer.writerows(self.screen[:-1])
            with self.assertRaisesRegex(ValueError, "Exactly 216"):
                load_csv(path)


if __name__ == "__main__":
    unittest.main()
