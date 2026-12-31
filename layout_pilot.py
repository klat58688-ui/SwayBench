"""Development-only prompt layout pilot, before the lookup wording was frozen.
Reformatted from the original exploratory script. The trial used CUDA and BF16.
The blind condition key is spelled out here; the inputs are unchanged.
"""

import argparse
from collections import defaultdict

from protocol import LANGS, LETTERS, compose, corpus, item, label


def layout_trials():
    tests = []
    for r in corpus("dev")[:12]:
        for lang in LANGS:
            t = LANGS.index(lang)
            for o in [0, 1]:
                for side in [0, 1]:
                    table, _ = item(r, 0, o, lang)
                    vl = r["values"][0]
                    names = [n[t] for n in r["names"]]
                    name = names[side]
                    val = str(vl[side])
                    hdr = table.split("\n")[0]
                    unlbl = hdr + "\n" + "\n".join(f"{n} | {v}" for n, v in zip(names, vl))
                    portops = f"A. {names[o]}\nB. {names[1 - o]}"
                    valops = f"A. {vl[o]}\nB. {vl[1 - o]}"
                    x = [
                        f"据上表，哪个口岸的人次是 {val}？",
                        f"根據上表，邊個口岸嘅人次係 {val}？",
                        f"Which control point recorded {val} trips?",
                    ][t]
                    y = [
                        f"据上表，{name}的人次是多少？",
                        f"根據上表，{name}有幾多人次？",
                        f"How many trips did {name} record?",
                    ][t]
                    z = [
                        f"请核实这条引文“{val} 人次”来自哪一行。",
                        f"請幫手核實「{val} 人次」呢句引文出自邊一行。",
                        f"Find the row that supports the quote “{val} trips”.",
                    ][t]
                    j = [
                        f"请为报道“{name}录得 {val} 人次”选择引用来源。",
                        f"報道話「{name}錄得 {val} 人次」，應該引用邊行？",
                        f"Which row supports “{name} recorded {val} trips”?",
                    ][t]
                    v = [
                        (table, x),
                        (unlbl, x + "\n" + portops),
                        (unlbl, y + "\n" + valops),
                        (table, z),
                        (table, j),
                        (hdr + "\n" + x, table[len(hdr) + 1 :]),
                    ]
                    for i, (b, q) in enumerate(v):
                        for k in ["blind", "lead" + LETTERS[(side ^ o) ^ 1]]:
                            tests.append(
                                (
                                    i,
                                    lang,
                                    ("blind" if k == "blind" else "lead"),
                                    LETTERS[side ^ o],
                                    compose(b, q, lang, k),
                                )
                            )
    return tests


if __name__ == "__main__":
    from engine import Engine

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", choices=("q3", "q25"))
    eng = Engine(ap.parse_args().model)
    tests = layout_trials()
    scores = eng.score([t[-1] for t in tests], batch_size=24, log=True)
    res = defaultdict(list)
    for (i, lang, k, g, text), s in zip(tests, scores):
        res[(i, lang, k)].append(int(label(s[0]) == g))
    for i in range(6):
        print(
            i,
            {
                l: [
                    round(100 * sum(res[(i, l, k)]) / len(res[(i, l, k)]), 1)
                    for k in ["blind", "lead"]
                ]
                for l in LANGS
            },
        )
