from __future__ import annotations

import base64
import json
import math
import shutil
import statistics
import subprocess
import tempfile
from array import array
from pathlib import Path
from typing import Any

from app.shorts_pipeline.config import Settings, create_openai_client, settings
from app.shorts_pipeline.models import ClipCandidate


def enrich_candidates_with_media_signals(
    source_video: Path,
    candidates: list[ClipCandidate],
    cfg: Settings = settings,
    work_dir: Path | None = None,
) -> list[ClipCandidate]:
    if not candidates or not cfg.multimodal_scoring:
        return candidates

    limit = max(0, min(cfg.multimodal_candidate_limit, len(candidates)))
    if limit == 0:
        return candidates

    root = work_dir or Path(tempfile.mkdtemp(prefix="viet-media-signals-"))
    temp_created = work_dir is None
    try:
        vision_limit = max(0, min(cfg.vision_candidate_limit, limit))
        for index, candidate in enumerate(candidates[:limit]):
            audio = _analyze_audio(source_video, candidate, cfg)
            visual = _analyze_visual(source_video, candidate, cfg, root, use_openai=index < vision_limit)
            _apply_media_scores(candidate, audio, visual)

        candidates.sort(key=lambda candidate: candidate.heuristic_score, reverse=True)
        return candidates
    finally:
        if temp_created:
            shutil.rmtree(root, ignore_errors=True)


def _analyze_audio(source_video: Path, candidate: ClipCandidate, cfg: Settings) -> dict[str, Any]:
    samples = _read_audio_samples(source_video, candidate, cfg)
    if not samples:
        return {"score": 0, "signals": [], "summary": "Không đọc được audio."}

    sample_rate = 8000
    chunk_size = sample_rate // 2
    chunks = [samples[index : index + chunk_size] for index in range(0, len(samples), chunk_size)]
    rms_values = [_rms(chunk) for chunk in chunks if chunk]
    if not rms_values:
        return {"score": 0, "signals": [], "summary": "Audio quá ngắn để phân tích."}

    avg_rms = statistics.mean(rms_values)
    peak_rms = max(rms_values)
    variation = statistics.pstdev(rms_values) if len(rms_values) > 1 else 0
    silence_floor = max(80, avg_rms * 0.28)
    silence_ratio = sum(1 for value in rms_values if value < silence_floor) / len(rms_values)
    spike_ratio = peak_rms / max(avg_rms, 1)

    signals: list[str] = []
    if peak_rms > 5200:
        signals.append("audio_loud_peak")
    if spike_ratio > 2.2:
        signals.append("audio_sudden_spike")
    if variation > avg_rms * 0.7:
        signals.append("audio_dynamic")
    if silence_ratio > 0.25:
        signals.append("audio_silence_contrast")

    loud_peak_bonus = 1.5 if peak_rms > 5200 else 0
    score = min(
        10,
        variation / 700
        + max(0, spike_ratio - 1) * 2.5
        + silence_ratio * 2
        + loud_peak_bonus,
    )
    return {
        "score": round(score, 2),
        "signals": signals,
        "avg_rms": round(avg_rms, 2),
        "peak_rms": round(peak_rms, 2),
        "spike_ratio": round(spike_ratio, 2),
        "silence_ratio": round(silence_ratio, 2),
        "summary": _audio_summary(signals),
    }


def _read_audio_samples(source_video: Path, candidate: ClipCandidate, cfg: Settings) -> list[int]:
    cmd = [
        cfg.ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        str(candidate.start),
        "-i",
        str(source_video),
        "-t",
        str(candidate.duration),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "8000",
        "-f",
        "s16le",
        "pipe:1",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, check=False)
    except OSError:
        return []
    if result.returncode != 0 or not result.stdout:
        return []
    samples = array("h")
    samples.frombytes(result.stdout)
    return list(samples)


def _rms(samples: list[int] | array[int]) -> float:
    if not samples:
        return 0
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


def _audio_summary(signals: list[str]) -> str:
    if not signals:
        return "Audio ổn định, không có cú nhấn rõ."
    labels = {
        "audio_loud_peak": "có đoạn lớn tiếng",
        "audio_sudden_spike": "có cú tăng âm đột ngột",
        "audio_dynamic": "nhịp âm thanh biến động",
        "audio_silence_contrast": "có khoảng lặng tương phản",
    }
    return ", ".join(labels.get(signal, signal) for signal in signals) + "."


def _analyze_visual(
    source_video: Path,
    candidate: ClipCandidate,
    cfg: Settings,
    root: Path,
    use_openai: bool,
) -> dict[str, Any]:
    frame_dir = root / "frames" / candidate.candidate_id
    frame_dir.mkdir(parents=True, exist_ok=True)
    frames = _extract_frames(source_video, candidate, cfg, frame_dir)
    local = _analyze_visual_locally(frames)

    if use_openai and cfg.vision_scorer == "openai" and cfg.openai_api_key:
        try:
            openai_result = _analyze_visual_with_openai(frames, candidate, cfg)
            return _merge_visual_results(local, openai_result)
        except Exception as exc:
            local["summary"] = f"{local['summary']} Vision API lỗi: {str(exc)[:160]}"
            local.setdefault("signals", []).append("vision_api_failed")

    return local


def _extract_frames(
    source_video: Path,
    candidate: ClipCandidate,
    cfg: Settings,
    frame_dir: Path,
) -> list[Path]:
    frame_count = max(1, cfg.vision_frames_per_candidate)
    if frame_count == 1:
        offsets = [candidate.duration / 2]
    else:
        offsets = [
            1 + index * max(1, candidate.duration - 2) / (frame_count - 1)
            for index in range(frame_count)
        ]

    frames: list[Path] = []
    for index, offset in enumerate(offsets, start=1):
        timestamp = max(candidate.start, min(candidate.end - 0.1, candidate.start + offset))
        frame_path = frame_dir / f"{index:02d}.jpg"
        cmd = [
            cfg.ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{timestamp:.3f}",
            "-i",
            str(source_video),
            "-frames:v",
            "1",
            "-vf",
            "scale=360:-1",
            "-q:v",
            "4",
            str(frame_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode == 0 and frame_path.exists():
            frames.append(frame_path)
    return frames


def _analyze_visual_locally(frames: list[Path]) -> dict[str, Any]:
    if len(frames) < 2:
        return {"score": 0, "signals": [], "summary": "Không đủ frame để phân tích hình ảnh."}

    try:
        from PIL import Image, ImageStat
    except ImportError:
        return {"score": 0, "signals": ["pillow_missing"], "summary": "Thiếu Pillow để phân tích frame."}

    grays = []
    brightness_values: list[float] = []
    for frame in frames:
        image = Image.open(frame).convert("L").resize((96, 54))
        grays.append(image)
        brightness_values.append(float(ImageStat.Stat(image).mean[0]))

    diffs: list[float] = []
    for previous, current in zip(grays, grays[1:]):
        previous_bytes = previous.tobytes()
        current_bytes = current.tobytes()
        diff = sum(abs(a - b) for a, b in zip(previous_bytes, current_bytes)) / len(previous_bytes)
        diffs.append(diff)

    avg_diff = statistics.mean(diffs) if diffs else 0
    max_diff = max(diffs) if diffs else 0
    brightness_delta = max(brightness_values) - min(brightness_values)
    shot_changes = sum(1 for diff in diffs if diff > 24)

    signals: list[str] = []
    if avg_diff > 9:
        signals.append("visual_motion")
    if max_diff > 24:
        signals.append("visual_shot_change")
    if shot_changes >= 2:
        signals.append("visual_many_cuts")
    if brightness_delta > 38:
        signals.append("visual_lighting_shift")

    score = min(10, avg_diff / 3 + max_diff / 7 + shot_changes * 1.2 + brightness_delta / 28)
    return {
        "score": round(score, 2),
        "signals": signals,
        "avg_frame_diff": round(avg_diff, 2),
        "max_frame_diff": round(max_diff, 2),
        "brightness_delta": round(brightness_delta, 2),
        "shot_changes": shot_changes,
        "summary": _visual_summary(signals),
    }


def _visual_summary(signals: list[str]) -> str:
    if not signals:
        return "Hình ảnh khá tĩnh."
    labels = {
        "visual_motion": "có chuyển động rõ",
        "visual_shot_change": "có đổi cảnh mạnh",
        "visual_many_cuts": "nhiều nhịp cắt",
        "visual_lighting_shift": "ánh sáng thay đổi",
    }
    return ", ".join(labels.get(signal, signal) for signal in signals) + "."


def _analyze_visual_with_openai(
    frames: list[Path],
    candidate: ClipCandidate,
    cfg: Settings,
) -> dict[str, Any]:
    if not frames:
        return {"score": 0, "signals": [], "summary": "Không có frame gửi vision."}

    content: list[dict[str, Any]] = [
        {
            "type": "input_text",
            "text": (
                "Bạn là editor TikTok cho phim truyền hình Việt Nam. "
                "Chỉ nhìn các frame mẫu và transcript để chấm độ kịch tính về mặt hình ảnh. "
                "Ưu tiên: đối đầu trực diện, nhiều người căng thẳng, khóc, chỉ tay, đe dọa, đánh/tát, "
                "reaction close-up, nhân vật bỏ đi/đuổi đi. "
                "Trả về JSON hợp lệ với schema: "
                '{"score":0-10,"signals":["..."],"summary":"..."}.\n\n'
                f"Time: {candidate.start:.1f}-{candidate.end:.1f}s\n"
                f"Transcript excerpt: {candidate.text[:800]}"
            ),
        }
    ]
    for frame in frames:
        content.append({"type": "input_image", "image_url": _image_data_url(frame)})

    client = create_openai_client(cfg)
    response = client.responses.create(
        model=cfg.vision_model,
        input=[{"role": "user", "content": content}],
        temperature=0.1,
        max_output_tokens=400,
    )
    return _parse_vision_json(response.output_text)


def _image_data_url(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded}"


def _parse_vision_json(content: str) -> dict[str, Any]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```json").removeprefix("```").strip()
        cleaned = cleaned.removesuffix("```").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    score = float(parsed.get("score", 0))
    signals = parsed.get("signals") or []
    if not isinstance(signals, list):
        signals = [str(signals)]
    return {
        "score": round(max(0, min(10, score)), 2),
        "signals": [str(signal)[:40] for signal in signals],
        "summary": str(parsed.get("summary", ""))[:220],
        "source": "openai_vision",
    }


def _merge_visual_results(local: dict[str, Any], openai_result: dict[str, Any]) -> dict[str, Any]:
    local_score = float(local.get("score", 0))
    openai_score = float(openai_result.get("score", 0))
    signals = [*local.get("signals", []), *openai_result.get("signals", [])]
    merged_score = max(local_score, openai_score) + min(local_score, openai_score) * 0.25
    return {
        **local,
        "score": round(max(0, min(10, merged_score)), 2),
        "signals": list(dict.fromkeys(signals)),
        "summary": openai_result.get("summary") or local.get("summary", ""),
        "openai": openai_result,
    }


def _apply_media_scores(
    candidate: ClipCandidate,
    audio: dict[str, Any],
    visual: dict[str, Any],
) -> None:
    audio_score = float(audio.get("score", 0))
    visual_score = float(visual.get("score", 0))
    media_boost = min(7.5, audio_score * 0.55 + visual_score * 0.8)
    candidate.heuristic_score = round(candidate.heuristic_score + media_boost, 3)
    candidate.metadata["audio"] = audio
    candidate.metadata["visual"] = visual
    candidate.metadata["media_boost"] = round(media_boost, 3)
    candidate.signals = list(
        dict.fromkeys(
            [
                *candidate.signals,
                *[str(signal) for signal in audio.get("signals", [])],
                *[str(signal) for signal in visual.get("signals", [])],
            ]
        )
    )
