"""File upload storage handler."""
from __future__ import annotations

import uuid
from pathlib import Path

from app.config import settings


ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mov", ".mkv", ".webm"}
ALLOWED_MIMETYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "video/mp4", "video/quicktime", "video/x-matroska", "video/webm",
}


def save_upload(file_bytes: bytes, filename: str, content_type: str) -> tuple[bool, str | None, str | None]:
    """Save uploaded file to media directory. Returns (success, url, error)."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, None, f"File type {ext} not allowed"

    if content_type not in ALLOWED_MIMETYPES:
        return False, None, f"MIME type {content_type} not allowed"

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        return False, None, f"File exceeds {settings.max_upload_mb}MB limit"

    media_dir = settings.media_dir
    media_dir.mkdir(parents=True, exist_ok=True)

    safe_name = f"{uuid.uuid4().hex}{ext}"
    file_path = media_dir / safe_name
    file_path.write_bytes(file_bytes)

    url = f"/media/{safe_name}"
    return True, url, None
