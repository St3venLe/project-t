"""Media upload and listing endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.auth import get_current_user
from app.config import settings
from app.models import MediaFileResponse, MediaUploadResponse
from app.storage.media_storage import save_upload
from app.storage.db import get_db

router = APIRouter(prefix="/api/media", tags=["media"])


@router.get("", response_model=list[MediaFileResponse])
def list_media(
    _current_user: dict = Depends(get_current_user),
) -> list[MediaFileResponse]:
    try:
        db = get_db(settings.database_url)
        rows = db.execute(
            "SELECT * FROM media_files ORDER BY created_at DESC"
        ).fetchall()
        return [
            MediaFileResponse(
                id=r["id"],
                filename=r["filename"],
                url=r["url"],
                size_bytes=r["size_bytes"],
                content_type=r["content_type"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to list media files", "code": "MEDIA_LIST_ERROR"},
        ) from exc


@router.post("/upload", response_model=MediaUploadResponse)
async def upload(
    file: UploadFile = File(...),
    _current_user: dict = Depends(get_current_user),
) -> MediaUploadResponse:
    try:
        contents = await file.read()
        success, url, error = save_upload(
            contents, file.filename or "upload", file.content_type or ""
        )
        if not success:
            raise HTTPException(
                status_code=400,
                detail={"error": True, "message": error or "Upload failed", "code": "MEDIA_UPLOAD_ERROR"},
            )
        # Record in database
        db = get_db(settings.database_url)
        db.execute(
            "INSERT INTO media_files (filename, url, size_bytes, content_type) VALUES (?, ?, ?, ?)",
            (file.filename or "upload", url, len(contents), file.content_type or ""),
        )
        db.commit()
        return MediaUploadResponse(success=True, url=url, error=None)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to process upload", "code": "MEDIA_PROCESS_ERROR"},
        ) from exc
