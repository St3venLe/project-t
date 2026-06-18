from __future__ import annotations

import math

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.learning.signals import LearnedSignals, load_learned_signals
from app.shorts_pipeline.models import ClipCandidate, TranscriptSegment

# Bounds so learned feedback nudges, never dominates, the base heuristics.
_MAX_LEARNED_BONUS = 4.0
_MAX_LEARNED_PENALTY = 3.0

# Window padding so the ranker sees a setup beat before the peak and a beat or two
# after it, instead of a window that starts/ends exactly on the high-signal line.
LEAD_IN_SECONDS = 8.0
LEAD_OUT_SECONDS = 4.0

# Anchor candidate windows on dramatic beats (down to _BEAT_MIN_GAP apart) while
# keeping a coarse coverage stride so quiet regions still produce candidates.
_COVERAGE_STRIDE_SECONDS = 18.0
_BEAT_MIN_GAP_SECONDS = 8.0


SIGNAL_WORDS = {
    "conflict": [
        "sai lầm", "tranh cãi", "vấn đề", "khủng hoảng", "áp lực", "thất bại",
        "bị chửi", "bị ghét", "phản đối", "cãi nhau", "đau", "sốc",
        "ra khỏi nhà", "đuổi khỏi nhà", "cút", "đánh", "tát", "mắng",
        "chửi", "hỗn láo", "vô ơn", "phản bội", "lừa dối", "ngoại tình",
        "ghen", "dằn mặt", "đe dọa", "không tha", "đừng hòng", "thương hại",
        "bắt đầu lo sợ", "tương lai", "ân nhân", "bà phản", "bà phấn",
    ],
    "emotion": [
        "sợ", "buồn", "vui", "hối hận", "tự hào", "xấu hổ", "cô đơn",
        "tức", "tức giận", "khóc", "mệt", "nản", "hy vọng", "biết ơn",
        "lo lắng", "lo sợ", "uất ức", "đau lòng", "bẽ mặt", "nhục nhã",
    ],
    "money_status": [
        "tiền", "giàu", "nghèo", "lương", "đầu tư", "kinh doanh", "startup",
        "nợ", "phá sản", "thu nhập", "tự do tài chính",
    ],
    "strong_opinion": [
        "tôi nghĩ", "mình nghĩ", "sự thật", "nói thẳng", "thật ra",
        "không ai nói", "rất nhiều người", "đừng", "phải", "không nên",
        "ngay lập tức", "khỏi nhà", "không có quyền", "không xứng đáng",
    ],
    "story": [
        "ngày xưa", "lúc đó", "sau đó", "cuối cùng", "một lần", "câu chuyện",
        "khi tôi", "khi mình", "hồi đó",
    ],
    "drama_dialogue": [
        "bà", "ông", "cô", "cậu", "mợ", "con", "mày", "tao", "anh", "em",
        "gia đình", "nhà này", "bàn thân", "bản thân", "tui", "tôi",
    ],
}

# Words that mark a dramatic beat worth anchoring a candidate window on.
_BEAT_WORDS = (
    set(SIGNAL_WORDS["conflict"]) | set(SIGNAL_WORDS["emotion"])
)

HIGH_RETENTION_WORDS = {
    "ra khỏi nhà",
    "đuổi khỏi nhà",
    "cút",
    "tát",
    "đánh",
    "vô ơn",
    "phản bội",
    "lừa dối",
    "ngoại tình",
    "đừng hòng",
    "thương hại",
    "ngay lập tức",
    "lo sợ",
    "bắt đầu lo sợ",
}


def generate_candidates(
    segments: list[TranscriptSegment],
    cfg: Settings = settings,
    max_candidates: int = 28,
) -> list[ClipCandidate]:
    if not segments:
        return []

    learned = load_learned_signals(cfg)
    candidates: list[ClipCandidate] = []
    start_indexes = _select_start_indexes(segments)

    for idx, start_index in enumerate(start_indexes):
        core_start = segments[start_index].start
        end_index = start_index
        while end_index < len(segments) and segments[end_index].end - core_start < cfg.target_clip_seconds:
            end_index += 1

        if end_index >= len(segments):
            end_index = len(segments) - 1

        # Lead-in: step back to include a setup beat so the clip isn't a cold open.
        lead_index = start_index
        while lead_index > 0 and core_start - segments[lead_index - 1].start <= LEAD_IN_SECONDS:
            lead_index -= 1

        # Lead-out: include a beat or two past the peak so the ranker can choose a
        # cliffhanger end instead of the last available line.
        while (
            end_index + 1 < len(segments)
            and segments[end_index + 1].end - core_start <= cfg.target_clip_seconds + LEAD_OUT_SECONDS
        ):
            end_index += 1

        start_time = segments[lead_index].start
        end_time = min(segments[end_index].end, start_time + cfg.max_clip_seconds)
        if end_time - start_time < cfg.min_clip_seconds:
            continue

        window_segments = [
            segment
            for segment in segments[lead_index : end_index + 1]
            if segment.start < end_time
        ]
        text = " ".join(segment.text.strip() for segment in window_segments).strip()
        if len(text) < 120:
            continue

        signals = detect_signals(text)
        score = score_candidate(text, end_time - start_time, signals, learned)
        candidates.append(
            ClipCandidate(
                candidate_id=f"c{idx + 1:03d}",
                start=start_time,
                end=end_time,
                text=text,
                heuristic_score=score,
                signals=signals,
            )
        )

    candidates.sort(key=lambda candidate: candidate.heuristic_score, reverse=True)
    return _dedupe_overlaps(candidates)[:max_candidates]


def detect_signals(text: str) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    for signal, words in SIGNAL_WORDS.items():
        if any(word in lower for word in words):
            found.append(signal)
    if "?" in text or "tại sao" in lower or "vì sao" in lower:
        found.append("question")
    if "!" in text:
        found.append("emphasis")
    return found


def score_candidate(
    text: str,
    duration: float,
    signals: list[str],
    learned: LearnedSignals | None = None,
) -> float:
    """Heuristic-fallback drama score. No fixed-length bias — clip length is driven by
    narrative structure (the LLM segmenter), not by proximity to a target duration."""
    lower = text.lower()
    signal_score = len(set(signals)) * 1.8
    conflict_score = sum(2.1 for word in HIGH_RETENTION_WORDS if word in lower)
    early_text = " ".join(text.split()[:70]).lower()
    early_conflict_bonus = 3.0 if any(word in early_text for word in HIGH_RETENTION_WORDS) else 0
    quote_energy_bonus = min(2.5, sum(lower.count(word) for word in ["bà", "cô", "anh", "em", "con"]) * 0.25)
    density_score = min(3, len(text.split()) / max(duration, 1) * 1.8)
    ending_score = 1.2 if text.strip().endswith((".", "!", "?")) else 0
    return round(
        signal_score
        + conflict_score
        + early_conflict_bonus
        + quote_energy_bonus
        + density_score
        + ending_score
        + _learned_adjustment(lower, signals, learned),
        3,
    )


def _learned_adjustment(lower: str, signals: list[str], learned: LearnedSignals | None) -> float:
    """Bounded nudge from supervised feedback; 0.0 when nothing has been learned."""
    if not learned or learned.is_empty:
        return 0.0
    bonus = sum(weight for phrase, weight in learned.good_phrases.items() if phrase in lower)
    penalty = sum(weight for phrase, weight in learned.bad_phrases.items() if phrase in lower)
    signal_bonus = sum(learned.signal_weights.get(signal, 0.0) for signal in set(signals))
    adjustment = bonus - penalty + signal_bonus
    return max(-_MAX_LEARNED_PENALTY, min(_MAX_LEARNED_BONUS, adjustment))


def _select_start_indexes(segments: list[TranscriptSegment]) -> list[int]:
    """Anchor windows on dramatic beats, with a coverage stride for quiet stretches.

    A beat segment (conflict/emotion words) opens a window as long as it's at least
    ``_BEAT_MIN_GAP_SECONDS`` past the last anchor; quiet regions still get an anchor
    every ``_COVERAGE_STRIDE_SECONDS`` so nothing is left uncovered.
    """
    indexes: list[int] = []
    last_start = -math.inf
    for index, segment in enumerate(segments):
        gap = segment.start - last_start
        is_beat = _is_beat(segment.text)
        if (is_beat and gap >= _BEAT_MIN_GAP_SECONDS) or gap >= _COVERAGE_STRIDE_SECONDS:
            indexes.append(index)
            last_start = segment.start
    return indexes


def _is_beat(text: str) -> bool:
    lower = text.lower()
    return any(word in lower for word in _BEAT_WORDS)


def _dedupe_overlaps(candidates: list[ClipCandidate]) -> list[ClipCandidate]:
    selected: list[ClipCandidate] = []
    for candidate in candidates:
        if all(_overlap_ratio(candidate, existing) < 0.45 for existing in selected):
            selected.append(candidate)
    return selected


def _overlap_ratio(a: ClipCandidate, b: ClipCandidate) -> float:
    overlap = max(0, min(a.end, b.end) - max(a.start, b.start))
    return overlap / max(1, min(a.duration, b.duration))
