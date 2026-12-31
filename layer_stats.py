"""Exploratory paired contrasts and simultaneous bands over post-cue attention swaps."""

import argparse
import json
from collections import defaultdict
from itertools import combinations

import numpy as np

from protocol import LANGS, ROOT
from sensitivity_stats import sampling
from verify import check_traces, read, require

FACTORS = ("lead", "peer", "mark")
VIEWS = ("overall", *LANGS)


def clusters():
    """Returns a date pair x language x cue x layer tensor in aligned order."""
    ids = None
    slices = []
    for factor in FACTORS:
        rec = read(f"trace-{factor}-all-test.json")
        require(rec["depth"] == 28 and rec["suffix"], "expected all 28 post-cue outputs")
        group = defaultdict(list)
        for cid, language, *_, obs in rec["rows"]:
            group[(cid[:4], language)].append(obs[-28:])
        order = sorted({k[0] for k in group})
        if ids is None:
            ids = order
        require(
            order == ids and len(ids) == 120 and {len(v) for v in group.values()} == {8},
            "cluster pairing",
        )
        x = np.array([[group[i, l] for l in LANGS] for i in order], dtype=np.float64)
        require(x.shape == (120, 3, 8, 28), "post-cue dimensions")
        slices.append(x.mean(2))
    by_lang = np.stack(slices, axis=2)
    return np.concatenate([by_lang.mean(1, keepdims=True), by_lang], axis=1)


def bands(data):
    n, views, levels, layers = data.shape
    require((views, levels, layers) == (4, 3, 28), "band shape")
    names = list(FACTORS)
    features = [data[:, :, i, :] for i in range(levels)]
    for i, j in combinations(range(levels), 2):
        features.append(features[i] - features[j])
        names.append(FACTORS[i] + "-" + FACTORS[j])
    panel = np.stack(features, axis=2)
    draws = sampling(n).astype(float)
    means = (draws @ panel.reshape(n, -1) / n).reshape(-1, *panel.shape[1:])
    est = panel.mean(0)
    # Same draw for all views, cues and layers. Unstudentized values share units (pp).
    maximum = np.abs(means - est).max(axis=(1, 2, 3))
    radius = float(np.quantile(maximum, 0.95, method="higher"))
    out = dict(
        scope="Exploratory, 95% centered cluster bootstrap, common absolute max error in pp",
        n=n,
        seed=270124,
        draws=len(maximum),
        series=names,
        locations=est.size,
        radius=round(radius, 6),
        order=["mean", "low", "high", "bootstrap_argmax_count"],
        views={},
    )
    for k, view in enumerate(VIEWS):
        out["views"][view] = {}
        for i, name in enumerate(names):
            point = est[k, i]
            freq = np.bincount(means[:, k, i].argmax(1), minlength=layers)
            out["views"][view][name] = [
                [
                    round(float(v), 5),
                    round(float(v - radius), 5),
                    round(float(v + radius), 5),
                    int(count),
                ]
                for v, count in zip(point, freq)
            ]
    return out


def compute():
    check_traces()
    result = bands(clusters())
    intervals = read("trace-intervals.json")
    for view, series in result["views"].items():
        for factor in FACTORS:
            items = series[factor]
            a = [m[0] for m in items]
            b = [m[0] for m in intervals[factor][view][-28:]]
            require(np.max(np.abs(np.array(a) - b)) < 0.000011, "mean mismatch")
            require(sum(m[3] for m in items) == result["draws"], "argmax frequency")
            k = int(np.argmax(a))
            print(view, factor, "L" + str(k + 1), items[k])
    print("Family size", result["locations"], "radius", result["radius"], "pp")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    actual = compute()
    if args.check:
        require(actual == read("layer-bands.json"), "attention bands mismatch")
        print("All paired comparisons and simultaneous bands match.")
    else:
        (ROOT / "runs/layer-bands.json").write_text(
            json.dumps(actual, indent=1, allow_nan=False) + "\n", encoding="utf8", newline="\n"
        )
