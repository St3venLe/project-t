---
name: python-pipeline-engineering
description: How to write Python for the viet-short-maker pipeline and FastAPI server — stage I/O contracts, the frozen Settings config pattern, env handling, storage, and the graceful-degradation reliability rule. Use when implementing or modifying any backend/app Python (pipeline stages, config, storage, API routes, models).
---

# Python Pipeline Engineering

Conventions for writing Python in `backend/app` that fits the existing codebase
and keeps the pipeline reliable. The pipeline's value is that it *finishes* and
produces usable shorts even when an external dependency misbehaves.

## Style this codebase uses
- `from __future__ import annotations` at module top; PEP 604 unions (`str | None`).
- `pathlib.Path` everywhere, never string paths — the project path contains a
  space, so string-concatenated paths break.
- Dataclasses for stage data objects, each exposing `.to_dict()` for JSON output.
- Return new objects; never mutate inputs in place.

## The config contract
`config.py:Settings` is a **frozen dataclass** populated from env via the module's
`_env` / `_env_bool` / `_env_int` / `_env_path` helpers. Rules:
- Add new settings only in `config.py`, using those helpers.
- **Never call `os.getenv` outside `config.py`.** Stages receive `cfg: Settings`.
- Every new setting gets a matching line in `.env.example` with a sane default —
  an undocumented env key is a setup failure for a future customer.

## The stage I/O contract
Each pipeline stage is a function taking typed inputs + `cfg` and returning objects
with `.to_dict()`. `run_pipeline` writes each stage's output to `job_dir/*.json`
(`video.json`, `candidates.json`, `highlights.json`, `result.json`). When you
change an output shape:
1. Update the producing stage.
2. Update **every** consumer (the next stage and any saved-JSON reader).
3. Tell `qa-verifier` which boundary moved.
Breaking this contract silently is the most common bug class here.

## The reliability rule (why this matters)
This pipeline has failed in production on invalid OpenAI keys, quota exhaustion,
conflicting OpenAI package versions, and FFmpeg builds missing the `subtitles`
filter. The codebase already encodes the answer: **try the rich path, catch the
specific failure, log it, continue with a reduced result.** Concretely:
- `rank_highlights` falls back to heuristic ranking when OpenAI auth fails.
- The renderer falls back ASS → PNG overlay → no captions.

So when you add an external call, structure it the same way: a failure must
*downgrade that stage*, never abort the run. Catch specific exceptions, not bare
`except`. Log enough to diagnose (status code, which key/project), but **never log
the API key or full env**.

## Errors & validation
Validate at boundaries (CLI args, FastAPI request bodies, env presence). Raise
specific exceptions inside stages; let `run_pipeline.py` and FastAPI surface
user-facing messages. Keep functions <50 lines and files focused — extract a
helper rather than growing a stage past readability.

## Verify
- Config change → `.venv/bin/python check_setup.py`.
- Logic change → `.venv/bin/pytest -q`.
- Report real output. A failing test is a finding, not something to hide.
