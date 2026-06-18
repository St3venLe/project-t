"""Refine highlight cut points so clips don't start or end abruptly.

The LLM ranker decides *where* the setup beat and the cliffhanger are; this step
makes the cuts clean against real sentence timing:

- Build true sentences from word-level timing + punctuation when the ASR backend
  provides it, so a Whisper chunk that merged "threat. resolution" splits into two
  sentences and the cliffhanger end can land right after the threat.
- Snap the start to a sentence boundary (never open mid-word) — keeps the setup beat.
- Snap the end to the end of the sentence in progress — preserves the cliffhanger.
- Satisfy min/max length by moving the **start** (more or less lead-in), never the end.
- Add a little breathing-room padding, clamped to the available audio.
- Optionally nudge the cut onto a nearby visual scene change for a cleaner open/close.

Pure over timings (plus a best-effort ffmpeg scene probe); returns new ``Highlight``s.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.highlights.scene_cuts import detect_scene_cuts_in_window
from app.shorts_pipeline.models import Highlight, TranscriptSegment

_START_PAD = 0.15
_END_PAD = 0.25

# A silence gap larger than this between two sentences marks a scene / conversation
# boundary: we never extend a clip's start across it just to satisfy min length, so a
# clip can't open by pulling in unrelated earlier content.
_SCENE_GAP_SECONDS = 2.0

# A word ends a sentence when it carries terminal punctuation.
_SENTENCE_END = re.compile(r"[.!?…]+[\"'”’)\]]*$")


class Sentence(NamedTuple):
    """A sentence-sized timing unit; duck-types as ``.start`` / ``.end``."""

    start: float
    end: float
    text: str


def refine_boundaries(
    highlights: list[Highlight],
    transcript: list[TranscriptSegment],
    cfg: Settings = settings,
    source_video: Path | None = None,
) -> list[Highlight]:
    if not highlights or not transcript:
        return highlights

    sentences = build_sentences(transcript)
    if not sentences:
        return highlights
    last_end = max(sentence.end for sentence in sentences)

    refined: list[Highlight] = []
    for highlight in highlights:
        start = _snap_start(highlight.start, sentences)
        end = _snap_end(highlight.end, sentences)
        if end <= start:
            refined.append(highlight)
            continue
        adjusted_start = _enforce_length(start, end, sentences, cfg)
        if adjusted_start is None:
            # Too short to meet min length without crossing a scene boundary — a
            # self-contained clip can't be salvaged here, so drop it rather than
            # pad with unrelated earlier content.
            continue
        start = adjusted_start
        start, end = _apply_padding(start, end, last_end, cfg)
        start, end = _snap_to_scene_cuts(start, end, last_end, cfg, source_video)
        refined.append(replace(highlight, start=round(start, 3), end=round(end, 3)))
    return refined


def build_sentences(transcript: list[TranscriptSegment]) -> list[Sentence]:
    """Split word-timed segments into sentences; fall back to whole segments.

    When a segment has no word timing we keep it as a single unit, which reproduces
    the original segment-level snapping behavior exactly.
    """
    sentences: list[Sentence] = []
    for segment in sorted(transcript, key=lambda seg: seg.start):
        words = segment.words
        if not words:
            sentences.append(Sentence(segment.start, segment.end, segment.text))
            continue
        bucket: list[dict] = []
        for word in sorted(words, key=lambda item: item["start"]):
            bucket.append(word)
            if _SENTENCE_END.search(str(word.get("word", "")).strip()):
                sentences.append(_sentence_from_words(bucket))
                bucket = []
        if bucket:
            sentences.append(_sentence_from_words(bucket))
    sentences.sort(key=lambda sentence: sentence.start)
    return sentences


def _sentence_from_words(words: list[dict]) -> Sentence:
    start = float(words[0]["start"])
    end = max(float(word["end"]) for word in words)
    text = " ".join(str(word.get("word", "")).strip() for word in words).strip()
    return Sentence(start, end, text)


def _snap_start(value: float, units: list) -> float:
    """Latest sentence start at or before ``value`` (the sentence we open on)."""
    best = units[0].start
    for unit in units:
        if unit.start <= value:
            best = unit.start
        else:
            break
    return best


def _snap_end(value: float, units: list) -> float:
    """End on the sentence the cut lands in.

    - Inside a sentence: finish that sentence (keeps the line intact).
    - In the gap *after* a sentence: end on the line that just finished, rather than
      rolling forward — this preserves a cliffhanger when the next line would resolve
      it. (Only relevant with word-level sentences; whole-segment units rarely gap.)
    """
    prev_end: float | None = None
    for unit in units:
        if value < unit.start:
            return prev_end if prev_end is not None else unit.end
        if value <= unit.end:
            return unit.end
        prev_end = unit.end
    return units[-1].end


def _enforce_length(
    start: float,
    end: float,
    units: list,
    cfg: Settings,
) -> float | None:
    """Meet min/max by moving the start only, keeping the natural end fixed.

    Returns the new start, or ``None`` when the clip is shorter than ``min`` and the
    only way to reach it is to extend back across a scene/conversation boundary — the
    caller drops such clips instead of opening on unrelated content.
    """
    duration = end - start
    if duration < cfg.min_clip_seconds:
        target = end - cfg.min_clip_seconds  # start must be <= target for enough length
        floor = _scene_floor(start, units)  # earliest start reachable without crossing a gap
        within_scene = [unit.start for unit in units if floor <= unit.start <= target]
        return max(within_scene) if within_scene else None
    if duration > cfg.max_clip_seconds:
        target = end - cfg.max_clip_seconds  # start must be >= target to fit
        later = [unit.start for unit in units if target <= unit.start < end]
        return min(later) if later else start
    return start


def _scene_floor(start: float, units: list) -> float:
    """Earliest sentence start reachable from ``start`` without crossing a scene gap.

    Walks backward from the sentence at ``start``; stops at the first silence gap
    wider than ``_SCENE_GAP_SECONDS`` so extension stays inside the current scene.
    """
    index = 0
    for position, unit in enumerate(units):
        if unit.start <= start:
            index = position
        else:
            break
    floor = units[index].start
    for position in range(index, 0, -1):
        if units[position].start - units[position - 1].end > _SCENE_GAP_SECONDS:
            break
        floor = units[position - 1].start
    return floor


def _apply_padding(start: float, end: float, last_end: float, cfg: Settings) -> tuple[float, float]:
    start = max(0.0, start - _START_PAD)
    end = min(last_end, end + _END_PAD)
    if end - start > cfg.max_clip_seconds:
        start = end - cfg.max_clip_seconds
    return start, end


def _snap_to_scene_cuts(
    start: float,
    end: float,
    last_end: float,
    cfg: Settings,
    source_video: Path | None,
) -> tuple[float, float]:
    """Best-effort nudge of each cut onto a nearby visual scene change.

    Windowed (only the seconds around each boundary), so it stays cheap and degrades
    to a no-op when detection is disabled, unavailable, or finds nothing.
    """
    if not cfg.scene_snap_enabled or source_video is None:
        return start, end

    window = max(0.0, cfg.scene_snap_window)
    if window == 0:
        return start, end

    new_start = start
    start_cuts = detect_scene_cuts_in_window(
        source_video, max(0.0, start - window), start + window, cfg
    )
    # Prefer a cut at or just before the start so we open on a fresh shot without
    # clipping into the first words.
    before = [cut for cut in start_cuts if cut <= start]
    if before:
        new_start = max(before)
    elif start_cuts:
        new_start = min(start_cuts)

    new_end = end
    end_cuts = detect_scene_cuts_in_window(
        source_video, max(0.0, end - window), min(last_end, end + window), cfg
    )
    # Prefer a cut at or just after the end so the last frame is a clean shot change.
    after = [cut for cut in end_cuts if cut >= end]
    if after:
        new_end = min(after)
    elif end_cuts:
        new_end = max(end_cuts)

    if new_end - new_start < cfg.min_clip_seconds or new_end - new_start > cfg.max_clip_seconds:
        return start, end  # scene snap would violate length bounds; keep sentence cut
    return max(0.0, new_start), min(last_end, new_end)
