"""Persistent knowledge store (per-series + global), JSON-backed.

Layout under ``cfg.knowledge_dir``:
- ``series/<series_key>.json`` — recurring characters, setting, vocabulary, and a
  distilled ASR-prompt seed for one show/channel.
- ``global.json`` — a cross-series Vietnamese-drama lexicon plus supervised
  selection signals (good/bad phrases, bounded signal weights, raw engagement).

All reads tolerate a missing store by returning empty defaults. Writes are atomic
(temp file + ``os.replace``).
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.models import VideoAsset
from app.shorts_pipeline.utils import ensure_dir, slugify


def new_series_record(series_key: str, channel: str | None) -> dict[str, Any]:
    return {
        "series_key": series_key,
        "channel": channel,
        "characters": {},
        "setting": "",
        "vocabulary": {},
        "asr_prompt_seed": "",
        "titles_seen": [],
        "jobs": [],
        "updated_at": None,
    }


def new_global_record() -> dict[str, Any]:
    return {
        "lexicon": {},
        "signal_weights": {},
        "good_phrases": {},
        "bad_phrases": {},
        "engagement": [],
        "updated_at": None,
    }


def series_key_for(video: VideoAsset) -> str:
    """Stable key for a show/channel; falls back to a title prefix."""
    channel = (video.metadata or {}).get("channel")
    if channel:
        return slugify(channel, fallback="series")
    words = (video.title or "").split()[:4]
    return slugify(" ".join(words), fallback="series")


def _series_path(cfg: Settings, key: str) -> Path:
    return cfg.knowledge_dir / "series" / f"{key}.json"


def _global_path(cfg: Settings) -> Path:
    return cfg.knowledge_dir / "global.json"


def recall_series(cfg: Settings = settings, key: str = "") -> dict[str, Any]:
    return _read_or(_series_path(cfg, key), new_series_record(key, None))


def recall_global(cfg: Settings = settings) -> dict[str, Any]:
    record = _read_or(_global_path(cfg), new_global_record())
    # Backfill any keys missing from an older store version.
    for field, default in new_global_record().items():
        record.setdefault(field, default)
    return record


def save_series(cfg: Settings, key: str, record: dict[str, Any]) -> None:
    record = {**record, "updated_at": datetime.now().isoformat()}
    _atomic_write(_series_path(cfg, key), record)


def save_global(cfg: Settings, record: dict[str, Any]) -> None:
    record = {**record, "updated_at": datetime.now().isoformat()}
    _atomic_write(_global_path(cfg), record)


def increment_counts(counts: dict[str, int], items: list[str], amount: int = 1) -> dict[str, int]:
    """Return a new dict with ``items`` counted up (immutable update)."""
    updated = dict(counts)
    for item in items:
        cleaned = str(item).strip()
        if cleaned:
            updated[cleaned] = updated.get(cleaned, 0) + amount
    return updated


def top_keys(counts: dict[str, int], limit: int) -> list[str]:
    return [key for key, _ in sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]]


def _read_or(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError) as exc:  # corrupt/unreadable → first-run behavior
        print(f"Knowledge store unreadable at {path} ({exc}); using empty defaults.")
    return dict(default)


def _atomic_write(path: Path, data: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
