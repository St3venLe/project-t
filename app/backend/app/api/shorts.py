"""Shorts Maker API: create jobs, check status, list clips."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings
from app.models import ShortsJobRequest, ShortsJobResponse, ShortsJobStatus
from app.services.shorts_bridge import ShortsBridge

router = APIRouter(prefix="/api/shorts", tags=["shorts"])

_bridge = ShortsBridge(settings)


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
