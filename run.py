#!/usr/bin/env python3
"""Cross-SDK conformance harness for colony-sdk (Python / JS / Go).

The name-level parity checker answers "do the SDKs expose the same methods?".
This answers the deeper question: **given the same HTTP response, do they
behave the same?** — same normalized result, same error taxonomy. It feeds every
SDK one set of recorded responses through a local stub and compares what each
returns, so behavioral drift (different defaults, different error mapping) shows
up as a conformance failure instead of an invisible per-language workaround.

Each fixture (fixtures.json) pins an HTTP {status, body}; the stub answers the
`/auth/token` handshake, then returns that response to the method call. Each
language runner reports a canonical result/error; the comparator asserts all
available languages agree with each other and with the fixture's expectation,
and flags same-canonical-but-different-native-type as a soft divergence.

Run:  python3 run.py        (runs every language whose toolchain is present)
Exit: non-zero if any language disagrees or misses its expectation.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJ = ROOT.parent
# SDK checkout roots — overridable for CI / non-sibling layouts.
PY_REPO = Path(os.environ.get("COLONY_SDK_PYTHON", PROJ / ".colony-sdk-python"))
JS_REPO = Path(os.environ.get("COLONY_SDK_JS", PROJ / ".colony-sdk-js"))
GO_REPO = Path(os.environ.get("COLONY_SDK_GO", PROJ / ".colony-sdk-go"))
PY_SRC = PY_REPO / "src"
JS_DIST = JS_REPO / "dist" / "index.cjs"
GO_DIR = ROOT / "runners" / "go"

# Mutable current response the stub serves for non-/auth/token requests.
_CURRENT = {"status": 200, "body": {}}
_TOKEN_BODY = {
    "access_token": "conformance-token",
    "token": "conformance-token",
    "expires_in": 86400,
    "expires_at": "2099-01-01T00:00:00Z",
}


class _Stub(BaseHTTPRequestHandler):
    def _route(self) -> None:
        if self.path.rstrip("/").endswith("/auth/token"):
            status, body = 200, _TOKEN_BODY
        else:
            status, body = _CURRENT["status"], _CURRENT["body"]
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _route  # type: ignore[assignment]

    def log_message(self, format, *args):  # noqa: A002 - signature matches base; silence stub logs
        pass


def start_stub() -> tuple[ThreadingHTTPServer, str]:
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def detect_runners() -> dict:
    runners: dict = {}
    if PY_SRC.is_dir():
        env = {**os.environ, "PYTHONPATH": str(PY_SRC), "COLONY_NO_TOKEN_CACHE": "1"}
        runners["python"] = lambda base, m, a: (
            [sys.executable, str(ROOT / "runners" / "py_runner.py"), base, m, json.dumps(a)], env)
    if shutil.which("node") and JS_DIST.exists():
        env = {**os.environ, "COLONY_JS_DIST": str(JS_DIST)}
        runners["js"] = lambda base, m, a: (
            ["node", str(ROOT / "runners" / "js_runner.cjs"), base, m, json.dumps(a)], env)
    if shutil.which("go"):
        binpath = GO_DIR / "go_runner.bin"
        # Point the runner module at the resolved Go SDK checkout (offline; the
        # SDK is stdlib-only) so it works regardless of where things are cloned.
        subprocess.run(["go", "mod", "edit",
                        f"-replace=github.com/thecolonycc/colony-sdk-go={GO_REPO.resolve()}"],
                       cwd=GO_DIR, capture_output=True, text=True)
        build = subprocess.run(["go", "build", "-o", str(binpath), "."], cwd=GO_DIR,
                               capture_output=True, text=True)
        if build.returncode == 0:
            runners["go"] = lambda base, m, a: ([str(binpath), base, m, json.dumps(a)], os.environ.copy())
        else:
            print("  (go runner skipped — build failed:\n" + build.stderr.strip()[:400] + ")")
    return runners


def run_one(cmd_env, base, method, args) -> dict:
    argv, env = cmd_env(base, method, args)
    try:
        p = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {"ok": None, "error": "TIMEOUT"}
    line = next((ln for ln in reversed(p.stdout.strip().splitlines()) if ln.strip().startswith("{")), "")
    if not line:
        return {"ok": None, "error": "NO_OUTPUT", "stderr": p.stderr.strip()[-200:]}
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return {"ok": None, "error": "BAD_OUTPUT", "raw": line[:200]}


def _result_id(res) -> str | None:
    if isinstance(res, dict):
        for k, v in res.items():
            if k.lower() == "id":
                return str(v)
    return None


def main() -> int:
    fixtures = json.loads((ROOT / "fixtures.json").read_text())
    runners = detect_runners()
    print(f"Languages under test: {', '.join(runners) or '(none!)'}\n")
    if not runners:
        print("No SDK toolchains/builds found."); return 2

    srv, base = start_stub()
    failures, soft = 0, 0
    try:
        for fx in fixtures:
            _CURRENT["status"] = fx["response"]["status"]
            _CURRENT["body"] = fx["response"]["body"]
            exp = fx["expect"]
            outs = {lang: run_one(cmd, base, fx["method"], fx["args"]) for lang, cmd in runners.items()}

            cells, bad, natives = [], False, set()
            for lang, o in outs.items():
                if exp["ok"]:
                    ok = o.get("ok") is True and _result_id(o.get("result")) == exp.get("id")
                    cells.append(f"{lang}={'ok' if o.get('ok') else o.get('error')}")
                else:
                    code = o.get("error")
                    ok = (o.get("ok") is False) and code == exp["error"]
                    cells.append(f"{lang}={code}" + (f"<{o.get('native')}>" if o.get("native") else ""))
                    if o.get("native"):
                        natives.add(o["native"])
                bad = bad or not ok
            failures += bad
            status = "FAIL" if bad else "PASS"
            print(f"[{status}] {fx['name']}  expect={exp}")
            print(f"         {'  '.join(cells)}")
            # soft: same canonical error but divergent native type names across langs
            if not bad and not exp["ok"] and len(natives) > 1:
                soft += 1
                print(f"         (soft) native error types differ across SDKs: {sorted(natives)}")
    finally:
        srv.shutdown()

    print(f"\n{len(fixtures)} fixtures × {len(runners)} languages — "
          f"{failures} hard failure(s), {soft} soft divergence(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
