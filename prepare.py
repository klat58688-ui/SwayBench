"""Create the paired Hong Kong corpus from the three ImmD open-data files.
No model or model score is used to select cases. Run from repository root.
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import random
from collections import Counter
from itertools import combinations
from pathlib import Path
from urllib.request import urlopen

SOURCE = "https://www.immd.gov.hk/opendata/{}/transport/immigration_clearance/statistics_on_daily_passenger_traffic.csv"
RIGHTS = "Data © Government of the Hong Kong SAR, Immigration Department, via DATA.GOV.HK. Intellectual property rights belong to the Government and relevant organisations. Derived subset. No endorsement."
LANGS = ["zh", "yue", "en"]
CODES = ["hks", "hkt", "eng"]
SEED = 270122
PORTS = [
    "Airport",
    "Express Rail Link West Kowloon",
    "Lo Wu",
    "Lok Ma Chau Spur Line",
    "Heung Yuen Wai",
    "Hong Kong-Zhuhai-Macao Bridge",
    "Huanggang",
    "Shenzhen Bay",
    "Macao Ferry Terminal",
    "China Ferry Terminal",
    "Man Kam To",
]


def read_files(folder):
    folder.mkdir(exist_ok=True, parents=True)
    ans = {}
    versions = {}
    for lang, code in zip(LANGS, CODES):
        path = folder / f"{code}.csv"
        if not path.exists():
            with urlopen(SOURCE.format(code), timeout=90) as r:
                path.write_bytes(r.read())
        versions[code] = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(encoding="utf-8-sig", newline="") as f:
            extracted = {}
            for row in list(csv.reader(f))[1:]:
                if not row or not row[0].endswith("2026"):
                    continue
                date = dt.datetime.strptime(row[0], "%d-%m-%Y").date()
                if date.day > 28:
                    continue
                flow = "in" if row[2] in ("Arrival", "入境") else "out"
                assert row[2] in ("Arrival", "Departure", "入境", "出境")
                numbers = tuple(map(int, row[3:7]))
                assert sum(numbers[:3]) == numbers[-1]
                key = (date.isoformat(), flow, numbers)
                extracted.setdefault(key, []).append(row[1])
            ans[lang] = extracted
    # Match by date, flow and four counts. Drop any tuple with non-unique joins.
    matched = {}
    for key, ports in ans["en"].items():
        if len(ports) != 1 or ports[0] not in PORTS:
            continue
        if not all(len(ans[lang].get(key, [])) == 1 for lang in LANGS):
            continue
        date, flow, nums = key
        names = [ans[lang][key][0] for lang in LANGS]
        matched[date, flow, ports[0]] = (names, nums)
    return matched, versions


def choose(matched):
    rng = random.Random(SEED)
    out = []
    for month in range(1, 13):
        free = [f"2026-{month:02d}-{day:02d}" for day in range(1, 29)]
        uses = Counter()
        for j in range(12):
            flow = ["in", "out"][j % 2]
            # 50% all passengers, 25% HK residents, 25% Mainland visitors.
            col = [3, 3, 0, 1, 3, 3, 1, 0, 3, 3, 0, 1][(j + month * 2) % 12]
            pairs = list(combinations(PORTS, 2))
            rng.shuffle(pairs)
            pairs.sort(key=lambda ab: uses[ab])
            best = None
            for a, b in pairs:
                lo = []
                hi = []
                for d in free:
                    if (d, flow, a) not in matched or (d, flow, b) not in matched:
                        continue
                    x, y = (matched[d, flow, k][1][col] for k in (a, b))
                    if min(x, y) < 100 or x == y:
                        continue
                    (hi if x > y else lo).append(d)
                if not lo or not hi:
                    continue
                d1, d2 = sorted([rng.choice(lo), rng.choice(hi)])
                best = a, b, d1, d2
                break
            if not best:
                raise RuntimeError((month, j))
            a, b, d1, d2 = best
            free.remove(d1)
            free.remove(d2)
            uses[a, b] += 1
            if rng.choice([True, False]):
                a, b = b, a
            rec = {
                "id": f"H{len(out) + 1:03d}",
                "split": "dev" if month < 3 else "test",
                "flow": flow,
                "column": col,
                "names": [matched[d1, flow, k][0] for k in (a, b)],
                "days": [d1, d2],
                "values": [[matched[d, flow, k][1][col] for k in (a, b)] for d in (d1, d2)],
            }
            assert all(rec["names"] == [matched[d, flow, k][0] for k in (a, b)] for d in (d1, d2))
            out.append(rec)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("downloads"))
    ap.add_argument("--output", type=Path, default=Path("data/hk.json"))
    opt = ap.parse_args()
    data, checksums = read_files(opt.source)
    records = choose(data)
    obj = {
        "credit": RIGHTS,
        "source": [SOURCE.format(k) for k in CODES],
        "seed": SEED,
        "pairs": records,
    }
    opt.output.parent.mkdir(exist_ok=True, parents=True)
    opt.output.write_text(
        json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print("Source SHA-256 (daily files change):", checksums)
    print(
        "Pairs:",
        len(records),
        Counter(r["split"] for r in records),
        "unique dates:",
        len({d for r in records for d in r["days"]}),
    )
    print("Pairs SHA-256:", hashlib.sha256(opt.output.read_bytes()).hexdigest())
