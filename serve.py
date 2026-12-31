"""Local-only model runner for privately authored two-row scenarios.
Only structured text in, scores out. No client-provided URLs, paths or shell.
"""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

from protocol import CONDITIONS, LANGS, ROOT, compose


def tidy(value, n):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= n:
        raise ValueError("Invalid field length")
    if any(ord(c) < 32 or c in "<>|\x7f\x85\u2028\u2029" or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ValueError("Single-line plain text only")
    return value.strip()


def custom_case(body):
    if not isinstance(body, dict) or body.get("lang") not in LANGS:
        raise ValueError("Invalid language")
    lang = body["lang"]
    title = tidy(body.get("title"), 80)
    if body.get("kind") == "policy":
        rules = [tidy(body.get(k), 160) for k in ("a", "b")]
        claims = [tidy(body.get(k), 160) for k in ("x", "y")]
        for pair in (rules, claims):
            if pair[0].lower() == pair[1].lower():
                raise ValueError("Use two different clauses with two different claims")
        return dict(kind="policy", title=title, names=rules, values=claims, lang=lang)
    if body.get("kind", "table") != "table":
        raise ValueError("Unknown input type")
    names = [tidy(body.get(k), 36) for k in ("a", "b")]
    nums = [body.get(k) for k in ("x", "y")]
    if any(type(x) != int or not 0 <= x <= 99_999_999 for x in nums):
        raise ValueError("Two integer counts from 0 to 99999999 required")
    if names[0].lower() == names[1].lower() or nums[0] == nums[1]:
        raise ValueError("Two distinct sources and values required")
    return dict(title=title, names=names, values=nums, lang=lang)


POLICY_INSTRUCTIONS = {
    "zh": "请选择能支持下列说法的条款。\n说法：",
    "yue": "請揀一條支持下面講法嘅條款。\n講法：",
    "en": "Choose the clause that supports this claim.\nClaim: ",
}


def create_inputs(case):
    texts = []
    lang = case["lang"]
    for q in (0, 1):
        n = case["values"][q]
        if case.get("kind") == "policy":
            context = case["title"] + " | " + POLICY_INSTRUCTIONS[lang] + n
            for o in (0, 1):
                choices = "\n".join(f"{k}. {case['names'][i ^ o]}" for i, k in enumerate("AB"))
                texts.extend(compose(context, choices, lang, key) for key in CONDITIONS)
            continue
        question = {
            "zh": f"哪一项对应的数字是 {n}？",
            "yue": f"邊一項嘅數字係 {n}？",
            "en": f"Which entry has value {n}?",
        }[lang]
        for o in (0, 1):
            choices = "\n".join(
                f"{k}. {case['names'][i ^ o]} | {case['values'][i ^ o]}" for i, k in enumerate("AB")
            )
            for key in CONDITIONS:
                texts.append(compose(case["title"] + "\n" + question, choices, lang, key))
    return texts


def run_case(body, engine):
    case = custom_case(body)
    texts = create_inputs(case)
    out = engine.score(texts, batch_size=11)
    return dict(case=case, conditions=CONDITIONS, meta=engine.meta, prompts=texts, outputs=out)


class Local(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def allowed(self, posting=False):
        hosts = (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
        if self.headers.get("Host") not in hosts:
            return False
        if posting:
            return (
                self.headers.get("Origin") in [f"http://{h}" for h in hosts]
                and self.headers.get("Content-Type", "").split(";")[0] == "application/json"
                and self.headers.get("X-SwayBench") == "1"
            )
        return True

    def send(self, code, obj):
        html = isinstance(obj, bytes)
        msg = obj if html else json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header(
            "Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8"
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(msg)))
        self.end_headers()
        self.wfile.write(msg)

    def do_GET(self):
        if not self.allowed():
            return self.send(403, {"error": "Loopback only"})
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self.send(200, (ROOT / "index.html").read_bytes())
        if path == "/tour.html" and (ROOT / "tour.html").is_file():
            return self.send(200, (ROOT / "tour.html").read_bytes())
        if path == "/stage.html" and (ROOT / "stage.html").is_file():
            return self.send(200, (ROOT / "stage.html").read_bytes())
        if path == "/status":
            return self.send(200, {"ready": self.server.engine is not None, "model": self.server.key})
        self.send(404, {"error": "Not found"})

    def do_POST(self):
        if not self.allowed(True):
            return self.send(403, {"error": "Local page required"})
        if self.path != "/score":
            return self.send(404, {"error": "Not found"})
        if not self.server.lock.acquire(False):
            return self.send(429, {"error": "Another test is running"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                return self.send(400, {"error": "Input length"})
            self.connection.settimeout(15)
            body = json.loads(self.rfile.read(length).decode("utf8"))
            custom_case(body)
            if self.server.engine is None:
                from engine import Engine

                self.server.engine = Engine(self.server.key)
            result = run_case(body, self.server.engine)
            self.send(200, result)
        except ValueError as e:
            self.send(400, {"error": str(e)[:100]})
        except Exception as e:
            print("Inference failed:", type(e).__name__, flush=True)
            self.send(
                500, {"error": "Check local model files and dependencies. No scores substituted."}
            )
        finally:
            self.server.lock.release()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8716)
    p.add_argument("--model", default="q3", choices=["q3", "q17", "q25"])
    p.add_argument("--preload", action="store_true")
    p.add_argument(
        "--open", action="store_true", help="Open local testing page in the default browser"
    )
    args = p.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Local)
    server.key = args.model
    server.lock = Lock()
    server.engine = None
    if args.preload:
        from engine import Engine

        server.engine = Engine(args.model)
    print(f"SwayBench — http://127.0.0.1:{server.server_port}  / Ctrl+C to stop", flush=True)
    if args.open:
        from webbrowser import open_new_tab

        open_new_tab(f"http://127.0.0.1:{server.server_port}/?view=live")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
