"""Recall cross-video knowledge to seed a new video's profile.

Returns the ``recalled`` dict consumed by
:func:`app.shorts_pipeline.highlights.video_profile.build_video_profile`. A brand-new
series (or learning disabled) returns ``None`` so the profiler knows it starts cold.
"""

from __future__ import annotations

from typing import Any

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.learning import knowledge_store as ks
from app.shorts_pipeline.models import VideoAsset

_MAX_RECALLED_CHARACTERS = 8
_MAX_RECALLED_KEYWORDS = 10


def recall_for_video(video: VideoAsset, cfg: Settings = settings) -> dict[str, Any] | None:
    if not cfg.learning_enabled:
        return None
    try:
        key = ks.series_key_for(video)
        series = ks.recall_series(cfg, key)
        global_record = ks.recall_global(cfg)
    except Exception as exc:  # noqa: BLE001 - recall is best-effort
        print(f"Knowledge recall failed, profiling starts cold: {exc}")
        return None

    characters = ks.top_keys(series.get("characters", {}), _MAX_RECALLED_CHARACTERS)
    keywords = ks.top_keys(series.get("vocabulary", {}), _MAX_RECALLED_KEYWORDS)
    if len(keywords) < _MAX_RECALLED_KEYWORDS:
        for term in ks.top_keys(global_record.get("lexicon", {}), _MAX_RECALLED_KEYWORDS):
            if term not in keywords:
                keywords.append(term)
            if len(keywords) >= _MAX_RECALLED_KEYWORDS:
                break
    setting = series.get("setting", "")
    channel = series.get("channel") or (video.metadata or {}).get("channel")

    if not characters and not keywords and not setting:
        return None

    return {
        "characters": characters,
        "keywords": keywords,
        "setting": setting,
        "channel": channel,
    }
