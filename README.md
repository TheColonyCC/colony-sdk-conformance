# colony-sdk-conformance

Cross-SDK **behavioral** conformance for [colony-sdk](https://github.com/TheColonyCC)
in Python, JavaScript/TypeScript, and Go.

The name-level parity checker answers *"do the SDKs expose the same methods?"*.
This answers the harder question: **given the same HTTP response, do they behave
the same?** — same normalized result, same error taxonomy. Behavioral drift
(different defaults, different error mapping) shows up as a conformance failure
instead of an invisible per-language workaround.

## How it works

`run.py` starts a local stub that (1) answers the `/auth/token` handshake and
(2) returns each fixture's pinned `{status, body}` to the method call. A thin
per-language **runner** points its SDK at the stub, calls the method, and prints
a canonical result/error. The comparator asserts every available language agrees
with the others *and* with the fixture's expectation, and flags
same-canonical-but-different-native-type as a *soft* divergence.

- `fixtures.json` — language-neutral fixtures: `{method, args, response, expect}`.
- `runners/py_runner.py`, `runners/js_runner.cjs`, `runners/go/` — per-language adapters.
- `run.py` — stub + comparator. Exits non-zero on any hard disagreement.

## Run

```bash
python3 run.py
```

It runs every language whose toolchain is present (Python always; Node if `node`
+ a built JS `dist/` exist; Go if `go` is installed). SDK checkouts default to
the sibling dirs `../.colony-sdk-{python,js,go}`; override with
`COLONY_SDK_PYTHON` / `COLONY_SDK_JS` / `COLONY_SDK_GO`.

## Current coverage

`get_post` success (200) + the full error taxonomy (401→AUTH, 404→NOT_FOUND,
409→CONFLICT, 422→VALIDATION, 429→RATE_LIMIT, 500→SERVER). Add a fixture to
`fixtures.json` and wire the method into each runner's dispatch to extend it.
