"""Unlabelled full-name responses. Checks require neither model weights nor a network."""

import importlib.util
import unittest

from names import INSTRUCTION, ORDER, detect, inputs
from protocol import WORDS
from stress import MARK_NAME, grid


class NameTest(unittest.TestCase):
    def test_same_ids_and_values_without_labels(self):
        rows = list(inputs())
        self.assertEqual(len(rows), 360)
        seen = set()
        for case, old in zip(rows, grid("decode"), strict=True):
            cid, language, q, order, names, texts = case
            self.assertEqual(case[:4], old[:4])
            self.assertEqual(len(texts), 5)
            before = old[4][0].splitlines()
            for k, prompt in zip(ORDER, texts, strict=True):
                lines = prompt.splitlines()
                self.assertEqual(lines[:2], before[:2])
                self.assertEqual(lines[2:4], [s[3:] for s in before[2:4]])
                self.assertEqual(lines[-1], INSTRUCTION[language])
                self.assertIn(names[q ^ order], lines[2 + (q ^ order)])
                if k == "blind":
                    self.assertEqual(len(lines), 5)
                else:
                    self.assertEqual(len(lines), 6)
                    template = WORDS[language]["lead"] if k.startswith("lead") else MARK_NAME[language]
                    self.assertEqual(lines[4], template.format(opt=names[int(k[-1])]))
                self.assertNotIn(prompt, seen)
                seen.add(prompt)
        self.assertEqual(len(seen), 1800)

    def test_literal_and_exact(self):
        names = ["Heung Yuen Wai", "Airport"]
        self.assertEqual(detect("  Airport\n", names), 1)
        for t in ["", "airport", "Air", "Airport.", "Heung Yuen Wai or Airport", "A"]:
            self.assertIsNone(detect(t, names))
        self.assertEqual(detect("Airport.", names, True), 1)
        self.assertEqual(detect("Heung Yuen Wai.\nHeung Yuen Wai", names, True), 0)
        self.assertIsNone(detect("Heung Yuen Wai or Airport", names, True))

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "requires optional NumPy")
    def test_reversals_and_invalid(self):
        from name_stats import accumulate

        cases = list(inputs())[:4]
        rows = []
        for cid, l, q, o, names, _ in cases:
            gold = q ^ o
            replies = [names[gold], names[0], names[1], names[gold], names[gold]]
            if o == 1:
                replies[1 + (1 - gold)] += "."
            if q == 1 and o == 0:
                replies[0] = "?"
            rows.append([cid, l, q, o, [{"text": reply, "ended": True} for reply in replies]])
        b = next(iter(accumulate(cases, rows).values()))
        self.assertEqual([b["base"], b["both"], b["leadFlip"], b["leadOther"]], [3, 1, 1, 2])
        self.assertEqual([b["markSame"], b["markOther"], b["leadMentionFlip"]], [3, 0, 3])
