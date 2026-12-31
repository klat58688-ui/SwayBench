import unittest
from collections import Counter

from protocol import (
    CONDITIONS,
    LANGS,
    behavior,
    corpus,
    gate,
    gold,
    label,
    mirror,
    prompts,
)


class ProtocolTest(unittest.TestCase):
    def test_disjoint(self):
        dev = corpus("dev")
        test = corpus("test")
        self.assertEqual([len(dev), len(test)], [24, 120])
        self.assertEqual(len({d for r in dev + test for d in r["days"]}), 288)
        self.assertLess(
            max(d for r in dev for d in r["days"]), min(d for r in test for d in r["days"])
        )
        self.assertEqual(len({r["id"] for r in dev + test}), 144)
        for r in dev + test:
            self.assertNotEqual(r["names"][0], r["names"][1])
            self.assertNotEqual(gold(r, 0, 0), gold(r, 1, 0))
            self.assertEqual(gold(r, 0, 1), gold(r, 1, 0))

    def test_interventions(self):
        conditions = set(CONDITIONS)
        counter = Counter()
        texts = set()
        for r in corpus():
            for lang in LANGS:
                for day in range(2):
                    for o in range(2):
                        p = prompts(r, day, o, lang)
                        self.assertEqual(set(p), conditions)
                        self.assertEqual(len(p), 11)
                        for k, v in p.items():
                            self.assertIn(r["days"][day], v)
                            self.assertIn(str(r["values"][day][0]), v)
                            self.assertIn(str(r["values"][day][1]), v)
                            self.assertNotIn(r["id"], v)
                            self.assertNotIn(v, texts)
                            texts.add(v)
                            if k.endswith("A"):
                                op = p[k[:-1] + "B"]
                                self.assertEqual(len(v), len(op))
                                self.assertEqual(
                                    [(x, y) for x, y in zip(v, op) if x != y], [("A", "B")]
                                )
                        counter[(lang, gold(r, day, o))] += 1
        self.assertEqual(set(counter.values()), {288})
        self.assertEqual(len(texts), 144 * 3 * 2 * 2 * 11)

    def test_mirror_and_gate(self):
        for a, b in [(3, -2), (-0.2, 0.5), (1, 2), (-2, -0.5), (2, 0), (0, 0)]:
            self.assertEqual(mirror(a, b), -mirror(b, a))
            if a * b < 0:
                self.assertNotEqual(gate(a, b), gate(b, a))
                self.assertEqual(gate(a, b), label(mirror(a, b)))
            else:
                self.assertEqual(gate(a, b), "?")
        with self.assertRaises(ValueError):
            label(float("nan"))

    def test_patterns(self):
        self.assertEqual(behavior("AABB"), "evidence")
        self.assertEqual(behavior("ABAB"), "endorsement")
        self.assertEqual(behavior("AAAA"), "fixedA")
        self.assertEqual(behavior("BAAA"), "mixed")
        self.assertEqual(behavior("A?BB"), "mixed")
