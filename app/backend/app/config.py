"""Immutable, env-driven configuration for the Project T backend.

Follows the same frozen-dataclass pattern as viet-short-maker.
Load once, never mutate.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # app/backend/app/config.py → Project-T/
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv()


def _env(name: str, default: str = "") -> str:
    value = os.getenv(name, default)
    return value.strip() if isinstance(value, str) and value.strip() else ""


def _env_bool(name: str, default: bool) -> bool:
    value = _env(name)
    if not value:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = _env(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_path(name: str, fallback: Path) -> Path:
    value = _env(name)
    if not value:
        return fallback
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


@dataclass(frozen=True)
class Settings:
    # Server
    host: str = _env("HOST", "127.0.0.1") or "127.0.0.1"
    port: int = _env_int("PORT", 8100)
    debug: bool = _env_bool("DEBUG", False)

    # Database
    database_url: str = _env("DATABASE_URL", f"sqlite:///{PROJECT_ROOT / 'app' / 'data' / 'app.db'}") or f"sqlite:///{PROJECT_ROOT / 'app' / 'data' / 'app.db'}"

    # Security
    secret_key: str = _env("SECRET_KEY", "change-me-in-production")

    # AI Provider (OpenAI or Anthropic)
    openai_api_key: str = _env("OPENAI_API_KEY")
    anthropic_api_key: str = _env("ANTHROPIC_API_KEY")
    ai_provider: str = _env("AI_PROVIDER", "openai") or "openai"  # "openai" | "anthropic" | "mock"
    ai_model: str = _env("AI_MODEL", "gpt-4o-mini") or "gpt-4o-mini"

    # Mock mode for AI (returns hardcoded responses, no API cost)
    ai_mock: bool = _env_bool("AI_MOCK", True)

    # Media
    media_dir: Path = _env_path("MEDIA_DIR", PROJECT_ROOT / "app" / "data" / "media")
    max_upload_mb: int = _env_int("MAX_UPLOAD_MB", 50)

    # Shorts Maker bridge
    shorts_maker_url: str = _env("SHORTS_MAKER_URL", "http://127.0.0.1:8000") or "http://127.0.0.1:8000"

    # Platform API keys (Facebook, Instagram, TikTok, YouTube)
    facebook_app_id: str = _env("FACEBOOK_APP_ID")
    facebook_app_secret: str = _env("FACEBOOK_APP_SECRET")
    instagram_account_id: str = _env("INSTAGRAM_ACCOUNT_ID")
    tiktok_client_key: str = _env("TIKTOK_CLIENT_KEY")
    tiktok_client_secret: str = _env("TIKTOK_CLIENT_SECRET")
    youtube_client_id: str = _env("YOUTUBE_CLIENT_ID")
    youtube_client_secret: str = _env("YOUTUBE_CLIENT_SECRET")

    # Scheduler
    scheduler_interval_seconds: int = _env_int("SCHEDULER_INTERVAL_SECONDS", 30)

    # Frontend (for static file serving)
    frontend_dir: Path = PROJECT_ROOT / "app" / "frontend"


settings = Settings()
