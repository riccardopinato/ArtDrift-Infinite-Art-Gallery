"""Authoritative Smithsonian source-rights/bitmap tests without network."""
import hashlib
from io import BytesIO
import unittest

from PIL import Image
import artdrift_smithsonian_painting_images as s


def painting(**overrides):
    record = {
        "id": 6000000123,
        "museum_source": "smithsonian",
        "museum_native_id": "hmsg:hmsg_66.1562",
        "museum_name": "Hirshhorn Museum and Sculpture Garden",
        "title": "<I>Example source artwork</I>",
        "artist_title": "Source Painter, 1844–1916",
        "date_display": "1890",
        "artwork_type_title": "Painting",
        "is_public_domain": True,
        "rights_license": "CC0",
        "rights_evidence_url": "https://www.si.edu/openaccess",
        "remote_preview_url": (
            "https://ids.si.edu/ids/deliveryService?id=HMSG-66.1562&max=320"),
    }
    record.update(overrides)
    return record


def image_bytes():
    buf = BytesIO()
    Image.new("RGB", (380, 330), color=(150, 100, 60)).save(
        buf, format="JPEG")
    return buf.getvalue()


class SmithsonianImageTests(unittest.TestCase):
    def test_strict_rights_and_source_identity(self):
        record, status = s.painting_candidate(painting())
        self.assertEqual(status, "SOURCE_RIGHTS_CANDIDATE")
        self.assertEqual(record["source_identity"], "smithsonian:6000000123")
        self.assertEqual(record["title"], "Example source artwork")
        self.assertTrue(record["bootstrap_asset"].endswith("6000000123.webp"))

    def test_uppercase_smithsonian_accession_is_a_valid_native_id(self):
        record, status = s.painting_candidate(painting(
            museum_native_id="hmsg:hmsg_66.55.A-B"))
        self.assertEqual(status, "SOURCE_RIGHTS_CANDIDATE")
        self.assertIsNotNone(record)

    def test_actual_smithsonian_numeric_id_range(self):
        record, status = s.painting_candidate(painting(id=6825133028))
        self.assertEqual(status, "SOURCE_RIGHTS_CANDIDATE")
        self.assertEqual(record["id"], 6825133028)

    def test_only_paintings_are_admitted(self):
        for kind in ("Print", "Photograph", "Drawing", "Textile", "Sculpture"):
            record, status = s.painting_candidate(painting(
                artwork_type_title=kind))
            self.assertIsNone(record)
            self.assertEqual(status, "NON_PAINTING")

    def test_artist_and_underlying_copyright_not_guessed(self):
        for author in ("Unknown", "Painter, 1900–1970",
                       "Painter, 1880–1956", "Living Artist"):
            record, status = s.painting_candidate(painting(
                artist_title=author))
            self.assertIsNone(record)
            self.assertEqual(status, "UNDERLYING_ARTIST_RIGHTS_UNCLEAR")

    def test_rights_and_host_fail_closed(self):
        for field, value in [
            ("rights_license", "CC BY-NC"), ("is_public_domain", False),
            ("rights_evidence_url", "https://other.example.test/openaccess"),
            ("remote_preview_url",
             "https://ids.si.edu.evil.test/ids/deliveryService?id=x&max=320"),
        ]:
            record, _ = s.painting_candidate(painting(**{field: value}))
            self.assertIsNone(record)

    def test_real_bitmap_webp_sha_and_six_source_bound_locales(self):
        raw = image_bytes()
        record, webp, evidence = s.audit_one(painting(), get=lambda _: raw)
        self.assertEqual(evidence["status"], "SOURCE_IMAGE_VALIDATED")
        self.assertEqual(evidence["source_image_sha256"],
                         hashlib.sha256(raw).hexdigest())
        self.assertEqual(evidence["webp_sha256"],
                         hashlib.sha256(webp).hexdigest())
        self.assertLessEqual(len(webp), 32000)
        with Image.open(BytesIO(webp)) as im:
            self.assertEqual(im.format, "WEBP")
        languages = s.factual_captions(record)
        self.assertEqual(set(languages), set(s.LOCALES))
        self.assertTrue(all(record["title"] in v["short"]
                            for v in languages.values()))

    def test_bad_image_is_held_without_approval(self):
        record, binary, evidence = s.audit_one(painting(), get=lambda _: b"not an image")
        self.assertIsNone(record)
        self.assertIsNone(binary)
        self.assertEqual(evidence["status"], "HOLD_IMAGE_ERROR")


if __name__ == "__main__":
    unittest.main()
