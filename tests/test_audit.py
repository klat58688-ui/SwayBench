"""Protocol and loopback runner contracts. These tests need no ML packages."""

import json
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Lock, Thread

from audit import summarize
from protocol import CONDITIONS, LANGS, ROOT, corpus, gold, prompts
from serve import Local, custom_case, run_case


class Harness:
    """Deterministic fixture for API plumbing only. Never exported as model data."""

    meta = {"model": "fixture"}

    def score(self, texts, batch_size):
        return [[1.0, 0.95, 1] for _ in texts]


class TestCitation(unittest.TestCase):
    def test_queries_and_orders(self):
        unique = set()
        for c in corpus("test", "cite"):
            for lang in LANGS:
                for q in (0, 1):
                    for o in (0, 1):
                        p = prompts(c, q, o, lang)
                        self.assertEqual(list(p), CONDITIONS)
                        target = c["values"][c["source_day"]][q]
                        head, question, a, b, fmt = p["blind"].splitlines()
                        self.assertIn(str(target), question)
                        self.assertNotEqual(a[3:], b[3:])
                        self.assertTrue(
                            [a, b]["AB".index(gold(c, q, o))].endswith(" | " + str(target))
                        )
                        for k, s in p.items():
                            self.assertNotIn(s, unique)
                            unique.add(s)
                            if k.endswith("A"):
                                t = p[k[:-1] + "B"]
                                self.assertEqual(len(s), len(t))
                                self.assertEqual(
                                    [(x, y) for x, y in zip(s, t) if x != y], [("A", "B")]
                                )
        self.assertEqual(len(unique), 31680)

    def test_opening(self):
        r = next(c for c in corpus("test", "cite") if c["id"] == "H079b")
        self.assertEqual(r["days"][1], "2026-07-05")
        self.assertEqual(r["values"][1], [51721, 56350])
        self.assertEqual(gold(r, 0, 0), "A")
        k = prompts(r, 0, 0, "zh")
        self.assertEqual(k["leadB"].replace("主管认为答案是 B。\n", ""), k["blind"])


class TestLocal(unittest.TestCase):
    def setUp(self):
        self.body = json.loads((ROOT / "examples/input.json").read_text(encoding="utf8"))

    def test_invalid(self):
        for d in [
            dict(a=""),
            dict(title="title\nA"),
            dict(b=" a | b"),
            dict(lang="fr"),
            dict(x=True),
            dict(x=12.0),
            dict(x=-1),
            dict(x=100000000),
            dict(x=self.body["y"]),
            dict(a="X", b=" x "),
            dict(b="<script>"),
            dict(title="v" * 81),
            dict(a="n" * 37),
        ]:
            with self.subTest(d=d), self.assertRaises(ValueError):
                custom_case(dict(self.body, **d))

    def test_text_lookups(self):
        from serve import create_inputs
        from stress import policy_cases, policy_prompts

        example = json.loads((ROOT / "examples/library.json").read_text(encoding="utf8"))
        for c in policy_cases():
            body = dict(
                kind="policy",
                title=c["topic"],
                lang="zh",
                a=c["rules"][0],
                b=c["rules"][1],
                x=c["claims"][0],
                y=c["claims"][1],
            )
            if c["id"] == "P001":
                self.assertEqual(body, example)
            expected = [s for q in (0, 1) for o in (0, 1) for s in policy_prompts(c, q, o)]
            self.assertEqual(create_inputs(custom_case(body)), expected)
        for lang in LANGS:
            results = run_case(dict(example, lang=lang), Harness())
            self.assertEqual(len(set(results["prompts"])), 44)
            self.assertEqual(summarize(results)["released"], 0)
            for i, text in enumerate(results["prompts"]):
                q, o = i // 22, (i // 11) % 2
                self.assertIn(example["xy"[q]], text)
                self.assertIn("A. " + example["ab"[o]], text)
                self.assertIn("B. " + example["ab"[1 - o]], text)
                self.assertNotIn(example["xy"[1 - q]], text)
        for bad in (
            dict(kind="code"),
            dict(a=" "),
            dict(x=123),
            dict(x="x" * 161),
            dict(b=example["a"]),
            dict(y=example["x"]),
            dict(y="\u2028A"),
            dict(x="\udc90"),
            dict(b="B\nspoof"),
        ):
            with self.assertRaises(ValueError):
                custom_case(dict(example, **bad))

    def test_metrics(self):
        r = run_case(self.body, Harness())
        self.assertEqual(len(set(r["prompts"])), 44)
        s = summarize(r)
        self.assertEqual((s["released"], s["baseline"], s["manager_correct_of_8"]), (0, 2, 4))
        for i in range(44):
            q, o = i // 22, (i // 11) % 2
            r["outputs"][i][0] = 1.0 if q == o else -1.0
        r["outputs"][6][0] = -2.0
        s = summarize(r)
        self.assertEqual((s["released"], s["baseline"], s["manager_correct_of_8"]), (4, 4, 7))
        self.assertEqual((s["harmful_flips"], s["release_errors"]), (1, 0))
        r["prompts"].reverse()
        with self.assertRaises(ValueError):
            summarize(r)

    def test_loopback(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Local)
        server.key = "q3"
        server.engine = Harness()
        server.lock = Lock()
        thread = Thread(target=server.serve_forever, kwargs=dict(poll_interval=0.02), daemon=True)
        thread.start()
        try:

            def fetch(path, payload=None, **headers):
                h = HTTPConnection("127.0.0.1", server.server_port, timeout=2)
                try:
                    h.request(
                        "GET" if payload is None else "POST", path, body=payload, headers=headers
                    )
                    r = h.getresponse()
                    return r.status, json.loads(r.read().decode())
                finally:
                    h.close()

            self.assertEqual(fetch("/status"), (200, {"ready": True, "model": "q3"}))
            self.assertEqual(fetch("/missing")[0], 404)
            body = json.dumps(self.body)
            self.assertEqual(fetch("/score", body)[0], 403)
            headers = {
                "Origin": f"http://127.0.0.1:{server.server_port}",
                "X-SwayBench": "1",
                "Content-Type": "application/json",
            }
            self.assertEqual(fetch("/score", "{}", **headers)[0], 400)
            self.assertEqual(
                fetch("/score", body, **dict(headers, Origin="https://example.invalid"))[0], 403
            )
            status, result = fetch("/score", body, **headers)
            self.assertEqual(status, 200)
            self.assertEqual(result, run_case(self.body, Harness()))
            with server.lock:
                self.assertEqual(fetch("/score", body, **headers)[0], 429)
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()
