# Project T

AI-first social media management web app. Product code lives in root `app/`
(`app/frontend` vanilla HTML/CSS/JS, `app/backend` FastAPI + SQLite). The deterministic
acceptance gate lives in `app/tools/verify/`.

## Harness: Project T loop

**Goal:** build, fix, finalize, and independently verify the SMM app against
`docs/brief-smm-platform.md` until it is ready to use.

**Trigger:** for any request to build/fix/finish/verify Project T or its views, "run
the loop", "loop until done", or "check it by codex", use the `project-t-loop` skill.
The orchestration that used to run as the standalone Python `loop-engine` is now native:
the skill drives the loop directly and routes to `pt-builder` (implement/fix) and
`pt-verifier` (acceptance gate). Simple questions can be answered directly.

**The loop (native):** entry (scoped target + gate runnable) → iterate
[`pt-builder` → run `app/tools/verify/run_checks.py` → `pt-verifier`] → on FAIL feed the
unmet criteria back into the next build → exit when a whole-app gate + verifier pass is
green → escalate (stop & report) after 5 rounds/module or 2 consecutive global-gate
failures. Auto mode follows these triggers without manual re-prompting. See the skill
for the full mapping back to the old `orchestrator.py` constructs.

**Claude↔Codex:** Codex is the independent second agent, governed by `AGENTS.md` (it
mirrors this loop and gate). Hand off to Codex on Claude usage limits, or for the "check
it by codex" re-verification. The handoff signal is the structured report (files
changed, gate numbers, unmet criteria) that both agents emit.

**Always:** run the cheap deterministic gate before spending agent credits:
```bash
app/tools/verify/.venv/bin/python app/tools/verify/run_checks.py
```
Use that venv's python, never bare `python` (anaconda lacks Playwright → captures fail
silently). Edit the root `app/` only. The gate measures per-element horizontal overflow
at desktop + mobile, console/network errors, and API functional health.

**변경 이력 / Change log:**
| Date | Change | Target | Reason |
|------|--------|--------|--------|
| 2026-06-17 | Initial harness | project-t-loop skill, pt-builder, pt-verifier, CLAUDE.md | Optimize the build/fix/verify workflow and token/credit usage by wrapping the existing loop-engine |
| 2026-06-18 | Embedded loop-engine orchestration natively; retired the engine | project-t-loop skill, pt-builder, pt-verifier, CLAUDE.md, AGENTS.md; extracted gate → app/tools/verify | Run the loop in Claude Code auto mode + Codex directly; keep only the reusable deterministic gate; make the repo a clean, GitHub-ready app |

Codex will review your output once you are done.
