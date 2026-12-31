"""Check per-question release regressions and exact prompt matching without weights."""

import copy
import itertools
import json
import unittest

from compare import blocked, compare, from_policies
from protocol import ROOT


def row(status):
    raw = json.loads((ROOT / "examples/result.json").read_text(encoding="utf8"))
    for q, value in enumerate(status):
        delta = 1 if q == 0 else -1
        raw["outputs"][22 * q][0] = -delta if value == "wrong" else delta
        raw["outputs"][22 * q + 11][0] = (
            0 if value == "held" else delta if value == "wrong" else -delta
        )
    return {"local": raw}


class ComparisonTest(unittest.TestCase):
    def test_same_total_different_failures(self):
        data = compare(row(["wrong", "right"]), row(["right", "wrong"]))
        m = data["counts"]
        self.assertEqual((m["baseWrong"], m["newWrong"], m["fixed"], m["addedError"]), (1, 1, 1, 1))
        self.assertTrue(blocked(m, True))
        self.assertEqual(m["commonClean"], 0)
        self.assertEqual((m["newFlip"], m["baseFlip"]), (0, 0))

    def test_tie_and_abstention(self):
        data = compare(row(["right", "wrong"]), row(["held", "held"]))
        m = data["counts"]
        self.assertEqual((m["toReview"], m["fixed"], m["newHeld"]), (1, 0, 2))
        self.assertTrue(blocked(m, False, 1))
        self.assertFalse(blocked(m, True, 2))

    def test_all_transitions(self):
        keys = ["right", "held", "wrong"]
        for a, b in itertools.product(keys, repeat=2):
            report = compare(row([a, a]), row([b, b]))
            self.assertEqual(report["transitions"][a][b], 2)
            self.assertEqual(len(report["changed"]), 0 if a == b else 2)
            self.assertEqual(report["counts"]["addedError"], 2 * int(b == "wrong" and a != b))

    def test_no_unpaired_or_malformed_data(self):
        first = row(["right", "right"])
        altered = copy.deepcopy(first)
        altered["local"]["prompts"][6] += "extra"
        with self.assertRaises(ValueError):
            compare(first, altered)
        with self.assertRaises(ValueError):
            compare(first, {})
        altered = copy.deepcopy(first)
        altered["local"]["outputs"][0][0] = float("nan")
        with self.assertRaises(ValueError):
            compare(first, altered)
        second = copy.deepcopy(first)
        second["local"]["case"]["title"] += " update"
        from serve import create_inputs

        second["local"]["prompts"] = create_inputs(second["local"]["case"])
        with self.assertRaises(ValueError):
            compare(first, second)

    def test_policy_witness(self):
        a, b = from_policies("q3"), from_policies("q25")
        report = compare(a, b)
        m = report["counts"]
        self.assertEqual((m["baseHeld"], m["newHeld"], m["queries"]), (68, 3, 96))
        self.assertEqual((m["baseWrong"], m["newWrong"]), (0, 0))
        self.assertEqual((m["commonClean"], m["baseFlip"], m["newFlip"]), (122, 122, 51))
        self.assertEqual(
            [e for e in report["changed"] if e[2] == "right"], [["P006", 1, "right", "held"]]
        )
        self.assertEqual(report["transitions"]["held"]["right"], 66)
        self.assertFalse(compare(a, a)["changed"])
