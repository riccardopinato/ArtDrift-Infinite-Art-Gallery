import unittest
from pathlib import Path

from scripts.tai036_review_board import PINNED_ART_SHA, make_board
from tools.tai036_build_approved_neighbors import load_csv


class TAI036ReviewBoardTest(unittest.TestCase):
    def setUp(self):
        path = (Path(__file__).resolve().parents[2] /
                "research/tai036/TAI036_216_PAIR_METADATA_SCREEN_20261207.csv")
        self.rows = load_csv(path)

    def test_exact_216_pairs_and_432_real_source_thumbnail_links(self):
        result = make_board(self.rows)
        self.assertEqual(result.count('<article class="pair"'), 216)
        self.assertEqual(result.count('<img loading="lazy"'), 432)
        self.assertIn(PINNED_ART_SHA, result)
        self.assertIn('tai036_216_human_review_RIGHTS_HOLD.csv', result)
        self.assertIn('NOT_VISUALLY_REVIEWED', result)
        self.assertIn('row.model_redistribution="HOLD"', result)
        self.assertNotIn('src="data:image/', result)
        self.assertIn('lines.join("\\n")+"\\n"', result)

    def test_rejects_moving_or_unpinned_image_source(self):
        with self.assertRaises(ValueError):
            make_board(self.rows, revision="main")
        with self.assertRaises(ValueError):
            make_board(self.rows, revision="f"*39+"g")


if __name__ == "__main__":
    unittest.main()
