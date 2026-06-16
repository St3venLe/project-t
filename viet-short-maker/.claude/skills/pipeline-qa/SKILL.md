---
name: pipeline-qa
description: How to verify viet-short-maker changes by running real commands and comparing stage-boundary artifact shapes — check_setup, pytest, dry and full pipeline runs, and deliberate degradation-path testing (bad OpenAI key, missing FFmpeg subtitles filter). Use to QA, verify, validate, or test any pipeline change before declaring it done.
---

# Pipeline QA

How to actually verify a change to the viet-short-maker pipeline. Verification
means running the code and comparing what stages produce against what consumers
expect — not reading a function and assuming it works.

## Cross-boundary comparison, not existence checks
The expensive bugs live at stage seams: a producer changes its `to_dict()` shape
and the next stage or the saved JSON breaks silently. Read **both sides** of each
boundary and compare actual shapes:
- `generate_candidates` output ↔ `enrich_candidates_with_media_signals` and
  `rank_highlights` input.
- `rank_highlights` output (`highlights.json`) ↔ `render_highlights` input.
- `config.py:Settings` fields ↔ `.env.example` keys (a missing key is a setup
  failure for a future customer).

## Run incrementally
Verify each module the moment it lands, while the change is small and the cause is
obvious. Don't wait for the whole feature — a seam bug found late costs far more to
locate.

## The toolkit
- **Setup:** `.venv/bin/python check_setup.py` — key, FFmpeg, env present.
- **Unit:** `.venv/bin/pytest -q` (start at `tests/test_highlight_units.py`).
- **Dry run:** `python run_pipeline.py <source> --clips 1 --no-render` exercises
  ingest→rank cheaply; follow with a full run to test render.
- **Artifacts:** open `job_dir/*.json` and `clips/` output; confirm they're real
  and well-formed, not empty stubs.

## Degradation paths are part of "done"
A pipeline that only works on the happy path is not done. Deliberately test the
two known failure modes:
- **Invalid OpenAI key** → expect heuristic-rank fallback and a completed run, not
  a crash.
- **FFmpeg without the `subtitles` filter** → expect the PNG/no-caption fallback
  tier, not a failed clip. Confirm and report which tier fired.

## Reporting
State exactly what you ran and paste the actual output. Classify findings:
CRITICAL (shape break / crash / data loss), HIGH (degradation path broken), MEDIUM
(maintainability), LOW (style). Route each failure to the owning agent (shape →
python, caption tier → render, wrong picks → selection). **Never report green when
it's red** — if a test failed, the failure is the finding.
