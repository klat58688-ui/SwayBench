"""Run all interventions. Output contains no hand-assigned model answers."""

import argparse
import hashlib
import json
import time

from protocol import CONDITIONS, LANGS, MODELS, ROOT, corpus, prompts


def contexts(split, langs, task="rank"):
    for c in corpus(split, task):
        for lang in langs:
            for day in (0, 1):
                for order in (0, 1):
                    yield c["id"], lang, day, order, prompts(c, day, order, lang)


def run(model, split, batch_size, device=None, limit=None, task="rank", engine=None):
    from engine import Engine

    engine = engine or Engine(model, device)
    print(engine.meta, flush=True)
    langs = ("en",) if model == "smol" else LANGS
    rows = list(contexts(split, langs, task))
    if limit:
        rows = rows[:limit]
    texts = [p[key] for *_, p in rows for key in CONDITIONS]
    t = time.monotonic()
    raw = engine.score(texts, batch_size=batch_size, log=True)
    if limit:
        print(texts[: len(CONDITIONS)], raw[: len(CONDITIONS)])
        return
    meta = {
        **engine.meta,
        "task": task,
        "split": split,
        "languages": langs,
        "batch_size": batch_size,
        "corpus_sha256": hashlib.sha256((ROOT / "data/hk.json").read_bytes()).hexdigest(),
        "texts_sha256": hashlib.sha256("\0".join(texts).encode("utf-8")).hexdigest(),
        "count": len(texts),
        "seconds": round(time.monotonic() - t, 3),
        "format": ["logit_A_minus_B", "p_A_plus_p_B", "unrestricted_first_token_id"],
    }
    entries = []
    for i, (*uid, _) in enumerate(rows):
        group = raw[i * len(CONDITIONS) : (i + 1) * len(CONDITIONS)]
        entries.append([*uid, group])
    directory = ROOT / "runs"
    directory.mkdir(exist_ok=True)
    output = directory / (("cite-" if task == "cite" else "") + f"{model}-{split}.json")
    output.write_text(
        json.dumps(dict(meta=meta, conditions=CONDITIONS, rows=entries), separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("Saved", output, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=MODELS, default="q3")
    p.add_argument("--split", choices=["test", "dev"], default="dev")
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--device", choices=["cuda", "cpu"])
    p.add_argument("--limit", type=int, help="Overridden for preview only. Does not save scores.")
    p.add_argument("--task", choices=["cite", "rank", "both"], default="cite")
    args = p.parse_args()
    from engine import Engine

    engine = Engine(args.model, args.device)
    for task in ["cite", "rank"] if args.task == "both" else [args.task]:
        run(args.model, args.split, args.batch, args.device, args.limit, task, engine)
