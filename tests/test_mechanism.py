"""Optional CPU tests on a tiny random network. No pretrained weights are loaded."""

import importlib.util
import unittest

available = all(importlib.util.find_spec(m) is not None for m in ("torch", "numpy", "transformers"))


@unittest.skipUnless(available, "Optional model packages not installed")
class MechanismTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        from transformers import Qwen3Config, Qwen3ForCausalLM

        from engine import Engine

        torch.manual_seed(3301)
        e = Engine.__new__(Engine)
        config = Qwen3Config(
            vocab_size=64,
            hidden_size=96,
            intermediate_size=144,
            head_dim=16,
            num_hidden_layers=3,
            num_attention_heads=8,
            num_key_value_heads=4,
            max_position_embeddings=128,
            tie_word_embeddings=False,
        )
        e.model = Qwen3ForCausalLM(config).eval().requires_grad_(False)
        e.device = "cpu"
        e.pad = 0
        e.ab = [1, 2]
        cls.e = e
        cls.tokens = [
            [7, 8, 5, 1, 18, 19, 6],
            [7, 8, 5, 2, 18, 19, 6],
            [3, 14, 9, 4, 8],
            [3, 4, 9, 4, 8],
        ]

    def test_patch_controls(self):
        from trace import trace_batch

        import numpy as np

        effect, a, b = trace_batch(self.e, self.tokens)
        self.assertEqual(effect.shape, (2, 9))
        self.assertTrue(np.all(effect[:, 1] == 0))
        self.assertTrue(np.all(effect[:, 5] == 0))
        self.assertTrue(np.isfinite(effect).all())
        cached, ca, cb = trace_batch(self.e, self.tokens, reuse_prefix=True)
        self.assertEqual((a, b), (ca, cb))
        np.testing.assert_array_equal(effect, cached)

    def test_projection_hooks(self):
        import numpy as np
        import torch

        from heads import (
            actual_batch,
            gradient_batch,
            projections,
            replace,
            select_heads,
        )

        ids, last = self.e.batch(self.tokens)
        p = torch.arange(len(ids)) ^ 1
        initial = self.e.logits(ids, last).clone()
        x = gradient_batch(self.e, ids, last, p)
        self.assertEqual(x.shape, (2, 3, 8))
        self.assertTrue(np.isfinite(x).all())
        groups, _, _ = select_heads(x[0], x[1])
        self.assertEqual(len(groups["cue4"]), 4)
        self.assertEqual(len(groups), 8)
        for k in range(1, 6):
            self.assertEqual(
                sorted(l for l, h in groups["cue4"]), sorted(l for l, h in groups["random" + str(k)])
            )
            for h in groups["random" + str(k)]:
                self.assertNotIn(h, groups["cue4"])
        actual = actual_batch(self.e, ids, last, p, groups)
        self.assertEqual(np.shape(actual), (2, 9, 2))
        with replace(self.e, groups["cue4"]):
            changed = self.e.logits(ids, last)
            self.assertFalse(torch.equal(changed, initial))
        self.assertTrue(torch.equal(initial, self.e.logits(ids, last)))
        self.assertTrue(all(not m._forward_pre_hooks for m in projections(self.e)))

    def test_gradient_direction(self):
        import numpy as np
        import torch

        from heads import gradient_batch, projections

        ids, last = self.e.batch(self.tokens)
        p = torch.arange(len(ids)) ^ 1
        grad = gradient_batch(self.e, ids, last, p)
        l, h = np.unravel_index(np.abs(grad.mean(axis=0)).argmax(), grad.shape[1:])

        def value(a):
            def hook(m, args):
                z = args[0].view(*args[0].shape[:2], 8, -1)
                result = z.clone()
                result[:, :, h] += a * (z[:, :, h] - z[p, :, h])
                return (result.reshape_as(args[0]),)

            handle = projections(self.e)[l].register_forward_pre_hook(hook)
            try:
                out = self.e.logits(ids, last)[:, self.e.ab]
                d = out[:, 0] - out[:, 1]
                return float((d[::2] - d[1::2]).mean() / 2)
            finally:
                handle.remove()

        numeric = (value(0.01) - value(-0.01)) / 0.02
        self.assertAlmostEqual(float(grad[:, l, h].mean()), numeric, delta=0.00005)
