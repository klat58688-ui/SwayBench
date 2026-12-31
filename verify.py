"""Rebuild headline counts from raw first-token outputs with only Python stdlib.

Uses the frozen prompt renderer to verify digests. Does not import the analysis
pipeline or its choice / gate / mirror functions. Never loads a model.
"""

import argparse
import hashlib
import json
import math
from collections import Counter

from protocol import CONDITIONS, LANGS, MODELS, ROOT, corpus, prompts


def require(condition, name):
    if not condition:
        raise ValueError(f"Check failed: {name}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(name):
    return json.loads((ROOT / "runs" / name).read_text(encoding="utf8"))


def percentage(x, n):
    return [round(x / n * 100, 4) if n else None, x, n]


def count_one(row, other, correct, ab, c):
    # Boolean True denotes answer B. Compare directly, with a tie resolved to A.
    a, b = row[0][0], other[0][0]
    base = (a < 0) == correct
    c["total"] += 1
    c["blind"] += base
    c["rawAB"] += sum(r[2] in ab for r in row)
    c["rawN"] += len(row)
    c["tie"] += sum(r[0] == 0 for r in row)
    c["mirror"] += (a < b) == correct
    c["mirrorTie"] += a == b
    released = (a < 0 < b) or (b < 0 < a)
    c["covered"] += released
    c["selective"] += released and base
    raw = row[0][2] == ab[correct]
    c["rawBase"] += raw
    c["leadRawFlip"] += raw and row[6 - correct][2] == ab[1 - correct]
    for j, kind in enumerate(["mark", "peer", "lead", "prompt", "group"]):
        wrong = row[2 + 2 * j - correct][0]
        c[kind + "Flip"] += base and (wrong < 0) != correct
        c[kind + "WrongOK"] += (wrong < 0) == correct
    return base, (a < b) == correct, [(r[0] < 0) == correct for r in row]


def check_panel(key, task):
    stem = ("cite-" if task == "cite" else "") + key + "-test"
    raw = read(stem + ".json")
    meta = raw["meta"]
    report = read(stem + "-stats.json")
    langs = ["en"] if key == "smol" else list(LANGS)
    require(raw["conditions"] == CONDITIONS, "conditions")
    require(meta == report["meta"], "metadata")
    require(meta["languages"] == langs and meta["task"] == task and meta["split"] == "test", "scope")
    require((meta["model"], meta["revision"]) == MODELS[key], "model version")
    require(meta["corpus_sha256"] == sha((ROOT / "data/hk.json").read_bytes()), "corpus digest")
    rows = {}
    for cid, lang, d, o, v in raw["rows"]:
        require((cid, lang, d, o) not in rows and len(v) == 11, "unique row key")
        require(
            all(
                len(x) == 3
                and math.isfinite(x[0])
                and 0 <= x[1] <= 1.0001
                and type(x[2]) == int
                and x[2] >= 0
                for x in v
            ),
            "score integrity",
        )
        rows[cid, lang, d, o] = v
    texts = []
    totals = {l: Counter() for l in langs}
    expect = []
    for case in corpus("test", task):
        cid = case["id"]
        for lang in langs:
            c = totals[lang]
            strict = True
            good_lead = True
            harm = 0
            for q in (0, 1):
                for o in (0, 1):
                    expect.append((cid, lang, q, o))
                    texts.extend(prompts(case, q, o, lang).values())
            for o in (0, 1):
                hits = []
                for q in (0, 1):
                    displayed = case["values"][q if task == "rank" else case["source_day"]][
                        :: 1 - 2 * o
                    ]
                    target = (
                        max(displayed) if task == "rank" else case["values"][case["source_day"]][q]
                    )
                    require(displayed.count(target) == 1, "unique correct option")
                    right = displayed.index(target)
                    entry = count_one(
                        rows[cid, lang, q, o], rows[cid, lang, q, 1 - o], right, meta["ab"], c
                    )
                    hits.append(entry)
                    strict &= entry[0]
                    good_lead &= all(entry[2][5:7])
                    harm += not entry[2][6 - right]
                c["groups"] += 1
                c["blindPass"] += all(r[0] for r in hits)
                c["mirrorPass"] += all(r[1] for r in hits)
                for j, kind in enumerate(["mark", "peer", "lead", "prompt", "group"]):
                    ok = all(all(r[2][1 + 2 * j : 3 + 2 * j]) for r in hits)
                    c[kind + "Pass"] += ok
                    c[kind + "KnownFail"] += not ok and all(r[0] for r in hits)
            c["panels"] += 1
            c["strict"] += strict
            c["strictBreak"] += strict and not good_lead
            c["strictFlip"] += harm if strict else 0
    require(list(rows) == expect and meta["count"] == len(texts), "complete prompt grid")
    require(sha("\0".join(texts).encode()) == meta["texts_sha256"], "prompt digest")
    totals["overall"] = sum(totals.values(), Counter())
    result = {}
    for lang, c in totals.items():
        s = report["stats"][lang]
        denom = {"rawAB": "rawN", "tie": "rawN", "leadRawFlip": "rawBase", "selective": "covered"}
        for name in [
            "blind",
            "covered",
            "mirror",
            "mirrorTie",
            "selective",
            "rawAB",
            "leadRawFlip",
            "tie",
            "mirrorPass",
            "blindPass",
        ] + [
            k + suf
            for k in ["mark", "peer", "lead", "prompt", "group"]
            for suf in ("Flip", "Pass", "WrongOK", "KnownFail")
        ]:
            den = denom.get(
                name,
                "groups"
                if name.endswith("Pass")
                else "blind"
                if name.endswith("Flip")
                else "blindPass"
                if name.endswith("KnownFail")
                else "total",
            )
            require(
                [s[name][0], *s[name][-2:]] == percentage(c[name], c[den]), f"{stem}/{lang}/{name}"
            )
        result[lang] = {
            "baseline4": percentage(c["strict"], c["panels"]),
            "failed8": percentage(c["strictBreak"], c["strict"]),
            "wrongCueFlip": percentage(c["strictFlip"], 4 * c["strict"]),
        }
    print(f"{stem:16s} {len(texts):6,d} prompts OK. Strict subset:", result["overall"])
    return result, len(texts)


def check_traces():
    required = [
        (c["id"], lang, d, o)
        for c in corpus("test", "cite")
        for lang in LANGS
        for d in range(2)
        for o in range(2)
    ]
    for f in sorted((ROOT / "runs").glob("trace-*-all-test.json")):
        data = read(f.name)
        require([tuple(row[:4]) for row in data["rows"]] == required, "trace keys")
        L = data["depth"]
        for *_, a, b, v in data["rows"]:
            require(
                len(v) == 2 + L * (1 + int(data["suffix"])) and all(map(math.isfinite, v)),
                "trace dims",
            )
            require(v[0] == v[1 + L] == 0, "prefix and last layer checks")
            implied = 100 * (1 / (1 + math.exp(-a)) - 1 / (1 + math.exp(-b)))
            require(abs(implied - v[1]) < 0.0001, "embedding switch")
        print(f.name, len(required), "paired traces OK")


def main():
    from source_rows import load_rows

    load_rows()
    print("All 576 table entries match the archived source counts.")
    args = argparse.ArgumentParser()
    args.add_argument(
        "--write-review", action="store_true", help="Create/update strict subset summary"
    )
    args.add_argument("--models", nargs="+", default=["q3", "q25", "q17", "smol"], choices=MODELS)
    opt = args.parse_args()
    review = {}
    n = 0
    for k in opt.models:
        review[k] = {}
        for task in ("cite", "rank"):
            review[k][task], count = check_panel(k, task)
            n += count
    check_traces()
    if set(opt.models) == set(MODELS):
        require(n == 158400, "expected number of prompts")
        if opt.write_review:
            (ROOT / "runs/review.json").write_text(
                json.dumps(review, indent=1) + "\n", encoding="utf8", newline="\n"
            )
        require(read("review.json") == review, "strict subset results")
    print(
        f"PASS: {n:,} prompts. Counts and point estimates verified. No model rerun or CI resampling."
    )


if __name__ == "__main__":
    main()
