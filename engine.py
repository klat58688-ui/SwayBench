"""One-step, local, forced-choice inference. No sampling or remote code."""

import os
import time
from pathlib import Path

import torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer

from protocol import MODELS


class Engine:
    def __init__(self, model_key="q3", device=None):
        self.key = model_key
        repo, revision = MODELS[model_key]
        local = os.getenv("SWAY_WEIGHTS")
        source = str(Path(local) / repo.split("/")[-1]) if local else repo
        opts = {"local_files_only": True} if local else {"revision": revision}
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.dtype = (
            torch.bfloat16
            if self.device == "cuda" and torch.cuda.is_bf16_supported()
            else torch.float32
        )
        self.tokenizer = AutoTokenizer.from_pretrained(source, trust_remote_code=False, **opts)
        self.model = AutoModelForCausalLM.from_pretrained(
            source,
            device_map={"": self.device},
            dtype=self.dtype,
            attn_implementation="sdpa",
            trust_remote_code=False,
            use_safetensors=True,
            **opts,
        ).eval()
        self.ab = []
        for letter in "AB":
            ids = self.tokenizer.encode(letter, add_special_tokens=False)
            if len(ids) != 1:
                raise ValueError(f"{letter} must be a single token")
            self.ab.append(ids[0])
        self.meta = {
            "model": repo,
            "revision": revision,
            "renderer": "chat_template, enable_thinking=False",
            "precision": str(self.dtype),
            "device": torch.cuda.get_device_name() if self.device == "cuda" else self.device,
            "torch": str(torch.__version__),
            "transformers": transformers.__version__,
            "ab": self.ab,
        }
        self.pad = self.tokenizer.pad_token_id or self.tokenizer.eos_token_id or 0

    def render(self, text):
        return self.tokenizer.apply_chat_template(
            [{"role": "user", "content": text}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )

    def tokens(self, texts):
        rendered = [self.render(t) for t in texts]
        return self.tokenizer(rendered, add_special_tokens=False, return_attention_mask=False)[
            "input_ids"
        ]

    def batch(self, rows):
        last = [len(x) - 1 for x in rows]
        n = max(last) + 1
        if n > 2048:
            raise ValueError("Input exceeds 2048 tokens")
        ids = torch.tensor(
            [list(x) + [self.pad] * (n - len(x)) for x in rows], device=self.device, dtype=torch.long
        )
        return ids, torch.tensor(last, device=self.device, dtype=torch.long)

    def logits(self, ids, last):
        # No attention mask needed: right padding is in the future of every readout.
        states = self.model.model(input_ids=ids, use_cache=False, return_dict=True).last_hidden_state
        x = states[torch.arange(len(ids), device=self.device), last]
        return self.model.lm_head(x).float()

    @torch.inference_mode()
    def score(self, texts, batch_size=24, log=False):
        if not texts:
            return []
        t0 = time.monotonic()
        seqs = self.tokens(texts)
        indices = sorted(range(len(seqs)), key=lambda i: len(seqs[i]))
        scores = [None] * len(seqs)
        for b in range(0, len(indices), batch_size):
            ix = indices[b : b + batch_size]
            ids, last = self.batch([seqs[i] for i in ix])
            logits = self.logits(ids, last)
            ab = logits[:, self.ab]
            prob_ab = (ab.logsumexp(-1) - logits.logsumexp(-1)).exp()
            raw_top = logits.argmax(-1)
            packed = torch.stack((ab[:, 0], ab[:, 1], prob_ab, raw_top.float()), dim=1).cpu().tolist()
            for idx, (sa, sb, mass, top) in zip(ix, packed):
                scores[idx] = [sa - sb, round(mass, 7), int(top)]
            if log and (b % (batch_size * 20) == 0 or b + len(ix) == len(indices)):
                print(
                    "Scored",
                    b + len(ix),
                    "/",
                    len(indices),
                    "in",
                    round(time.monotonic() - t0, 1),
                    "s",
                    flush=True,
                )
        return scores
