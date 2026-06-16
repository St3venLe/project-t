from __future__ import annotations

from pathlib import Path

from fastapi import BackgroundTasks, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.app.pipeline import create_job_id, run_pipeline


app = FastAPI(title="Viet Short Maker", version="0.1.0")
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class CreateJobRequest(BaseModel):
    source: str = Field(..., description="YouTube URL or local file path on this machine.")
    clips: int | None = Field(
        None, ge=1, le=50, description="Optional max number of shorts (ceiling, not a target)."
    )
    render: bool = True
    captions: bool = True


JOBS: dict[str, dict] = {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "language": "vi"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/jobs")
def create_job(payload: CreateJobRequest, background_tasks: BackgroundTasks) -> dict:
    job_id = create_job_id()
    JOBS[job_id] = {"status": "queued", "source": payload.source}
    background_tasks.add_task(_run_job, job_id, payload)
    return {"job_id": job_id, "status": "queued"}


@app.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    return JOBS.get(job_id, {"job_id": job_id, "status": "unknown"})


def _run_job(job_id: str, payload: CreateJobRequest) -> None:
    try:
        JOBS[job_id] = {"status": "running", "source": payload.source}
        result = run_pipeline(
            source=payload.source,
            max_clips=payload.clips,
            job_id=job_id,
            render=payload.render,
            captions=payload.captions,
        )
        JOBS[job_id] = {"status": "complete", **result}
    except Exception as exc:
        JOBS[job_id] = {"status": "failed", "error": str(exc), "source": payload.source}
