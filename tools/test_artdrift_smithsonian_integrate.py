"""No duplicate source IDs and exact image hashes for Smithsonian app packs."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import artdrift_smithsonian_integrate as s


class SmithsonianIntegrationTests(unittest.TestCase):
    def make_tree(self, d: Path):
        for name in s.BASE_CATALOGS:
            file = d / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("[]\n")
        count = d / s.COUNTS
        count.parent.mkdir(parents=True, exist_ok=True)
        count.write_text("const int fastTrackSmithsonianNetNewCount = 0;\n"
                         "const int fastTrackSmithsonianNewPinnedCount = 0;\n")
        staged = d / "staged"
        (staged / "thumbs").mkdir(parents=True)
        img = b"RIFF" + (8).to_bytes(4, "little") + b"WEBP" + b"VP8 " + b"abcd"
        entry = {
            "id": 6000000011, "museum_source": "smithsonian",
            "source_identity": "smithsonian:6000000011",
            "museum_native_id": "hmsg:hmsg_66.55.A-B",
            "museum_name": "Hirshhorn Museum and Sculpture Garden",
            "title": "Painting", "artwork_type_title": "Painting",
            "is_public_domain": True, "rights_license": "CC0",
            "rights_evidence_url": "https://www.si.edu/openaccess",
            "bootstrap_asset": "assets/museums/thumbs/smithsonian_6000000011.webp",
        }
        (staged / "smithsonian_verified_paintings.json").write_text(json.dumps([entry]))
        (staged / "thumbs/smithsonian_6000000011.webp").write_bytes(img)
        (staged / "smithsonian_image_review.json").write_text(json.dumps({
            "verified_images": 1,
            "records": [{
                "app_id": 6000000011, "source_id": "hmsg:hmsg_66.55.A-B",
                "status": "SOURCE_IMAGE_VALIDATED",
                "webp_sha256": hashlib.sha256(img).hexdigest(),
            }]
        }))
        return staged, entry

    def test_exact_data_fingerprint_and_source_count(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            staged, row = self.make_tree(root)
            output = s.integrate(root, staged)
            self.assertEqual(output["app_visible_images_admitted"], 1)
            self.assertEqual(output["new_unique_catalog_ids"], 1)
            self.assertEqual(output["new_offline_pinned_images"], 1)
            self.assertTrue(json.loads((root/s.TARGET).read_text())[0][
                "pixel_manifest_additive"])
            self.assertIn("Count = 1", (root/s.COUNTS).read_text())
            self.assertEqual(json.loads((root/s.TARGET).read_text())[0]["id"],
                             row["id"])

    def test_original_pinned_preview_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            staged, row = self.make_tree(root)
            original = root / s.BASE_CATALOGS[0]
            original.write_text(json.dumps([row]))
            result = s.integrate(root, staged)
            self.assertEqual(result["admitted"], 0)
            self.assertFalse((root / row["bootstrap_asset"]).exists())

    def test_invalid_fingerprint_blocks_catalog_write(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            staged, row = self.make_tree(root)
            p = staged / "thumbs/smithsonian_6000000011.webp"
            p.write_bytes(b"RIFF0000WEBPbad")
            with self.assertRaises(ValueError):
                s.integrate(root, staged)
            self.assertFalse((root / s.TARGET).exists())


if __name__ == "__main__":
    unittest.main()
