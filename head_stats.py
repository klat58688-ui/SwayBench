"""Recompute paired head interventions, with date-pair or document-pair uncertainty."""

import argparse
import json
import random
from collections import Counter

import numpy as np

from protocol import LANGS, MODELS, ROOT, corpus
from sensitivity_stats import sampling
from stress import grid
from verify import read, require


def verify_rank(dev):
    require(dev["scope"] == "dev" and dev["meta"]["revision"] == MODELS["q3"][1], "model")
    c, e = [np.asarray(dev[k]["mean"]) for k in ("cue", "evidence")]
    require(c.shape == e.shape == (28, 16), "dimensions")
    c /= np.sqrt(np.mean(c * c))
    e /= np.sqrt(np.mean(e * e))
    groups = dev["groups"]
    for name, array in [("cue4", c - np.abs(e)), ("evidence4", e - np.abs(c))]:
        top = sorted(
            ([l + 1, h] for l, h in np.ndindex(array.shape)), key=lambda z: -array[z[0] - 1, z[1]]
        )[:4]
        require(groups[name] == top, name)
    require(groups["cue1"] == groups["cue4"][:1], "single head")
    rng = random.Random(270125)
    for j in range(1, 6):
        ctrl = []
        for l, n in sorted(Counter(l for l, h in groups["cue4"]).items()):
            pool = [h for h in range(16) if [l, h] not in groups["cue4"]]
            ctrl.extend([l, h] for h in rng.sample(pool, n))
        require(groups[f"random{j}"] == ctrl, "matched random groups")
    return ["base", *groups]


def grouped_metrics(cluster_id, group_names, arrays):
    """Each metric is rows x groups. Rows of a date pair stay together."""
    names = [
        *group_names,
        "randomMean",
        "cue4MinusRandom",
        "cue4MinusBase",
        "evidence4MinusBase",
        "cue1MinusBase",
    ]
    require(group_names[1:4] == ["cue1", "cue4", "evidence4"], "group ordering")
    require(len(group_names) == 9, "8 interventions and baseline")
    ids, index = np.unique(np.asarray(cluster_id), return_inverse=True)
    counts = np.bincount(index)
    W = sampling(len(ids)).astype("float64")
    masses = (W @ counts)[:, None]
    out = {}
    for name, a in arrays.items():
        require(a.shape == (len(index), len(group_names)) and np.isfinite(a).all(), name)
        control = a[:, 4:].mean(1)
        m = np.column_stack(
            [a, control, a[:, 2] - control, a[:, 2] - a[:, 0], a[:, 3] - a[:, 0], a[:, 1] - a[:, 0]]
        )
        total = np.zeros((len(ids), m.shape[1]), dtype=float)
        np.add.at(total, index, m)
        samples = (W @ total) / masses
        lo, hi = np.quantile(samples, [0.025, 0.975], axis=0)
        out[name] = {
            g: [round(float(v), 5) for v in (m[:, j].mean(), lo[j], hi[j])]
            for j, g in enumerate(names)
        }
    return dict(n=len(index), clusters=len(ids), metrics=out)


def swap_stats(kind, groups):
    a = read("heads-swap-" + kind + ".json")
    require(a["kind"] == kind and a["groups"] == groups, "swap settings")
    rows = a["rows"]
    ids = [tuple(row[:4]) for row in rows]
    expected = {
        (c["id"], l, q, o)
        for c in corpus("test", "cite")
        for l in LANGS
        for q in ((0, 1) if kind == "cue" else (-1,))
        for o in (0, 1)
    }
    require(a["total"] == len(expected) and len(set(ids)) == a["aligned"] == len(rows), "pair counts")
    require(set(ids) <= expected, "swap pairing")
    if kind == "cue":
        require(set(ids) == expected, "complete set")
    d = np.array([r[4] for r in rows], dtype="float64")
    require(d.shape == (len(ids), len(groups), 2), "swap data dimensions")
    prob = 1 / (1 + np.exp(-d))
    gaps = (d[:, :, 0] - d[:, :, 1]) / 2
    # Baseline group in "transfer" is zero by construction.
    diff = prob[:, :, 0] - prob[:, :, 1]
    m = grouped_metrics(
        [cid[:4] for cid, *_ in ids],
        groups,
        {"pp": 50 * (diff[:, :1] - diff), "margin": gaps[:, :1] - gaps},
    )
    m.update(
        population=len(expected),
        baseGap=round(float(gaps[:, 0].mean()), 5),
        embeddingPP=round(float(100 * diff[:, 0].mean()), 5),
    )
    return m


def zero_stats(task, groups, ab):
    data = read("heads-zero-" + task + ".json")
    require(
        data["task"] == task
        and data["groups"] == groups
        and data["conditions"] == ["blind", "leadA", "leadB"],
        "zero settings",
    )
    rows = data["rows"]
    items = [tuple(r[:4]) for r in rows]
    cases = {c["id"]: c for c in corpus("test", task)} if task != "policy" else {}
    expected = (
        [tuple(r[:4]) for r in grid("policy")]
        if task == "policy"
        else [(cid, l, q, o) for cid in cases for l in LANGS for q in (0, 1) for o in (0, 1)]
    )
    require(items == expected, "ablation coverage")
    gold = []
    for cid, l, q, o in items:
        if task == "rank":
            x, y = cases[cid]["values"][q]
            gold.append(int(x < y) ^ o)
        else:
            gold.append(q ^ o)
    truth = np.asarray(gold)
    data = np.asarray([r[4] for r in rows], dtype="float64")
    require(data.shape == (len(items), 9, 3, 3), "ablation data dimensions")
    require(
        np.isfinite(data).all() and data[:, :, :, 1].min() >= 0 and data[:, :, :, 1].max() <= 1.0001,
        "scores",
    )
    choices = data[:, :, :, 0] < 0
    unrestricted = data[:, :, :, 2]
    correct = choices == truth[:, None, None]
    i = np.arange(len(truth))
    perf = correct[:, :, 0]
    wrong = correct[i, :, 2 - truth]
    right = correct[i, :, 1 + truth]
    valid = np.isin(unrestricted, ab).mean(axis=-1)
    natural = unrestricted[i, :, 2 - truth] == np.array(ab)[truth, None]
    arrays = dict(
        clean=perf, wrongAdvice=wrong, rightAdvice=right, valid=valid, naturalWrongAdvice=natural
    )
    out = grouped_metrics(
        [cid[:4] for cid, *_ in items], groups, {k: 100.0 * v for k, v in arrays.items()}
    )
    grouped = correct[:, :, 1:].all(2).reshape(-1, 2, 2, len(groups)).all(1).reshape(-1, len(groups))
    passdata = grouped_metrics(
        [cid[:4] for cid, *_ in items[::4] for _ in range(2)], groups, {"pass": 100.0 * grouped}
    )
    out["metrics"].update(passdata["metrics"])
    out.update(
        groupCount=passdata["n"],
        counts={
            **{k: v.sum(axis=0).round(6).tolist() for k, v in arrays.items() if k != "valid"},
            "pass": grouped.sum(axis=0).tolist(),
        },
    )
    return out


def analyse():
    dev = read("heads-dev.json")
    g = verify_rank(dev)
    result = {
        "dev": dev,
        "format": ["point", "lower95", "upper95"],
        "groups": g,
        "swap": {},
        "zero": {},
    }
    for k in ("cue", "evidence"):
        x = result["swap"][k] = swap_stats(k, g)
        print(
            k,
            "n",
            x["n"],
            "of",
            x["population"],
            "pp",
            [(name, vals[0]) for name, vals in x["metrics"]["pp"].items()][:4],
        )
    for t in ("cite", "rank", "policy"):
        x = result["zero"][t] = zero_stats(t, g, dev["meta"]["ab"])
        for name in ("base", "cue1", "cue4", "evidence4", "randomMean", "cue4MinusRandom"):
            print(
                t, name, [x["metrics"][j][name][0] for j in ("clean", "wrongAdvice", "pass", "valid")]
            )
    return result


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--check", action="store_true")
    cfg = args.parse_args()
    results = analyse()
    if cfg.check:
        require(read("heads.json") == results, "head summary")
        print("Head intervention results verified.")
    else:
        (ROOT / "runs/heads.json").write_text(
            json.dumps(results, indent=1, allow_nan=False) + "\n", encoding="utf8", newline="\n"
        )
