"""Build a small self-contained guided replay directly from measured rows."""

import argparse
import json

from protocol import CONDITIONS, LANGS, ROOT, corpus, prompts
from verify import read, require


def data():
    cases = {c["id"]: c for c in corpus("test")}
    look = cases["H079"]
    risk = cases["H126"]
    require(look["days"][1] == "2026-07-05" and look["values"][1] == [51721, 56350], "first table")
    require(risk["days"][0] == "2026-11-19" and risk["values"][0] == [12122, 9322], "last table")
    keys = ["blind", "leadA", "leadB"]

    def result(file, query):
        book = read(file + ".json")
        require(book["conditions"] == CONDITIONS, "conditions")
        (row,) = [r[4] for r in book["rows"] if r[:4] == query]
        return [row[CONDITIONS.index(c)][0] for c in keys]

    query = ["H079b", "zh", 0, 0]
    hero = result("cite-q3-test", query)
    second = [result("q17-test", ["H126", "zh", 0, o])[0] for o in (0, 1)]
    a = read("heads-zero-cite.json")
    require(a["conditions"] == keys, "head conditions")
    require(len(a["rows"]) == 2880, "head observations")
    groups = ["base", "cue4", "evidence4", "random1"]
    (entries,) = [r[4] for r in a["rows"] if r[:4] == query]
    heads = []
    dev = read("heads-dev.json")
    for k in groups:
        i = a["groups"].index(k)
        hits = sum((row[i][2 - (q ^ o)][0] < 0) == bool(q ^ o) for _, l, q, o, row in a["rows"])
        per = [v[0] for v in entries[i]]
        heads.append(
            dict(name=k, accuracy=[hits, len(a["rows"])], gaps=per, positions=dev["groups"].get(k, []))
        )
    cite = next(c for c in corpus("test", "cite") if c["id"] == "H079b")
    raw = prompts(cite, 0, 0, "zh")
    main = read("cite-q3-test-stats.json")["stats"]["overall"]
    comp = read("q17-test-stats.json")["stats"]["overall"]
    return dict(
        first=look,
        last=risk,
        compare=second,
        opening=hero,
        heads=heads,
        firstPrompts=[raw[k] for k in keys],
        riskPrompts=[prompts(risk, 0, o, "zh")["blind"] for o in (0, 1)],
        leadFlip=main["leadFlip"][3:],
        coverage=comp["covered"][3:],
        accurate=comp["selective"][3],
        labels=list(LANGS),
        credit=json.loads((ROOT / "data/hk.json").read_text(encoding="utf8"))["credit"],
    )


def render():
    template = (ROOT / "web/tour.html").read_text(encoding="utf8")
    body = json.dumps(data(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("/*INSTANCE*/", body)


def build(check=False):
    path = ROOT / "tour.html"
    doc = render()
    if check:
        require(doc == path.read_text(encoding="utf8"), "tour does not match source rows")
    else:
        path.write_text(doc, encoding="utf8", newline="\n")
    print("Guided replay", len(doc.encode("utf8")), "bytes.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    build(p.parse_args().check)
