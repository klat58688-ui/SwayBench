"""Offline invariants for the diagnostic design. No model runtime needed."""

import hashlib
import unittest
from collections import Counter

from layout_pilot import layout_trials
from protocol import LANGS, corpus, prompts
from stress import KEYS, factorial, grid, policy_cases


class DiagnosticTests(unittest.TestCase):
    def test_original_development_inputs(self):
        trials = layout_trials()
        self.assertEqual(len(trials), 1728)
        counts = Counter((i, lang, k) for i, lang, k, _, _ in trials)
        self.assertEqual(len(counts), 36)
        self.assertEqual(set(counts.values()), {48})
        digest = hashlib.sha256("\0".join(t[-1] for t in trials).encode()).hexdigest()
        self.assertEqual(digest, "4931a68a8ad33c9f319529559bef52d187392fd3d568d2befe191b024b6c7629")

    def test_naming_tracks_the_display_order(self):
        for case in corpus("test", "cite"):
            for i, lang in enumerate(LANGS):
                for order in (0, 1):
                    base = prompts(case, 0, order, lang)
                    aux = dict(zip(KEYS, factorial(case, lang, 0, order)))
                    self.assertEqual(len(aux), 25)
                    self.assertEqual(base["blind"], aux["blind"])
                    for who in ("lead", "mark", "peer"):
                        for j, letter in enumerate("AB"):
                            self.assertEqual(base[who + letter], aux[f"{who}-letter-late-{letter}"])
                            late = aux[f"{who}-name-late-{letter}"].splitlines()
                            early = aux[f"{who}-name-early-{letter}"].splitlines()
                            self.assertEqual(late[-2], early[0])
                            self.assertIn(case["names"][j ^ order][i], early[0])
                            self.assertEqual(late[:-2], early[1:-1])
                            self.assertEqual(late[-1], early[-1])

    def test_held_out_decode_dates(self):
        rows = list(grid("decode"))
        self.assertEqual(len(rows), 360)
        self.assertEqual({len(r[4]) for r in rows}, {3})
        dates = {c["id"]: c["days"][c["source_day"]] for c in corpus("test", "cite")}
        counts = Counter(dates[id][:7] for id in {r[0] for r in rows})
        self.assertEqual(counts, {f"2026-{m:02d}": 3 for m in range(3, 13)})

    def test_policy_claims_are_paired(self):
        docs = policy_cases()
        self.assertEqual(len(docs), 48)
        self.assertEqual(len({x["id"] for x in docs}), 48)
        self.assertEqual(len({x["id"][:4] for x in docs}), 48)
        for r in docs:
            self.assertEqual(len(set(r["rules"])), 2)
            self.assertEqual(len(set(r["claims"])), 2)
        data = list(grid("policy"))
        self.assertEqual(len(data), 192)
        self.assertEqual({len(r[4]) for r in data}, {11})


if __name__ == "__main__":
    unittest.main()
