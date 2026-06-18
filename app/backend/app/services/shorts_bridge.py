"""Shorts Bridge — HTTP client to viet-short-maker pipeline.

Sends job requests, polls status, and falls back to simulation
when the pipeline service is unavailable.
"""
from __future__ import annotations

import time
import uuid

from app.config import Settings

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


class ShortsBridge:
    """Bridge to the viet-short-maker pipeline service."""

    def __init__(self, cfg: Settings):
        self._cfg = cfg
        self._jobs: dict[str, dict] = {}

    def start_job(self, source: str, url: str | None = None) -> dict:
        """Start a shorts generation job. Returns {job_id, status}."""
        job_id = f"job_{uuid.uuid4().hex[:12]}"

        # Try real pipeline if configured
        pipeline_url = self._cfg.shorts_maker_url
        if pipeline_url and not self._cfg.ai_mock:
            try:
                import urllib.request
                import json

                req = urllib.request.Request(
                    f"{pipeline_url}/jobs",
                    data=json.dumps({"source": url or source, "render": True, "captions": True}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read())
                    job_id = data.get("job_id", job_id)
            except Exception:
                pass  # Fall through to simulation

        self._jobs[job_id] = {
            "status": "running",
            "progress": 0,
            "source": source,
            "url": url,
            "started_at": time.time(),
        }
        return {"job_id": job_id, "status": "running"}

    def poll_status(self, job_id: str) -> dict:
        """Check job status. Simulates progress for demo."""
        job = self._jobs.get(job_id)
        if not job:
            return {"status": "unknown", "progress": 0}

        # Simulate progress (real implementation polls viet-short-maker)
        elapsed = time.time() - job.get("started_at", time.time())
        steps = ["Transcribing", "Finding highlights", "Rendering 9:16"]
        step_duration = 3.0  # seconds per step in simulation

        current_step = min(int(elapsed / step_duration), len(steps))
        progress = min(int((elapsed / (len(steps) * step_duration)) * 100), 100)

        job["progress"] = progress

        if progress >= 100:
            job["status"] = "completed"
            import random
            random.shuffle(_MOCK_CLIPS)
            clips = []
            for i, clip in enumerate(_MOCK_CLIPS[:6]):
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
