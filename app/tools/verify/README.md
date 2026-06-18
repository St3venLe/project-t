# Project T — deterministic acceptance gate

This is the objective verification gate for the app, extracted from the (now retired)
`loop-engine`. It boots the backend, drives the real app in a headless browser, and
reports a machine-readable PASS/FAIL. The `pt-builder` and `pt-verifier` agents, the
`project-t-loop` skill, and CI all call it. **Behavior, not vibes** — it measures:

- **Per-element horizontal overflow** at desktop (1440×900) and mobile (390×844). It
  checks every element's right edge against `clientWidth`, not just the page scrollbar
  (an `overflow:hidden` ancestor can hide a real overflow from a naive check).
- **Zero console errors / page errors / failed (≥400) network requests** on load.
- **API functional test** — the core `/api/*` endpoints respond 200.

## Files

| File | Role |
|------|------|
| `tester.py` | `capture()` (screenshots + overflow + console/network) and `functional_test()`. Extracted from `loop-engine/tester.py`. |
| `devserver.py` | `BackendServer` — boots uvicorn serving `/api/*` + frontend same-origin. Extracted from `loop-engine/devserver.py`. |
| `run_checks.py` | CLI that wires the two together and prints a JSON verdict. Replaces the orchestrator's internal gate plumbing. |

## One-time setup

```bash
cd app/tools/verify
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium
# backend deps must also be importable (same venv is simplest):
.venv/bin/pip install -r ../../backend/requirements.txt
```

## Run the gate

From the **repo root** (never bare `python` — it lacks Playwright):

```bash
app/tools/verify/.venv/bin/python app/tools/verify/run_checks.py
```

Exit code `0` = PASS, `1` = FAIL. Add `--json-only` for CI, `--paths /,/#/dashboard`
to limit routes, `--port N` to change the backend port.
