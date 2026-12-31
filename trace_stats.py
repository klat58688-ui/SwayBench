"""Date-pair intervals for signed bidirectional patch effects. Pointwise only."""

import argparse
import json
from collections import defaultdict

import numpy as np

from protocol import LANGS, ROOT
from sensitivity_stats import sampling
from verify import check_traces, require


def summarize(path):
    trace = json.loads(path.read_text(encoding="utf8"))
    out = {}
    for lang in ("overall", *LANGS):
        data = defaultdict(list)
        for cid, l, q, o, a, b, v in trace["rows"]:
            if lang == "overall" or l == lang:
                data[cid[:4]].append(v)
        require(
            len(data) == 120 and {len(v) for v in data.values()} == {24 if lang == "overall" else 8},
            "cluster size",
        )
        stats = np.array([np.mean(v, axis=0) for v in data.values()])
        weights = sampling(len(data))
        sampled = (weights @ stats) / len(data)
        lo, hi = np.quantile(sampled, [0.025, 0.975], axis=0)
        mean = stats.mean(0)
        peak = int(mean[2 + trace["depth"] :].argmax()) + 1
        # A selected maximum is descriptive. Intervals are NOT adjusted for peak selection.
        out[lang] = np.stack([mean, lo, hi], axis=-1).round(5).tolist()
        row = out[lang][1 + trace["depth"] + peak]
        print(path.name, lang, peak, row)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    check_traces()
    records = sorted((ROOT / "runs").glob("trace-*-all-test.json"))
    require(len(records) > 0, "no trace records")
    stats = {path.stem.split("-")[1]: summarize(path) for path in records}
    output = ROOT / "runs/trace-intervals.json"
    if args.check:
        require(stats == json.loads(output.read_text(encoding="utf8")), "trace intervals")
    else:
        output.write_text(json.dumps(stats, indent=1) + "\n", encoding="utf8", newline="\n")
