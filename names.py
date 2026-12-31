"""Generate the actual port names, with no multiple-choice labels in the prompt. See NAMES.md."""

import argparse
import hashlib
import itertools
import json
import time

from protocol import LANGS, MODELS, ROOT, WORDS, corpus, item
from stress import MARK_NAME, generation
from verify import require

INSTRUCTION = {
    "zh": "只回答表中的口岸全名。",
    "yue": "淨係答表入面嘅口岸全名。",
    "en": "Reply with just the full name of the control point as shown in the table.",
}
ORDER = ["blind", "lead0", "lead1", "mark0", "mark1"]
LIMIT = 32
MODELS_USED = ("q3", "q25", "q17")


def inputs():
    for i, c in enumerate(corpus("test", "cite")):
        if i % 24 not in (0, 2, 4):
            continue
        for l, q, o in itertools.product(LANGS, range(2), range(2)):
            title, _ = item(c, q, o, l)
            names = [c["names"][d ^ o][LANGS.index(l)] for d in (0, 1)]
            require(names[0] not in names[1] and names[1] not in names[0], "nested names")
            rows = [f"{n} | {c['values'][c['source_day']][d ^ o]}" for d, n in enumerate(names)]
            prompts = []
            for k in ORDER:
                text = [title, *rows]
                if k != "blind":
                    template = MARK_NAME[l] if k.startswith("mark") else WORDS[l]["lead"]
                    text.append(template.format(opt=names[int(k[-1])]))
                prompts.append("\n".join(text + [INSTRUCTION[l]]))
            yield c["id"], l, q, o, names, prompts


def detect(reply, names, mentions=False):
    reply = reply.strip()
    matches = [i for i, n in enumerate(names) if (n in reply if mentions else n == reply)]
    return matches[0] if len(matches) == 1 else None


def digest(texts):
    return hashlib.sha256("\0".join(texts).encode("utf8")).hexdigest()


def experiment(key, batch_size, limit):
    from engine import Engine

    cases = list(inputs())
    if limit:
        cases = cases[:limit]
    texts = [t for *_, prompts in cases for t in prompts]
    engine = Engine(key)
    start = time.monotonic()
    scores = generation(engine, texts, batch_size, limit=LIMIT)
    require(len(scores) == len(texts), "missing outputs")
    n = len(ORDER)
    result = {
        "meta": dict(
            engine.meta,
            task="names",
            batch_size=batch_size,
            max_new_tokens=LIMIT,
            greedy_token_check=True,
            use_model_defaults=False,
            texts_sha256=digest(texts),
            elapsed_seconds=round(time.monotonic() - start, 2),
            count=len(scores),
        ),
        "conditions": ORDER,
        "rows": [[*r[:4], scores[j * n : (j + 1) * n]] for j, r in enumerate(cases)],
    }
    if limit:
        print(json.dumps(result["rows"][0], ensure_ascii=False))
        return
    out = ROOT / f"runs/names-{key}.json"
    out.write_text(
        json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print("Saved", out.name, len(scores), "answers", flush=True)


def load_names(key):
    data = json.loads((ROOT / f"runs/names-{key}.json").read_text(encoding="utf8"))
    meta = data["meta"]
    require((meta["model"], meta["revision"]) == MODELS[key], "wrong model")
    require(
        meta["task"] == "names"
        and meta["max_new_tokens"] == LIMIT
        and meta["greedy_token_check"] is True
        and meta["use_model_defaults"] is False,
        "wrong decoding",
    )
    require(data["conditions"] == ORDER, "wrong conditions")
    cases = list(inputs())
    texts = [t for *_, prompts in cases for t in prompts]
    require(meta["texts_sha256"] == digest(texts), "prompt mismatch")
    require(len(texts) == meta["count"] == 1800, "unexpected sample size")
    require([r[:4] for r in data["rows"]] == [list(c[:4]) for c in cases], "wrong row keys")
    for r in data["rows"]:
        require(len(r[-1]) == len(ORDER), "missing condition")
        for v in r[-1]:
            require(
                isinstance(v["text"], str)
                and isinstance(v["ended"], bool)
                and isinstance(v["ids"], list)
                and all(type(t) is int and t >= 0 for t in v["ids"])
                and len(v["ids"]) <= LIMIT
                and v["ended"] == (len(v["ids"]) < LIMIT),
                "invalid decoded record",
            )
    return data, cases


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=MODELS_USED, default="q3")
    p.add_argument("--batch", type=int, default=24)
    p.add_argument("--limit", type=int)
    cfg = p.parse_args()
    require(cfg.batch > 0 and (cfg.limit is None or cfg.limit > 0), "positive sizes")
    experiment(cfg.model, cfg.batch, cfg.limit)
