"""Shorts Maker API: create jobs, check status, list clips, serve clip files."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.auth import get_current_user
from app.config import settings
from app.models import ShortsJobRequest, ShortsJobResponse, ShortsJobStatus
from app.services.shorts_bridge import ShortsBridge

router = APIRouter(prefix="/api/shorts", tags=["shorts"])

_bridge = ShortsBridge(settings)

# Strict ids to block path traversal in the clip-serving route.
_JOB_ID_RE = re.compile(r"^job_[A-Za-z0-9_]+$")
_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _pipeline_clips_dir(job_id: str) -> Path | None:
    """Resolve <data_dir>/outputs/{job_id}/clips, lazily importing the config.

    Returns None when the pipeline package is unavailable (heavy deps missing),
    so the route degrades to a 404 rather than crashing.
    """
    try:
        from app.shorts_pipeline.config import settings as pipeline_settings
    except Exception:
        return None
    return pipeline_settings.data_dir / "outputs" / job_id / "clips"


@router.post("/jobs", response_model=ShortsJobResponse)
def create_job(
    payload: ShortsJobRequest,
    _current_user: dict = Depends(get_current_user),
) -> ShortsJobResponse:
    try:
        job = _bridge.start_job(payload.source, payload.url)
        return ShortsJobResponse(job_id=job["job_id"], status=job["status"])
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to create shorts job", "code": "SHORTS_JOB_ERROR"},
        ) from exc


@router.get("/jobs/{job_id}", response_model=ShortsJobStatus)
def get_job_status(
    job_id: str,
    _current_user: dict = Depends(get_current_user),
) -> ShortsJobStatus:
    try:
        status = _bridge.poll_status(job_id)
        if status.get("status") == "unknown":
            raise HTTPException(
                status_code=404,
                detail={"error": True, "message": f"Job {job_id} not found", "code": "NOT_FOUND"},
            )
        return ShortsJobStatus(
            job_id=job_id,
            status=status["status"],
            progress=status.get("progress", 0),
            clips=status.get("clips"),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to check job status", "code": "SHORTS_STATUS_ERROR"},
        ) from exc


@router.get("/clips")
def list_clips(
    _current_user: dict = Depends(get_current_user),
) -> list[dict]:
    try:
        return _bridge.list_clips()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to list clips", "code": "SHORTS_CLIPS_ERROR"},
        ) from exc


@router.get("/jobs/{job_id}/clips/{filename}")
def get_clip_file(
    job_id: str,
    filename: str,
    _current_user: dict = Depends(get_current_user),
) -> FileResponse:
    """Serve a rendered clip from the pipeline outputs dir.

    Hardened against path traversal: strict id/filename regexes plus a resolved
    containment check that the file stays inside the job's clips directory.
    """
    not_found = HTTPException(
        status_code=404,
        detail={"error": True, "message": "Clip not found", "code": "NOT_FOUND"},
    )

    if not _JOB_ID_RE.match(job_id) or not _FILENAME_RE.match(filename):
        raise not_found

    clips_dir = _pipeline_clips_dir(job_id)
    if clips_dir is None:
        raise not_found

    try:
        base = clips_dir.resolve()
        target = (clips_dir / filename).resolve()
    except Exception as exc:
        raise not_found from exc

    # Reject anything that escapes the job's clips dir, or is missing.
    if base not in target.parents or not target.is_file():
        raise not_found

    return FileResponse(path=str(target), media_type="video/mp4", filename=filename)
