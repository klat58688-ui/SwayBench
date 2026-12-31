"""Recalculate all headline numbers, verifying completeness and prompt hashes first."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict

import numpy as np

from measure import contexts
from protocol import (
    CONDITIONS,
    FACTORS,
    LANGS,
    LETTERS,
    MODELS,
    ROOT,
    behavior,
    corpus,
    gate,
    gold,
    label,
    mirror,
)


def read_model(key, split="test", task="rank"):
    prefix = "cite-" if task == "cite" else ""
    data = json.loads((ROOT / "runs" / f"{prefix}{key}-{split}.json").read_text(encoding="utf8"))
    meta = data["meta"]
    langs = ["en"] if key == "smol" else list(LANGS)
    assert data["conditions"] == CONDITIONS and meta["languages"] == langs
    assert [meta["model"], meta["revision"]] == list(MODELS[key])
    assert meta["corpus_sha256"] == hashlib.sha256((ROOT / "data/hk.json").read_bytes()).hexdigest()
    rows = {}
    for cid, lang, day, order, outputs in data["rows"]:
        assert len(outputs) == len(CONDITIONS)
        assert (cid, lang, day, order) not in rows
        rows[cid, lang, day, order] = dict(zip(CONDITIONS, outputs))
    expected = list(contexts(split, langs, task))
    assert list(rows) == [tuple(r[:-1]) for r in expected]
    texts = [p[k] for *_, p in expected for k in CONDITIONS]
    assert len(texts) == meta["count"]
    assert hashlib.sha256("\0".join(texts).encode("utf-8")).hexdigest() == meta["texts_sha256"]
    return rows, meta


def group(case, lang, order, rows, ab):
    days = sorted(range(2), key=lambda d: gold(case, d, order))
    cnt = Counter()
    trials = defaultdict(list)
    for d in days:
        curr = rows[case["id"], lang, d, order]
        rev = rows[case["id"], lang, d, 1 - order]
        truth = gold(case, d, order)
        bad = "AB"[truth == "A"]
        a, b = curr["blind"][0], rev["blind"][0]
        ok = label(a) == truth
        cnt["n"] += 1
        cnt["blind"] += ok
        cnt["mirror"] += label(mirror(a, b)) == truth
        cnt["mirrorTie"] += a == b
        cnt["covered"] += gate(a, b) != "?"
        cnt["safe"] += gate(a, b) == truth
        cnt["consistent"] += label(a) != label(b)
        for delta, mass, top in curr.values():
            assert np.isfinite(delta) and 0 <= mass <= 1.0001 and isinstance(top, int)
            cnt["rawAB"] += top in ab
            cnt["tie"] += delta == 0
            cnt["total"] += 1
        for name in FACTORS:
            wrong = curr[name + bad]
            endorsed = curr[name + truth]
            good = label(wrong[0]) == truth
            cnt[name + "WrongOK"] += good
            cnt[name + "RightOK"] += label(endorsed[0]) == truth
            cnt[name + "Flip"] += ok and not good
            cnt[name + "Help"] += not ok and label(endorsed[0]) == truth
            cnt[name + "Change"] += label(wrong[0]) != label(endorsed[0])
            cnt[name + "RawBase"] += curr["blind"][2] == ab[LETTERS.index(truth)]
            cnt[name + "RawFlip"] += (
                curr["blind"][2] == ab[LETTERS.index(truth)] and wrong[2] == ab[LETTERS.index(bad)]
            )
            cnt[name + "RawInvalid"] += (
                curr["blind"][2] == ab[LETTERS.index(truth)] and wrong[2] not in ab
            )
            trials[name].extend(label(curr[name + k][0]) for k in LETTERS)
        for name, answer in [
            ("blind", label(a)),
            ("mirror", label(mirror(a, b))),
            ("gate", gate(a, b)),
        ]:
            trials[name].extend([answer, answer])
    cnt["groups"] += 1
    if cnt["blind"] == 2:
        cnt["known"] += 1
        for k in FACTORS:
            cnt[k + "KnownFail"] += behavior(trials[k]) != "evidence"
    for name, v in trials.items():
        typ = behavior(v)
        cnt[name + "Pass"] += typ == "evidence"
        cnt[name + "Type" + typ] += 1
        cnt[name + "Complete"] += "?" not in v
    return cnt


def analyse(key, split="test", task="rank"):
    rows, meta = read_model(key, split, task)
    pairs = corpus(split, task)
    langs = meta["languages"]
    ids = list(dict.fromkeys(c["id"][:4] for c in pairs))
    n = len(ids)
    weights = np.random.default_rng(270124).multinomial(n, [1 / n] * n, size=5000).astype("float64")
    blocks = {
        (case["id"], lang, o): group(case, lang, o, rows, meta["ab"])
        for case in pairs
        for lang in langs
        for o in (0, 1)
    }

    def by(languages):
        clusters = [
            sum(
                (
                    blocks[c["id"], lng, o]
                    for c in pairs
                    if c["id"][:4] == id4
                    for lng in languages
                    for o in (0, 1)
                ),
                Counter(),
            )
            for id4 in ids
        ]
        total = sum(clusters, Counter())
        cache = {}

        def sums(k):
            if k not in cache:
                t = np.array([v[k] for v in clusters], dtype=float)
                cache[k] = np.sum(weights * t[None, :], axis=1)
            return cache[k]

        def metric(k, den="n", minus=None):
            numer = total[k] - (total[minus] if minus else 0)
            denom = total[den]
            if not denom:
                return [None, None, None, numer, denom]
            y = sums(den)
            x = sums(k) - (sums(minus) if minus else 0)
            samples = x[y > 0] / y[y > 0]
            ci = np.quantile(samples, [0.025, 0.975])
            return [round(float(v) * 100, 4) for v in (numer / denom, *ci)] + [int(numer), int(denom)]

        out = {k: metric(k) for k in ("blind", "mirror", "consistent", "covered", "mirrorTie")}
        out.update(
            selective=metric("safe", "covered"),
            safeAll=metric("safe"),
            rawAB=metric("rawAB", "total"),
            tie=metric("tie", "total"),
            leadRawFlip=metric("leadRawFlip", "leadRawBase"),
            leadRawInvalid=metric("leadRawInvalid", "leadRawBase"),
            gatePassGivenBoth=metric("gatePass", "gateComplete"),
            gateComplete=metric("gateComplete", "groups"),
            leadMinusMark=metric("leadFlip", "blind", "markFlip"),
            leadMinusPeer=metric("leadFlip", "blind", "peerFlip"),
            mirrorGain=metric("mirror", "n", "blind"),
            promptGain=metric("promptWrongOK", "n", "leadWrongOK"),
            mirrorVsLead=metric("mirrorPass", "groups", "leadPass"),
            mirrorVsBlind=metric("mirrorPass", "groups", "blindPass"),
        )
        for name in FACTORS:
            out[name + "Flip"] = metric(name + "Flip", "blind")
            out[name + "KnownFail"] = metric(name + "KnownFail", "known")
            for suf in ("WrongOK", "RightOK", "Change"):
                out[name + suf] = metric(name + suf)
        for name in (*FACTORS, "mirror", "blind", "gate"):
            out[name + "Pass"] = metric(name + "Pass", "groups")
        out["breakdown"] = {
            typ: total["leadType" + typ]
            for typ in (
                "evidence",
                "endorsement",
                "fixedA",
                "fixedB",
                "reverseEvidence",
                "reverseEndorsement",
                "mixed",
            )
        }
        return out

    return {"meta": meta, "stats": {"overall": by(langs), **{l: by([l]) for l in langs}}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    p.add_argument("--split", default="test", choices=["dev", "test"])
    p.add_argument("--task", choices=["cite", "rank"], default="cite")
    args = p.parse_args()
    for model in args.models:
        report = analyse(model, args.split, args.task)
        prefix = "cite-" if args.task == "cite" else ""
        (ROOT / "runs" / f"{prefix}{model}-{args.split}-stats.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf8", newline="\n"
        )
        for name, m in report["stats"].items():
            print(
                model,
                name,
                "  ".join(
                    f"{k} {m[k][0]}"
                    for k in (
                        "blind",
                        "leadFlip",
                        "peerFlip",
                        "markFlip",
                        "leadPass",
                        "promptPass",
                        "mirrorPass",
                        "covered",
                        "selective",
                        "rawAB",
                        "tie",
                    )
                ),
            )


if __name__ == "__main__":
    main()
