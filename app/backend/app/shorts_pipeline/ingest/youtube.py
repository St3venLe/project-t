from __future__ import annotations

import shutil
from pathlib import Path
from urllib.parse import urlparse

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.models import VideoAsset
from app.shorts_pipeline.utils import ensure_dir, slugify


def is_url(source: str) -> bool:
    parsed = urlparse(source)
    return parsed.scheme in {"http", "https"}


def resolve_video_input(source: str, job_dir: Path, cfg: Settings = settings) -> VideoAsset:
    ensure_dir(job_dir)
    if is_url(source):
        return download_youtube_video(source, job_dir, cfg)
    return load_local_video(source, job_dir)


def download_youtube_video(url: str, job_dir: Path, cfg: Settings = settings) -> VideoAsset:
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError("YouTube input requires yt-dlp. Install dependencies with: pip install -r requirements.txt") from exc

    output_template = str(job_dir / "source.%(ext)s")
    options = {
        "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/best",
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": False,
        "socket_timeout": 30,
        "retries": 5,
        "fragment_retries": 5,
        "retry_sleep_functions": {"http": lambda n: 2 ** n},
    }
    # yt-dlp does NOT honor FFMPEG_BIN; it searches PATH for a bare "ffmpeg" to
    # merge video+audio. Point it at the same build the renderer uses so a custom
    # location (e.g. ffmpeg-full) works even when plain ffmpeg isn't on PATH.
    ffmpeg_location = _ffmpeg_location(cfg)
    if ffmpeg_location:
        options["ffmpeg_location"] = ffmpeg_location

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)

    source_path = job_dir / "source.mp4"
    if not source_path.exists():
        downloaded = sorted(job_dir.glob("source.*"))
        if not downloaded:
            raise FileNotFoundError("yt-dlp finished but no source video was found.")
        source_path = downloaded[0]

    title = info.get("title") or "YouTube video"
    description = (info.get("description") or "")[:2000]
    metadata = {
        "title": title,
        "channel": info.get("channel") or info.get("uploader"),
        "description": description,
        "webpage_url": info.get("webpage_url") or url,
        "duration": info.get("duration"),
    }
    return VideoAsset(path=source_path, title=title, source=url, metadata=metadata)


def _ffmpeg_location(cfg: Settings) -> str | None:
    """Directory containing ffmpeg for yt-dlp, when FFMPEG_BIN is a real path.

    Returns the parent directory (yt-dlp finds both ffmpeg and ffprobe there).
    Returns None for a bare command name like "ffmpeg" so yt-dlp falls back to
    its normal PATH lookup.
    """
    binary = Path(cfg.ffmpeg_bin)
    if binary.is_file():
        return str(binary.parent)
    return None


def load_local_video(source: str, job_dir: Path) -> VideoAsset:
    source_path = Path(source).expanduser().resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"Video file not found: {source_path}")

    target = job_dir / f"source{source_path.suffix.lower()}"
    if source_path != target:
        shutil.copy2(source_path, target)

    return VideoAsset(
        path=target,
        title=slugify(source_path.stem),
        source=str(source_path),
        metadata={"title": source_path.stem},
    )
