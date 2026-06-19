"""Agentic critique / repair of already-selected highlights.

A stronger critic model re-audits each *selected* clip against the hard boundary
rules (no mid-conversation start, no mid-sentence end, self-contained) and either
keeps it, tightens its start/end onto real sentence boundaries, or drops it.

Best-effort and cost-gated: a single call to ``cfg.critic_model`` covering only the
shortlist. Without an API key, with ``critique_enabled=false``, or on any failure it
returns the highlights unchanged — it never crashes a run that already has clips. The
deterministic ``refine_boundaries`` step downstream re-snaps any adjusted cut onto
sentence/scene boundaries, so the critic only needs to propose approximate fixes.
"""

from __future__ import annotations

from dataclasses import replace

from app.shorts_pipeline.config import Settings, create_openai_client, settings
from app.shorts_pipeline.highlights.boundary import Sentence, build_sentences
from app.shorts_pipeline.highlights.prompts import build_critique_prompt
from app.shorts_pipeline.models import Highlight, TranscriptSegment
from app.shorts_pipeline.utils import parse_json_array, seconds_to_timestamp

# Seconds of surrounding transcript shown on each side of a clip so the critic can
# propose precise, sentence-aligned boundary fixes without seeing the whole episode.
_CONTEXT_WINDOW_SECONDS = 10.0


def critique_highlights(
    highlights: list[Highlight],
    transcript: list[TranscriptSegment],
    cfg: Settings = settings,
    profile_context: str | None = None,
    title: str = "",
) -> list[Highlight]:
    """Audit and repair the selected clips; degrade to the input on any failure."""
    if not highlights or not transcript:
        return highlights
    if not cfg.critique_enabled or not cfg.openai_api_key:
        return highlights

    sentences = build_sentences(transcript)
    if not sentences:
        return highlights

    try:
        verdicts = _request_critique(title, highlights, sentences, cfg, profile_context)
    except Exception as exc:  # noqa: BLE001 - critique is best-effort, clips already exist
        print(f"Critique skipped ({exc}); highlights returned unchanged.")
        return highlights

    return _apply_verdicts(highlights, verdicts)


def _request_critique(
    title: str,
    highlights: list[Highlight],
    sentences: list[Sentence],
    cfg: Settings,
    profile_context: str | None,
) -> dict[str, dict]:
    client = create_openai_client(cfg)
    clips_block = _build_clips_block(highlights, sentences)
    prompt = build_critique_prompt(title, clips_block, profile_context)
    response = client.chat.completions.create(
        model=cfg.critic_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
    )
    content = response.choices[0].message.content or "[]"
    verdicts: dict[str, dict] = {}
    for item in parse_json_array(content):
        clip_id = str(item.get("id", "")).strip()
        if clip_id:
            verdicts[clip_id] = item
    return verdicts


def _build_clips_block(highlights: list[Highlight], sentences: list[Sentence]) -> str:
    blocks: list[str] = []
    for index, highlight in enumerate(highlights):
        clip_id = _clip_id(highlight, index)
        window = _window_sentences(highlight, sentences)
        lines = [
            f"[id={clip_id}] start={highlight.start:.1f}s end={highlight.end:.1f}s "
            f"(tiêu đề: {highlight.title})",
            "Câu thoại quanh đoạn (start/end phải rơi đúng một mốc [giây] dưới đây):",
        ]
        for sentence in window:
            text = " ".join(str(sentence.text).split())
            lines.append(
                f"[{sentence.start:.1f}s | {seconds_to_timestamp(sentence.start)}] {text}"
            )
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _window_sentences(highlight: Highlight, sentences: list[Sentence]) -> list[Sentence]:
    low = highlight.start - _CONTEXT_WINDOW_SECONDS
    high = highlight.end + _CONTEXT_WINDOW_SECONDS
    return [s for s in sentences if s.end >= low and s.start <= high]


def _apply_verdicts(highlights: list[Highlight], verdicts: dict[str, dict]) -> list[Highlight]:
    result: list[Highlight] = []
    for index, highlight in enumerate(highlights):
        verdict = verdicts.get(_clip_id(highlight, index))
        if verdict is None:
            result.append(highlight)  # critic said nothing about this clip → keep it
            continue
        decision = str(verdict.get("verdict", "keep")).strip().lower()
        if decision == "drop":
            continue
        if decision == "adjust":
            adjusted = _adjusted(highlight, verdict)
            if adjusted is not None:
                result.append(adjusted)
                continue
        result.append(highlight)
    return result


def _adjusted(highlight: Highlight, verdict: dict) -> Highlight | None:
    try:
        start = float(verdict["start"])
        end = float(verdict["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if end <= start:
        return None
    return replace(highlight, start=round(start, 3), end=round(end, 3))


def _clip_id(highlight: Highlight, index: int) -> str:
    return highlight.source_candidate_id or f"idx{index}"
