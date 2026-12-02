"""Offline rights/pixel/identity gates for Walters second additive CC0 batch."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0,str(Path(__file__).parent))
import artdrift_fasttrack43_walters_wave2 as wave


class Wave2Tests(unittest.TestCase):
    def row(self):
        return {"ObjectID":"5042","Title":"Verified test painting",
                "ObjectName":"painting","Classification":"Paintings",
                "DateEndYear":"1841","DateText":"c. 1840",
                "ResourceURL":"https://purl.thewalters.org/art/31.100",
                "Medium":"oil on canvas","CreditLine":"Museum source",
                "Creators":"","Dimensions":""}

    def test_strict_pre_1850_public_domain_filter(self):
        base=self.row()
        self.assertTrue(wave.old_painting(base))
        self.assertFalse(wave.old_painting({**base,"DateEndYear":"1920"}))
        self.assertFalse(wave.old_painting({**base,"DateEndYear":"1851"}))
        self.assertFalse(wave.old_painting({**base,"DateEndYear":""}))
        self.assertFalse(wave.old_painting({**base,"Classification":"Textiles",
                                           "ObjectName":"textile"}))

    def test_original_bitmap_converts_and_reopens_real_webp(self):
        im=Image.new("RGB",(800,600),(100,70,50))
        output=io.BytesIO()
        im.save(output,format="PNG")
        raw=output.getvalue()
        blob,ev=wave.webp_photo(raw)
        self.assertGreater(len(blob),200)
        self.assertLessEqual(len(blob),32000)
        self.assertEqual(ev["source_dimensions"],[800,600])
        self.assertEqual(ev["webp_dimensions"],[480,360])
        self.assertEqual(len(ev["source_image_sha256"]),64)
        self.assertEqual(len(ev["thumbnail_sha256"]),64)
        with Image.open(io.BytesIO(blob)) as img:
            img.load()
            self.assertEqual(img.format,"WEBP")

    def test_fake_bytes_and_tiny_pixels_are_rejected(self):
        with self.assertRaises((OSError,ValueError)):
            wave.webp_photo(b"not an image")
        im=Image.new("RGB",(30,40))
        output=io.BytesIO()
        im.save(output,format="PNG")
        with self.assertRaisesRegex(ValueError,"GEOMETRY"):
            wave.webp_photo(output.getvalue())

    def test_source_domain_security_without_network(self):
        for url in [
            "http://art.thewalters.org/images/raw/a.jpg",
            "https://evil.art.thewalters.org/images/raw/a.jpg",
            "https://art.thewalters.org/images/raw/a.jpg?unsafe=1",
        ]:
            with self.assertRaisesRegex(ValueError,"NONOFFICIAL_WALTERS_IMAGE"):
                wave.strict_image_bytes(url)

    def test_existing_native_id_cannot_be_reimported(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"assets/museums").mkdir(parents=True)
            (root/"assets/gallery").mkdir(parents=True)
            (root/"assets/museums/catalog_fasttrack_walters_20261130_001.json").write_text(
                json.dumps([{"museum_source":"walters","museum_native_id":"5042",
                             "source_identity":"walters:5042","id":7000005042}]))
            (root/"assets/gallery/catalog.json").write_text("[]")
            known, keys=wave.known_identities(root)
            self.assertIn("walters:5042",known)
            self.assertIn(("walters","5042"),keys)

    def test_output_is_never_claimed_without_actual_source_images(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"assets/museums").mkdir(parents=True)
            (root/"assets/gallery").mkdir(parents=True)
            (root/"assets/gallery/catalog.json").write_text("[]")
            with patch.object(wave.source,"official_raw_csv",
                  side_effect=[([self.row()],"a"*64),([],"b"*64),([],"c"*64)]):
                with self.assertRaisesRegex(ValueError,"TOO_FEW_INDEPENDENT"):
                    wave.acquire(root,root/"out",target=20,lookahead=20,workers=1)
            self.assertFalse((root/"out"/wave.CATALOG).is_file())

    def test_completed_wave_is_not_silently_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"assets/museums").mkdir(parents=True)
            (root/"assets/gallery").mkdir(parents=True)
            (root/"assets/museums"/wave.CATALOG).write_text(
                json.dumps([{"museum_source":"walters","museum_native_id":"111",
                             "source_identity":"walters:111","id":7000000111}]))
            (root/"assets/gallery/catalog.json").write_text("[]")
            with self.assertRaisesRegex(ValueError,"ALREADY_IMPORTED_WAVE2"):
                wave.acquire(root,root/"out",target=1,lookahead=1,workers=1)


if __name__=="__main__":
    unittest.main()
