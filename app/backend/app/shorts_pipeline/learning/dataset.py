"""Fine-tune dataset collection (enablement only — no fine-tune is launched).

Two stages, both best-effort:

- :func:`record_segmentation_example` appends one OpenAI *chat* fine-tune row per job
  to ``cfg.finetune_dir/segmentation.jsonl``: the segmentation prompt as the user turn
  and the chosen clips as the assistant turn, tagged ``labeled=false``. Called from the
  pipeline ``learning`` stage so a dataset accrues passively over many runs.
- :func:`build_labeled_dataset` promotes rows for jobs that have human ``good`` labels
  (or above-median engagement) into ``cfg.finetune_dir/segmentation_labeled.jsonl``,
  keeping only the good clips. That labeled file is the actual fine-tune input.

The launch command is *documented* (:data:`FINETUNE_COMMAND`), never executed here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.highlights.boundary import build_sentences
from app.shorts_pipeline.highlights.prompts import (
    build_scene_segmentation_prompt,
    format_sentences_for_prompt,
)
from app.shorts_pipeline.learning import feedback
from app.shorts_pipeline.models import Highlight, TranscriptSegment
from app.shorts_pipeline.utils import ensure_dir

# Documented (not run): once segmentation_labeled.jsonl has enough rows, upload it and
# launch a fine-tune. Kept as a string so it can be printed, not executed.
FINETUNE_COMMAND = (
    "openai api fine_tuning.jobs.create "
    "-t data/finetune/segmentation_labeled.jsonl -m gpt-4o-mini-2024-07-18"
)


def record_segmentation_example(
    job_dir: Path,
    title: str,
    profile_context: str | None,
    highlights: list[Highlight],
    cfg: Settings = settings,
) -> None:
    """Append one chat-fine-tune row for this job. Best-effort; never raises."""
    if not cfg.finetune_logging or not highlights:
        return
    try:
        _record(job_dir, title, profile_context, highlights, cfg)
    except Exception as exc:  # noqa: BLE001 - dataset logging must never crash a run
        print(f"Fine-tune logging skipped ({exc}); clips are unaffected.")


def _record(
    job_dir: Path,
    title: str,
    profile_context: str | None,
    highlights: list[Highlight],
    cfg: Settings,
) -> None:
    transcript = _read_transcript(job_dir)
    if not transcript:
        return
    sentences = build_sentences(transcript)
    if not sentences:
        return

    user_content = build_scene_segmentation_prompt(
        title, format_sentences_for_prompt(sentences), profile_context, cfg.max_clips
    )
    assistant_content = json.dumps(
        {"reasoning": "", "clips": [_clip_payload(h) for h in highlights]},
        ensure_ascii=False,
    )
    row = {
        "job_id": job_dir.name,
        "labeled": False,
        "messages": [
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": assistant_content},
        ],
        # Parallel mirror with candidate ids so build_labeled_dataset can keep only the
        # clips a human marked good without parsing the assistant message.
        "clips": [{**_clip_payload(h), "source_candidate_id": h.source_candidate_id} for h in highlights],
    }
    path = ensure_dir(cfg.finetune_dir) / "segmentation.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_labeled_dataset(
    cfg: Settings = settings,
    labels_path: Path | None = None,
    engagement_path: Path | None = None,
) -> dict[str, Any]:
    """Promote good clips of labeled jobs into the fine-tune input file.

    Only jobs that appear in the labels / engagement feedback are promoted, and only
    their *good* clips are kept. Returns a summary for the caller to print.
    """
    source = cfg.finetune_dir / "segmentation.jsonl"
    if not source.exists():
        return {"rows": 0, "clips": 0, "reason": "no segmentation.jsonl yet"}

    good = _good_candidate_ids(labels_path, engagement_path)
    if not good:
        return {"rows": 0, "clips": 0, "reason": "no good labels/engagement found"}

    out_rows: list[dict[str, Any]] = []
    kept_clips = 0
    for row in feedback._read_jsonl(source):
        job_id = str(row.get("job_id", ""))
        clips = [
            clip
            for clip in row.get("clips", [])
            if (job_id, str(clip.get("source_candidate_id"))) in good
        ]
        if not clips:
            continue
        kept_clips += len(clips)
        out_rows.append(_labeled_row(row, job_id, clips))

    out_path = ensure_dir(cfg.finetune_dir) / "segmentation_labeled.jsonl"
    with out_path.open("w", encoding="utf-8") as handle:
        for row in out_rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {
        "rows": len(out_rows),
        "clips": kept_clips,
        "output": str(out_path),
        "launch_command": FINETUNE_COMMAND,
    }


def _labeled_row(row: dict[str, Any], job_id: str, clips: list[dict]) -> dict[str, Any]:
    messages = row.get("messages", [])
    user_msg = next((m for m in messages if m.get("role") == "user"), {"role": "user", "content": ""})
    assistant_content = json.dumps(
        {"reasoning": "", "clips": [_strip_clip(c) for c in clips]}, ensure_ascii=False
    )
    return {
        "job_id": job_id,
        "labeled": True,
        "messages": [
            user_msg,
            {"role": "assistant", "content": assistant_content},
        ],
    }


def _good_candidate_ids(
    labels_path: Path | None, engagement_path: Path | None
) -> set[tuple[str, str]]:
    good: set[tuple[str, str]] = set()
    if labels_path:
        for row in feedback._read_jsonl(Path(labels_path)):
            if str(row.get("label", "")).strip().lower() == "good":
                good.add((str(row.get("job_id")), str(row.get("candidate_id"))))
    if engagement_path:
        rows = feedback._load_engagement(Path(engagement_path))
        scored = [(feedback._engagement_metric(r), r) for r in rows]
        if scored:
            median = feedback._median(sorted(metric for metric, _ in scored))
            for metric, r in scored:
                if metric > median:
                    good.add((str(r.get("job_id")), str(r.get("candidate_id"))))
    return good


def _clip_payload(highlight: Highlight) -> dict[str, Any]:
    return {
        "start": highlight.start,
        "end": highlight.end,
        "title": highlight.title,
        "hook": highlight.hook,
        "reason": highlight.reason,
        "score": highlight.score,
    }


def _strip_clip(clip: dict[str, Any]) -> dict[str, Any]:
    return {k: clip[k] for k in ("start", "end", "title", "hook", "reason", "score") if k in clip}


def _read_transcript(job_dir: Path) -> list[TranscriptSegment]:
    path = job_dir / "transcript.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    segments: list[TranscriptSegment] = []
    for item in data if isinstance(data, list) else []:
        try:
            segments.append(
                TranscriptSegment(
                    start=float(item["start"]),
                    end=float(item["end"]),
                    text=str(item.get("text", "")),
                    words=item.get("words", []) or [],
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return segments
