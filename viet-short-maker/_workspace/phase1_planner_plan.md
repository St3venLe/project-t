# Phase 1 Plan — Improve short-clip cutting for Vietnamese movies

Request: 4 items selected by user. Orchestrator executes directly (team-runner
tools unavailable in this env); discipline & phases per the orchestrator skill.

## Stage contract change (cross-cutting — affects 3 stages)
`models.TranscriptSegment` gains an optional `words: list[dict]` field
(`{start,end,word}`). Backward-compatible default `[]`:
- `to_dict()` (asdict) now emits `words`; `transcript.json` grows.
- Reload `TranscriptSegment(**item)` works for old (no words) and new files.
- Downstream that reads it: `boundary.py`, `captions.py` — both must degrade to
  segment-level behavior when `words == []`.

## Tasks

| # | Goal | Files | Stage | Owner | New env |
|---|------|-------|-------|-------|---------|
| 1 | Request word timestamps; attach words to segments | `transcription/vietnamese_asr.py`, `models.py` | transcribe | python-engineer | — |
| 2 | Build true sentences from words+punctuation; cliffhanger-accurate `_snap_end`; snap on sentences | `highlights/boundary.py` | rank/refine | selection-quality-tuner | — |
| 3 | Word-synced caption chunks (fall back to even split) | `rendering/captions.py` | render | media-render-specialist | — |
| 4 | Frame-accurate cut: drop `-c copy` rough cut, fold into compose re-encode | `rendering/clipper.py` | render | media-render-specialist | — |
| 5 | Env-configurable + shorter clip lengths (20/45/75) | `config.py`, `.env.example`, `candidate_generator.score_candidate` duration target | config/candidates | python-engineer | MIN_/TARGET_/MAX_CLIP_SECONDS |
| 6 | Windowed scene-cut detection; snap start/end to nearby cut | new `highlights/scene_cuts.py`, `boundary.py`, `pipeline.py`, `config.py`, `.env.example` | rank/refine | selection-quality-tuner | SCENE_SNAP_ENABLED, SCENE_SNAP_WINDOW, SCENE_SNAP_THRESHOLD |
| 7 | Smarter candidate anchoring on conflict/emotion beats + coverage stride | `candidate_generator.py` | candidates | selection-quality-tuner | — |

## Decisions
- New clip-length defaults: min=20, target=45, max=75 (VN drama short sweet spot),
  all env-overridable — so the value choice is no longer load-bearing.
- Scene detection is **windowed** (only ±window around each boundary, not a full
  movie decode) → cheap and best-effort.

## Risks & degradation
- Whisper word timestamps absent / API returns no `words` → segments keep `words=[]`
  → boundary + captions fall back to current segment-level behavior. No crash.
- `-ss` before `-i` with re-encode is decode-accurate in modern ffmpeg; if a build
  misbehaves, output still renders (just less precise) — no new failure mode.
- Scene detect ffmpeg pass fails / filter missing / disabled → returns `[]` → no
  snapping, sentence-aligned cuts stand. No crash.
- Lower max (75s) shortens clips; min (20s) still satisfied by `_enforce_length`.
- Existing unit tests reference `settings.*` for lengths, so default changes don't
  break the length assertions; `_snap_*` still operate on `.start/.end` ducks.
