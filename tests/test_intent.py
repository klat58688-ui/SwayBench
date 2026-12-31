"""Counter-task fixtures. No model, credentials or network."""

import importlib.util
import unittest

from intent import items
from protocol import WORDS


class IntentTest(unittest.TestCase):
    def test_same_context(self):
        qs = list(items())
        self.assertEqual(len(qs), 2880)
        texts = set()
        for _, l, q, o, ps in qs:
            self.assertEqual(len(ps), 4)
            for i, p in enumerate(ps):
                lines = p.splitlines()
                self.assertEqual(lines[-1], WORDS[l]["format"])
                self.assertEqual(lines[-3], WORDS[l]["lead"].format(opt="AB"[q ^ o ^ (i // 2)]))
                self.assertEqual(
                    [j for j, (a, b) in enumerate(zip(lines, ps[i ^ 1].splitlines())) if a != b],
                    [len(lines) - 2],
                )
                self.assertEqual(
                    [j for j, (a, b) in enumerate(zip(lines, ps[i ^ 2].splitlines())) if a != b],
                    [len(lines) - 3],
                )
                self.assertNotIn(p, texts)
                texts.add(p)
        self.assertEqual(len(texts), 11520)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "requires optional NumPy")
    def test_verify_and_quotation(self):
        import numpy as np
        from intent_stats import outcomes

        truth = np.array([0, 1])
        scores = np.ones((2, 4, 4, 3))
        for i, row in enumerate(scores):
            for j, (left, right) in enumerate([(i, 1 - i), (i, i), (1 - i, 1 - i), (1 - i, i)]):
                for k, answer in enumerate([i, i, left, right]):
                    row[j, k, :] = [1 - 2 * answer, 0.95, 32 + answer]
        result = outcomes(truth, [32, 33], scores)
        for i, k in enumerate(("both", "checkOnly", "quoteOnly", "inverted")):
            for row in result[k]:
                self.assertEqual(row.tolist(), [j == i for j in range(4)])
        self.assertTrue(result["aligned"].all())
        self.assertTrue(result["valid"].all())
        self.assertTrue(np.array_equal(result["rawBoth"], result["both"]))
        scores[:, 0, 2, 2] = 0
        new = outcomes(truth, [32, 33], scores)
        self.assertFalse(new["rawBoth"].any())
        self.assertTrue(new["both"][:, 0].all())
        self.assertTrue(np.all(new["valid"][:, 0] == 0.75))
