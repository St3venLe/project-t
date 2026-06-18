from __future__ import annotations

from datetime import datetime
from pathlib import Path

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.highlights.boundary import refine_boundaries
from app.shorts_pipeline.highlights.critique import critique_highlights
from app.shorts_pipeline.highlights.scene_segmenter import segment_candidates
from app.shorts_pipeline.highlights.selection import select_highlights
from app.shorts_pipeline.highlights.signal_analyzer import enrich_candidates_with_media_signals
from app.shorts_pipeline.highlights.video_profile import GENERIC_ASR_BASE, VideoProfile, build_video_profile
from app.shorts_pipeline.ingest.youtube import resolve_video_input
from app.shorts_pipeline.learning.accumulate import accumulate_from_job
from app.shorts_pipeline.learning.dataset import record_segmentation_example
from app.shorts_pipeline.learning.recall import recall_for_video
from app.shorts_pipeline.rendering.clipper import render_highlights
from app.shorts_pipeline.storage.db import upsert_job
from app.shorts_pipeline.transcription.vietnamese_asr import transcribe_audio_sample, transcribe_vietnamese
from app.shorts_pipeline.utils import ensure_dir, write_json


def create_job_id() -> str:
    return datetime.now().strftime("job_%Y%m%d_%H%M%S")


def run_pipeline(
    source: str,
    max_clips: int | None = None,
    cfg: Settings = settings,
    job_id: str | None = None,
    render: bool = True,
    captions: bool = True,
) -> dict:
    """Run the pipeline, recording a terminal "failed" status on any error.

    Without this, an exception mid-stage (e.g. missing yt-dlp/ffmpeg) would leave
    the jobs.db row stuck at a non-terminal stage and a poller would report
    "running" forever. We always write "failed" so the seam degrades cleanly.
    """
    job_id = job_id or create_job_id()
    db_path = cfg.data_dir / "jobs.db"
    job_dir = ensure_dir(ensure_dir(cfg.data_dir / "outputs") / job_id)
    try:
        return _run_pipeline_impl(
            source, max_clips=max_clips, cfg=cfg, job_id=job_id,
            render=render, captions=captions,
        )
    except Exception:
        try:
            upsert_job(db_path, job_id, source, "failed", job_dir)
        except Exception:
            pass
        raise


def _run_pipeline_impl(
    source: str,
    max_clips: int | None = None,
    cfg: Settings = settings,
    job_id: str | None = None,
    render: bool = True,
    captions: bool = True,
) -> dict:
    job_id = job_id or create_job_id()
    output_root = ensure_dir(cfg.data_dir / "outputs")
    job_dir = ensure_dir(output_root / job_id)
    db_path = cfg.data_dir / "jobs.db"

    upsert_job(db_path, job_id, source, "ingesting", job_dir)
    video = resolve_video_input(source, job_dir, cfg)
    write_json(job_dir / "video.json", video.to_dict())

    profile = VideoProfile(asr_prompt=cfg.asr_prompt or GENERIC_ASR_BASE)
    if cfg.asr_prompt_auto:
        upsert_job(db_path, job_id, source, "profiling", job_dir)
        recalled = recall_for_video(video, cfg)
        sample = transcribe_audio_sample(video.path, job_dir, cfg)
        profile = build_video_profile(video, sample, cfg, recalled=recalled)
        write_json(job_dir / "video_profile.json", profile.to_dict())

    upsert_job(db_path, job_id, source, "transcribing", job_dir)
    transcript = transcribe_vietnamese(video.path, job_dir, cfg, asr_prompt=profile.asr_prompt)

    upsert_job(db_path, job_id, source, "finding_candidates", job_dir)
    candidates = segment_candidates(
        video.title, transcript, cfg, profile_context=profile.ranker_context, max_clips=max_clips
    )

    upsert_job(db_path, job_id, source, "scoring_media_signals", job_dir)
    candidates = enrich_candidates_with_media_signals(video.path, candidates, cfg)
    write_json(job_dir / "candidates.json", [candidate.to_dict() for candidate in candidates])

    upsert_job(db_path, job_id, source, "ranking", job_dir)
    highlights = select_highlights(candidates, cfg, max_clips=max_clips)
    highlights = critique_highlights(
        highlights, transcript, cfg, profile_context=profile.ranker_context, title=video.title
    )
    highlights = refine_boundaries(highlights, transcript, cfg, source_video=video.path)
    write_json(job_dir / "highlights.json", [highlight.to_dict() for highlight in highlights])

    rendered_paths: list[Path] = []
    if render and highlights:
        upsert_job(db_path, job_id, source, "rendering", job_dir)
        rendered_paths = render_highlights(
            source_video=video.path,
            transcript=transcript,
            highlights=highlights,
            output_dir=ensure_dir(job_dir / "clips"),
            cfg=cfg,
            add_captions=captions,
        )

    if cfg.learning_enabled or cfg.finetune_logging:
        upsert_job(db_path, job_id, source, "learning", job_dir)
        if cfg.learning_enabled:
            accumulate_from_job(video, job_dir, highlights, cfg)
        if cfg.finetune_logging:
            record_segmentation_example(
                job_dir, video.title, profile.ranker_context, highlights, cfg
            )

    upsert_job(db_path, job_id, source, "complete", job_dir)
    result = {
        "job_id": job_id,
        "job_dir": str(job_dir),
        "video": video.to_dict(),
        "transcript_segments": len(transcript),
        "candidate_count": len(candidates),
        "highlights": [highlight.to_dict() for highlight in highlights],
        "clips": [str(path) for path in rendered_paths],
    }
    write_json(job_dir / "result.json", result)
    return result
