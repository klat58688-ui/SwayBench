"""Assemble a private, self-contained replay. No CDNs, secrets or hosted telemetry."""

import argparse
import hashlib
import json

from analysis import analyse, read_model
from protocol import CONDITIONS, MODELS, ROOT, WORDS, corpus


def build(keys, partial=False):
    db = {
        "models": {},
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
    for key in ("review", "transfer", "heads", "trace-intervals"):
        path = ROOT / "runs" / f"{key}.json"
        if path.exists():
            db[key] = json.loads(path.read_text(encoding="utf8"))
    assert db["models"]
    db["n"] = sum(
        o[t]["meta"]["count"] for o in db["models"].values() for t in ("rank", "cite") if t in o
    )
    src = ROOT / "web"
    html = (src / "base.html").read_text(encoding="utf-8")
    body = json.dumps(db, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = html.replace("/*STYLE*/", (src / "style.css").read_text(encoding="utf8")).replace(
        "/*DATA*/", body
    )
    html = html.replace(
        "/*APP*/",
        "\n".join(
            (src / (n + ".js")).read_text(encoding="utf8")
            for n in ["app", "lab", "report", "inside", "trace_detail", "live", "external", "actions"]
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
