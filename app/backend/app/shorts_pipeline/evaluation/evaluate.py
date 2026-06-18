"""Offline segmentation eval against hand-labeled gold clip windows.

Loads gold windows (``data/eval/gold.jsonl``: ``{"job_id", "clips":[{start,end}]}``),
reads each job's produced ``highlights.json``, greedily matches predicted↔gold by best
IoU (reusing :func:`timestamp_overlap_score`), and reports precision / recall /
mean-IoU. This is what lets prompt and critique iterations be compared on numbers
rather than vibes.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.evaluation.metrics import timestamp_overlap_score

# An overlap at or above this IoU counts as a correct match for precision/recall.
_MATCH_IOU = 0.5


def evaluate_jobs(gold_path: Path, cfg: Settings = settings) -> dict[str, Any]:
    gold_rows = _read_jsonl(Path(gold_path))
    total_gold = 0
    total_pred = 0
    matches = 0
    matched_ious: list[float] = []

    per_job: list[dict[str, Any]] = []
    for row in gold_rows:
        job_id = str(row.get("job_id", ""))
        gold_clips = _windows(row.get("clips", []))
        pred_clips = _windows(_load_highlights(cfg, job_id))
        total_gold += len(gold_clips)
        total_pred += len(pred_clips)

        job_matches, job_ious = _match(pred_clips, gold_clips)
        matches += job_matches
        matched_ious.extend(job_ious)
        per_job.append(
            {
                "job_id": job_id,
                "gold": len(gold_clips),
                "predicted": len(pred_clips),
                "matches": job_matches,
                "mean_iou": _mean(job_ious),
            }
        )

    return {
        "jobs": len(gold_rows),
        "gold_clips": total_gold,
        "predicted_clips": total_pred,
        "matches": matches,
        "precision": round(matches / total_pred, 4) if total_pred else 0.0,
        "recall": round(matches / total_gold, 4) if total_gold else 0.0,
        "mean_iou": _mean(matched_ious),
        "per_job": per_job,
    }


def _match(
    pred_clips: list[tuple[float, float]], gold_clips: list[tuple[float, float]]
) -> tuple[int, list[float]]:
    """Greedy best-IoU matching; each predicted clip is used at most once."""
    used: set[int] = set()
    matches = 0
    ious: list[float] = []
    for gold_start, gold_end in gold_clips:
        best_iou = 0.0
        best_index = -1
        for index, (pred_start, pred_end) in enumerate(pred_clips):
            if index in used:
                continue
            iou = timestamp_overlap_score(
                SimpleNamespace(start=pred_start, end=pred_end), gold_start, gold_end
            )
            if iou > best_iou:
                best_iou = iou
                best_index = index
        if best_index >= 0 and best_iou >= _MATCH_IOU:
            used.add(best_index)
            matches += 1
            ious.append(best_iou)
    return matches, ious


def _windows(clips: list[dict]) -> list[tuple[float, float]]:
    windows: list[tuple[float, float]] = []
    for clip in clips:
        try:
            start = float(clip["start"])
            end = float(clip["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if end > start:
            windows.append((start, end))
    return windows


def _load_highlights(cfg: Settings, job_id: str) -> list[dict]:
    path = cfg.data_dir / "outputs" / job_id / "highlights.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0
