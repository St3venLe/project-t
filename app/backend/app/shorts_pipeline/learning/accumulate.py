"""Accumulate knowledge from a finished job into the persistent store.

Runs as the pipeline's final ``learning`` stage. Clips are already produced by the
time this runs, so any failure here is logged and ignored — it must never crash a
run that already succeeded.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.learning import knowledge_store as ks
from app.shorts_pipeline.models import Highlight, VideoAsset

_SEED_TERMS = 6
_MAX_TITLES = 50


def accumulate_from_job(
    video: VideoAsset,
    job_dir: Path,
    highlights: list[Highlight],
    cfg: Settings = settings,
) -> None:
    if not cfg.learning_enabled:
        return
    try:
        _accumulate(video, job_dir, cfg)
    except Exception as exc:  # noqa: BLE001 - learning is best-effort, run already done
        print(f"Knowledge accumulation skipped ({exc}); clips are unaffected.")


def _accumulate(video: VideoAsset, job_dir: Path, cfg: Settings) -> None:
    profile = _read_profile(job_dir)
    characters = [str(c) for c in profile.get("characters", []) if str(c).strip()]
    keywords = [str(k) for k in profile.get("keywords", []) if str(k).strip()]
    setting = str(profile.get("setting", "")).strip()
    channel = (video.metadata or {}).get("channel") or profile.get("channel")

    key = ks.series_key_for(video)
    series = ks.recall_series(cfg, key)
    series["channel"] = series.get("channel") or channel
    series["characters"] = ks.increment_counts(series.get("characters", {}), characters)
    series["vocabulary"] = ks.increment_counts(series.get("vocabulary", {}), keywords)
    series["setting"] = series.get("setting") or setting
    series["titles_seen"] = _append_unique(series.get("titles_seen", []), video.title, _MAX_TITLES)
    series["jobs"] = _append_unique(series.get("jobs", []), job_dir.name, _MAX_TITLES)
    series["asr_prompt_seed"] = _distill_seed(series)
    ks.save_series(cfg, key, series)

    global_record = ks.recall_global(cfg)
    global_record["lexicon"] = ks.increment_counts(global_record.get("lexicon", {}), keywords)
    ks.save_global(cfg, global_record)


def _read_profile(job_dir: Path) -> dict[str, Any]:
    path = job_dir / "video_profile.json"
    try:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _distill_seed(series: dict[str, Any]) -> str:
    characters = ks.top_keys(series.get("characters", {}), _SEED_TERMS)
    keywords = ks.top_keys(series.get("vocabulary", {}), _SEED_TERMS)
    parts: list[str] = []
    if characters:
        parts.append("Nhân vật: " + ", ".join(characters) + ".")
    if keywords:
        parts.append("Từ khoá: " + ", ".join(keywords) + ".")
    return " ".join(parts)


def _append_unique(items: list[Any], value: Any, cap: int) -> list[Any]:
    if value in items:
        return items
    return ([*items, value])[-cap:]
