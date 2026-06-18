from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from dotenv import load_dotenv

if TYPE_CHECKING:
    from openai import OpenAI


# app/backend/app/shorts_pipeline/config.py → parents[2] == app/backend/
# The pipeline keeps its own Settings (separate from Project T's app.config) but
# writes all outputs inside Project T so nothing leaks to the old folder.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv()

# Project-T-owned default outputs root: app/backend/data/shorts/
_DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "shorts"


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _env_bool(name: str, default: bool) -> bool:
    value = _env(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = _env(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = _env(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _env_path(name: str) -> Path | None:
    value = _env(name)
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def _default_logo_path() -> Path | None:
    logo_path = PROJECT_ROOT / "logo" / "logo.png"
    return logo_path if logo_path.exists() else None


@dataclass(frozen=True)
class Settings:
    data_dir: Path = _env_path("DATA_DIR") or _DEFAULT_DATA_DIR
    ffmpeg_bin: str = _env("FFMPEG_BIN", "ffmpeg") or "ffmpeg"
    ffprobe_bin: str = _env("FFPROBE_BIN", "ffprobe") or "ffprobe"
    openai_api_key: str | None = _env("OPENAI_API_KEY")
    openai_org_id: str | None = _env("OPENAI_ORG_ID")
    openai_project_id: str | None = _env("OPENAI_PROJECT_ID")
    asr_provider: str = _env("ASR_PROVIDER", "openai") or "openai"
    asr_model: str = _env("ASR_MODEL", "whisper-1") or "whisper-1"
    asr_prompt: str | None = _env("ASR_PROMPT")
    asr_prompt_auto: bool = _env_bool("ASR_PROMPT_AUTO", True)
    asr_sample_seconds: int = _env_int("ASR_SAMPLE_SECONDS", 240)
    highlight_model: str = _env("HIGHLIGHT_MODEL", "gpt-4o-mini") or "gpt-4o-mini"
    # Agentic critique/repair pass: a stronger model audits each *selected* clip
    # against the hard boundary rules and adjusts/drops it. Best-effort; cost-gated to
    # the shortlist. Disable or run without an API key to skip it entirely.
    critique_enabled: bool = _env_bool("CRITIQUE_ENABLED", True)
    critic_model: str = _env("CRITIC_MODEL", "gpt-4o") or "gpt-4o"
    # Fine-tune enablement: log each job's chosen clips as a chat-fine-tune row so a
    # dataset accrues over time. No fine-tune is launched automatically.
    finetune_logging: bool = _env_bool("FINETUNE_LOGGING", True)
    finetune_dir: Path = _env_path("FINETUNE_DIR") or (
        (_env_path("DATA_DIR") or _DEFAULT_DATA_DIR) / "finetune"
    )
    multimodal_scoring: bool = _env_bool("MULTIMODAL_SCORING", True)
    multimodal_candidate_limit: int = _env_int("MULTIMODAL_CANDIDATE_LIMIT", 12)
    vision_scorer: str = (_env("VISION_SCORER", "local") or "local").lower()
    vision_model: str = _env("VISION_MODEL", "gpt-4.1-mini") or "gpt-4.1-mini"
    vision_candidate_limit: int = _env_int("VISION_CANDIDATE_LIMIT", 6)
    vision_frames_per_candidate: int = _env_int("VISION_FRAMES_PER_CANDIDATE", 4)
    caption_font: str = _env("DEFAULT_CAPTION_FONT", "Arial") or "Arial"
    render_bar_color: str = _env("RENDER_BAR_COLOR", "#123D18") or "#123D18"
    render_accent_color: str = _env("RENDER_ACCENT_COLOR", "#D7F05F") or "#D7F05F"
    render_layout: str = (_env("RENDER_LAYOUT", "blur_fill") or "blur_fill").lower()
    render_blur_sigma: int = _env_int("RENDER_BLUR_SIGMA", 24)
    render_show_brand: bool = _env_bool("RENDER_SHOW_BRAND", False)
    render_caption_fontsize: int = _env_int("RENDER_CAPTION_FONTSIZE", 84)
    brand_name: str = _env("BRAND_NAME", "THVL Phim") or "THVL Phim"
    brand_logo_path: Path | None = _env_path("BRAND_LOGO_PATH") or _default_logo_path()
    learning_enabled: bool = _env_bool("LEARNING_ENABLED", True)
    knowledge_dir: Path = _env_path("KNOWLEDGE_DIR") or (
        (_env_path("DATA_DIR") or _DEFAULT_DATA_DIR) / "knowledge"
    )
    learning_min_support: int = _env_int("LEARNING_MIN_SUPPORT", 2)
    language: str = "vi"
    # Clip length (seconds). Soft narrative bounds — the LLM segmenter chooses where
    # a scene/beat naturally ends within this range; there is no fixed-length target.
    min_clip_seconds: int = _env_int("MIN_CLIP_SECONDS", 20)
    max_clip_seconds: int = _env_int("MAX_CLIP_SECONDS", 180)
    # Fallback-only: window size for the heuristic candidate generator when the LLM
    # segmenter is unavailable. Does NOT bias LLM-chosen clip length.
    target_clip_seconds: int = _env_int("TARGET_CLIP_SECONDS", 45)
    # Clip count is content-driven: keep every clip whose score clears the quality
    # bar, up to a safety cap. No padding to hit a fixed number.
    max_clips: int = _env_int("MAX_CLIPS", 12)
    clip_score_threshold: float = _env_float("CLIP_SCORE_THRESHOLD", 6.0)
    # Snap cuts onto nearby visual scene changes (best-effort, windowed).
    scene_snap_enabled: bool = _env_bool("SCENE_SNAP_ENABLED", True)
    scene_snap_window: float = _env_float("SCENE_SNAP_WINDOW", 1.5)
    scene_snap_threshold: float = _env_float("SCENE_SNAP_THRESHOLD", 0.4)


settings = Settings()


def create_openai_client(cfg: Settings) -> "OpenAI":
    # Imported lazily so merely importing this config never pulls in the heavy
    # `openai` SDK — keeps app.main importable in deps-light environments.
    from openai import OpenAI

    return OpenAI(
        api_key=cfg.openai_api_key,
        organization=cfg.openai_org_id,
        project=cfg.openai_project_id,
    )
