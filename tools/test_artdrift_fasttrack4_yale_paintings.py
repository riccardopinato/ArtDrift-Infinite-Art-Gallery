#!/usr/bin/env python3
"""Offline Yale OAI native identity/painting gating tests."""
import unittest
from unittest.mock import patch

import artdrift_fasttrack4_yale_paintings as ycba


class YaleSourceTest(unittest.TestCase):
    def test_oai_page_identifiers_and_resumption_token_are_native(self):
        xml = b'''<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
        <ListIdentifiers><header><identifier>oai:tms.ycba.yale.edu:1000</identifier></header>
        <header><identifier>oai:untrusted.example:1001</identifier></header>
        <resumptionToken>cursor-1</resumptionToken></ListIdentifiers></OAI-PMH>'''
        ids, token = ycba.parse_identifiers(xml)
        self.assertEqual(ids, ["oai:tms.ycba.yale.edu:1000"])
        self.assertEqual(token, "cursor-1")

    def test_canonical_pagination_windows_are_disjoint(self):
        def page(values, cursor=""):
            headers = "".join("<header><identifier>oai:tms.ycba.yale.edu:%s</identifier></header>" % n for n in values)
            return ('<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListIdentifiers>%s<resumptionToken>%s</resumptionToken></ListIdentifiers></OAI-PMH>' % (headers,cursor)).encode()
        with patch.object(ycba, "fetch", side_effect=[
            (page([10, 11], "cursor-2"), {"sha256":"a"*64}),
            (page([12, 13], ""), {"sha256":"b"*64}),
        ]):
            first, _ = ycba.harvest_ids(2, offset=2)
        self.assertEqual(first, ["oai:tms.ycba.yale.edu:12",
                                 "oai:tms.ycba.yale.edu:13"])
        with self.assertRaises(ValueError):
            ycba.harvest_ids(1001, offset=0)

    def test_real_lido_worktype_requires_exact_painting(self):
        import xml.etree.ElementTree as ET
        nonpaint = ET.fromstring("<root><objectWorkType><term>drawing</term></objectWorkType></root>")
        paint = ET.fromstring("<root><objectWorkType><term>Painting</term></objectWorkType></root>")
        self.assertNotIn("painting", ycba.lido_terms(nonpaint))
        self.assertIn("painting", ycba.lido_terms(paint))

    def test_source_painting_is_still_on_hold_without_rights(self):
        xml = b'''<root><objectWorkType><term>Painting</term></objectWorkType>
        <titleSet><appellationValue>Example historic landscape</appellationValue></titleSet>
        <displayDate>1801</displayDate>
        <linkResource>https://manifests.collections.yale.edu/v2/ycba/obj/1000</linkResource></root>'''
        with patch.object(ycba, "fetch", return_value=(xml, {"sha256": "a" * 64})):
            row = ycba.inspect_oai("oai:tms.ycba.yale.edu:1000")
        self.assertTrue(row["is_painting"])
        self.assertEqual(row["source_title_unreviewed"], "Example historic landscape")
        self.assertTrue(row["status"].startswith("HOLD_"))
        self.assertTrue(row["official_iiif_manifest"].startswith(
            "https://manifests.collections.yale.edu/"))

    def test_source_exception_cannot_make_fake_painting(self):
        with patch.object(ycba, "fetch", side_effect=TimeoutError("timeout")):
            row = ycba.inspect_oai("oai:tms.ycba.yale.edu:1000")
        self.assertFalse(row["is_painting"])
        self.assertEqual(row["status"], "HOLD_OAI_RECORD_ERROR")


if __name__ == "__main__":
    unittest.main()
