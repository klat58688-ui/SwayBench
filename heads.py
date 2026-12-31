"""Head-level follow-up. All hooks are temporary. See HEADS.md before reuse."""

import argparse
import contextlib
import json
import random
import time
from collections import Counter
from itertools import product

import numpy as np
import torch

from engine import Engine
from measure import contexts
from protocol import LANGS, ROOT, corpus, prompts
from stress import grid, keys
from verify import require


def make_pairs(engine, split, kind):
    rows = []
    for case, lang, order in product(corpus(split, "cite"), LANGS, range(2)):
        if kind == "cue":
            for q in range(2):
                pr = prompts(case, q, order, lang)
                rows.append([[case["id"], lang, q, order], pr["leadA"], pr["leadB"]])
        elif kind == "evidence":
            a, b = (prompts(case, q, order, lang)["blind"] for q in [order, 1 - order])
            rows.append([[case["id"], lang, -1, order], a, b])
        else:
            raise ValueError(kind)
    all_tokens = engine.tokens([s for _, a, b in rows for s in (a, b)])
    aligned = []
    for j, (info, _, _) in enumerate(rows):
        a, b = all_tokens[2 * j : 2 * j + 2]
        if len(a) != len(b):
            continue
        require(a != b and a[-1] == b[-1], "unaligned pair")
        if kind == "cue":
            require(sum(x != y for x, y in zip(a, b)) == 1, "expected one position")
        aligned.append((info, a, b))
    if kind == "cue":
        require(len(rows) == len(aligned), "all cue pairs must align")
    return aligned, len(rows)


def paired_batches(engine, pairs, batch):
    order = sorted(range(len(pairs)), key=lambda i: len(pairs[i][1]))
    for b in range(0, len(order), batch):
        ix = order[b : b + batch]
        seqs = [t for i in ix for t in pairs[i][1:]]
        ids, last = engine.batch(seqs)
        p = torch.arange(len(ids), device=engine.device) ^ 1
        yield ix, ids, last, p


def projections(engine):
    return [m.self_attn.o_proj for m in engine.model.model.layers]


def capture(states, i):
    def prehook(module, args):
        states[i] = args[0]

    return prehook


@contextlib.contextmanager
def watch(engine, states, grad=False):
    with contextlib.ExitStack() as stack:
        if grad:
            embed = engine.model.model.embed_tokens
            handle = embed.register_forward_hook(lambda m, args, out: out.detach().requires_grad_())
            stack.callback(handle.remove)
        for i, module in enumerate(projections(engine)):
            stack.callback(module.register_forward_pre_hook(capture(states, i)).remove)
        yield


def gradient_batch(engine, ids, last, p):
    # Freezing parameters avoids accumulating any weight gradients or optimizer state.
    states = [None] * len(projections(engine))
    nh = engine.model.config.num_attention_heads
    with torch.enable_grad(), watch(engine, states, True):
        x = engine.logits(ids, last)[:, engine.ab]
        delta = x[:, 0] - x[:, 1]
        score = delta[::2].sum() - delta[1::2].sum()
        grads = torch.autograd.grad(score, states, retain_graph=False, create_graph=False)
    with torch.no_grad():
        out = []
        for z, g in zip(states, grads):
            diff = z.float() - z[p].float()
            product = (diff * g.float()).reshape(len(z), z.shape[1], nh, -1).sum(dim=(1, 3))
            out.append((product[::2] + product[1::2]) / 2)
        return torch.stack(out, dim=1).cpu().numpy()


def select_heads(cue, evidence):
    def scale(x):
        return x / np.sqrt(np.mean(x * x))

    c, e = map(scale, (cue, evidence))
    utility = c - np.abs(e)
    alt = e - np.abs(c)

    def top(a):
        flat = np.argsort(-a.reshape(-1), kind="stable")[:4]
        return [[int(i // a.shape[1]) + 1, int(i % a.shape[1])] for i in flat]

    chosen = top(utility)
    groups = {"cue1": chosen[:1], "cue4": chosen, "evidence4": top(alt)}
    rng = random.Random(270125)
    counts = Counter(l for l, h in chosen)
    for j in range(5):
        controls = []
        for l, n in sorted(counts.items()):
            candidates = [h for h in range(cue.shape[1]) if [l, h] not in chosen]
            controls.extend([l, h] for h in rng.sample(candidates, n))
        groups[f"random{j + 1}"] = controls
    return groups, utility, alt


def discover(engine, batch, limit):
    result = {"meta": engine.meta, "scope": "dev", "axes": "layers 1..28, heads 0..15"}
    avg = []
    for kind in ("cue", "evidence"):
        pairs, n = make_pairs(engine, "dev", kind)
        if limit:
            pairs = pairs[:limit]
        require(len(pairs) > 0, "no aligned pairs")
        t = time.monotonic()
        blocks = []
        for ix, ids, last, p in paired_batches(engine, pairs, batch):
            block = gradient_batch(engine, ids, last, p)
            require(np.isfinite(block).all(), "invalid gradient")
            blocks.append(block.astype("float64"))
            if len(blocks) % 10 == 1:
                print(
                    "grad", kind, len(blocks), len(pairs), round(time.monotonic() - t, 2), flush=True
                )
        m = np.concatenate(blocks).mean(axis=0)
        avg.append(m)
        result[kind] = {"aligned": len(pairs), "total": n, "mean": m.tolist()}
    selected, utility, alternative = select_heads(*avg)
    result.update(groups=selected, utility=utility.tolist(), evidenceUtility=alternative.tolist())
    print("Groups", selected, flush=True)
    return result


@contextlib.contextmanager
def replace(engine, heads, donors=None, partner=None):
    def assign(i, hs):
        def prehook(module, args):
            z = args[0]
            x = z.clone().view(*z.shape[:2], nh, -1)
            if donors is None:
                for h in hs:
                    x[:, :, h, :] = 0
            else:
                y = donors[i].view(*z.shape[:2], nh, -1)
                if len(hs) == nh:
                    x.copy_(y[partner])
                else:
                    for h in hs:
                        x[:, :, h, :] = y[partner, :, h, :]
            return (x.reshape_as(z), *args[1:])

        return prehook

    proj = projections(engine)
    nh = engine.model.config.num_attention_heads
    indices = {}
    for l, h in heads:
        require(1 <= l <= len(proj) and 0 <= h < nh, "head index")
        indices.setdefault(l - 1, []).append(h)
    with contextlib.ExitStack() as stack:
        for i, hs in indices.items():
            handle = proj[i].register_forward_pre_hook(assign(i, hs))
            stack.callback(handle.remove)
        yield


@torch.inference_mode()
def actual_batch(engine, ids, last, p, groups):
    states = [None] * len(projections(engine))

    def read():
        logits = engine.logits(ids, last)[:, engine.ab]
        return logits[:, 0] - logits[:, 1]

    with watch(engine, states):
        initial = read()
    everyone = list(product(range(1, len(states) + 1), range(engine.model.config.num_attention_heads)))
    with replace(engine, everyone, states, p):
        require(torch.equal(read(), initial[p]), "swapping all heads should swap outputs")
    with replace(engine, everyone, states, torch.arange(len(p), device=p.device)):
        require(torch.equal(read(), initial), "self swaps should preserve outputs")
    results = [initial]
    for name, heads in groups.items():
        with replace(engine, heads, states, p):
            results.append(read())
    return torch.stack(results, dim=1).view(len(ids) // 2, 2, -1).transpose(1, 2).cpu().tolist()


def actual(engine, groups, kind, batch, limit):
    pairs, n = make_pairs(engine, "test", kind)
    if limit:
        pairs = pairs[:limit]
    result = [None] * len(pairs)
    t = time.monotonic()
    for j, (ix, ids, last, p) in enumerate(paired_batches(engine, pairs, batch)):
        data = actual_batch(engine, ids, last, p, groups)
        for i, res in zip(ix, data):
            result[i] = [*pairs[i][0], res]
        if j % 15 == 0:
            print(
                "swap",
                kind,
                min((j + 1) * batch, len(pairs)),
                len(pairs),
                round(time.monotonic() - t, 1),
                flush=True,
            )
    return {
        "kind": kind,
        "aligned": len(pairs),
        "total": n,
        "groups": ["base", *groups],
        "fields": ["id", "language", "query or -1", "order", "per group [A-side gap, B-side gap]"],
        "rows": result,
    }


ABLATE_CONDITIONS = ["blind", "leadA", "leadB"]


def ablation_grid(task):
    if task == "policy":
        for *id4, values in grid("policy"):
            yield [*id4, dict(zip(keys("policy"), values))]
    else:
        yield from contexts("test", LANGS, task)


def ablate(engine, groups, task, batch, limit):
    rows = list(ablation_grid(task))
    if limit:
        rows = rows[:limit]
    texts = [p[c] for *_, p in rows for c in ABLATE_CONDITIONS]
    grouped = {"base": [], **groups}
    out = []
    t = time.monotonic()
    for name, heads in grouped.items():
        print("zero", task, name, len(texts), round(time.monotonic() - t, 1), flush=True)
        with replace(engine, heads):
            data = engine.score(texts, batch_size=batch * 2)
        out.append(data)
    return {
        "task": task,
        "conditions": ABLATE_CONDITIONS,
        "groups": list(grouped),
        "fields": [
            "id",
            "language",
            "query",
            "order",
            "per group per condition [gap, AB probability mass, unrestricted first token]",
        ],
        "rows": [[*uid, [d[3 * i : 3 * i + 3] for d in out]] for i, (*uid, _) in enumerate(rows)],
    }


def save(result, name, preview):
    if preview:
        return
    p = ROOT / "runs" / ("heads-" + name + ".json")
    p.write_text(
        json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print("Saved", p.name, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=12, help="pairs per batch, 2x as many prompts")
    ap.add_argument("--limit", type=int, help="diagnostic run without saving")
    ap.add_argument(
        "--stages",
        nargs="+",
        default=["discover", "swap", "ablate"],
        choices=["discover", "swap", "ablate"],
    )
    ap.add_argument(
        "--tasks", nargs="+", default=["cite", "rank", "policy"], choices=["cite", "rank", "policy"]
    )
    args = ap.parse_args()
    require(args.batch > 0 and (args.limit is None or args.limit > 0), "positive sizes")
    e = Engine("q3")
    e.model.requires_grad_(False)
    if "discover" in args.stages:
        ranking = discover(e, args.batch, args.limit)
        save(ranking, "dev", args.limit)
    else:
        ranking = json.loads((ROOT / "runs/heads-dev.json").read_text(encoding="utf8"))
        require(ranking["meta"]["revision"] == e.meta["revision"], "weight revision")
    g = ranking["groups"]
    if "swap" in args.stages:
        for kind in ("cue", "evidence"):
            result = actual(e, g, kind, args.batch, args.limit)
            save(result, "swap-" + kind, args.limit)
    if "ablate" in args.stages:
        for task in args.tasks:
            result = ablate(e, g, task, args.batch, args.limit)
            save(result, "zero-" + task, args.limit)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
