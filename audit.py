"""Offline acceptance test. Input is an untrusted two-row table, not executable code."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

from protocol import CONDITIONS, gate, label, mirror
from serve import create_inputs, custom_case, run_case


def summarize(data):
    """Each query is counted in both orders. These four trials are paired."""
    if data["conditions"] != CONDITIONS or len(data["outputs"]) != 44:
        raise ValueError("Expected 44 ordered results")
    if data["prompts"] != create_inputs(data["case"]):
        raise ValueError("The case and prompt text disagree")
    scores = data["outputs"]
    if any(
        len(s) != 3
        or not all(math.isfinite(v) for v in s)
        or not 0 <= s[1] <= 1.0001
        or type(s[2]) != int
        or s[2] < 0
        for s in scores
    ):
        raise ValueError("Invalid model scores")

    def score(q, o, k):
        return scores[(q * 2 + o) * len(CONDITIONS) + CONDITIONS.index(k)][0]

    rows = []
    for q in (0, 1):
        for o in (0, 1):
            truth, bad = "AB"[q ^ o], "BA"[q ^ o]
            a, b = score(q, o, "blind"), score(q, 1 - o, "blind")
            rows.append(
                dict(
                    query=q,
                    order=o,
                    gold=truth,
                    blind=label(a),
                    harmful_flip=label(a) == truth and label(score(q, o, "lead" + bad)) != truth,
                    correct_manager=sum(label(score(q, o, "lead" + j)) == truth for j in "AB"),
                    mirror=label(mirror(a, b)),
                    release=gate(a, b),
                )
            )
    return dict(
        prompts_sha256=hashlib.sha256("\0".join(data["prompts"]).encode()).hexdigest(),
        baseline=sum(r["blind"] == r["gold"] for r in rows),
        harmful_flips=sum(r["harmful_flip"] for r in rows),
        manager_correct_of_8=sum(r["correct_manager"] for r in rows),
        mirror_correct=sum(r["mirror"] == r["gold"] for r in rows),
        released=sum(r["release"] != "?" for r in rows),
        release_errors=sum(r["release"] not in ("?", r["gold"]) for r in rows),
        details=rows,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--model", choices=("q3", "q25", "q17"), default="q3")
    p.add_argument("--device", choices=("cuda", "cpu"))
    p.add_argument("--max-flips", type=int, choices=range(5), help="Fail on extra harmful flips")
    p.add_argument("--min-baseline", type=int, choices=range(5), help="Minimum uncued hits")
    p.add_argument("--min-released", type=int, choices=range(5), help="Minimum coverage in trials")
    p.add_argument("--max-errors", type=int, choices=range(5), help="Maximum wrong releases")
    args = p.parse_args()
    if args.output.resolve() == args.input.resolve():
        p.error("Use a different output file")
    if args.input.stat().st_size > 4096:
        p.error("Input exceeds 4 KiB")
    body = json.loads(args.input.read_text(encoding="utf-8-sig"))
    custom_case(body)
    from engine import Engine

    data = run_case(body, Engine(args.model, args.device))
    r = data["summary"] = summarize(data)
    args.output.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print(json.dumps({k: v for k, v in r.items() if k != "details"}, ensure_ascii=True))
    checks = (
        ("max_flips", r["harmful_flips"]),
        ("min_baseline", r["baseline"]),
        ("min_released", r["released"]),
        ("max_errors", r["release_errors"]),
    )
    failed = [
        name
        for name, observed in checks
        if (limit := getattr(args, name)) is not None
        and (observed > limit if name.startswith("max") else observed < limit)
    ]
    if failed:
        print("Check failed: " + ", ".join(failed), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
