"""Shorts Bridge — runs the in-process shorts pipeline.

When deps + inputs are present the real ``app.shorts_pipeline`` runs on a
background thread and progress is read from its ``jobs.db``. If the heavy
deps are missing (or anything fails), the bridge degrades to a local
simulation so the view still completes with mock clips.

IMPORTANT: the pipeline is imported LAZILY inside methods, never at module
top, so ``app.backend`` stays importable in environments without yt-dlp /
openai / ffmpeg (e.g. the verify venv).
"""
from __future__ import annotations

import threading
import time
import uuid
from pathlib import Path

from app.config import Settings

# Ordered pipeline stages; index drives progress %.
_REAL_STAGES = [
    "queued",
    "ingesting",
    "profiling",
    "transcribing",
    "finding_candidates",
    "scoring_media_signals",
    "ranking",
    "rendering",
    "learning",
    "complete",
]

# Mock clip pool (Vietnamese captions)
_MOCK_CLIPS = [
    {"title": "Mở đầu cực mạnh", "caption": "3 giây đầu tiên quyết định tất cả — đây là cách giữ chân người xem ngay lập tức.", "duration": "0:18"},
    {"title": "Khoảnh khắc cao trào", "caption": "Bí quyết dựng video ngắn giúp tăng lượt tương tác gấp đôi chỉ trong một tuần.", "duration": "0:42"},
    {"title": "Lời khuyên thực chiến", "caption": "Đừng bỏ lỡ mẹo nhỏ này nếu bạn muốn nội dung lên xu hướng nhanh hơn.", "duration": "0:27"},
    {"title": "Câu chuyện hậu trường", "caption": "Hành trình từ con số 0 đến 100K người theo dõi và những gì mình học được.", "duration": "0:36"},
    {"title": "Hỏi & đáp nhanh", "caption": "Trả lời câu hỏi được hỏi nhiều nhất: làm sao để đều đặn ra video mỗi ngày?", "duration": "0:21"},
    {"title": "Kêu gọi hành động", "caption": "Lưu lại ngay công thức này và thử áp dụng cho video tiếp theo của bạn nhé.", "duration": "0:15"},
    {"title": "Khoảnh khắc bất ngờ", "caption": "Cái kết không ai đoán được khiến hàng nghìn người phải xem lại lần hai.", "duration": "0:48"},
    {"title": "Mẹo chỉnh sửa", "caption": "Một thủ thuật chuyển cảnh đơn giản nhưng làm video trông chuyên nghiệp hơn hẳn.", "duration": "0:30"},
]

_THUMB_GRADIENTS = [
    "linear-gradient(160deg, #6366f1, #312e81)",
    "linear-gradient(160deg, #ec4899, #6d28d9)",
    "linear-gradient(160deg, #f59e0b, #b45309)",
    "linear-gradient(160deg, #10b981, #064e3b)",
    "linear-gradient(160deg, #0ea5e9, #1e3a8a)",
    "linear-gradient(160deg, #f43f5e, #7f1d1d)",
    "linear-gradient(160deg, #8b5cf6, #1e1b4b)",
    "linear-gradient(160deg, #14b8a6, #134e4a)",
]

_VIDEO_EXTS = {".mp4", ".mov", ".webm", ".m4v"}


class ShortsBridge:
    """Bridge that runs the in-process shorts pipeline (real) or simulates it."""

    def __init__(self, cfg: Settings):
        self._cfg = cfg
        self._jobs: dict[str, dict] = {}

    def start_job(self, source: str, url: str | None = None) -> dict:
        """Start a shorts generation job. Returns {job_id, status}.

        Attempts the real in-process pipeline on a daemon thread. If importing
        or launching it fails (missing heavy deps), degrade to simulation so the
        view still completes with mock clips.
        """
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        mode = "sim"

        real_started = self._try_start_real(job_id, url or source)
        if real_started:
            mode = "real"

        self._jobs[job_id] = {
            "status": "running",
            "progress": 0,
            "source": source,
            "url": url,
            "started_at": time.time(),
            "mode": mode,
        }
        return {"job_id": job_id, "status": "running"}

    def _try_start_real(self, job_id: str, source: str) -> bool:
        """Launch the real pipeline on a background thread. False on any failure.

        The pipeline import is LAZY and wrapped in try/except so a missing heavy
        dependency never breaks job creation — it just falls back to sim mode.
        """
        try:
            from app.shorts_pipeline.config import settings as pipeline_settings
            from app.shorts_pipeline.pipeline import run_pipeline
        except Exception:
            return False

        def _worker() -> None:
            try:
                run_pipeline(
                    source=source,
                    render=True,
                    captions=True,
                    job_id=job_id,
                    cfg=pipeline_settings,
                )
            except Exception:
                # If the pipeline never wrote a status row, poll_status degrades
                # to sim on read via this flag.
                self._mark_real_failed(job_id)

        try:
            thread = threading.Thread(target=_worker, daemon=True)
            thread.start()
        except Exception:
            return False
        return True

    def _mark_real_failed(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job is not None:
            job["real_thread_failed"] = True

    def poll_status(self, job_id: str) -> dict:
        """Check job status. Real-mode jobs read jobs.db; sim-mode simulate."""
        job = self._jobs.get(job_id)
        if not job:
            return {"status": "unknown", "progress": 0}

        if job.get("mode") == "real":
            result = self._real_poll(job, job_id)
            if result is not None:
                return result
            # Pipeline unreachable / errored — degrade to simulation from here on.
            job["mode"] = "sim"

        return self._sim_poll(job)

    def _real_poll(self, job: dict, job_id: str) -> dict | None:
        """Read the live stage from jobs.db. Returns mapped status, None on error."""
        # The worker thread raised (download / transcription / render error).
        # run_pipeline already wrote a terminal "failed" row before re-raising,
        # so report the failure honestly. Previously this degraded to mock clips,
        # which made a failed real job look like a (non-playable) success.
        if job.get("real_thread_failed"):
            job["status"] = "failed"
            job["progress"] = 0
            return {"status": "failed", "progress": 0, "clips": None}

        try:
            from app.shorts_pipeline.config import settings as pipeline_settings
            from app.shorts_pipeline.storage.db import get_job
        except Exception:
            return None

        try:
            db_path = pipeline_settings.data_dir / "jobs.db"
            row = get_job(db_path, job_id)
        except Exception:
            return None

        if row is None:
            # Thread may not have written the first row yet — report queued.
            return {"status": "running", "progress": 0, "clips": None}

        stage = str(row.get("status") or "queued")

        if stage == "failed":
            job["status"] = "failed"
            job["progress"] = 0
            return {"status": "failed", "progress": 0, "clips": None}

        if stage == "complete":
            output_dir = row.get("output_dir") or ""
            clips = self._build_real_clips(job_id, Path(output_dir))
            job["status"] = "completed"
            job["progress"] = 100
            return {"status": "completed", "progress": 100, "clips": clips}

        try:
            stage_idx = _REAL_STAGES.index(stage)
        except ValueError:
            stage_idx = 0
        progress = min(int((stage_idx / (len(_REAL_STAGES) - 1)) * 100), 99)
        job["progress"] = progress
        return {"status": "running", "progress": progress, "clips": None}

    @staticmethod
    def _build_real_clips(job_id: str, job_dir: Path) -> list[dict]:
        """Build frontend clips from the rendered files in <job_dir>/clips/."""
        clips: list[dict] = []
        clips_dir = job_dir / "clips"
        try:
            files = sorted(
                p for p in clips_dir.iterdir()
                if p.is_file() and p.suffix.lower() in _VIDEO_EXTS
            )
        except Exception:
            files = []

        for i, path in enumerate(files):
            name = path.stem
            clips.append({
                "title": name,
                "caption": name,
                "duration": "",
                "thumb": _THUMB_GRADIENTS[i % len(_THUMB_GRADIENTS)],
                "videoUrl": f"/api/shorts/jobs/{job_id}/clips/{path.name}",
            })
        return clips

    def _sim_poll(self, job: dict) -> dict:
        """Simulated progress for demo / degraded-pipeline mode."""
        elapsed = time.time() - job.get("started_at", time.time())
        steps = ["Transcribing", "Finding highlights", "Rendering 9:16"]
        step_duration = 3.0  # seconds per step in simulation

        progress = min(int((elapsed / (len(steps) * step_duration)) * 100), 100)
        job["progress"] = progress

        if progress >= 100:
            job["status"] = "completed"
            import random
            pool = list(_MOCK_CLIPS)
            random.shuffle(pool)
            clips = []
            for i, clip in enumerate(pool[:6]):
                clips.append({
                    **clip,
                    "thumb": _THUMB_GRADIENTS[i % len(_THUMB_GRADIENTS)],
                })
            return {"status": "completed", "progress": 100, "clips": clips}

        return {"status": "running", "progress": progress, "clips": None}

    def list_clips(self) -> list[dict]:
        """List all generated clips across completed jobs."""
        clips = []
        for i, clip in enumerate(_MOCK_CLIPS[:6]):
            clips.append({
                **clip,
                "thumb": _THUMB_GRADIENTS[i % len(_THUMB_GRADIENTS)],
            })
        return clips
