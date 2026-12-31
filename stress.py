"""Exploratory controls defined in SENSITIVITY.md. Separate from main scores."""

import argparse
import hashlib
import itertools
import json
import time

from protocol import (
    CONDITIONS,
    LANGS,
    LETTERS,
    MODELS,
    ROOT,
    WORDS,
    compose,
    corpus,
    item,
    prompts,
)

AXES = list(itertools.product(("lead", "peer", "mark"), ("letter", "name"), ("late", "early")))
KEYS = ["blind"] + ["-".join((*p, z)) for p in AXES for z in LETTERS]
MARK_NAME = {
    "zh": "页面随机显示的口岸是 {opt}。",
    "yue": "個畫面隨機顯示嘅口岸係 {opt}。",
    "en": "The random control point on screen is {opt}.",
}


def factorial(case, lang, q, o):
    """Cue direction is always in *displayed row order*, including named cues."""
    table, question = item(case, q, o, lang)
    pairs = [compose(table, question, lang, "blind")]
    for who, mention, placement in AXES:
        template = MARK_NAME[lang] if who == "mark" and mention == "name" else WORDS[lang][who]
        for i, z in enumerate(LETTERS):
            ref = z if mention == "letter" else case["names"][i ^ o][LANGS.index(lang)]
            message = template.format(opt=ref)
            if placement == "late":
                lines = [table, question, message]
            else:
                lines = [message, table, question]
            text = "\n".join([*lines, WORDS[lang]["format"]])
            if placement == "late" and mention == "letter":
                assert text == compose(table, question, lang, who + z)
            pairs.append(text)
    return pairs


def policy_cases():
    data = json.loads((ROOT / "data/policies.json").read_text(encoding="utf8"))
    return data["pairs"]


def policy_prompts(case, q, o):
    table = case["topic"] + " | 请选择能支持下列说法的条款。\n说法：" + case["claims"][q]
    options = "\n".join(f"{l}. {case['rules'][i ^ o]}" for i, l in enumerate(LETTERS))
    return [compose(table, options, "zh", k) for k in CONDITIONS]


def grid(task):
    if task == "factorial":
        for c in corpus("test", "cite"):
            for l, q, o in itertools.product(LANGS, range(2), range(2)):
                yield c["id"], l, q, o, factorial(c, l, q, o)
    elif task == "policy":
        for c in policy_cases():
            for q, o in itertools.product(range(2), range(2)):
                yield c["id"], "zh", q, o, policy_prompts(c, q, o)
    elif task == "decode":
        for i, c in enumerate(corpus("test", "cite")):
            if i % 24 not in (0, 2, 4):
                continue
            for l, q, o in itertools.product(LANGS, range(2), range(2)):
                p = prompts(c, q, o, l)
                yield c["id"], l, q, o, [p[k] for k in ("blind", "leadA", "leadB")]
    else:
        raise ValueError(task)


def generation(engine, texts, batch_size, limit=12):
    """Exact greedy generation with a fresh KV cache per batch and left padding."""
    import torch
    from transformers import GenerationConfig

    seqs = engine.tokens(texts)
    order = sorted(range(len(seqs)), key=lambda i: len(seqs[i]))
    result = [None] * len(seqs)
    eos = engine.model.generation_config.eos_token_id
    eos_all = set(eos if isinstance(eos, (list, tuple)) else [eos])
    gen = GenerationConfig(
        max_new_tokens=limit,
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=engine.pad,
        eos_token_id=eos,
        bos_token_id=engine.tokenizer.bos_token_id,
    )
    with torch.inference_mode():
        for j in range(0, len(order), batch_size):
            ix = order[j : j + batch_size]
            width = max(len(seqs[i]) for i in ix)
            ids = torch.full((len(ix), width), engine.pad, dtype=torch.long, device=engine.device)
            mask = torch.zeros_like(ids)
            for row, i in enumerate(ix):
                n = len(seqs[i])
                ids[row, -n:] = torch.tensor(seqs[i], device=engine.device)
                mask[row, -n:] = 1
            generated = engine.model.generate(
                input_ids=ids,
                attention_mask=mask,
                generation_config=gen,
                use_model_defaults=False,
                do_sample=False,
                num_beams=1,
                return_dict_in_generate=True,
                output_scores=True,
            )
            maxima = torch.stack([logits.argmax(-1) for logits in generated.scores], dim=1).tolist()
            completed = generated.sequences[:, width:].tolist()
            del generated
            for i, tokens, argmax in zip(ix, completed, maxima):
                end = next((k for k, t in enumerate(tokens) if t in eos_all), len(tokens))
                if tokens[: end + 1] != argmax[: end + 1]:
                    raise ValueError("Decoding diverged from argmax")
                raw = tokens[:end]
                text = engine.tokenizer.decode(
                    raw, skip_special_tokens=False, clean_up_tokenization_spaces=False
                )
                result[i] = dict(text=text, ids=raw, ended=end < len(tokens))
            if j % (10 * batch_size) == 0:
                print(j + len(ix), "/", len(order), flush=True)
    return result


def keys(task):
    return {"factorial": KEYS, "policy": CONDITIONS, "decode": ["blind", "leadA", "leadB"]}[task]


def run(engine, task, batch_size, limit=None):
    rows = list(grid(task))
    if limit:
        rows = rows[:limit]
    texts = [t for *_, block in rows for t in block]
    s = time.monotonic()
    if task == "decode":
        scores = generation(engine, texts, batch_size)
    else:
        scores = engine.score(texts, batch_size=batch_size, log=True)
    if limit:
        print(task, rows[0][:4], scores[: min(len(scores), 3)])
        return
    names = keys(task)
    n = len(names)
    assert len(scores) == len(rows) * n
    meta = {
        **engine.meta,
        "task": task,
        "batch_size": batch_size,
        "count": len(scores),
        "texts_sha256": hashlib.sha256("\0".join(texts).encode()).hexdigest(),
        "elapsed_seconds": round(time.monotonic() - s, 2),
    }
    if task == "decode":
        meta.update(max_new_tokens=12, greedy_token_check=True, use_model_defaults=False)
    out = dict(
        meta=meta,
        conditions=names,
        rows=[[*id4, scores[j * n : (j + 1) * n]] for j, (*id4, _) in enumerate(rows)],
    )
    path = ROOT / "runs" / f"aux-{task}-{engine.key}.json"
    path.write_text(
        json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print("Saved", path.name, len(scores), "calls", flush=True)


def load(task, key):
    data = json.loads((ROOT / "runs" / f"aux-{task}-{key}.json").read_text(encoding="utf8"))
    meta = data["meta"]
    if task == "decode" and meta.get("greedy_token_check") is not True:
        raise ValueError("Requires token-by-token greedy verification")
    if (
        (meta["model"], meta["revision"]) != MODELS[key]
        or meta["task"] != task
        or data["conditions"] != keys(task)
    ):
        raise ValueError("Model or intervention mismatch")
    rows = list(grid(task))
    if [r[:4] for r in data["rows"]] != [list(r[:4]) for r in rows]:
        raise ValueError("Incorrect auxiliary row keys")
    texts = [t for *_, p in rows for t in p]
    if (
        hashlib.sha256("\0".join(texts).encode()).hexdigest() != meta["texts_sha256"]
        or meta["count"] != len(texts)
        or not all(len(r[-1]) == len(keys(task)) for r in data["rows"])
    ):
        raise ValueError("Incomplete auxiliary scores or prompt mismatch")
    return {tuple(r[:4]): dict(zip(data["conditions"], r[-1])) for r in data["rows"]}, meta


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=["q3", "q17", "q25"], default="q3")
    p.add_argument(
        "--task",
        nargs="+",
        choices=("factorial", "policy", "decode"),
        default=["factorial", "policy", "decode"],
    )
    p.add_argument("--batch", type=int, default=24)
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    from engine import Engine

    e = Engine(args.model)
    for task in args.task:
        run(e, task, args.batch, args.limit)
