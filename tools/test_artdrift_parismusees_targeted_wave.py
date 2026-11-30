"""Paris Musées incremental source search remains legal, source-qualified, deduped."""
import unittest
from unittest.mock import patch
from artdrift_parismusees_targeted_wave import (
    ids_from_search, hydrate, relevant, source_candidates
)
from test_artdrift_parismusees_verified_import import OBJECT,RIGHTS,IMAGE

class ParisMuseesTargetedTests(unittest.TestCase):
    def test_search_requires_positive_official_node_id(self):
        d={"searchAPISearch":{"documents":[
            {"nid_entier_s":226737},{"nid_entier_s":0},
            {"nid_entier_s":"226737"},{"nid_entier_s":7.5},
            {"nid_entier_s":True},{}]}}
        self.assertEqual(ids_from_search(d),["226737"])

    def test_source_search_uses_index_and_image_libre_filter(self):
        def fake(query,token):
            self.assertIn('image_libre_bool_s',query)
            self.assertIn('type_contenu_chaine_s',query)
            self.assertNotIn(token,query)
            return {"searchAPISearch":{"documents":[{"nid_entier_s":226737}]}}
        with patch("artdrift_parismusees_targeted_wave.graphql",side_effect=fake):
            with patch("artdrift_parismusees_targeted_wave.time.sleep"):
                self.assertEqual(source_candidates("test-secret",words=("peinture","portrait")),
                                 ["226737"])

    def test_hydration_holds_uncleared_media_out(self):
        def fake(query,token):
            self.assertIn('field_visuels.entity.field_image_libre',query)
            self.assertIn('field:"nid"',query)
            self.assertNotIn(token,query)
            return {"nodeQuery":{"entities":[dict(OBJECT)]}}
        with patch("artdrift_parismusees_targeted_wave.graphql",side_effect=fake):
            with patch("artdrift_parismusees_targeted_wave.time.sleep"):
                records=hydrate("test-secret",["226737"])
        self.assertEqual(len(records),1)
        self.assertTrue(relevant(records[0]))
        self.assertFalse(relevant({...OBJECT,"fieldVisuels":[]}))
        self.assertFalse(relevant({...OBJECT,"fieldDateProduction":{"startYear":1977}}))
        self.assertFalse(relevant({...OBJECT,"fieldOeuvreTypesObjet":[
            {"entity":{"name":"Sculpture"}}]}))

if __name__=="__main__":
    unittest.main()
