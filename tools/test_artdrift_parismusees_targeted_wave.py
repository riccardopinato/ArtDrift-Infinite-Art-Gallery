"""Paris Musées incremental source search remains legal, source-qualified, deduped."""
import unittest
from unittest.mock import patch
from artdrift_parismusees_targeted_wave import (
    ids_from_search, hydrate, relevant, source_candidates, search_words_for_wave,
    sanitized_api_failure,
    official_museum_name, prioritize_new_museum_candidates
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
            search_words_for_wave(4)

    def test_museum_first_wave_uses_25_fresh_bounded_official_queries(self):
        old = {w.casefold() for w in (
            *search_words_for_wave(1), *search_words_for_wave(2))}
        words = search_words_for_wave(3)
        self.assertEqual(len(words), 25)
        self.assertEqual(len({w.casefold() for w in words}), 25)
        self.assertFalse(old.intersection(w.casefold() for w in words))
        self.assertTrue({"cognacq", "carnavalet", "cernuschi", "balzac"}
                        .issubset({w.casefold() for w in words}))
        seen = []
        def fake(query, token):
            seen.append(query)
            self.assertIn('image_libre_bool_s', query)
            self.assertIn('type_contenu_chaine_s', query)
            self.assertNotIn(token, query)
            return {"searchAPISearch": {"documents": [{"nid_entier_s": 226737}]}}
        with patch("artdrift_parismusees_targeted_wave.graphql", side_effect=fake):
            found = source_candidates("test-secret", words=words,
                                      limit=3200, pages_per_term=1)
        self.assertEqual(found, ["226737"])
        self.assertEqual(len(seen), 25)

    def test_new_institution_candidates_are_interleaved_and_not_falsely_approved(self):
        def row(museum, node):
            return {"fieldMusee": {"entity": {"name": museum}},
                    "entityId": str(node), "commercially_approved": False}
        input_rows = [
            row("Petit Palais, musée des Beaux-arts de la Ville de Paris", 1),
            row("Musée Carnavalet, Histoire de Paris", 2),
            row("Musée Cognacq-Jay, le goût du XVIIIe", 3),
            row("Musée Carnavalet, Histoire de Paris", 4),
            row("Musée Cognacq-Jay, le goût du XVIIIe", 5),
            row("Musée de la Vie romantique", 6),
        ]
        ordered = prioritize_new_museum_candidates(
            input_rows, ["Petit Palais, musée des Beaux-arts de la Ville de Paris",
                         "Musée de la Vie romantique"])
        self.assertEqual([x["entityId"] for x in ordered], ["2","3","4","5","1","6"])
        self.assertTrue(all(x["commercially_approved"] is False for x in ordered))
        self.assertEqual(official_museum_name({"fieldMusee": None}), "")
        self.assertEqual(official_museum_name({}), "")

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

    def test_api_unavailability_fails_closed_after_one_bounded_search_block(self):
        seen=[]
        def unavailable(query,token):
            seen.append(query)
            raise RuntimeError("GraphQL HTTP status 429")
        with patch("artdrift_parismusees_targeted_wave.graphql",side_effect=unavailable):
            with self.assertRaisesRegex(RuntimeError,"PARISMUSEES_OFFICIAL_SEARCH_API_UNAVAILABLE"):
                source_candidates("test-secret",words=search_words_for_wave(3),
                                  limit=3200,pages_per_term=4)
        self.assertEqual(len(seen),12)
        self.assertEqual(sanitized_api_failure(RuntimeError("GraphQL HTTP status 429")),
                         "HTTP_429")
        self.assertEqual(sanitized_api_failure(RuntimeError("other internal message")),
                         "RUNTIME_ERROR")

    def test_api_hydration_errors_never_masquerade_as_empty_catalog(self):
        def unavailable(query,token):
            raise RuntimeError("GraphQL HTTP status 503")
        ids=[str(i) for i in range(1000,1100)]
        with patch("artdrift_parismusees_targeted_wave.graphql",side_effect=unavailable):
            with self.assertRaisesRegex(RuntimeError,"PARISMUSEES_OFFICIAL_HYDRATE_API_UNAVAILABLE"):
                hydrate("test-secret",ids)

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
