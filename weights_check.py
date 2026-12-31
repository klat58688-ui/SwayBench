"""Check the local Hugging Face snapshots without importing any ML libraries."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from protocol import MODELS, ROOT


def verify_snapshot(key, base):
    card = json.loads((ROOT / "data/weights.json").read_text(encoding="utf8"))[key]
    repo, version = MODELS[key]
    if repo != card["model"] or version != card["revision"]:
        raise ValueError("Snapshot version mismatch")
    folder = base / repo.split("/")[-1]
    n = 0
    seen = set()
    for row in card["files"]:
        name = row["name"]
        if Path(name).name != name or name in seen:
            raise ValueError("Invalid filename")
        seen.add(name)
        path = folder / name
        if path.stat().st_size != row["bytes"]:
            raise ValueError("Wrong file size: " + name)
        h = hashlib.sha256()
        with path.open("rb") as f:
            for data in iter(lambda: f.read(1024 * 1024), b""):
                h.update(data)
        if h.hexdigest() != row["sha256"]:
            raise ValueError("SHA-256 mismatch: " + name)
        n += row["bytes"]
    print(repo, version, len(seen), "files", n, "bytes verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=os.getenv("SWAY_WEIGHTS", "weights"))
    p.add_argument("--models", nargs="+", choices=MODELS, default=list(MODELS))
    args = p.parse_args()
    for k in args.models:
        verify_snapshot(k, args.root)
