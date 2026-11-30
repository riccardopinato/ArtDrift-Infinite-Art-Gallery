"""Crosswalk cannot fabricate museum metadata or clear image rights."""
import unittest
import artdrift_fng_archived_facts as f

class FNGArchiveFacts(unittest.TestCase):
    def example(self):
        data={"descriptionSet":[{"identifier":[{"id":"A II 1444"}],
                "title":[{"value":"Original title"}],
                "creator":[{"value":"Historical Painter"}],
                "date":[{"value":"1893"}],"type":[{"value":"painting"}]}]}
        source={"matches":[{
            "key":"AII1444",
            "claims":[{"source_accession":"A II 1444","museum_key":"ateneum_helsinki",
                        "commons_file_id":"commons:1"}],
            "archived_metadata_occurrences":[{"field":"id","source_path":"descriptionSet/0/identifier/0"}],
        }]}
        return data,source
    def test_exact_factual_fields_remain_on_hold(self):
        raw,claims=self.example()
        r=f.facts(raw,claims)
        self.assertEqual(r["distinct_inventory_records"],1)
        self.assertEqual(r["rows"][0]["archival_object_records"][0]["source_fields"]["title"],["Original title"])
        self.assertFalse(r["commercial_release_approved"])
        self.assertEqual(r["image_bytes_downloaded"],0)
        self.assertEqual(r["app_visible_artworks_added"],0)
    def test_multilingual_title_and_recursive_dictionary_fields(self):
        raw,claims=self.example()
        raw["descriptionSet"][0]["title"]=[{"fi":"Metsämaisema","en":"Forest scene"}]
        report=f.facts(raw,claims)
        value=report["rows"][0]["archival_object_records"][0]
        self.assertIn("Metsämaisema",value["source_fields"]["title"])
        self.assertIn("Forest scene",value["source_fields"]["title"])
        self.assertIn("title",value["original_record_field_names"])

    def test_changed_accession_blocks_all_approval(self):
        raw,claims=self.example()
        raw["descriptionSet"][0]["identifier"][0]["id"]="UNKNOWN"
        with self.assertRaises(ValueError):
            f.facts(raw,claims)
    def test_malformed_museum_source_fails(self):
        with self.assertRaises(ValueError):
            f.facts([],{"matches":[]})

if __name__=="__main__":
    unittest.main()
