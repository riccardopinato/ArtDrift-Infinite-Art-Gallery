"""Fail-closed tests for live source triage; fake local data, no network."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from artdrift_fasttrack4_live_source import (
    audit_shard, classify, consolidate, HOLD, plain, structured_hint,
    SHARD_SCHEMA
)


def input_manifest():
    shards = []
    for shard in range(4):
        rows = []
        for n in range(25):
            num = shard * 25 + n + 1
            rows.append({
                "source_id": f"commons:{num}",
                "file_title": f"File:Test {num}.jpg",
                "commons_page": f"https://commons.wikimedia.org/wiki/File:Test_{num}.jpg",
                "museum_category_claims": [{"museum_key": "test_gallery"}],
                "source_only": True, "verified_photo_commercial_rights": False,
                "official_museum_native_accession": None,
                "approved_image_webp_sha256": None,
            })
        shards.append({"shard": shard, "source_only": True,
                       "review_item_count": 25, "records": rows})
    return {
        "schema": "artdrift.fasttrack4.wave1.crosswalk_hold.v1",
        "source_only": True, "commercial_release_approved": False,
        "catalog_artworks_added": 0, "new_museums_added": 0,
        "shards": shards,
    }


def successful_source(params):
    if params["action"] == "query":
        pages = []
        for ident in params["pageids"].split("|"):
            pid = int(ident)
            pages.append({
                "pageid": pid, "title": f"File:Test {pid}.jpg",
                "imageinfo": [{
                    "mime": "image/jpeg", "width": 900, "height": 700,
                    "sha1": "a" * 40, "extmetadata": {
                        "LicenseShortName": {"value": "Public domain"},
                        "Copyrighted": {"value": "False"},
                    },
                }],
            })
        return {"query": {"pages": pages}}, "ab"*32
    return {"entities": {
        x: {"claims": {"P195": [{
            "mainsnak": {"snaktype": "value", "datavalue": {
                "value": {"id": "Q12345"}}},
        }]}} for x in params["ids"].split("|")
    }}, "cd"*32


class SourceTriageTests(unittest.TestCase):
    def test_source_file_raster_is_still_on_hold(self):
        report = audit_shard(input_manifest(), 0, get=successful_source)
        self.assertEqual(report["review_count"], 25)
        self.assertEqual(report["app_artworks_added"], 0)
        self.assertEqual(report["commons_file_query_sha256"], "ab"*32)
        self.assertEqual(report["records"][0]["mediainfo_hints"]["P195"], ["Q12345"])
        self.assertTrue(all(x["admission_status"] == HOLD for x in report["records"]))
        self.assertTrue(all(x["file_triage"].startswith("HOLD_") for x in report["records"]))
        self.assertTrue(all(x["commercial_reuse_approved"] is False
                            for x in report["records"]))

    def test_pdf_license_changed_and_small_files_remain_hold(self):
        self.assertEqual(classify("application/pdf", 1000, 1000,
                                  "Public domain", "False"),
                         "HOLD_NON_RASTER_OR_UNSUPPORTED_MEDIA")
        self.assertEqual(classify("image/jpeg", 500, 300, "CC BY-NC", "True"),
                         "HOLD_LIVE_FILE_LEVEL_LICENSE")
        self.assertEqual(classify("image/jpeg", 100, 300, "Public domain", "False"),
                         "HOLD_FILE_GEOMETRY")
        self.assertTrue(classify("image/jpeg", 500, 300,
                                 "Public domain", "False").startswith("HOLD_"))
        self.assertEqual(plain("<a>PD</a>"), "PD")

    def test_external_failures_do_not_forge_success(self):
        def blocked(_):
            raise OSError("Temporary Commons outage")
        row = audit_shard(input_manifest(), 0, get=blocked)
        self.assertTrue(all(x["file_triage"] == "HOLD_SOURCE_QUERY_UNAVAILABLE"
                            for x in row["records"]))
        self.assertTrue(all(x["admission_status"] == HOLD for x in row["records"]))
        self.assertIsNone(row["commons_file_query_sha256"])

    def test_consolidation_has_exact_100_disjoint_hold_records(self):
        manifest = input_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for shard in range(4):
                report = audit_shard(manifest, shard, get=successful_source)
                (root / f"source_shard_{shard}.json").write_text(json.dumps(report))
            full = consolidate(root, manifest)
            self.assertEqual(full["records_audited"], 100)
            self.assertEqual(full["artworks_added"], 0)
            self.assertEqual(
                full["file_triage_counts"]["HOLD_RASTER_PD_CLAIM_NEEDS_OFFICIAL_OBJECT_AND_IMAGE_RIGHTS"],
                100)
            broken = json.loads((root/"source_shard_2.json").read_text())
            broken["records"][0]["app_artwork_admitted"] = True
            (root/"source_shard_2.json").write_text(json.dumps(broken))
            with self.assertRaisesRegex(ValueError, "incorrectly admitted"):
                consolidate(root, manifest)

    def test_non_accession_sdc_claims_never_approved(self):
        hints = {"statements": {"P217": [{
            "mainsnak": {"snaktype": "value", "datavalue": {
                "value": "unknown accession"}},
        }]}}
        self.assertEqual(structured_hint(hints, "P217"), ["unknown accession"])


if __name__ == "__main__":
    unittest.main()
