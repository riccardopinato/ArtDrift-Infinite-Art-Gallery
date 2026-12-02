import unittest
import artdrift_nga_official_site_audit as audit

class MuseumPages(unittest.TestCase):
    def test_candidate_from_title(self):
        row={"museum_native_id":"157928","title":"Village by the Sea in Brittany",
             "remote_museum_url":"https://www.nga.gov/artworks/157928"}
        self.assertEqual(audit.candidates(row)[0],
          "https://www.nga.gov/artworks/157928-village-sea-brittany")
    def test_exact_identity_and_page_rights(self):
        url="https://www.nga.gov/artworks/46631-nude-seated"
        blocked="<h1>Nude Seated</h1>This object’s media is not available for download."
        self.assertEqual(audit.classify(blocked,url,"46631","Nude Seated"),
                         "RIGHTS_HOLD_MEDIA_NOT_DOWNLOADABLE")
        ok="<h1>Nude Seated</h1>This object’s media is free and in the public domain."
        self.assertEqual(audit.classify(ok,url,"46631","Nude Seated"),
                         "VERIFIED_PD_MEDIA")
        self.assertEqual(audit.classify(ok,"https://www.nga.gov/artworks/46631",
                                        "46631","Nude Seated"),
                         "WRONG_DESTINATION")
        self.assertEqual(audit.classify(ok,url,"46631","Different title"),
                         "TITLE_MISMATCH")
        self.assertEqual(audit.classify("<h1>Nude Seated</h1>",url,"46631","Nude Seated"),
                         "MEDIA_RIGHTS_UNVERIFIED")
if __name__ == "__main__": unittest.main()
