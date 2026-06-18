from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from openai import APIStatusError, AuthenticationError, RateLimitError

from app.shorts_pipeline.config import Settings, create_openai_client, settings
from app.shorts_pipeline.highlights.video_profile import GENERIC_ASR_BASE
from app.shorts_pipeline.models import TranscriptSegment
from app.shorts_pipeline.utils import run_command, write_json

_OPENAI_MAX_BYTES = 24 * 1024 * 1024  # 24 MB safety margin (API hard limit is 25 MB)


def extract_audio(
    video_path: Path,
    output_path: Path,
    cfg: Settings = settings,
    max_seconds: int | None = None,
) -> Path:
    cmd = [
        cfg.ffmpeg_bin,
        "-y",
        "-i",
        str(video_path),
        "-vn",
    ]
    if max_seconds:
        cmd += ["-t", str(max_seconds)]
    cmd += [
        "-acodec",
        "libmp3lame",
        "-ar",
        "16000",
        "-ac",
        "1",
        "-b:a",
        "64k",
        str(output_path),
    ]
    run_command(cmd)
    return output_path


def transcribe_vietnamese(
    video_path: Path,
    job_dir: Path,
    cfg: Settings = settings,
    asr_prompt: str | None = None,
) -> list[TranscriptSegment]:
    transcript_path = job_dir / "transcript.json"
    if transcript_path.exists():
        return [
            TranscriptSegment(**item)
            for item in __import__("json").loads(transcript_path.read_text(encoding="utf-8"))
        ]

    audio_path = extract_audio(video_path, job_dir / "audio.mp3", cfg)

    if cfg.asr_provider == "openai":
        segments = _transcribe_openai(audio_path, cfg, prompt=asr_prompt, job_dir=job_dir)
    elif cfg.asr_provider == "local":
        segments = _transcribe_faster_whisper(audio_path, cfg, prompt=asr_prompt)
    else:
        raise ValueError(f"Unsupported ASR_PROVIDER: {cfg.asr_provider}")

    write_json(transcript_path, [segment.to_dict() for segment in segments])
    return segments


def transcribe_audio_sample(
    video_path: Path,
    job_dir: Path,
    cfg: Settings = settings,
) -> list[TranscriptSegment]:
    """Cheaply transcribe the first ``cfg.asr_sample_seconds`` of audio.

    Used to learn the movie's context before the full pass. Primes with the
    generic base only (we don't yet know the characters). Degrades to an empty
    list on any failure so profiling never crashes the run.
    """
    sample_path = job_dir / "sample_transcript.json"
    if sample_path.exists():
        return [
            TranscriptSegment(**item)
            for item in __import__("json").loads(sample_path.read_text(encoding="utf-8"))
        ]

    try:
        audio_path = extract_audio(
            video_path, job_dir / "audio_sample.mp3", cfg, max_seconds=cfg.asr_sample_seconds
        )
        if cfg.asr_provider == "openai":
            segments = _transcribe_openai(audio_path, cfg, prompt=GENERIC_ASR_BASE)
        elif cfg.asr_provider == "local":
            segments = _transcribe_faster_whisper(audio_path, cfg, prompt=GENERIC_ASR_BASE)
        else:
            return []
    except Exception as exc:  # noqa: BLE001 - sample is best-effort
        print(f"Sample transcription failed, profiling falls back to metadata: {exc}")
        return []

    write_json(sample_path, [segment.to_dict() for segment in segments])
    return segments


def _audio_duration(audio_path: Path, cfg: Settings) -> float:
    """Return audio duration in seconds via ffprobe."""
    result = subprocess.run(
        [
            cfg.ffprobe_bin, "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def _split_audio_chunks(
    audio_path: Path, job_dir: Path, cfg: Settings, chunk_seconds: int
) -> list[tuple[Path, float]]:
    """Split audio into fixed-duration chunks; returns (chunk_path, start_offset) pairs."""
    duration = _audio_duration(audio_path, cfg)
    chunks: list[tuple[Path, float]] = []
    start = 0.0
    idx = 0
    while start < duration:
        chunk_path = job_dir / f"audio_chunk_{idx:03d}.mp3"
        run_command([
            cfg.ffmpeg_bin, "-y",
            "-ss", str(start),
            "-i", str(audio_path),
            "-t", str(chunk_seconds),
            "-acodec", "copy",
            str(chunk_path),
        ])
        if chunk_path.exists() and chunk_path.stat().st_size > 0:
            chunks.append((chunk_path, start))
        start += chunk_seconds
        idx += 1
    return chunks


def _parse_openai_response(response: Any, time_offset: float = 0.0) -> list[TranscriptSegment]:
    """Convert a Whisper verbose_json response to TranscriptSegments with optional time offset."""
    raw_segments = getattr(response, "segments", None) or []
    if not raw_segments and isinstance(response, dict):
        raw_segments = response.get("segments") or []

    raw_words = getattr(response, "words", None)
    if raw_words is None and isinstance(response, dict):
        raw_words = response.get("words")
    all_words = _normalize_words(raw_words or [])

    segments: list[TranscriptSegment] = []
    for item in raw_segments:
        start = float(_field(item, "start", 0)) + time_offset
        end = float(_field(item, "end", start - time_offset)) + time_offset
        text = str(_field(item, "text", "")).strip()
        if text:
            words = [
                {**w, "start": w["start"] + time_offset, "end": w["end"] + time_offset}
                for w in _words_in_span(all_words, start - time_offset, end - time_offset)
            ]
            segments.append(TranscriptSegment(start=start, end=end, text=text, words=words))

    if not segments:
        text = getattr(response, "text", None) or (response.get("text") if isinstance(response, dict) else "")
        if text:
            segments.append(TranscriptSegment(start=time_offset, end=time_offset, text=text.strip()))

    return segments


def _call_openai_whisper(
    audio_path: Path, cfg: Settings, client: Any, prompt: str | None
) -> Any:
    """Send a single audio file to the OpenAI Whisper API and return the raw response."""
    with audio_path.open("rb") as audio_file:
        request: dict[str, Any] = {
            "model": cfg.asr_model,
            "file": audio_file,
            "language": cfg.language,
            "response_format": "verbose_json",
            "temperature": 0,
            # Word timing lets boundary/captions align to real sentences and
            # speech, not coarse Whisper chunks. Best-effort: ignored on backends
            # that don't support it (we fall back to segment timing below).
            "timestamp_granularities": ["segment", "word"],
        }
        if prompt:
            request["prompt"] = prompt
        return client.audio.transcriptions.create(**request)


def _transcribe_openai(
    audio_path: Path, cfg: Settings, prompt: str | None = None, job_dir: Path | None = None
) -> list[TranscriptSegment]:
    if not cfg.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required for ASR_PROVIDER=openai.")

    effective_prompt = prompt if prompt is not None else cfg.asr_prompt
    client = create_openai_client(cfg)

    try:
        file_size = audio_path.stat().st_size
        if file_size <= _OPENAI_MAX_BYTES:
            response = _call_openai_whisper(audio_path, cfg, client, effective_prompt)
            segments = _parse_openai_response(response)
        else:
            # Audio exceeds the 25 MB API limit — split into chunks and merge.
            chunk_dir = job_dir if job_dir is not None else audio_path.parent
            duration = _audio_duration(audio_path, cfg)
            bytes_per_second = file_size / max(duration, 1)
            # Target ~20 MB per chunk with a 60-second minimum.
            chunk_seconds = max(60, int(20 * 1024 * 1024 / bytes_per_second))
            chunks = _split_audio_chunks(audio_path, chunk_dir, cfg, chunk_seconds)
            segments = []
            for chunk_path, start_offset in chunks:
                response = _call_openai_whisper(chunk_path, cfg, client, effective_prompt)
                segments.extend(_parse_openai_response(response, time_offset=start_offset))
    except RateLimitError as exc:
        raise RuntimeError(
            "OpenAI transcription failed because this API key/project has no available quota.\n\n"
            "What this means:\n"
            "- Your OpenAI billing may not be set up, or\n"
            "- Your credits/quota are exhausted, or\n"
            "- This API key belongs to a project with a low/zero usage limit.\n\n"
            "Fix options:\n"
            "1. Add billing or credits to the OpenAI project used by OPENAI_API_KEY.\n"
            "2. Use another API key with available quota.\n"
            "3. Switch to local transcription by setting ASR_PROVIDER=local and installing faster-whisper."
        ) from exc
    except AuthenticationError as exc:
        raise RuntimeError(
            "OpenAI transcription failed because OPENAI_API_KEY is invalid or not authorized.\n\n"
            "Check OPENAI_API_KEY, OPENAI_ORG_ID, and OPENAI_PROJECT_ID in .env, then run:\n"
            ".venv/bin/python check_setup.py"
        ) from exc
    except APIStatusError as exc:
        raise RuntimeError(
            f"OpenAI transcription failed with HTTP {exc.status_code}.\n\n"
            f"Response: {exc.response.text[:500]}"
        ) from exc

    if not segments:
        raise RuntimeError("Transcription returned no text.")

    return segments


def _field(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _normalize_words(raw_words: Any) -> list[dict[str, Any]]:
    """Coerce backend word objects/dicts into ``{start, end, word}`` dicts."""
    words: list[dict[str, Any]] = []
    for item in raw_words or []:
        text = str(_field(item, "word", "") or _field(item, "text", "")).strip()
        if not text:
            continue
        start = float(_field(item, "start", 0) or 0)
        end = float(_field(item, "end", start) or start)
        words.append({"start": start, "end": end, "word": text})
    return words


def _words_in_span(words: list[dict[str, Any]], start: float, end: float) -> list[dict[str, Any]]:
    """Words whose midpoint falls inside the segment span (best-effort grouping)."""
    if not words:
        return []
    selected: list[dict[str, Any]] = []
    for word in words:
        midpoint = (word["start"] + word["end"]) / 2
        if start <= midpoint <= end:
            selected.append(word)
    return selected


def _transcribe_faster_whisper(
    audio_path: Path, cfg: Settings, prompt: str | None = None
) -> list[TranscriptSegment]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "ASR_PROVIDER=local requires faster-whisper. Install it with: pip install faster-whisper"
        ) from exc

    model_name = cfg.asr_model if cfg.asr_model != "whisper-1" else "large-v3"
    model = WhisperModel(model_name, device="auto", compute_type="auto")
    transcribe_options: dict[str, Any] = {
        "language": cfg.language,
        "vad_filter": True,
        "word_timestamps": True,
    }
    effective_prompt = prompt if prompt is not None else cfg.asr_prompt
    if effective_prompt:
        transcribe_options["initial_prompt"] = effective_prompt
    raw_segments, _info = model.transcribe(str(audio_path), **transcribe_options)

    segments = [
        TranscriptSegment(
            start=float(segment.start),
            end=float(segment.end),
            text=segment.text.strip(),
            words=_normalize_words(getattr(segment, "words", None)),
        )
        for segment in raw_segments
        if segment.text.strip()
    ]
    if not segments:
        raise RuntimeError("Local transcription returned no text.")
    return segments
