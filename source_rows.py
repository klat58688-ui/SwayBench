"""Check the archived operands behind every answer. No calls to a model or network."""

import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

from protocol import ROOT


def require(ok, reason):
    if not ok:
        raise ValueError(f"Source check failed: {reason}")


FILE = ROOT / "data/source-rows.json"
CODES = ("hks", "hkt", "eng")
HASHES = [
    "b1ff8e6c636b4cd893fb52c2be7e2a9a95be602fd750054bf24af6144a827cd6",
    "b07dc99b87ca362c0cfb7be55cf013d7ab8b8bdef5c2f170a8ddc70e1f75c467",
    "fedd6016e34b640b02f3475d977cf3d2efe2c22656b47b3ccd101a8d8166acf1",
]


def dataset():
    return json.loads((ROOT / "data/hk.json").read_text(encoding="utf8"))


def tag(d, day, p, language):
    raw_date = dt.date.fromisoformat(d["days"][day]).strftime("%d-%m-%Y")
    flow = (("入境", "出境"), ("Arrival", "Departure"))[language == 2][d["flow"] == "out"]
    return raw_date, d["names"][p][language], flow


def extract(dir_):
    data = dataset()
    out = {
        "credit": data["credit"],
        "fileDate": "2026-12-31",
        "sources": data["source"],
        "columns": ["Hong Kong residents", "Mainland visitors", "Other visitors", "Total"],
        "rows": {},
        "sha256": [],
        "rowIndex": "CSV record number starting at one including the header, in hks,hkt,eng order",
    }
    for i, code in enumerate(CODES):
        path = dir_ / (code + ".csv")
        out["sha256"].append(hashlib.sha256(path.read_bytes()).hexdigest())
        query = {}
        for d in data["pairs"]:
            for a, suffix in enumerate("ab"):
                k = d["id"] + suffix
                out["rows"].setdefault(k, [{}, {}])
                for p in (0, 1):
                    query[tag(d, a, p, i)] = (k, p)
        require(len(query) == 576, "nonunique source key")
        seen = set()
        with path.open(encoding="utf-8-sig", newline="") as f:
            for index, row in enumerate(csv.reader(f), start=1):
                ref = tuple(row[:3])
                if ref not in query:
                    continue
                require(ref not in seen, f"duplicate source row for {ref}")
                seen.add(ref)
                k, p = query[ref]
                dst = out["rows"][k][p]
                values = list(map(int, row[3:7]))
                if i == 0:
                    dst.update(date=ref[0], names=[], flows=[], counts=values, records=[])
                require(dst["counts"] == values, f"translations disagree for {ref}")
                dst["names"].append(ref[1])
                dst["flows"].append(ref[2])
                dst["records"].append(index)
        require(len(seen) == 576, f"incomplete CSV {code}")
    return out


def validate(archive, frozen=True):
    data = dataset()
    require(
        archive["credit"] == data["credit"] and archive["sources"] == data["source"], "attribution"
    )
    if frozen:
        require(archive["sha256"] == HASHES, "snapshot digests")
    require(len(archive["rows"]) == 288, "date count")
    indices = [set() for _ in CODES]
    for d in data["pairs"]:
        for day, suffix in enumerate("ab"):
            k = d["id"] + suffix
            rows = archive["rows"][k]
            require(len(rows) == 2, f"row count {k}")
            for p, row in enumerate(rows):
                for lang in range(3):
                    triples = (row["date"], row["names"][lang], row["flows"][lang])
                    require(triples == tag(d, day, p, lang), f"source fields {k}")
                    number = row["records"][lang]
                    require(
                        type(number) is int and number > 1 and number not in indices[lang],
                        f"record {k}",
                    )
                    indices[lang].add(number)
                v = row["counts"]
                require(len(v) == 4 and all(type(n) is int and n >= 0 for n in v), f"counts {k}")
                require(v[0] + v[1] + v[2] == v[3], f"total {k}")
                require(v[d["column"]] == d["values"][day][p], f"selected operand {k}")
    return archive


def load_rows():
    return validate(json.loads(FILE.read_text(encoding="utf8")))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, help="Directory containing hks.csv, hkt.csv, eng.csv")
    p.add_argument(
        "--write", action="store_true", help="Build only from the exact collection snapshot"
    )
    args = p.parse_args()
    if args.write:
        require(args.source is not None, "missing CSV directory")
        frozen = validate(extract(args.source))
        FILE.write_text(
            json.dumps(frozen, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf8",
            newline="\n",
        )
    archive = load_rows()
    print("576 operands in 288 daily tables match the archived breakdown and totals.")
    if args.source:
        new = validate(extract(args.source), frozen=False)
        if new["sha256"] == HASHES:
            require(new == archive, "snapshot mismatch")
            print("All 1,728 source records, positions and original file digests match.")
        else:
            for k, pair in new["rows"].items():
                for j, r in enumerate(pair):
                    require(
                        r["counts"] == archive["rows"][k][j]["counts"], f"revised group counts for {k}"
                    )
            print(
                "Files changed. All 1,728 selected records still agree by date, name, direction and all four counts."
            )
