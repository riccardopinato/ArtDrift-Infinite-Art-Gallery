"""Only three exact museum-source pre-1800 Ethiopian icons can bypass the artist-death label."""
import unittest
from artdrift_smithsonian_painting_images import (
    painting_candidate,source_pre1800_anonymous_icon
)

def icon(date="Late18th century",museum="Smithsonian National Museum of African Art"):
    return {
        "id":6136788467,
        "museum_source":"smithsonian",
        "museum_name":museum,
        "museum_native_id":"nmafa:nmafa_2014-21-1",
        "title":"Icon",
        "artist_title":"Ethiopian Orthodox",
        "date_display":date,
        "artwork_type_title":"Painting",
        "is_public_domain":True,
        "rights_license":"CC0",
        "rights_evidence_url":"https://www.si.edu/openaccess",
        "remote_preview_url":"https://ids.si.edu/ids/deliveryService?id=NMAfA-D20160002-000003&max=320",
    }

class HistoricallyDatedIcons(unittest.TestCase):
    def test_exact_museum_dated_pre1800_icon_source(self):
        for date in ("Late18th century","15th-16th century",
                     "Mid-late 17th century"):
            row=icon(date)
            self.assertTrue(source_pre1800_anonymous_icon(row))
            rec,status=painting_candidate(row)
            self.assertEqual(status,"SOURCE_RIGHTS_CANDIDATE")
            self.assertEqual(rec["title"],"Icon")
    def test_historic_claims_are_not_generic_license_bypasses(self):
        for change,value in [
            ("date_display","20th century"),
            ("date_display","Unknown"),
            ("museum_name","Hirshhorn Museum and Sculpture Garden"),
            ("rights_license","CC BY-NC 4.0"),
            ("is_public_domain",False),
            ("artwork_type_title","Photograph"),
            ("artist_title","Modern Artist"),
        ]:
            row=icon()
            row[change]=value
            self.assertFalse(source_pre1800_anonymous_icon(row),change)
            rec,status=painting_candidate(row)
            self.assertIsNone(rec,change)
    def test_does_not_claim_author_death_year(self):
        row=icon()
        rec,_=painting_candidate(row)
        self.assertIn("Ethiopian Orthodox",rec["artist_title"])
        self.assertNotIn("1955",rec["artist_title"])

if __name__=="__main__":
    unittest.main()
