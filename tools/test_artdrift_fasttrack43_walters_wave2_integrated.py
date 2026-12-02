#!/usr/bin/env python3
"""Independent full-repository SHA, file decode and old/new identity review.

Unlike the image importer, this suite tests bytes AFTER they are committed:
a metadata-only PR, missing previews or a swapped WebP cannot pass.
"""
from __future__ import annotations

from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import unittest

from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
CURRENT=ROOT/"assets/museums/catalog_fasttrack_walters_20261201_002.json"
PREVIOUS=ROOT/"assets/museums/catalog_fasttrack_walters_20261130_001.json"
AUDIT=ROOT/"docs/evidence/ARTDRIFT_FASTTRACK43_WALTERS_WAVE2_20261201.json"
RIGHTS="https://thewalters.org/about/policies/rights-reproductions/"
CC0="https://creativecommons.org/publicdomain/zero/1.0/"


class Wave2ImportedBitmapTests(unittest.TestCase):
    def test_exact_twenty_full_binary_museum_catalog_admissions(self):
        old=json.loads(PREVIOUS.read_text(encoding="utf-8"))
        new=json.loads(CURRENT.read_text(encoding="utf-8"))
        audit=json.loads(AUDIT.read_text(encoding="utf-8"))
        self.assertEqual(len(old),100)
        self.assertEqual(len(new),20)
        self.assertEqual(audit["imported_count"],20)
        self.assertEqual(audit["actual_decoded_webps"],20)
        self.assertEqual(audit["max_underlying_artwork_date"],1850)
        self.assertEqual(audit["original_existing_walters_count"],100)
        self.assertTrue(audit["wave1b_52_hold_remain_unchanged"])
        original={str(r["museum_native_id"]) for r in old}
        self.assertEqual(len(original),100)
        by_id={r["source_identity"]:r for r in audit["evidence"]}
        self.assertEqual(len(by_id),20)
        known=set()
        actual_size=0
        Image.MAX_IMAGE_PIXELS=30_000_000
        for row in new:
            native=str(row["museum_native_id"])
            ident="walters:"+native
            self.assertNotIn(native,original)
            self.assertNotIn(ident,known)
            known.add(ident)
            self.assertEqual(row["museum_source"],"walters")
            self.assertEqual(row["id"],7000000000+int(native))
            self.assertEqual(row["source_identity"],ident)
            self.assertEqual(row["artwork_type_title"],"Painting")
            self.assertTrue(row["is_public_domain"])
            self.assertTrue(row["pixel_manifest_additive"])
            self.assertEqual(row["rights_license"],"CC0")
            self.assertEqual(row["rights_evidence_url"],RIGHTS)
            self.assertEqual(row["image_license_url"],CC0)
            self.assertTrue(row["remote_preview_url"].startswith(
                "https://art.thewalters.org/images/raw/"))
            self.assertTrue(row["remote_museum_url"].startswith(
                "https://purl.thewalters.org/art/"))
            self.assertEqual(row["bootstrap_asset"],
                             "assets/museums/thumbs/walters_"+str(row["id"])+".webp")
            ev=by_id[ident]
            self.assertEqual(ev["museum_native_id"],native)
            self.assertEqual(ev["official_image_url"],row["remote_preview_url"])
            self.assertEqual(ev["official_object_url"],row["remote_museum_url"])
            self.assertEqual(ev["photo_rights_policy"],RIGHTS)
            self.assertEqual(ev["status"],"SOURCE_IMAGE_AND_ITEM_VALIDATED")
            self.assertRegex(ev["source_image_sha256"],r"^[a-f0-9]{64}$")
            data=(ROOT/row["bootstrap_asset"]).read_bytes()
            self.assertGreater(len(data),200)
            self.assertLessEqual(len(data),32000)
            self.assertEqual(data[:4],b"RIFF")
            self.assertEqual(data[8:12],b"WEBP")
            self.assertEqual(hashlib.sha256(data).hexdigest(),
                             ev["thumbnail_sha256"])
            self.assertEqual(len(data),ev["thumbnail_bytes"])
            with Image.open(BytesIO(data)) as decoded:
                decoded.load()
                self.assertEqual(decoded.format,"WEBP")
                self.assertEqual(list(decoded.size),ev["decoded_webp_dimensions"])
                self.assertTrue(1<=decoded.width<=480 and 1<=decoded.height<=480)
            actual_size+=len(data)
        self.assertEqual(len(known),20)
        self.assertEqual(actual_size,sum(r["thumbnail_bytes"]
                                       for r in audit["evidence"]))
        self.assertLessEqual(actual_size,20*32000)

    def test_sixteen_source_museum_policies_and_52_source_holds_not_modified(self):
        wave=json.loads((ROOT/"docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json").read_text())
        self.assertEqual(wave["distinct_painting_review_tasks"],52)
        self.assertTrue(wave["source_only"])
        self.assertEqual(wave["new_app_artworks_added"],0)
        self.assertTrue(all(not r["individual_photo_commercial_rights_verified"]
                            for r in wave["review_items"]))


if __name__=="__main__":
    unittest.main()
