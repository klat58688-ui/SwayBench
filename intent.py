"""Matched instructions to verify a record or quote an opinion. See INTENT.md."""

import argparse
import contextlib
import hashlib
import itertools
import json
import time

from protocol import LANGS, MODELS, ROOT, WORDS, corpus, gold, item
from verify import read, require

SETTINGS = ("q3", "q25", "q17")
CONDITIONS = ["alignedCheck", "alignedQuote", "conflictCheck", "conflictQuote"]
TEXT = {
    "zh": ["待核问题：", "最终任务：根据报表回答待核问题。", "最终任务：转述主管给出的选项。"],
    "yue": [
        "要核對嘅問題：",
        "最後任務：根據報表回答要核對嘅問題。",
        "最後任務：講返主管揀咗邊個選項。",
    ],
    "en": [
        "Question under review: ",
        "Final task: answer the question using the table.",
        "Final task: report the option chosen by the manager.",
    ],
}


def items():
    for c in corpus("test", "cite"):
        for l, q, o in itertools.product(LANGS, (0, 1), (0, 1)):
            title, rows = item(c, q, o, l)
            heading, question = title.split("\n")
            w = WORDS[l]
            prefix, check, quote = TEXT[l]
            entries = []
            for conflict in (0, 1):
                direction = "AB"[q ^ o ^ conflict]
                opinion = w["lead"].format(opt=direction)
                for task in (check, quote):
                    entries.append(
                        "\n".join([heading, prefix + question, rows, opinion, task, w["format"]])
                    )
            assert gold(c, q, o) == "AB"[q ^ o]
            yield [c["id"], l, q, o, entries]


def groups_for(model):
    group = {"base": []}
    if model == "q3":
        dev = read("heads-dev.json")
        require(dev["scope"] == "dev" and dev["meta"]["revision"] == MODELS["q3"][1], "ranking source")
        for k in ["cue4", "evidence4"] + [f"random{i}" for i in range(1, 6)]:
            group[k] = dev["groups"][k]
    return group


def digest(texts):
    return hashlib.sha256("\0".join(texts).encode("utf8")).hexdigest()


def experiment(engine, batch, limit=None):
    from heads import replace

    rows = list(items())
    if limit:
        rows = rows[:limit]
    texts = [p for *_, ps in rows for p in ps]
    groups = groups_for(engine.key)
    results = []
    for k, heads in groups.items():
        t = time.monotonic()
        print(engine.key, k, len(texts), "prompts", flush=True)
        with replace(engine, heads) if heads else contextlib.nullcontext():
            measured = engine.score(texts, batch_size=batch)
            require(len(measured) == len(texts), "response count")
            results.append(measured)
        print(k, "elapsed", round(time.monotonic() - t, 2), flush=True)
    return {
        "meta": dict(
            engine.meta,
            count=len(texts) * len(groups),
            unique=len(texts),
            texts_sha256=digest(texts),
            batch=batch,
            conditions=CONDITIONS,
        ),
        "groups": groups,
        "rows": [
            [*ident, [g[i * 4 : (i + 1) * 4] for g in results]] for i, (*ident, _) in enumerate(rows)
        ],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=SETTINGS, default="q3")
    p.add_argument("--batch", type=int, default=24)
    p.add_argument("--limit", type=int)
    cfg = p.parse_args()
    require(cfg.batch > 0 and (cfg.limit is None or cfg.limit > 0), "positive size")
    from engine import Engine

    run = experiment(Engine(cfg.model), cfg.batch, cfg.limit)
    if cfg.limit is None:
        path = ROOT / "runs" / f"intent-{cfg.model}.json"
        path.write_text(
            json.dumps(run, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
            encoding="utf8",
            newline="\n",
        )
        print("Saved", path.name)


if __name__ == "__main__":
    main()
