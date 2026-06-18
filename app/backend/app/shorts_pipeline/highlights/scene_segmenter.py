"""LLM-driven scene segmentation.

The segmenter reads the *full* word-timed transcript and proposes self-contained
drama moments with natural start/end boundaries — replacing the fixed-size sliding
windows for the primary path. It degrades to the heuristic candidate generator when
OpenAI is unavailable or fails, so the pipeline never crashes on this stage.

Media signals are *not* fused here (they are computed downstream, on the chosen
candidates, and fused at the deterministic selection step) to avoid a second
full-transcript LLM call.
"""

from __future__ import annotations

import json

from openai import APIStatusError, AuthenticationError

from app.shorts_pipeline.config import Settings, create_openai_client, settings
from app.shorts_pipeline.highlights.boundary import Sentence, build_sentences
from app.shorts_pipeline.highlights.candidate_generator import detect_signals, generate_candidates
from app.shorts_pipeline.highlights.prompts import (
    build_scene_segmentation_prompt,
    format_sentences_for_prompt,
)
from app.shorts_pipeline.models import ClipCandidate, TranscriptSegment
from app.shorts_pipeline.utils import parse_json_array, parse_json_object

# Char budget for one segmentation call; longer transcripts are split into
# sequential chunks with a small overlap so no scene is orphaned at a seam.
_MAX_BLOCK_CHARS = 24000
_CHUNK_OVERLAP_SENTENCES = 6


def segment_candidates(
    title: str,
    transcript: list[TranscriptSegment],
    cfg: Settings = settings,
    profile_context: str | None = None,
    max_clips: int | None = None,
) -> list[ClipCandidate]:
    if not transcript:
        return []
    max_clips = max_clips or cfg.max_clips

    if not cfg.openai_api_key:
        return generate_candidates(transcript, cfg)

    sentences = build_sentences(transcript)
    if not sentences:
        return generate_candidates(transcript, cfg)

    try:
        candidates = _segment_with_openai(title, sentences, cfg, profile_context, max_clips)
    except Exception as exc:  # noqa: BLE001 - degrade to heuristic path on any failure
        print(f"Scene segmenter failed, using heuristic candidates: {_summarize_error(exc)}")
        return generate_candidates(transcript, cfg)

    if not candidates:
        return generate_candidates(transcript, cfg)
    return candidates


def _segment_with_openai(
    title: str,
    sentences: list[Sentence],
    cfg: Settings,
    profile_context: str | None,
    max_clips: int,
) -> list[ClipCandidate]:
    client = create_openai_client(cfg)
    moments: list[dict] = []
    for chunk in _chunk_sentences(sentences):
        prompt = build_scene_segmentation_prompt(
            title, format_sentences_for_prompt(chunk), profile_context, max_clips
        )
        response = client.chat.completions.create(
            model=cfg.highlight_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        content = response.choices[0].message.content or "[]"
        moments.extend(_parse_moments(content))

    candidates = _moments_to_candidates(moments, sentences)
    candidates.sort(key=lambda candidate: candidate.heuristic_score, reverse=True)
    return _assign_ids(candidates)


def _parse_moments(content: str) -> list[dict]:
    """Parse the ``{"reasoning", "clips"}`` object form, falling back to a bare array.

    The hardened prompt requests an object so the model's chain-of-thought can't
    corrupt array parsing; older prompts / models that still emit a bare array keep
    working. ``reasoning`` is discarded.
    """
    try:
        obj = parse_json_object(content)
        if "clips" in obj:
            clips = obj["clips"]
            return clips if isinstance(clips, list) else []
    except (ValueError, json.JSONDecodeError):
        pass
    # No object form (or it grabbed an inner element of a bare array) → array fallback.
    return parse_json_array(content)


def _chunk_sentences(sentences: list[Sentence]) -> list[list[Sentence]]:
    """Single call when the transcript fits the budget; otherwise overlapping chunks."""
    total = sum(len(sentence.text) for sentence in sentences)
    if total <= _MAX_BLOCK_CHARS:
        return [sentences]

    chunks: list[list[Sentence]] = []
    current: list[Sentence] = []
    size = 0
    for sentence in sentences:
        current.append(sentence)
        size += len(sentence.text)
        if size >= _MAX_BLOCK_CHARS:
            chunks.append(current)
            current = current[-_CHUNK_OVERLAP_SENTENCES:]
            size = sum(len(item.text) for item in current)
    if current and current not in chunks:
        chunks.append(current)
    return chunks


def _moments_to_candidates(moments: list[dict], sentences: list[Sentence]) -> list[ClipCandidate]:
    candidates: list[ClipCandidate] = []
    for moment in moments:
        try:
            start = float(moment["start"])
            end = float(moment["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if end <= start:
            continue
        text = _text_between(sentences, start, end)
        if not text:
            continue
        score = _coerce_score(moment.get("score", 5))
        candidates.append(
            ClipCandidate(
                candidate_id="",
                start=start,
                end=end,
                text=text,
                heuristic_score=score,
                signals=detect_signals(text),
                metadata={
                    "source": "llm_segmenter",
                    "llm_score": score,
                    "draft": {
                        "title": str(moment.get("title", "")).strip(),
                        "hook": str(moment.get("hook", "")).strip(),
                        "reason": str(moment.get("reason", "")).strip(),
                        "score": score,
                    },
                },
            )
        )
    return candidates


def _text_between(sentences: list[Sentence], start: float, end: float) -> str:
    parts = [
        sentence.text.strip()
        for sentence in sentences
        if sentence.start < end and sentence.end > start
    ]
    return " ".join(part for part in parts if part).strip()


def _coerce_score(value: object) -> float:
    try:
        return max(1.0, min(10.0, float(value)))
    except (TypeError, ValueError):
        return 5.0


def _assign_ids(candidates: list[ClipCandidate]) -> list[ClipCandidate]:
    for index, candidate in enumerate(candidates):
        candidate.candidate_id = f"c{index + 1:03d}"
    return candidates


def _summarize_error(exc: Exception) -> str:
    if isinstance(exc, AuthenticationError):
        return (
            "OpenAI authentication failed. Check OPENAI_API_KEY"
            ", OPENAI_ORG_ID, and OPENAI_PROJECT_ID with: .venv/bin/python check_setup.py"
        )
    if isinstance(exc, APIStatusError):
        return f"OpenAI returned HTTP {exc.status_code}."
    return str(exc)
