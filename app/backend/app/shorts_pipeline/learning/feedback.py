"""Supervised learning from manual labels and real engagement metrics.

Turns two kinds of feedback into bounded selection signals in the global store:

- **Manual labels** (JSONL): ``{"job_id","candidate_id","label":"good|bad","reason"}``
  or an inline ``{"text","label"}``.
- **Engagement** (JSON list / CSV): ``{"job_id","candidate_id","views","watch_through"}``;
  top performers become positive examples, bottom performers negative.

A phrase or signal is promoted only above ``cfg.learning_min_support`` distinct
supporting clips and only when it leans clearly one way — single examples are
ignored, so the model generalizes instead of overfitting one clip.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.highlights.candidate_generator import detect_signals
from app.shorts_pipeline.learning import knowledge_store as ks
from app.shorts_pipeline.learning.text import mine_phrases

_MAX_PHRASE_WEIGHT = 4.0
_MAX_SIGNAL_WEIGHT = 1.5
_SIGNAL_WEIGHT_STEP = 0.3


def update_from_feedback(
    cfg: Settings = settings,
    labels_path: Path | None = None,
    engagement_path: Path | None = None,
) -> dict[str, Any]:
    """Ingest feedback files and update the global store. Returns a summary."""
    examples: list[tuple[str, str]] = []  # (text, "good"|"bad")
    engagement_rows: list[dict[str, Any]] = []

    if labels_path:
        examples.extend(_examples_from_labels(cfg, Path(labels_path)))
    if engagement_path:
        rows = _load_engagement(Path(engagement_path))
        engagement_rows = rows
        examples.extend(_examples_from_engagement(cfg, rows))

    good_counts, bad_counts, sig_good, sig_bad = _tally(examples)

    record = ks.recall_global(cfg)
    promoted_good = _promote(record["good_phrases"], good_counts, bad_counts, cfg.learning_min_support)
    promoted_bad = _promote(record["bad_phrases"], bad_counts, good_counts, cfg.learning_min_support)
    record["signal_weights"] = _update_signal_weights(
        record.get("signal_weights", {}), sig_good, sig_bad, cfg.learning_min_support
    )
    if engagement_rows:
        record["engagement"] = [*record.get("engagement", []), *engagement_rows]
    ks.save_global(cfg, record)

    return {
        "examples": len(examples),
        "promoted_good": promoted_good,
        "promoted_bad": promoted_bad,
        "signal_weights": dict(record["signal_weights"]),
    }


def _examples_from_labels(cfg: Settings, path: Path) -> list[tuple[str, str]]:
    examples: list[tuple[str, str]] = []
    for row in _read_jsonl(path):
        label = str(row.get("label", "")).strip().lower()
        if label not in {"good", "bad"}:
            continue
        text = row.get("text") or _lookup_candidate_text(cfg, row.get("job_id"), row.get("candidate_id"))
        if text:
            examples.append((text, label))
    return examples


def _examples_from_engagement(cfg: Settings, rows: list[dict[str, Any]]) -> list[tuple[str, str]]:
    scored: list[tuple[float, str]] = []
    for row in rows:
        text = row.get("text") or _lookup_candidate_text(cfg, row.get("job_id"), row.get("candidate_id"))
        if not text:
            continue
        metric = _engagement_metric(row)
        scored.append((metric, text))
    if not scored:
        return []

    median = _median(sorted(metric for metric, _ in scored))
    examples: list[tuple[str, str]] = []
    for metric, text in scored:
        if metric > median:
            examples.append((text, "good"))
        elif metric < median:
            examples.append((text, "bad"))
    return examples


def _median(values: list[float]) -> float:
    count = len(values)
    mid = count // 2
    if count % 2:
        return values[mid]
    return (values[mid - 1] + values[mid]) / 2


def _engagement_metric(row: dict[str, Any]) -> float:
    for key in ("watch_through", "watch_time", "retention", "views", "play_count"):
        if row.get(key) not in (None, ""):
            try:
                return float(row[key])
            except (TypeError, ValueError):
                continue
    return 0.0


def _tally(
    examples: list[tuple[str, str]],
) -> tuple[dict[str, int], dict[str, int], dict[str, int], dict[str, int]]:
    good_counts: dict[str, int] = defaultdict(int)
    bad_counts: dict[str, int] = defaultdict(int)
    sig_good: dict[str, int] = defaultdict(int)
    sig_bad: dict[str, int] = defaultdict(int)
    for text, label in examples:
        target = good_counts if label == "good" else bad_counts
        for phrase in mine_phrases(text):
            target[phrase] += 1
        sig_target = sig_good if label == "good" else sig_bad
        for signal in set(detect_signals(text)):
            sig_target[signal] += 1
    return good_counts, bad_counts, sig_good, sig_bad


def _promote(
    target: dict[str, float],
    counts: dict[str, int],
    opposite: dict[str, int],
    min_support: int,
) -> dict[str, float]:
    promoted: dict[str, float] = {}
    for phrase, count in counts.items():
        against = opposite.get(phrase, 0)
        if count >= min_support and count > against:
            weight = float(min(_MAX_PHRASE_WEIGHT, count - against))
            target[phrase] = max(target.get(phrase, 0.0), weight)
            promoted[phrase] = target[phrase]
    return promoted


def _update_signal_weights(
    weights: dict[str, float],
    sig_good: dict[str, int],
    sig_bad: dict[str, int],
    min_support: int,
) -> dict[str, float]:
    updated = dict(weights)
    for signal in set(sig_good) | set(sig_bad):
        delta = sig_good.get(signal, 0) - sig_bad.get(signal, 0)
        if abs(delta) >= min_support:
            value = max(-_MAX_SIGNAL_WEIGHT, min(_MAX_SIGNAL_WEIGHT, delta * _SIGNAL_WEIGHT_STEP))
            updated[signal] = round(value, 3)
    return updated


def _lookup_candidate_text(cfg: Settings, job_id: Any, candidate_id: Any) -> str | None:
    if not job_id or not candidate_id:
        return None
    candidates_path = cfg.data_dir / "outputs" / str(job_id) / "candidates.json"
    try:
        items = json.loads(candidates_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for item in items:
        if item.get("candidate_id") == candidate_id:
            return item.get("text")
    return None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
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


def _load_engagement(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    return []
