import json, unittest
from io import BytesIO
from pathlib import Path
from PIL import Image
import artdrift_fasttrack43_color_massive as m
class ColorMassiveTest(unittest.TestCase):
    def photo(self, color):
        f=BytesIO();Image.new("RGB",(480,480),color).save(f,"WEBP");return f.getvalue()
    def test_pixel_color_is_measured_not_inferred(self):
        self.assertGreater(m.pixel_score(self.photo((240,50,45)))["score"],m.pixel_score(self.photo((30,30,30)))["score"])
        self.assertEqual(m.pixel_score(self.photo((30,30,30)))["dominant_hue"],-1)
    def test_installed_images_and_evidence(self):
        root=Path(__file__).resolve().parents[1]
        rows=json.loads((root/"assets/museums"/m.PACK).read_text())
        if not rows:return
        report=json.loads((root/"docs/evidence"/m.AUDIT).read_text())
        self.assertEqual(len(rows),report["import_ready"])
        by_id={x["source_identity"]:x for x in report["evidence"]}
        self.assertEqual(len(by_id),len(rows))
        hashes=set()
        for row in rows:
            ev=by_id[row["source_identity"]];data=(root/row["bootstrap_asset"]).read_bytes()
            self.assertEqual(m.digest(data),ev["thumbnail_sha256"])
            self.assertEqual(row["rights_license"],"CC0")
            self.assertTrue(row["pixel_manifest_additive"])
            self.assertLessEqual(len(data),32000)
            self.assertNotIn(m.digest(data),hashes);hashes.add(m.digest(data))
            with Image.open(BytesIO(data)) as im:im.load();self.assertEqual(im.format,"WEBP")
            self.assertEqual(m.pixel_score(data)["score"],ev["score"])
