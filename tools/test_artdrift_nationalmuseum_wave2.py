"""Second Nationalmuseum wave never imports an existing source accession."""
import json
from pathlib import Path
import tempfile
import unittest
from artdrift_nationalmuseum_wave2 import (
    existing_source_ids, update_wave2_counts, PACK1,
)
from artdrift_nationalmuseum_acquire import discover

class NationalmuseumWave2Tests(unittest.TestCase):
    def test_prior_source_ids_required_and_unique(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/PACK1
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps([
                {"museum_source":"nationalmuseum","museum_native_id":"123"},
                {"museum_source":"nationalmuseum","museum_native_id":"124"}]))
            self.assertEqual(existing_source_ids(root),{"123","124"})
            p.write_text(json.dumps([
                {"museum_source":"nationalmuseum","museum_native_id":"123"},
                {"museum_source":"nationalmuseum","museum_native_id":"123"}]))
            with self.assertRaises(ValueError):
                existing_source_ids(root)

    def test_new_count_is_separate_from_first_wave(self):
        content=("const int fastTrackNationalmuseumNetNewCount = 99;\n"
                 "const int fastTrackNationalmuseumWave2NetNewCount = 0;\n"
                 "const int fastTrackNationalmuseumWave2PinnedCount = 0;\n")
        updated=update_wave2_counts(content,42)
        self.assertIn("fastTrackNationalmuseumNetNewCount = 99;",updated)
        self.assertIn("fastTrackNationalmuseumWave2NetNewCount = 42;",updated)
        self.assertIn("fastTrackNationalmuseumWave2PinnedCount = 42;",updated)

if __name__=="__main__":
    unittest.main()
