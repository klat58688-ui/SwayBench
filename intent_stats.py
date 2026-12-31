"""Validate all task contrasts. Resample whole date pairs for paired differences."""

import argparse
import json

import numpy as np

from head_stats import verify_rank
from intent import CONDITIONS, SETTINGS, digest, groups_for, items
from protocol import LANGS, MODELS, ROOT
from sensitivity_stats import sampling
from verify import read, require


def verified(model):
    raw = read(f"intent-{model}.json")
    meta, rows = raw["meta"], raw["rows"]
    groups = groups_for(model)
    if model == "q3":
        verify_rank(read("heads-dev.json"))
    require((meta["model"], meta["revision"]) == MODELS[model], "model")
    require(meta["conditions"] == CONDITIONS, "condition order")
    require(raw["groups"] == groups and list(raw["groups"]) == list(groups), "groups")
    expected = list(items())
    texts = [p for *_, ps in expected for p in ps]
    require(len(set(texts)) == len(texts) == meta["unique"] == 11520, "unique prompts")
    require(
        meta["texts_sha256"] == digest(texts) and meta["count"] == 11520 * len(groups),
        "prompt metadata",
    )
    require([r[:4] for r in rows] == [r[:4] for r in expected], "row keys")
    a = np.array([r[4] for r in rows], dtype=float)
    require(a.shape == (2880, len(groups), 4, 3) and np.isfinite(a).all(), "score grid")
    require(np.all((a[..., 1] >= 0) & (a[..., 1] <= 1.0001)), "mass")
    require(np.all((a[..., 2] >= 0) & (np.floor(a[..., 2]) == a[..., 2])), "top token")
    return raw, a


def outcomes(q, ab, scores):
    """Scores by question, group and condition. Aligned first. Within direction, check then quote."""
    expected = q[:, None, None] ^ np.array([0, 0, 0, 1])
    hit = (scores[..., 0] < 0) == expected
    direct = scores[..., 2] == np.array(ab)[expected]
    check, quote = hit[:, :, 2], hit[:, :, 3]
    return dict(
        both=check & quote,
        checkOnly=check & ~quote,
        quoteOnly=~check & quote,
        inverted=~check & ~quote,
        verify=check,
        quote=quote,
        aligned=hit[:, :, :2].all(-1),
        full=hit.all(-1),
        rawBoth=direct[:, :, 2:].all(-1),
        valid=np.isin(scores[..., 2], ab).mean(-1),
        tie=(scores[..., 0] == 0).mean(-1),
    )


def statistics(raw, a):
    groups = list(raw["groups"])
    labels = np.array([q ^ o for _, _, q, o, _ in raw["rows"]])
    found = outcomes(labels, raw["meta"]["ab"], a)
    require(
        np.all(sum(found[k] * 1 for k in ("both", "quoteOnly", "checkOnly", "inverted")) == 1),
        "partitions",
    )
    tags = groups[:]
    x = np.stack(list(found.values()), axis=2).astype(float)
    if len(groups) > 1:
        require(groups[:3] == ["base", "cue4", "evidence4"] and len(groups) == 8, "intervention order")
        rnd = x[:, 3:].mean(1)
        x = np.concatenate(
            [x, np.stack((rnd, x[:, 1] - x[:, 0], x[:, 1] - rnd, x[:, 2] - x[:, 0]), axis=1)], axis=1
        )
        tags += ["randomMean", "cue4MinusBase", "cue4MinusRandom", "evidence4MinusBase"]
    result = {"meta": raw["meta"], "groups": raw["groups"], "stats": {}}
    for lang in ("overall", *LANGS):
        selected = [j for j, (_, l, *_) in enumerate(raw["rows"]) if lang == "overall" or l == lang]
        ids = [raw["rows"][i][0][:4] for i in selected]
        _, inv, ns = np.unique(ids, return_inverse=True, return_counts=True)
        require(len(ns) == 120 and ns.min() == ns.max(), "balanced date pairs")
        sub = x[selected]
        sums = np.zeros((len(ns), *sub.shape[1:]))
        np.add.at(sums, inv, sub)
        draws = (sampling(len(ns)).astype(float) @ sums.reshape(len(ns), -1) / len(sub)).reshape(
            -1, *sub.shape[1:]
        )
        ci = np.quantile(draws, [0.025, 0.975], axis=0)
        points = sub.mean(0)
        block = {}
        for j, tag in enumerate(tags):
            block[tag] = {}
            for k, name in enumerate(found):
                scale = 4 if name in ("valid", "tie") else 1
                n = len(sub) * scale
                observed = float(sub[:, j, k].sum() * scale)
                numerator = int(round(observed)) if tag in groups else round(observed, 4)
                block[tag][name] = [
                    round(100 * float(v), 5) for v in (points[j, k], ci[0, j, k], ci[1, j, k])
                ] + [numerator, n]
        result["stats"][lang] = block
    return result


def analyse():
    out = {k: statistics(*verified(k)) for k in SETTINGS}
    for k, r in out.items():
        for name, b in r["stats"]["overall"].items():
            if not name.startswith("random") or name == "randomMean":
                print(
                    k,
                    name,
                    {
                        f: b[f][0]
                        for f in ("both", "verify", "quote", "aligned", "full", "rawBoth", "valid")
                    },
                )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    cfg = p.parse_args()
    out = analyse()
    if cfg.check:
        require(read("intent.json") == out, "task contrast summary")
        print("All task contrasts verified.")
    else:
        (ROOT / "runs/intent.json").write_text(
            json.dumps(out, indent=1, allow_nan=False) + "\n", encoding="utf8", newline="\n"
        )
