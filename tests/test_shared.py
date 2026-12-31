"""Independent sanity checks, with no model inference or network requests."""

import importlib.util
import unittest
from itertools import product

from source_rows import load_rows, validate


class SourceTest(unittest.TestCase):
    def test_counts_and_breakdowns(self):
        data = load_rows()
        a, b = data["rows"]["H079b"]
        self.assertEqual(a["counts"], [29197, 20519, 2005, 51721])
        self.assertEqual(b["counts"], [47342, 8493, 515, 56350])
        self.assertEqual(a["records"], [59732] * 3)
        self.assertEqual(b["records"], [59738] * 3)
        a["counts"][0] += 1
        with self.assertRaises(ValueError):
            validate(data)
        a["counts"][3] += 1
        with self.assertRaises(ValueError):
            validate(data)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "requires optional NumPy")
class SharedTest(unittest.TestCase):
    def test_exclude_single_tie_or_miss(self):
        from shared_stats import MODELS, matched

        rows = {
            key: {
                ("H001a", "en", q, o): {"blind": [1 - 2 * (q ^ o)]}
                for q, o in product(range(2), repeat=2)
            }
            for key in MODELS
        }
        self.assertEqual(matched(rows), [("H001a", "en")])
        rows["q17"]["H001a", "en", 0, 0]["blind"] = [0]
        self.assertFalse(matched(rows))
        rows["q17"]["H001a", "en", 0, 0]["blind"] = [-1]
        self.assertFalse(matched(rows))

    def test_signed_difference_and_paired_weights(self):
        import numpy as np

        from shared_stats import bands, contrasts

        # Every block has an identical ratio, but block sizes vary.
        den = np.arange(1, 121)[:, None] * np.array([[12, 4, 4, 4]])
        cells = den[:, :, None, None, None] * np.array([1, 0, 0, 1])[None, None, None, None, :]
        cells = np.tile(cells, (1, 1, 3, 2, 1))
        pts, width, valid = bands(cells, den)
        self.assertTrue(np.all(pts == np.array([100, -100, -200])))
        self.assertEqual(valid, 5000)
        self.assertLess(width, 1e-9)
        flipped = cells[..., [1, 0, 3, 2]]
        self.assertTrue(np.array_equal(contrasts(cells), -contrasts(flipped)))
