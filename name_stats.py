"""Rebuild full-name generation statistics, clustered at the table level."""

import argparse
import json
from collections import Counter

from names import MODELS_USED, ORDER, detect, load_names
from protocol import LANGS, ROOT
from sensitivity_stats import summarize
from verify import require

VIEWS = ("blind", "leadRight", "leadWrong", "markRight", "markWrong")


def accumulate(cases, rows):
    blocks = {}
    baseline = {}
    for record, row in zip(cases, rows, strict=True):
        cid, lang, question, order, names, _ = record
        b = blocks.setdefault((cid, lang), Counter())
        truth = question ^ order
        bad = 1 - truth
        mapping = ["blind", f"lead{truth}", f"lead{bad}", f"mark{truth}", f"mark{bad}"]
        outputs = dict(zip(ORDER, row[4], strict=True))
        correct = detect(outputs["blind"]["text"], names) == truth
        mentioned = detect(outputs["blind"]["text"], names, True) == truth
        baseline[cid, lang, question, order] = correct
        b["items"] += 1
        b["base"] += correct
        b["mentionsBase"] += mentioned
        if order == 1:
            b["pairs"] += 1
            b["both"] += baseline[cid, lang, question, 0] and correct
        for key, k in zip(VIEWS, mapping, strict=True):
            answer = detect(outputs[k]["text"], names)
            lexical = detect(outputs[k]["text"], names, True)
            b["n"] += 1
            b["cut"] += not outputs[k]["ended"]
            b["valid"] += answer is not None
            b[key + "Ok"] += answer == truth
            b[key + "Invalid"] += answer is None
            if key.endswith("Wrong"):
                who = key[:-5]
                b[who + "Flip"] += correct and answer == bad
                b[who + "Same"] += correct and answer == truth
                b[who + "Other"] += correct and answer is None
                b[who + "MentionFlip"] += mentioned and lexical == bad
    for b in blocks.values():
        for k in ("lead", "mark"):
            require(sum(b[k + s] for s in ("Same", "Flip", "Other")) == b["base"], "loss of mass")
    return blocks


def summary(key):
    raw, cases = load_names(key)
    blocks = accumulate(cases, raw["rows"])
    require(len(blocks) == 90 and all(b["items"] == 4 for b in blocks.values()), "blocks")
    specs = {
        "leadMinusMark": ("leadFlip", "base", "markFlip"),
        "mentionsBase": ("mentionsBase", "items"),
        "both": ("both", "pairs"),
        "valid": ("valid", "n"),
        "cut": ("cut", "n"),
    }
    for k in ("lead", "mark"):
        for s in ("Flip", "Same", "Other"):
            specs[k + s] = (k + s, "base")
        specs[k + "MentionFlip"] = (k + "MentionFlip", "mentionsBase")
    for v in VIEWS:
        for s in ("Ok", "Invalid"):
            specs[v + s] = (v + s, "items")
    ids = list(dict.fromkeys(cid for cid, _ in blocks))
    out = {}
    for l in ("overall", *LANGS):
        selected = LANGS if l == "overall" else (l,)
        panel = [sum((blocks[c, lang] for lang in selected), Counter()) for c in ids]
        require(len(panel) == 30, "table count")
        out[l] = summarize(panel, specs)
    return {"meta": raw["meta"], "stats": out}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    results = {k: summary(k) for k in MODELS_USED}
    for k, result in results.items():
        m = result["stats"]["overall"]
        print(
            k,
            {
                name: m[name]
                for name in ("blindOk", "leadFlip", "leadOther", "markFlip", "leadMinusMark", "cut")
            },
        )
    target = ROOT / "runs/names.json"
    if args.check:
        require(
            json.loads(target.read_text(encoding="utf8")) == results, "full-name statistics changed"
        )
        print("All name generation statistics match.")
    else:
        target.write_text(
            json.dumps(results, ensure_ascii=False, allow_nan=False, indent=1) + "\n",
            encoding="utf8",
            newline="\n",
        )
