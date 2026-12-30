import json
import unittest
from pathlib import Path

from tools.tai036_build_approved_neighbors import load_csv, MODEL_SHA256
from tools.tai036_build_approved_shortlist29 import build_shortlist_index


class ApprovedShortlist29Test(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        self.shortlist = json.loads((root / "research/tai036" /
            "TAI036_SHORTLIST_29_RESEARCH_ONLY.json").read_text(
                encoding="utf-8"))
        self.screen = load_csv(root / "research/tai036" /
            "TAI036_216_PAIR_METADATA_SCREEN_20261207.csv")
        pairs = [(src, dst)
                 for src, targets in self.shortlist["neighbors"].items()
                 for dst in targets]
        keys = set(k for pair in pairs for k in pair)
        self.model = dict(model_id="TAI-036", model_sha256=MODEL_SHA256,
                          redistribution_approved=True,
                          license_evidence_url="https://example.org/model",
                          reviewer="Synthetic legal reviewer",
                          review_reference="SYNTHETIC-EVIDENCE-NOT-REAL")
        self.artwork = {
            "schema_version": 1,
            "artworks": {
                key: dict(commercially_approved=True,
                          provenance_verified=True,
                          worldwide_distribution_reviewed=True,
                          derived_index_approved=True,
                          rights_evidence_url="https://example.org/rights",
                          rights_reviewer="Synthetic reviewer",
                          rights_review_reference="TEST-ONLY") for key in keys
            },
        }
        def url(key):
            return "https://www.artic.edu/iiif/2/" + key.replace("aic:", "") + "/full/843,/0/default.jpg"
        self.reviews = [
            {"source": src, "target": dst,
             "source_image": url(src), "target_image": url(dst),
             "rating": "STRONG", "reviewer": "Synthetic curator",
             "evidence": "https://example.org/test",
             "status": "NOT_INDEPENDENTLY_REVIEWED"}
            for src, dst in pairs
        ]
        self.highres = {
            "type": "TAI036_29_highres_official_source_research",
            "model_sha256": MODEL_SHA256,
            "images_verified": 29, "relationships_verified": 29,
            "release_ready": False,
            "model_and_derived_rights_approved": False,
            "source_proofs": {
                key: {"official_iiif_url": url(key)}
                for key in keys
            },
            "comparisons": [
                {"source_key": src, "target_key": dst}
                for src,dst in pairs
            ],
        }
        self.aic = {
            "official_records_verified": 29,
            "commercial_derived_index_legal_clearance": False,
            "records": {
                key: {
                    "official_api_record_confirmed": True,
                    "official_is_public_domain": True,
                } for key in keys
            },
        }

    def build(self):
        return build_shortlist_index(self.shortlist, self.screen,
            self.reviews, self.highres, self.aic, self.model, self.artwork)

    def test_synthetic_complete_source_rights_and_reviews_allow_compact_index(self):
        result = self.build()
        self.assertEqual(result["reviewed_pair_count"], 29)
        self.assertEqual(result["screened_pair_count"], 216)
        self.assertEqual(result["approved_pair_count"], 29)
        self.assertEqual(sum(len(x) for x in result["neighbors"].values()), 29)
        self.assertLess(len(json.dumps(result, separators=(",", ":"))), 4000)

    def test_real_state_with_no_complete_highres_source_remains_blocked(self):
        self.highres["images_verified"] = 0
        with self.assertRaisesRegex(ValueError, "complete lawful"):
            self.build()

    def test_missing_model_license_stays_blocked(self):
        self.model["redistribution_approved"] = False
        with self.assertRaisesRegex(ValueError, "distribution rights HOLD"):
            self.build()

    def test_missing_image_derived_rights_stays_blocked(self):
        src = self.reviews[0]["source"]
        self.artwork["artworks"][src]["derived_index_approved"] = False
        with self.assertRaisesRegex(ValueError, "rights HOLD"):
            self.build()

    def test_missing_independent_review_blocks_index(self):
        self.reviews[0]["rating"] = ""
        with self.assertRaisesRegex(ValueError, "human assessment"):
            self.build()

    def test_wrong_843_source_cannot_be_substituted(self):
        self.reviews[0]["source_image"] = "https://example.com/image.jpg"
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.build()

    def test_187_untested_pairs_never_implicitly_approved(self):
        self.reviews[0]["rating"] = "REJECT"
        result = self.build()
        self.assertEqual(result["approved_pair_count"], 28)
        self.assertEqual(sum(len(x) for x in result["neighbors"].values()), 28)


if __name__ == "__main__":
    unittest.main()
