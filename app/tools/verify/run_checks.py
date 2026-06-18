#!/usr/bin/env python3
# Origin: replaces loop-engine/orchestrator.py's internal _capture + _safe_functional
# + _global_verdict plumbing. The orchestrator wove these calls into its Python loop;
# here they are a single stable command the pt-builder/pt-verifier agents (and CI) run.
# Controls: the whole-app acceptance gate — boots the backend, captures every view at
# desktop + mobile, runs the API functional test, and prints a JSON verdict + exit code.
"""Run the deterministic acceptance gate against the Project T app.

Boots the FastAPI backend (serving `/api/*` and the frontend same-origin), captures
each route at desktop (1440×900) and mobile (390×844), and runs the API functional
test. Prints a JSON verdict and exits non-zero if any check fails.

Usage (from repo root, using this tool's venv — never bare `python`):

    app/tools/verify/.venv/bin/python app/tools/verify/run_checks.py

Options:
    --port N        backend port (default 8120)
    --backend DIR   backend dir (default app/backend)
    --paths a,b,c   routes to capture (default the six core views)
    --json-only     print only the JSON verdict (no human summary)
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

# This file lives in app/tools/verify/ alongside tester.py and devserver.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tester  # noqa: E402
from devserver import BackendServer  # noqa: E402

# Mirrors the brief's acceptance viewports (loop-engine config DESKTOP/MOBILE_VIEWPORT).
VIEWPORTS = {"desktop": (1440, 900), "mobile": (390, 844)}
DEFAULT_PATHS = ["/", "/#/dashboard", "/#/inbox", "/#/composer", "/#/shorts", "/#/settings"]


def run(backend_dir: Path, port: int, paths: list[str]) -> dict:
    """Boot backend, capture all views, run functional test; return a verdict dict."""
    srv = BackendServer(backend_dir, "app.main:app", "127.0.0.1", port).start()
    try:
        with tempfile.TemporaryDirectory() as out_dir:
            cap = tester.capture(srv.url, out_dir=Path(out_dir), viewports=VIEWPORTS, paths=paths)
            ft = tester.functional_test(srv.url)
    finally:
        srv.stop()

    failed_endpoints = [t for t in ft.tests if not t.get("ok")]
    passed = (
        cap.ok
        and not cap.overflows
        and not cap.console_errors
        and not cap.page_errors
        and not cap.failed_resources
        and ft.passed
    )
    return {
        "passed": passed,
        "capture_ok": cap.ok,
        "overflows": list(cap.overflows),
        "console_errors": list(cap.console_errors),
        "page_errors": list(cap.page_errors),
        "failed_resources": list(cap.failed_resources),
        "functional_passed": ft.passed,
        "functional_failures": failed_endpoints,
        "note": cap.note,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Project T deterministic acceptance gate")
    parser.add_argument("--port", type=int, default=8120)
    parser.add_argument("--backend", default="app/backend")
    parser.add_argument("--paths", default=",".join(DEFAULT_PATHS))
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args()

    verdict = run(Path(args.backend), args.port, [p for p in args.paths.split(",") if p])

    if not args.json_only:
        print("overflows:", verdict["overflows"] or "NONE")
        print("console:", verdict["console_errors"] or "none",
              "| failed:", verdict["failed_resources"] or "none")
        print("functional:", "PASS" if verdict["functional_passed"] else "FAIL",
              verdict["functional_failures"] or "")
        print("VERDICT:", "PASS" if verdict["passed"] else "FAIL")
    print(json.dumps(verdict))
    return 0 if verdict["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
