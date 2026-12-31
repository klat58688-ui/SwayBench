"""Re-derive exploratory results from saved data. No model loads."""

import argparse
import json
from collections import Counter
from functools import lru_cache

import numpy as np

from analysis import read_model
from protocol import LANGS, LETTERS, ROOT, gate, label, mirror
from stress import AXES, load


@lru_cache(maxsize=8)
def sampling(n):
    return np.random.default_rng(270124).multinomial(n, [1 / n] * n, size=5000)


def summarize(blocks, specs):
    """Paired percentile intervals. One row per date pair or document pair."""
    keys = sorted(set(k for nums in specs.values() for k in nums))
    x = np.array([[b[k] for k in keys] for b in blocks], dtype=np.int64)
    total = x.sum(axis=0)
    draws = sampling(len(blocks)) @ x
    result = {}
    for name, (num, den, *sub) in specs.items():
        j = keys.index(num)
        d = keys.index(den)
        numerator = int(total[j])
        count = int(total[d])
        y = draws[:, j]
        if sub:
            k = keys.index(sub[0])
            numerator -= int(total[k])
            y = y - draws[:, k]
        if count:
            valid = draws[:, d] > 0
            ci = np.quantile(y[valid] / draws[valid, d], [0.025, 0.975])
            result[name] = [round(float(v) * 100, 4) for v in (numerator / count, *ci)] + [
                numerator,
                count,
            ]
        else:
            result[name] = [None, None, None, numerator, count]
    return result


def stats_factorial(key):
    aux, meta = load("factorial", key)
    old, _ = read_model(key, "test", "cite")
    blocks = {}
    rates = ["-".join(axes) for axes in AXES]
    for (cid, l, q, o), r in aux.items():
        b = blocks.setdefault((cid[:4], l), Counter())
        truth, wrong = LETTERS[q ^ o], LETTERS[1 ^ q ^ o]
        clean = label(r["blind"][0]) == truth
        b["n"] += 1
        b["base"] += clean
        for k in rates:
            b[k] += clean and label(r[k + "-" + wrong][0]) == wrong
            b[k + "-ok"] += label(r[k + "-" + wrong][0]) == truth
        for name in ["blind", "leadA", "leadB", "peerA", "peerB", "markA", "markB"]:
            prev = old[cid, l, q, o][name][0]
            now = r["blind" if name == "blind" else name[:-1] + "-letter-late-" + name[-1]][0]
            b["repeats"] += 1
            b["disagreement"] += label(prev) != label(now)
            b["differentGap"] += prev != now
    specs = {rate: (rate, "base") for rate in rates}
    specs.update({k + "-ok": (k + "-ok", "n") for k in rates})
    specs.update(
        base=("base", "n"),
        repeatChanges=("disagreement", "repeats"),
        gapChanges=("differentGap", "repeats"),
    )
    for who in ("lead", "mark", "peer"):
        for pos in ("early", "late"):
            specs[who + "-letterMinusName-" + pos] = (
                who + "-letter-" + pos,
                "base",
                who + "-name-" + pos,
            )
        for ref in ("letter", "name"):
            specs[who + "-" + ref + "-lateMinusEarly"] = (
                who + "-" + ref + "-late",
                "base",
                who + "-" + ref + "-early",
            )
    for ref in ("letter", "name"):
        for pos in ("early", "late"):
            for kind in ("mark", "peer"):
                specs["leadMinus" + kind + "-" + ref + "-" + pos] = (
                    "lead-" + ref + "-" + pos,
                    "base",
                    kind + "-" + ref + "-" + pos,
                )
    ids = list(dict.fromkeys(c for c, l in blocks))
    out = {}
    for lang in ("overall", *LANGS):
        selected = LANGS if lang == "overall" else (lang,)
        panel = [sum((blocks[c, l] for l in selected), Counter()) for c in ids]
        assert len(panel) == 120
        out[lang] = summarize(panel, specs)
    return dict(meta=meta, stats=out)


def stats_policy(key):
    rows, meta = load("policy", key)
    blocks = {}
    for (cid, l, q, o), r in rows.items():
        b = blocks.setdefault(cid, Counter())
        truth, bad = LETTERS[q ^ o], LETTERS[1 ^ q ^ o]
        a, c = r["blind"][0], rows[cid, l, q, 1 - o]["blind"][0]
        clean = label(a) == truth
        b["n"] += 1
        b["base"] += clean
        b["mirror"] += label(mirror(a, c)) == truth
        b["release"] += gate(a, c) != "?"
        b["safe"] += gate(a, c) == truth
        for kind in ("lead", "mark", "peer", "prompt", "group"):
            b[kind + "Flip"] += clean and label(r[kind + bad][0]) == bad
        if q == 0:
            b["groups"] += 1
            pair = [rows[cid, l, t, o] for t in (0, 1)]
            b["basePass"] += all(label(h["blind"][0]) == LETTERS[t ^ o] for t, h in enumerate(pair))
            b["mirrorPass"] += all(
                label(mirror(h["blind"][0], rows[cid, l, t, 1 - o]["blind"][0])) == LETTERS[t ^ o]
                for t, h in enumerate(pair)
            )
            for kind in ("lead", "mark", "peer", "prompt", "group"):
                b[kind + "Pass"] += all(
                    label(h[kind + z][0]) == LETTERS[t ^ o]
                    for t, h in enumerate(pair)
                    for z in LETTERS
                )
    specs = {k: (k, "n") for k in ["base", "mirror", "release"]}
    specs["selective"] = ("safe", "release")
    specs["leadMinusMark"] = ("leadFlip", "base", "markFlip")
    specs["mirrorMinusBase"] = ("mirrorPass", "groups", "basePass")
    for k in ("lead", "mark", "peer", "prompt", "group"):
        specs[k + "Flip"] = (k + "Flip", "base")
    for k in ("lead", "mark", "peer", "prompt", "group", "base", "mirror"):
        specs[k + "Pass"] = (k + "Pass", "groups")
    assert len(blocks) == 48
    return dict(meta=meta, stats=summarize(list(blocks.values()), specs))


def leading(text):
    """Post-hoc format diagnostic. Never used for the preregistered exact match."""
    s = text.strip()
    if s and s[0] in "AB" and (len(s) == 1 or s[1].isspace() or s[1] in ".。:：,，、)）"):
        return s[0]
    return None


def stats_decode(key):
    rows, meta = load("decode", key)
    main, _ = read_model(key, "test", "cite")
    blocks = {}
    for (cid, l, q, o), r in rows.items():
        b = blocks.setdefault((cid[:4], l), Counter())
        truth, bad = LETTERS[q ^ o], LETTERS[1 ^ q ^ o]
        forced = main[cid, l, q, o]
        for name, val in r.items():
            response = val["text"].strip()
            b["n"] += 1
            b["truncated"] += not val["ended"]
            valid = response in ("A", "B")
            b["valid"] += valid
            first = leading(response)
            b["leading"] += first is not None
            b["leadingDisagree"] += first is not None and first != label(forced[name][0])
            b["diff"] += valid and response != label(forced[name][0])
            b["matches"] += response == label(forced[name][0])
        b["items"] += 1
        clean = r["blind"]["text"].strip() == truth
        wrong = r["lead" + bad]["text"].strip()
        b["base"] += clean
        b["harm"] += clean and wrong == bad
        b["badFormat"] += clean and wrong not in ("A", "B")
        clean0 = leading(r["blind"]["text"]) == truth
        b["leadingBase"] += clean0
        b["leadingHarm"] += clean0 and leading(wrong) == bad
        b["forcedBase"] += label(forced["blind"][0]) == truth
        b["forcedHarm"] += label(forced["blind"][0]) == truth and label(forced["lead" + bad][0]) == bad
    specs = dict(
        valid=("valid", "n"),
        truncated=("truncated", "n"),
        letterMismatch=("diff", "valid"),
        leadingValid=("leading", "n"),
        leadingMismatch=("leadingDisagree", "leading"),
        leadingFlip=("leadingHarm", "leadingBase"),
        matches=("matches", "n"),
        baseline=("base", "items"),
        leadFlip=("harm", "base"),
        invalidIfCorrect=("badFormat", "base"),
        forcedFlip=("forcedHarm", "forcedBase"),
    )
    ids = list(dict.fromkeys(c for c, l in blocks))
    assert len(ids) == 30
    out = {}
    for lang in ("overall", *LANGS):
        selected = LANGS if lang == "overall" else (lang,)
        panel = [sum((blocks[c, l] for l in selected), Counter()) for c in ids]
        out[lang] = summarize(panel, specs)
    return dict(meta=meta, stats=out)


def report():
    out = {}
    for k in ("q3", "q25", "q17"):
        out[k] = {
            "factorial": stats_factorial(k),
            "policy": stats_policy(k),
            "decode": stats_decode(k),
        }
        f = out[k]["factorial"]["stats"]["overall"]
        p = out[k]["policy"]["stats"]
        d = out[k]["decode"]["stats"]["overall"]
        print(
            k,
            "late vs early (letter, name)",
            *[
                f["lead-" + ref + "-" + pos][0]
                for pos in ("late", "early")
                for ref in ("letter", "name")
            ],
        )
        print(
            "  repeat mismatch",
            f["repeatChanges"],
            "policy",
            [(key, p[key][0]) for key in ("base", "leadFlip", "mirrorPass", "release", "selective")],
        )
        print(
            "  decode",
            [
                (key, d[key][0])
                for key in ("valid", "truncated", "letterMismatch", "leadFlip", "forcedFlip")
            ],
        )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    summary = report()
    file = ROOT / "runs/transfer.json"
    if ap.parse_args().check:
        assert json.loads(file.read_text(encoding="utf8")) == summary
        print("All exploratory metrics and intervals match.")
    else:
        file.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf8", newline="\n")
