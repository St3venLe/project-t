---
name: video-pipeline-orchestrator
description: Coordinates the viet-short-maker agent team to build, fix, or improve the Vietnamese long-form→short-form video pipeline (ingest, transcription, highlight selection, 9:16 rendering, captions, FastAPI). Use this for any feature work, bug fix, quality tuning, reliability/fallback work, or re-run/update/refine request on this pipeline — "add a stage", "improve clip selection", "fix the captions", "make rendering reliable", "redo the ranking", "update the API". Simple one-off questions can be answered directly without the team.
---

# Video Pipeline Orchestrator

Coordinates a five-agent team to evolve the **viet-short-maker** pipeline: a
local-first Python/FastAPI system that turns a long Vietnamese video (YouTube URL
or local file) into 9:16 captioned short clips. This module is the
content-generation core of a larger social-media-management platform, so the bar
is product quality: **reliable, degrades gracefully, never crashes the run.**

## The team

| Agent | Owns | Type |
|-------|------|------|
| `pipeline-planner` | Decomposes requests into stage-scoped tasks | Plan |
| `python-engineer` | Pipeline orchestration, config, storage, FastAPI | general-purpose |
| `media-render-specialist` | 9:16 render, captions, FFmpeg fallbacks, layout | general-purpose |
| `selection-quality-tuner` | Ranking prompt, candidates, multimodal/vision, eval | general-purpose |
| `qa-verifier` | Cross-boundary + end-to-end verification | general-purpose |

**Execution mode: agent team** (default). Members self-coordinate via `SendMessage`
and a shared task list (`TaskCreate`/`TaskUpdate`); large artifacts go through
files. **Every agent runs with `model: "opus"`.**

## The pipeline (the system you operate on)
`backend/app/pipeline.py:run_pipeline` runs stages in order, each writing JSON to
`job_dir`: ingest → transcribe → candidates → media-signals → rank → render →
store. Config is the frozen `config.py:Settings` dataclass, env-driven, mirrored
in `.env.example`.

## Phase 0 — Context check (always first)
Before dispatching, decide the run mode:
- `_workspace/` exists **and** user asked to fix/refine part → **partial re-run**:
  re-invoke only the owning agent(s) with the prior artifact + feedback.
- `_workspace/` exists **and** user gave a new request → **new run**: move
  `_workspace/` to `_workspace_prev/`, start fresh.
- No `_workspace/` → **initial run**.

Read the target stage module(s) in `backend/app/` before planning — never plan
from memory.

## Phase 1 — Plan
Dispatch `pipeline-planner`. It returns an ordered task list, each task tagged with
its owning agent and any new env keys, plus a **Risks & degradation** section.
Confirm the plan's shape with the user if the request was ambiguous.

## Phase 2 — Build (team)
1. `TeamCreate` with the implementers the plan requires (usually a subset of
   `python-engineer`, `media-render-specialist`, `selection-quality-tuner`).
2. `TaskCreate` one task per plan item, with dependencies (e.g. a render task
   depends on the ranking-shape task).
3. Implementers self-coordinate. When one changes a stage's `to_dict()` shape, it
   messages downstream owners so they adjust.

## Phase 3 — Verify (incremental)
`qa-verifier` joins the same task list and verifies **each module as it lands**,
not just at the end. It compares stage-boundary shapes and runs the real commands
(`check_setup.py`, `pytest`, a `--no-render` dry run, then a real render). It must
exercise the **degradation paths** (bad OpenAI key → heuristic fallback; missing
FFmpeg `subtitles` filter → caption fallback). Failures route back to the owning
agent, not to a generic "redo."

## Phase 4 — Synthesize & evolve
Collect results, summarize what changed and what was verified (with actual command
output, not claims). Then ask the user for feedback. Record every change in
`CLAUDE.md`'s change-log table. If the same feedback recurs or an agent keeps
failing a pattern, propose a harness change (split/merge an agent, extend a skill).

## Data passing
- **Task-based** for coordination and dependencies.
- **File-based** for artifacts: intermediate work in `_workspace/` named
  `{phase}_{agent}_{artifact}.{ext}`; the pipeline's own outputs stay under
  `data/outputs/<job_id>/`. Keep `_workspace/` for audit; only final deliverables
  go to user-specified paths.
- **Message-based** for real-time shape/contract coordination between members.

## Error handling
One retry per failed agent task; if it fails again, proceed without that result
and note the gap in the summary. Never delete conflicting outputs — keep both with
their source. A stage's external-dependency failure (OpenAI, yt-dlp, ffmpeg) is
expected behavior to be handled by the degradation chain, not a reason to abort.

## Team size
This is a medium harness: 3–5 members per run. Don't spin up all five if the task
touches one stage — a focused two-member team plus QA beats five idle members.

## Test scenarios
- **Normal:** "Improve clip selection for fight scenes." → planner scopes
  `prompts.py` + `signal_analyzer.py`; `selection-quality-tuner` edits and tunes;
  `qa-verifier` re-ranks saved `candidates.json` and reports the pick delta.
- **Error:** "Captions stopped rendering." → planner scopes `captions.py`;
  `media-render-specialist` inspects the FFmpeg filter fallback chain;
  `qa-verifier` reproduces with a libass-less ffmpeg and confirms which fallback
  tier fires instead of a crash.
