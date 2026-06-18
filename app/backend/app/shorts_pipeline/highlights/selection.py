"""Deterministic highlight selection.

Fuses the transcript signal (the LLM segmenter's score, carried on
``candidate.heuristic_score``) with the media signal (``media_boost`` already folded
into the same score by ``signal_analyzer``) and learned nudges, then keeps every clip
that clears the quality bar — up to a safety cap. No second LLM call, and no padding
with weak filler to hit a fixed count.
"""

from __future__ import annotations

import re

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.models import ClipCandidate, Highlight

_OVERLAP_REJECT = 0.5


def select_highlights(
    candidates: list[ClipCandidate],
    cfg: Settings = settings,
    max_clips: int | None = None,
) -> list[Highlight]:
    if not candidates:
        return []
    cap = max_clips or cfg.max_clips

    ranked = sorted(candidates, key=lambda candidate: candidate.heuristic_score, reverse=True)
    selected: list[Highlight] = []
    for candidate in ranked:
        if candidate.heuristic_score < cfg.clip_score_threshold:
            break  # sorted desc: nothing after this clears the bar
        if candidate.end - candidate.start <= 0:
            continue
        highlight = _to_highlight(candidate)
        if all(_overlap_ratio(highlight, existing) < _OVERLAP_REJECT for existing in selected):
            selected.append(highlight)
        if len(selected) >= cap:
            break

    # Never emit zero clips when usable candidates exist: keep the single best moment
    # rather than producing an empty result. This is a floor, not a fixed target.
    if not selected and ranked:
        selected.append(_to_highlight(ranked[0]))
    return selected


def _to_highlight(candidate: ClipCandidate) -> Highlight:
    draft = (candidate.metadata or {}).get("draft") or {}
    hook = draft.get("hook") or _make_hook(candidate.text)
    title = draft.get("title") or _make_dramatic_title(candidate.text, hook)
    reason = draft.get("reason") or "Điểm cao: có mâu thuẫn, cảm xúc mạnh hoặc đối thoại căng."
    raw_score = draft.get("score", candidate.heuristic_score)
    return Highlight(
        start=candidate.start,
        end=candidate.end,
        title=str(title).strip()[:62],
        hook=str(hook).strip()[:120],
        reason=str(reason).strip()[:220],
        score=int(round(max(1.0, min(10.0, float(raw_score))))),
        source_candidate_id=candidate.candidate_id or None,
    )


def _make_hook(text: str) -> str:
    sentence = re.split(r"(?<=[.!?])\s+", text.strip())[0]
    words = sentence.split()
    if len(words) > 16:
        sentence = " ".join(words[:16])
    return sentence or "Khoảnh khắc đáng chú ý"


def _make_dramatic_title(text: str, hook: str) -> str:
    lower = text.lower()
    rules = [
        ("ra khỏi nhà", "Bị đuổi khỏi nhà ngay trước mặt mọi người"),
        ("đuổi khỏi nhà", "Bị đuổi khỏi nhà ngay trước mặt mọi người"),
        ("vô ơn", "Bị mắng là vô ơn ngay giữa nhà"),
        ("thương hại", "Câu nói thương hại khiến mọi chuyện vỡ òa"),
        ("lo sợ", "Bà bắt đầu lo sợ cho tương lai của mình"),
        ("phản bội", "Màn phản bội khiến cả nhà chết lặng"),
        ("lừa dối", "Bị lật mặt vì một lời nói dối"),
        ("ngoại tình", "Bí mật ngoại tình bị kéo ra ánh sáng"),
        ("tát", "Cú tát làm cả nhà đứng hình"),
        ("đánh", "Cảnh đối đầu khiến mọi người sững lại"),
        ("cút", "Một câu nói khiến tình thân đổ vỡ"),
        ("đừng hòng", "Lời đe dọa khiến đối phương cứng họng"),
    ]
    for needle, title in rules:
        if needle in lower:
            return title[:62]
    if hook:
        return hook[:62]
    return "Cảnh căng thẳng khiến ai cũng muốn xem tiếp"


def _overlap_ratio(a: Highlight, b: Highlight) -> float:
    overlap = max(0, min(a.end, b.end) - max(a.start, b.start))
    return overlap / max(1, min(a.duration, b.duration))
