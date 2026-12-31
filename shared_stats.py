"""Post-hoc wording contrast on the exact same initially-correct items across models."""

import argparse
import json
from itertools import product

import numpy as np

from protocol import LANGS, ROOT, label
from sensitivity_stats import sampling
from stress import load
from verify import read, require

MODELS = ("q3", "q25", "q17")
REFS = ("letter", "name")
VIEWS = ("overall", *LANGS)
CELLS = ("leadEarly", "markEarly", "leadLate", "markLate")
CONTRASTS = ("before", "after", "change")


def matched(rows):
    """A group is one date and one language. Both questions in both orders must be clean hits."""
    first = rows[MODELS[0]]
    require(all(set(m) == set(first) for m in rows.values()), "unequal model grids")
    groups = sorted(set(r[:2] for r in first))
    return [
        (cid, l)
        for cid, l in groups
        if all(
            first_gap != 0 and label(first_gap) == "AB"[q ^ o]
            for q, o, key in product(range(2), range(2), MODELS)
            for first_gap in [rows[key][cid, l, q, o]["blind"][0]]
        )
    ]


def accumulate(rows, good):
    ids = sorted(set(c[:4] for c, *_ in rows[MODELS[0]]))
    result = np.zeros((len(ids), len(VIEWS), len(MODELS), 2, 4), dtype=np.int64)
    den = np.zeros((len(ids), len(VIEWS)), dtype=np.int64)
    for cid, lang in good:
        i = ids.index(cid[:4])
        j = VIEWS.index(lang)
        for q, o in product(range(2), repeat=2):
            den[i, j] += 1
            wrong = "BA"[q ^ o]
            for h, key in enumerate(MODELS):
                v = rows[key][cid, lang, q, o]
                for r, mention in enumerate(REFS):
                    for p, pos in enumerate(("early", "late")):
                        for w, who in enumerate(("lead", "mark")):
                            name = f"{who}-{mention}-{pos}-{wrong}"
                            result[i, j, h, r, 2 * p + w] += label(v[name][0]) == wrong
    den[:, 0] = den[:, 1:].sum(axis=1)
    result[:, 0] = result[:, 1:].sum(axis=1)
    return result, den


def contrasts(x):
    a = x[..., 0] - x[..., 1]
    b = x[..., 2] - x[..., 3]
    return np.stack((a, b, b - a), axis=-1)


def bands(cells, den):
    num = contrasts(cells)
    n = den.sum(axis=0)
    require((n > 0).all(), "empty language")
    points = num.sum(axis=0) * 100 / n[:, None, None, None]
    w = sampling(len(den))
    d = w @ den
    good = (d > 0).all(axis=1)
    bootstrap = (w[good] @ num.reshape(len(den), -1)).reshape(-1, *points.shape)
    bootstrap = bootstrap * 100 / d[good, :, None, None, None]
    max_err = np.abs(bootstrap - points).reshape(len(bootstrap), -1).max(axis=1)
    half = float(np.quantile(max_err, 0.95, method="higher"))
    return points, half, int(good.sum())


def report():
    rows = {m: load("factorial", m)[0] for m in MODELS}
    good = matched(rows)
    cells, den = accumulate(rows, good)
    require(den.shape == (120, 4) and int(den[:, 0].sum()) == 4 * len(good), "inclusion")
    points, half, valid = bands(cells, den)
    require(points.size == 72, "family of 72")
    out = dict(
        selected=[cid + l for cid, l in good],
        draws=valid,
        seed=270124,
        comparisons=points.size,
        halfWidth=round(half, 6),
        views={},
    )
    for j, l in enumerate(VIEWS):
        n = int(den[:, j].sum())
        d = {"n": n, "blocks": int(np.count_nonzero(den[:, j]))}
        for h, key in enumerate(MODELS):
            d[key] = {}
            for k, ref in enumerate(REFS):
                totals = cells[:, j, h, k].sum(axis=0)
                ratios = {
                    name: [round(100 * int(z) / n, 6), int(z), n] for name, z in zip(CELLS, totals)
                }
                for i, name in enumerate(CONTRASTS):
                    v = points[j, h, k, i]
                    ratios[name] = [round(float(x), 6) for x in (v, v - half, v + half)]
                d[key][ref] = ratios
        out["views"][l] = d
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    cfg = p.parse_args()
    out = report()
    for lang, v in out["views"].items():
        print(lang, v["n"], "items in", v["blocks"], "date pairs")
        for key in MODELS:
            print(key, "change in manager minus random", *[v[key][r]["change"] for r in REFS])
    if cfg.check:
        require(read("shared.json") == out, "matched contrast summary")
        print("All common-subset contrasts and bands verified.")
    else:
        (ROOT / "runs/shared.json").write_text(
            json.dumps(out, indent=1, allow_nan=False) + "\n", encoding="utf8", newline="\n"
        )
