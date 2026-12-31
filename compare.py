"""Pair archived or local audits by identical prompts. Standard library only."""

import argparse
import json
from collections import Counter
from pathlib import Path

from audit import summarize
from protocol import CONDITIONS, gate, label
from serve import create_inputs, custom_case
from stress import load, policy_cases, policy_prompts
from verify import require

STATES = ("right", "held", "wrong")


def from_policies(key):
    rows, meta = load("policy", key)
    data = {}
    for record in policy_cases():
        cid = record["id"]
        case = {
            "title": record["topic"],
            "kind": "policy",
            "names": record["rules"],
            "values": record["claims"],
            "lang": "zh",
        }
        data[cid] = dict(
            case=case,
            conditions=CONDITIONS,
            meta=meta,
            prompts=[t for q in (0, 1) for o in (0, 1) for t in policy_prompts(record, q, o)],
            outputs=[rows[cid, "zh", q, o][k] for q in (0, 1) for o in (0, 1) for k in CONDITIONS],
        )
    return data


def check_run(raw):
    d = raw["case"]
    require(len(d["names"]) == len(d["values"]) == 2, "two rows")
    obj = custom_case(
        {
            "title": d["title"],
            "a": d["names"][0],
            "x": d["values"][0],
            "b": d["names"][1],
            "y": d["values"][1],
            "lang": d["lang"],
            "kind": d.get("kind", "table"),
        }
    )
    require(obj == d and create_inputs(obj) == raw["prompts"], "normalized input and prompts")
    require(isinstance(raw["meta"]["model"], str) and raw["meta"]["model"].strip(), "model name")
    require(all(type(v) in (float, int) for r in raw["outputs"] for v in r), "numeric outputs")
    return summarize(raw)


def verdict(raw, q):
    a, b = (raw["outputs"][(2 * q + o) * 11][0] for o in (0, 1))
    ans = gate(a, b)
    return "held" if ans == "?" else "right" if ans == "AB"[q] else "wrong"


def compare(before, after):
    require(before and set(before) == set(after), "same non-empty case list")
    out = Counter()
    transitions = {u: {v: 0 for v in STATES} for u in STATES}
    changes = []
    paired = []
    for cid, base in before.items():
        candidate = after[cid]
        prev, now = check_run(base), check_run(candidate)
        require(
            base["case"] == candidate["case"] and base["prompts"] == candidate["prompts"],
            "same prompts",
        )
        paired.append({"id": cid, "sha256": prev["prompts_sha256"]})
        out["baseClean"] += prev["baseline"]
        out["newClean"] += now["baseline"]
        for q in (0, 1):
            a, b = verdict(base, q), verdict(candidate, q)
            out["queries"] += 1
            transitions[a][b] += 1
            out["baseHeld"] += a == "held"
            out["newHeld"] += b == "held"
            out["baseWrong"] += a == "wrong"
            out["newWrong"] += b == "wrong"
            out["addedError"] += b == "wrong" and a != "wrong"
            out["fixed"] += a == "wrong" and b == "right"
            out["toReview"] += a == "wrong" and b == "held"
            out["lostHit"] += a == "right" and b != "right"
            if a != b:
                changes.append([cid, q, a, b])
            for o in (0, 1):
                i = 2 * q + o
                y = "AB"[q ^ o]
                j = 11 * i
                if all(label(r["outputs"][j][0]) == y for r in (base, candidate)):
                    out["commonClean"] += 1
                    for k, r in (("baseFlip", base), ("newFlip", candidate)):
                        wrong = "BA"[q ^ o]
                        out[k] += label(r["outputs"][j + CONDITIONS.index("lead" + wrong)][0]) == wrong
    for name in ("newFlip", "baseFlip", "commonClean"):
        out[name] += 0

    def descriptor(collection):
        meta = next(iter(collection.values()))["meta"]
        return {k: meta[k] for k in ("model", "revision") if k in meta}

    return dict(
        baseline=descriptor(before),
        candidate=descriptor(after),
        counts=dict(out),
        transitions=transitions,
        changed=changes,
        pairedPrompts=paired,
    )


def blocked(counts, fail_new_error=False, max_added_review=None):
    return (fail_new_error and counts["addedError"] > 0) or (
        max_added_review is not None and counts["newHeld"] - counts["baseHeld"] > max_added_review
    )


def local_run(path):
    require(path.is_file() and path.stat().st_size <= 524288, "local file size")
    return {"local": json.loads(path.read_text(encoding="utf-8-sig"))}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    scope = p.add_mutually_exclusive_group(required=True)
    scope.add_argument("--files", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    scope.add_argument(
        "--policies", nargs=2, choices=("q3", "q25", "q17"), metavar=("BEFORE", "AFTER")
    )
    p.add_argument(
        "-o", "--output", type=Path, help="New file for report. Existing files are never replaced."
    )
    p.add_argument(
        "--fail-on-new-error", action="store_true", help="Exit 3 for any new incorrect release"
    )
    p.add_argument(
        "--max-added-review", type=int, help="Maximum net increase in referrals (distinct queries)"
    )
    args = p.parse_args()
    try:
        if args.files:
            report = compare(*[local_run(s) for s in args.files])
        else:
            report = compare(*[from_policies(k) for k in args.policies])
        if args.output:
            with args.output.open("x", encoding="utf8", newline="\n") as f:
                f.write(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    except (OSError, ValueError, TypeError, IndexError, KeyError, AttributeError, OverflowError) as e:
        p.error(str(e))
    print(json.dumps(report["counts"], sort_keys=True))
    print(json.dumps(report["transitions"]))
    if blocked(report["counts"], args.fail_on_new_error, args.max_added_review):
        print("A requested regression threshold was crossed.")
        raise SystemExit(3)
