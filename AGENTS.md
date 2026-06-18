# AGENTS.md — Codex instructions for Project T

Codex is the **independent second agent** in the Project T workflow, the counterpart to
Claude Code. This file mirrors `CLAUDE.md` so the two share one loop, one gate, and one
acceptance contract. (The orchestration here was extracted from the retired Python
`loop-engine`, whose `adapters/router.py` used Codex as the Claude fallback and `codex`
re-check — that role is now described directly, in prose, here.)

## What this app is

AI-first social media management web app. Product code is in root `app/`
(`app/frontend` vanilla HTML/CSS/JS, `app/backend` FastAPI + SQLite). Acceptance
criteria: `docs/brief-smm-platform.md`. Edit the root `app/` only.

## Your two roles

1. **Builder fallback.** When Claude is rate-/usage-limited mid-loop, take over the
   current module: implement/fix in `app/frontend` / `app/backend` against the brief,
   then self-verify with the gate before handing back.
2. **Independent verifier ("check it by codex").** Re-run the deterministic gate and
   confirm Claude's result. Do not rubber-stamp — measure.

## The loop (mirrors CLAUDE.md / the project-t-loop skill)

- **Entry:** a scoped target (a view, or the brief's 7 surfaces) and a runnable gate.
- **Iterate:** build/fix one module → run the gate → judge against the brief.
- **Continue:** on FAIL, address the *named* failures (route/selector/field/viewport)
  from the handoff report — do not rebuild from scratch. Re-iterate.
- **Exit:** all targeted modules green on a final whole-app gate pass.
- **Escalate:** stop and report after 5 rounds on one module, or 2 consecutive
  whole-app gate failures. Never spin.

## The gate (the objective contract)

Run from the repo root (never bare `python` — it lacks Playwright):

```bash
app/tools/verify/.venv/bin/python app/tools/verify/run_checks.py
```

PASS requires: zero per-element horizontal overflow at desktop (1440×900) **and** mobile
(390×844), zero console/page errors, zero failed (≥400) requests, and the API functional
test green. See `app/tools/verify/README.md` for venv setup.

## Handoff (coordination signal)

Whenever you hand work back to Claude or report a verdict, emit the same structured
report Claude does — it is the loop's coordination signal:
- **Files changed** (+ why)
- **Gate numbers** (overflows / console / failed / functional)
- **Unmet criteria**, each with route + selector/field + viewport, or "none"

Forward this report intact across the Codex↔Claude boundary so the loop continues
without re-investigation.
