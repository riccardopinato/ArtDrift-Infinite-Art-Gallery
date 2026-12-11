"""Fourth independent Nationalmuseum image wave is fail-closed and idempotent."""
from __future__ import annotations

import hashlib
import json
from io import BytesIO
from pathlib import Path
import re
import tempfile
import unittest

from PIL import Image
import artdrift_nationalmuseum_wave4 as wave4

ROOT = Path(__file__).resolve().parents[1]


class FourthWaveTests(unittest.TestCase):
    def test_exact_228_native_id_exclusions_from_original_packs(self):
        old = wave4.previously_published(ROOT)
        self.assertEqual(len(old), 228)
        self.assertFalse(any(not s.isdecimal() for s in old))
        seen = set()
        for pack in wave4.PACKS:
            rows = json.loads((ROOT / pack).read_text())
            self.assertEqual(seen.intersection(
                row["museum_native_id"] for row in rows), set())
            seen.update(row["museum_native_id"] for row in rows)
        self.assertEqual(seen, old)

    def test_fourth_wave_distinct_counts(self):
        content = (ROOT / "test/support/fasttrack_counts.dart").read_text()
        changed = wave4.update_counts(content, 37)
        self.assertEqual(
            len(re.findall(r"const int fastTrackNationalmuseumWave4NetNewCount = 37;", changed)), 1
        )
        self.assertEqual(
            len(re.findall(r"const int fastTrackNationalmuseumWave4PinnedCount = 37;", changed)), 1
        )
        with self.assertRaises(ValueError):
            wave4.update_counts("const int something = 1;", 37)

    def test_old_catalog_cannot_claim_same_identity_twice(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for original in wave4.PACKS:
                dst = root / original
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes((ROOT / original).read_bytes())
            self.assertEqual(len(wave4.previously_published(root)), 228)
            rows = json.loads((root / wave4.PACKS[2]).read_text())
            rows[0]["museum_native_id"] = json.loads(
                (root / wave4.PACKS[0]).read_text()
            )[0]["museum_native_id"]
            (root / wave4.PACKS[2]).write_text(json.dumps(rows))
            with self.assertRaises(ValueError):
                wave4.previously_published(root)

    def test_preexisting_corrupt_wave4_webp_sha_blocks_reuse(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = BytesIO()
            Image.new("RGB", (380, 240), (15, 70, 185)).save(
                data, format="WEBP"
            )
            webp = data.getvalue()
            row = {
                "id": 10_000_099_999, "museum_source": "nationalmuseum",
                "museum_native_id": "99999",
                "source_identity": "nationalmuseum:99999",
                "rights_license": "Public Domain", "image_license_url": wave4.PDM,
                "bootstrap_asset": "assets/museums/thumbs/nationalmuseum_10000099999.webp",
                "thumbnail": {"width": 380, "height": 240},
            }
            pack = root / wave4.PACK4
            pack.parent.mkdir(parents=True, exist_ok=True)
            pack.write_text(json.dumps([row]))
            proof = root / wave4.AUDIT4
            proof.parent.mkdir(parents=True, exist_ok=True)
            proof.write_text(json.dumps({
                "new_source_artwork_records": 1,
                "image_sha256_by_id": {str(row["id"]): hashlib.sha256(webp).hexdigest()}
            }))
            img = root / row["bootstrap_asset"]
            img.parent.mkdir(parents=True, exist_ok=True)
            img.write_bytes(b"RIFFbad WEBP")
            with self.assertRaises(ValueError):
                wave4.verify_existing(root, set())

    def test_empty_source_is_held_without_new_app_rows(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for original in wave4.PACKS:
                dest = root / original
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes((ROOT / original).read_bytes())
            from unittest.mock import patch
            with patch.object(wave4, "build", return_value={
                "verified_webp_paintings": 0, "commons_pages": [],
                "source_statuses": {"HOLD_IMAGE_ERROR": 5},
            }):
                self.assertEqual(wave4.execute(root, root / "build"), 0)
                self.assertFalse((root / wave4.AUDIT4).exists())
                self.assertTrue((root / wave4.HOLD4).exists())


if __name__ == "__main__":
    unittest.main()
