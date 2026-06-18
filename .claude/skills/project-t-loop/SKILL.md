---
name: project-t-loop
description: Use for any request to build, fix, finish, or verify the Project T SMM web app or its views — "run the loop", "loop until done", "check it by codex". Runs a native build→gate→verify→escalate loop using the pt-builder and pt-verifier agents and the app/tools/verify gate, with a Claude↔Codex handoff. Simple questions can be answered directly without the loop.
---

# Project T loop

This skill is the **native reinterpretation of the retired `loop-engine`**. Where the
old engine was a Python supervisor (`orchestrator.py`) that scheduled agents, captured
the app, judged it, and re-queued failures, *you* now drive that same loop directly in
Claude Code auto mode. No separate engine, no `loop-engine/.venv`. Behavior was
extracted, not the code.

Acceptance criteria live in `docs/brief-smm-platform.md`. The objective gate lives in
`app/tools/verify/` (`run_checks.py`).

## Loop control (origin: orchestrator.py `_loop`)

Run this loop. Each numbered piece maps to the engine construct it replaces.

### Entry conditions (origin: `Orchestrator.run`)
Begin a loop iteration only when:
- The work is a build/fix/verify request for Project T (else just answer directly).
- The target is scoped: a specific view/module, or "all views" decomposed into the
  brief's 7 surfaces (shell, dashboard, inbox, composer, shorts, settings, API).
- The gate is runnable: `app/tools/verify/.venv` exists (see its README) and
  `app/backend` is importable.

### Iteration step (origin: `_run_round` + `_run_task`)
Per module under work, in order:
1. **Build/fix** — dispatch the `pt-builder` agent with the target + any prior feedback.
   It edits `app/frontend` / `app/backend` and self-checks before returning.
2. **Gate** — run the deterministic gate yourself (do not trust the builder's word):
   ```bash
   app/tools/verify/.venv/bin/python app/tools/verify/run_checks.py --json-only
   ```
   Exit 0 = green. Parse `overflows`, `console_errors`, `failed_resources`,
   `functional_failures` from the JSON.
3. **Verify** — dispatch the `pt-verifier` agent for an independent PASS/FAIL with
   evidence (it also does the API↔frontend boundary cross-check the gate can't).

### Continuation (origin: `_integrate` — reopen-with-feedback)
- If gate FAIL **or** verifier FAIL: collect the concrete failures (offending selector,
  route, mismatched field, viewport) and feed them verbatim into the next `pt-builder`
  dispatch. Do **not** rebuild from scratch — address the named failures. Re-iterate.
- If gate PASS **and** verifier PASS for this module: mark it done, move to the next.
- Auto mode reads these triggers and continues to the next iteration **without waiting
  for the user to re-prompt**.

### Exit (origin: `_global_verdict`)
Stop and report success only when every targeted module is done **and** a final
whole-app `run_checks.py` + `pt-verifier` pass is green. This is the global gate; run
it once all modules are individually green.

### Escalation / hard limits (origin: `max_rounds`, `max_global_attempts=2`)
Never spin. Bound the loop:
- **Max 5 rounds** per module. If still red after 5, stop and report the blocker.
- **Max 2 consecutive global-gate failures.** After the 2nd, stop — report the
  remaining failures and the last verdict rather than looping again.
On hitting a limit, surface the exact failing evidence and ask the user how to proceed.

## Claude↔Codex handoff (origin: `adapters/router.py` Claude-first → Codex fallback)

Codex is the independent second agent, governed by `AGENTS.md` (it mirrors this loop).
Hand off to Codex when:
- **Usage limit / rate limit** hits Claude mid-loop (the engine's `UsageLimitError`
  fallback). Hand the current module + the structured handoff report to Codex as
  builder so the loop continues.
- **Independent re-check** is requested ("check it by codex"). After Claude's verifier
  passes, have Codex run the same `app/tools/verify/run_checks.py` gate and confirm.

The **handoff report is the coordination signal** (origin: the engine's task/verdict
objects). Always pass: files changed + why, the latest gate numbers, and the unmet
criteria with route/selector/viewport. Both `pt-builder` and `pt-verifier` already
emit this; forward it intact across the Claude↔Codex boundary.

## Notes
- Always use `app/tools/verify/.venv/bin/python`, never bare `python` (anaconda lacks
  Playwright → captures fail silently).
- Edit the root `app/` only.
- Run the cheap deterministic gate before spending agent credits on a verifier pass.
