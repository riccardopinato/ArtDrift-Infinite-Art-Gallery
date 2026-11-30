"""Paris Musées incremental source search remains legal, source-qualified, deduped."""
import unittest
from unittest.mock import patch
from artdrift_parismusees_targeted_wave import (
    ids_from_search, hydrate, relevant, source_candidates, search_words_for_wave
)
from test_artdrift_parismusees_verified_import import OBJECT,RIGHTS,IMAGE

class ParisMuseesTargetedTests(unittest.TestCase):
    def test_second_wave_is_independent_and_bounded(self):
        old=search_words_for_wave(1)
        new=search_words_for_wave(2)
        self.assertEqual(len(old),24)
        self.assertEqual(len(new),25)
        self.assertEqual(len(set(w.casefold() for w in new)),25)
        self.assertFalse(set(w.casefold() for w in old) & set(w.casefold() for w in new))
        with self.assertRaisesRegex(ValueError,"Unsupported"):
            search_words_for_wave(3)

    def test_second_wave_queries_distinct_official_painting_leads(self):
        seen=[]
        def fake(query,token):
            seen.append(query)
            self.assertIn('image_libre_bool_s',query)
            self.assertIn('type_contenu_chaine_s',query)
            self.assertNotIn(token,query)
            return {"searchAPISearch":{"documents":[{"nid_entier_s":215432}]}}
        with patch("artdrift_parismusees_targeted_wave.graphql",side_effect=fake):
            results=source_candidates("test-secret",words=search_words_for_wave(2),
                                      limit=3200,pages_per_term=1)
        self.assertEqual(results,["215432"])
        self.assertEqual(len(seen),25)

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
        self.assertFalse(relevant({**OBJECT,"fieldVisuels":[]}))
        self.assertFalse(relevant({**OBJECT,"fieldDateProduction":{"startYear":1977}}))
        self.assertFalse(relevant({**OBJECT,"fieldOeuvreTypesObjet":[
            {"entity":{"name":"Sculpture"}}]}))

if __name__=="__main__":
    unittest.main()
