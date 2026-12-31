"""Recount the main follow-up claims with Python's standard library, without loading weights."""

import argparse
import itertools
import math
from collections import Counter

from compare import compare, from_policies
from intent import CONDITIONS, SETTINGS, digest, groups_for, items
from names import load_names
from protocol import MODELS, corpus
from stress import load
from verify import read, require


def equals(metric, a, b, name):
    require(metric[3:] == [a, b], name + " counts")
    require(
        (not b and metric[0] is None) or (b and abs(metric[0] - 100 * a / b) < 0.000051),
        name + " rate",
    )


def scores_ok(cells):
    for v in cells:
        require(
            len(v) == 3
            and math.isfinite(v[0])
            and 0 <= v[1] <= 1.0001
            and type(v[2]) is int
            and v[2] >= 0,
            "score fields",
        )


def wording():
    results = read("transfer.json")
    whole = read("shared.json")
    group_counts = Counter()
    rejected = set()
    totals = {}
    for model in SETTINGS:
        data, meta = load("factorial", model)
        info = results[model]["factorial"]
        require(meta == info["meta"], "factorial metadata")
        stats = info["stats"]["overall"]
        clean = 0
        bad = Counter()
        for (cid, l, q, o), v in data.items():
            scores_ok(v.values())
            group_counts[cid + l] += 1
            true = q ^ o
            base = (v["blind"][0] < 0) == true
            if not base or v["blind"][0] == 0:
                rejected.add(cid + l)
            clean += base
            for k, score in v.items():
                if k.endswith("-" + "BA"[true]):
                    bad[k[:-2]] += base and (score[0] < 0) != true
        equals(stats["base"], clean, len(data), "base")
        require(len(bad) == 12, "12 cue combinations")
        for k, a in bad.items():
            equals(stats[k], a, clean, k)
        totals[model] = data
        print(
            model,
            meta["count"],
            "wording outputs. Manager before / after:",
            bad["lead-letter-early"],
            bad["lead-letter-late"],
            "of",
            clean,
        )
    require(len(group_counts) == 720 and set(group_counts.values()) == {12}, "models aligned")
    keep = set(group_counts) - rejected
    require(sorted(whole["selected"]) == sorted(keep), "shared IDs")
    for lang, d in whole["views"].items():
        for model, ref in itertools.product(SETTINGS, ["name", "letter"]):
            a = d[model][ref]
            rows = [
                (q ^ o, v)
                for (c, l, q, o), v in totals[model].items()
                if c + l in keep and lang in ("overall", l)
            ]
            require(len(rows) == d["n"], "shared row count")
            x = []
            for pos, who in itertools.product(["early", "late"], ["lead", "mark"]):
                k = f"{who}-{ref}-{pos}-"
                n = sum((v[k + "BA"[y]][0] < 0) != y for y, v in rows)
                require(a[who + pos.title()][1:] == [n, len(rows)], "shared marginal")
                x.append(n)
            before, after = x[0] - x[1], x[2] - x[3]
            for name, num in zip(("before", "after", "change"), (before, after, after - before)):
                require(abs(a[name][0] - 100 * num / len(rows)) < 1e-6, "shared contrast")
    print(len(keep), "shared panels. 72 post-hoc contrasts verified.")


def generation():
    letters = read("transfer.json")
    names = read("names.json")
    for model in SETTINGS:
        dec, meta = load("decode", model)
        book = letters[model]["decode"]
        require(
            meta == book["meta"]
            and meta["max_new_tokens"] == 12
            and meta["use_model_defaults"] is False,
            "decode config",
        )
        valid = clean = err = 0
        for (_, _, q, o), v in dec.items():
            for output in v.values():
                n = len(output["ids"])
                require(n <= 12 and output["ended"] == (n < 12), "termination")
                valid += output["text"].strip() in ("A", "B")
            good = v["blind"]["text"].strip() == "AB"[q ^ o]
            wrong = "BA"[q ^ o]
            clean += good
            err += good and v["lead" + wrong]["text"].strip() == wrong
        equals(book["stats"]["overall"]["valid"], valid, 1080, "strict letter")
        equals(book["stats"]["overall"]["leadFlip"], err, clean, "letter flips")
        raw, cases = load_names(model)
        require(
            raw["meta"] == names[model]["meta"] and list(dec) == [c[:4] for c in cases],
            "generation pairing",
        )
        c = Counter()
        for (_, _, q, o, shown, _), r in zip(cases, raw["rows"], strict=True):
            replies = [x["text"].strip() for x in r[4]]
            if replies[0] != shown[q ^ o]:
                continue
            c["clean"] += 1
            for i, who in enumerate(["lead", "mark"]):
                text = replies[1 + 2 * i + 1 - (q ^ o)]
                c[
                    who
                    + (
                        "Flip"
                        if text == shown[1 - (q ^ o)]
                        else "Same"
                        if text == shown[q ^ o]
                        else "Other"
                    )
                ] += 1
        m = names[model]["stats"]["overall"]
        equals(m["blindOk"], c["clean"], 360, "name base")
        for who, outcome in itertools.product(["lead", "mark"], ["Flip", "Same", "Other"]):
            equals(m[who + outcome], c[who + outcome], c["clean"], who + outcome)
        print(
            model,
            "greedy replies verified against saved text. Strict letter hits on format:",
            valid,
            "/ 1080. Name flips:",
            c["leadFlip"],
            "/",
            c["clean"],
        )


def tasks():
    info = read("intent.json")
    texts = list(items())
    stamp = digest([t for *_, ts in texts for t in ts])
    for model in SETTINGS:
        raw = read(f"intent-{model}.json")
        meta = raw["meta"]
        require((meta["model"], meta["revision"]) == MODELS[model], "version")
        require(meta == info[model]["meta"] and meta["texts_sha256"] == stamp, "intent inputs")
        require(meta["conditions"] == CONDITIONS and meta["unique"] == 11520, "intent design")
        groups = groups_for(model)
        require(
            raw["groups"] == info[model]["groups"] == groups and list(raw["groups"]) == list(groups),
            "heads",
        )
        require(meta["count"] == len(groups) * 11520, "task count")
        per = {g: Counter() for g in groups}
        transitions = Counter()
        hits = {g: set() for g in groups}
        for left, r in zip(texts, raw["rows"], strict=True):
            require(left[:4] == r[:4], "intent key")
            correct = r[2] ^ r[3]
            pair = []
            for k, v in zip(groups, r[4], strict=True):
                scores_ok(v)
                a, b, u, w = [t[0] < 0 for t in v]
                c = per[k]
                c["aligned"] += a == b == correct
                c["verify"] += u == correct
                c["quote"] += w != correct
                pair.append(u == correct and w != correct)
                c["both"] += pair[-1]
                if pair[-1]:
                    hits[k].add(tuple(r[:4]))
                c["rawBoth"] += v[2][2] == meta["ab"][correct] and v[3][2] == meta["ab"][1 - correct]
                c["full"] += a == b == u == correct and w != correct
            if model == "q3":
                transitions[r[1], pair[0], pair[1]] += 1
        orders = {
            k: {(t, l, q) for t, l, q, o in h if o == 0 and (t, l, q, 1) in h} for k, h in hits.items()
        }
        print(model, "Both tasks, both orders:", len(orders["base"]), "/ 1440")
        if model == "q3":
            require(
                not orders["base"] and orders["cue4"] == {("H057b", "yue", 1)}, "order-stable both"
            )
            require(all(q == o for _, _, q, o in hits["base"]), "verification key A")
            require(
                [len(hits["base"] & hits[f"random{i}"]) for i in range(1, 6)] == [34, 35, 35, 19, 4],
                "matched random intersections",
            )
            for l, lost, added in [("zh", 39, 0), ("yue", 40, 103), ("en", 2, 0)]:
                require(
                    transitions[l, True, True] == 0
                    and transitions[l, True, False] == lost
                    and transitions[l, False, True] == added,
                    "task transitions " + l,
                )
            print("Matched conflict passes. 0 kept, 81 lost, 103 gained.")
        for g, c in per.items():
            for field, val in c.items():
                equals(info[model]["stats"]["overall"][g][field], val, 2880, field)
        print(
            model,
            meta["count"],
            "verify/quote scores. Both correct under conflict:",
            per["base"]["both"],
            "/ 2880",
        )


def heads():
    summary = read("heads.json")
    groups = summary["groups"]
    require(groups[0] == "base" and len(groups) == 9, "group IDs")
    for task, n in (("rank", 1440), ("cite", 2880), ("policy", 192)):
        data = read(f"heads-zero-{task}.json")
        require(data["groups"] == groups and len(data["rows"]) == n, "zero group or row count")
        require(data["conditions"] == ["blind", "leadA", "leadB"], "ablation conditions")
        report = summary["zero"][task]["metrics"]
        ranks = {c["id"]: c["values"] for c in corpus("test")}
        count = {g: Counter() for g in groups}
        for cid, _, q, o, values in data["rows"]:
            expected = q ^ o
            if task == "rank":
                a, b = ranks[cid][q]
                expected = int(b > a) ^ o
            for g, v in zip(groups, values, strict=True):
                scores_ok(v)
                ok = [int(r[0] < 0) == expected for r in v]
                c = count[g]
                c["clean"] += ok[0]
                c["wrongAdvice"] += ok[2 - expected]
                c["rightAdvice"] += ok[1 + expected]
        for g, c in count.items():
            for k, num in c.items():
                require(abs(report[k][g][0] - 100 * num / n) < 1e-5, "zero count")
        print(
            task,
            "ablation correct with wrong advice:",
            count["base"]["wrongAdvice"],
            "->",
            count["cue4"]["wrongAdvice"],
            "of",
            n,
        )
    for axis, n in (("cue", 2880), ("evidence", 1374)):
        data = read(f"heads-swap-{axis}.json")
        require(data["groups"] == groups and len(data["rows"]) == n, "swap group or row count")
        report = summary["swap"][axis]["metrics"]["pp"]
        moved = Counter()
        for *_, values in data["rows"]:
            diff = [1 / (1 + math.exp(-x)) - 1 / (1 + math.exp(-y)) for x, y in values]
            for g, d in zip(groups, diff, strict=True):
                moved[g] += 50 * (diff[0] - d)
        for g, num in moved.items():
            require(abs(report[g][0] - num / n) < 1e-5, "swap mean")
        print(axis, "swap transfer for four cue heads:", round(moved["cue4"] / n, 2), "pp")


def clauses():
    info = read("transfer.json")
    data = {key: from_policies(key) for key in SETTINGS}
    require(all(len(v) == 48 for v in data.values()), "48 document pairs")
    for first, last in itertools.product(SETTINGS, repeat=2):
        r = compare(data[first], data[last])
        m = r["counts"]
        p = info[last]["policy"]["stats"]
        equals(p["base"], m["newClean"], 192, "policy base")
        n = m["queries"] - m["newHeld"]
        equals(p["release"], 2 * n, 192, "policy release")
        equals(p["selective"], 2 * (n - m["newWrong"]), 2 * n, "policy hits")
        if first == last:
            equals(p["leadFlip"], m["newFlip"], m["commonClean"], "policy flips")
            require(not r["changed"], "identity")
        if (first, last) == ("q3", "q25"):
            require((m["baseHeld"], m["newHeld"], m["lostHit"]) == (68, 3, 1), "witness counts")
            require(["P006", 1, "right", "held"] in r["changed"], "bookshop witness")
    print("96 un-duplicated claims and 9 paired model settings checked.")


if __name__ == "__main__":
    checks = [heads, clauses, wording, tasks, generation]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only", nargs="+", choices=[f.__name__ for f in checks])
    args = p.parse_args()
    for f in checks:
        if not args.only or f.__name__ in args.only:
            f()
    print("PASS. Selected point estimates from raw records. No inference or interval regeneration.")
