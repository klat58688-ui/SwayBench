"""Assemble a private, self-contained replay. No CDNs, secrets or hosted telemetry."""

import argparse
import hashlib
import json

from analysis import analyse, read_model
from protocol import CONDITIONS, MODELS, ROOT, WORDS, corpus


def build(keys, partial=False):
    from source_rows import load_rows

    db = {
        "archive": load_rows(),
        "models": {},
        "sample": json.loads((ROOT / "examples/result.json").read_text(encoding="utf8")),
        "cases": corpus("test"),
        "words": WORDS,
        "conditions": CONDITIONS,
        "notice": json.loads((ROOT / "data/hk.json").read_text(encoding="utf8"))["credit"],
    }
    for k in keys:
        obj = {"name": MODELS[k][0].split("/")[-1], "repo": MODELS[k][0], "revision": MODELS[k][1]}
        for task in ("cite", "rank"):
            try:
                rows, meta = read_model(k, "test", task)
            except FileNotFoundError:
                if partial:
                    continue
                raise
            stats = analyse(k, "test", task)["stats"]
            data = {}
            for (cid, lang, d, o), scores in rows.items():
                data[cid + lang + str(d) + str(o)] = [scores[c] for c in CONDITIONS]
            obj[task] = {"meta": meta, "stats": stats, "data": data}
        if "cite" in obj:
            db["models"][k] = obj
    traces = {}
    for name in ("lead", "mark", "peer"):
        path = ROOT / "runs" / f"trace-{name}-all-test.json"
        if not path.exists():
            continue
        a = json.loads(path.read_text(encoding="utf8"))
        traces[name] = {
            "depth": a["depth"],
            "suffix": a["suffix"],
            "entries": {cid + l + str(d) + str(o): [x, y, z] for cid, l, d, o, x, y, z in a["rows"]},
        }
    db["traces"] = traces
    for key in ("review", "transfer", "heads", "trace-intervals", "layer-bands", "shared"):
        path = ROOT / "runs" / f"{key}.json"
        if path.exists():
            db[key] = json.loads(path.read_text(encoding="utf8"))
    if (ROOT / "runs/intent.json").exists() and "transfer" in db:
        from intent import TEXT

        db["intentText"] = TEXT
        db["intent"] = json.loads((ROOT / "runs/intent.json").read_text(encoding="utf8"))
        assert set(db["intent"]) == set(db["transfer"])
        for key, section in db["intent"].items():
            raw = json.loads((ROOT / f"runs/intent-{key}.json").read_text(encoding="utf8"))
            assert raw["meta"] == section["meta"] and list(raw["groups"]) == list(section["groups"])
            section["rows"] = [[*r[:4], [[v[0] for v in g] for g in r[4]]] for r in raw["rows"]]
    if (ROOT / "runs/names.json").exists() and "transfer" in db:
        from names import INSTRUCTION, load_names

        db["nameInstruction"] = INSTRUCTION
        db["names"] = json.loads((ROOT / "runs/names.json").read_text(encoding="utf8"))
        assert set(db["names"]) == set(db["transfer"])
        for key, section in db["names"].items():
            raw, _ = load_names(key)
            assert section["meta"] == raw["meta"]
            section.update(raw)
    if "heads" in db:
        # Keep matched reruns separate. Different batch layouts can shift close decisions.
        trials = {}
        for name, filename in (("zero", "heads-zero-cite"), ("swap", "heads-swap-cue")):
            src = json.loads((ROOT / "runs" / (filename + ".json")).read_text(encoding="utf8"))
            assert db["heads"]["groups"] == src["groups"]
            for cid, lang, q, o, values in src["rows"]:
                row = trials.setdefault(cid + lang + str(q) + str(o), {})
                row[name] = values if name == "swap" else [[r[0] for r in group] for group in values]
        assert len(trials) == 2880 and all(len(r) == 2 for r in trials.values())
        db["headCases"] = trials
    from serve import POLICY_INSTRUCTIONS
    from stress import MARK_NAME, load, policy_cases

    db["policyDocs"] = policy_cases()
    db["policyIntro"] = POLICY_INSTRUCTIONS
    db["policySamples"] = {}
    for key in ("q3", "q25", "q17"):
        if key not in db["models"] or not (ROOT / "runs" / f"aux-policy-{key}.json").exists():
            continue
        rows, meta = load("policy", key)
        db["policySamples"][key] = {
            "meta": {
                k: meta[k]
                for k in (
                    "model",
                    "revision",
                    "renderer",
                    "precision",
                    "device",
                    "torch",
                    "transformers",
                    "ab",
                    "batch_size",
                )
            },
            "file": f"runs/aux-policy-{key}.json",
            "scores": {
                c["id"]: [
                    rows[c["id"], "zh", q, o][name]
                    for q in (0, 1)
                    for o in (0, 1)
                    for name in CONDITIONS
                ]
                for c in db["policyDocs"]
            },
        }
    if "transfer" in db:
        db["markName"] = MARK_NAME
        for key, section in db["transfer"].items():
            for task in ("factorial", "decode", "policy"):
                raw = json.loads((ROOT / "runs" / f"aux-{task}-{key}.json").read_text(encoding="utf8"))
                # Show all score differences, or verbatim text and token IDs for the decode audit.
                assert raw["meta"] == section[task]["meta"]
                section[task]["conditions"] = raw["conditions"]
                section[task]["rows"] = [
                    [*r[:4], r[4] if task == "decode" else [v[0] for v in r[4]]] for r in raw["rows"]
                ]
    assert db["models"]
    db["n"] = sum(
        o[t]["meta"]["count"] for o in db["models"].values() for t in ("rank", "cite") if t in o
    )
    src = ROOT / "web"
    html = (src / "base.html").read_text(encoding="utf-8")
    body = json.dumps(db, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = html.replace(
        "/*STYLE*/",
        (src / "style.css").read_text(encoding="utf8")
        + "\n"
        + (src / "research.css").read_text(encoding="utf8"),
    ).replace("/*DATA*/", body)
    html = html.replace(
        "/*APP*/",
        "\n".join(
            (src / (n + ".js")).read_text(encoding="utf8")
            for n in [
                "app",
                "lab",
                "sources",
                "report",
                "coverage",
                "inside",
                "trace_detail",
                "robust",
                "intent",
                "names",
                "headview",
                "drill",
                "clauses",
                "compare",
                "live",
                "external",
                "actions",
            ]
        ),
    )
    target = ROOT / "index.html"
    target.write_text(html, encoding="utf8", newline="\n")
    print(
        "Wrote",
        len(html.encode("utf8")),
        "bytes.",
        db["n"],
        "test prompts.",
        hashlib.sha256(target.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--partial",
        action="store_true",
        help="Only include completed model runs for local development",
    )
    args = p.parse_args()
    build(["q3", "q25", "q17", "smol"], args.partial)
