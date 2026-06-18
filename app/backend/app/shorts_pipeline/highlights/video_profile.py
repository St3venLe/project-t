"""Per-video context profiling.

Derives *what a movie is about* from its metadata plus a cheap sample transcript,
and turns that into two things the rest of the pipeline adapts to:

- ``asr_prompt`` — a short Vietnamese priming string for the full transcription pass
  so Whisper spells the right character names / channel / drama vocabulary.
- ``ranker_context`` — a "BỐI CẢNH PHIM" block injected into the ranking prompt so
  titles, hooks, and picks fit this specific movie.

Degrades gracefully: with no OpenAI key or any failure it falls back to a generic
Vietnamese-drama base (optionally enriched by recalled cross-video knowledge) and
never raises.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from app.shorts_pipeline.config import Settings, create_openai_client, settings
from app.shorts_pipeline.models import TranscriptSegment, VideoAsset

# Neutral Vietnamese-drama priming with no show-specific names. This replaces the
# old hardcoded "bà Phấn, THVL" string as the universal fallback base.
GENERIC_ASR_BASE = (
    "Phim truyền hình Việt Nam, đối thoại gia đình, cảm xúc, mâu thuẫn, tranh cãi."
)

_MAX_ASR_PROMPT_CHARS = 220
_MAX_SAMPLE_CHARS = 3000
_MAX_CHARACTERS = 10


@dataclass
class VideoProfile:
    characters: list[str] = field(default_factory=list)
    setting: str = ""
    channel: str | None = None
    keywords: list[str] = field(default_factory=list)
    asr_prompt: str = GENERIC_ASR_BASE
    ranker_context: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_video_profile(
    video: VideoAsset,
    sample_segments: list[TranscriptSegment],
    cfg: Settings = settings,
    recalled: dict[str, Any] | None = None,
) -> VideoProfile:
    """Build a :class:`VideoProfile` for ``video``.

    ``recalled`` carries cross-video knowledge (Phase 2) with optional keys
    ``characters``, ``keywords``, ``setting``, ``channel``. It is merged with
    anything the LLM extracts so a known series is primed instantly.
    """
    recalled = recalled or {}
    base = cfg.asr_prompt or GENERIC_ASR_BASE
    channel = video.metadata.get("channel") or recalled.get("channel")

    seed_characters = list(recalled.get("characters") or [])
    seed_keywords = list(recalled.get("keywords") or [])
    seed_setting = str(recalled.get("setting") or "")

    extracted: dict[str, Any] = {}
    if cfg.openai_api_key:
        try:
            extracted = _extract_with_llm(video, sample_segments, cfg)
        except Exception as exc:  # noqa: BLE001 - never break the run on profiling
            print(f"Video profiling failed, using fallback context: {exc}")

    characters = _dedupe_keep_order(seed_characters + list(extracted.get("characters") or []))[
        :_MAX_CHARACTERS
    ]
    keywords = _dedupe_keep_order(seed_keywords + list(extracted.get("keywords") or []))
    setting = str(extracted.get("setting") or seed_setting).strip()
    channel = _first_nonempty(extracted.get("channel_terms")) or channel

    return VideoProfile(
        characters=characters,
        setting=setting,
        channel=channel,
        keywords=keywords,
        asr_prompt=_compose_asr_prompt(base, characters, keywords, channel),
        ranker_context=_compose_ranker_context(characters, setting, channel, keywords),
    )


def _extract_with_llm(
    video: VideoAsset,
    sample_segments: list[TranscriptSegment],
    cfg: Settings,
) -> dict[str, Any]:
    sample_text = " ".join(segment.text.strip() for segment in sample_segments).strip()
    prompt = _build_profile_prompt(
        title=video.title,
        channel=video.metadata.get("channel") or "",
        description=str(video.metadata.get("description") or "")[:1500],
        sample_text=sample_text[:_MAX_SAMPLE_CHARS],
    )
    client = create_openai_client(cfg)
    response = client.chat.completions.create(
        model=cfg.highlight_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    content = response.choices[0].message.content or "{}"
    return _parse_json_object(content)


def _build_profile_prompt(title: str, channel: str, description: str, sample_text: str) -> str:
    return f"""Bạn phân tích metadata và một đoạn transcript mẫu của một video phim/drama tiếng Việt để tạo hồ sơ ngữ cảnh.

Trả về DUY NHẤT một JSON object hợp lệ, không markdown, không giải thích, với các khóa:
- characters: mảng tên nhân vật/người xuất hiện (tên riêng tiếng Việt), tối đa 10, có thể rỗng
- setting: một câu ngắn mô tả bối cảnh và thể loại
- channel_terms: mảng tên kênh/thương hiệu (vd THVL), có thể rỗng
- keywords: mảng 4-8 từ khoá drama đặc trưng thực sự xuất hiện trong nội dung

Chỉ dựa vào dữ kiện dưới đây, không bịa tên không có căn cứ.

Tiêu đề: {title}
Kênh: {channel}
Mô tả: {description}
Transcript mẫu: {sample_text}
"""


def _parse_json_object(content: str) -> dict[str, Any]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Profile response must be a JSON object.")
    return parsed


def _compose_asr_prompt(
    base: str,
    characters: list[str],
    keywords: list[str],
    channel: str | None,
) -> str:
    parts = [base.rstrip(". ") + "."]
    if characters:
        parts.append("Nhân vật: " + ", ".join(characters[:8]) + ".")
    if channel:
        parts.append("Kênh: " + channel + ".")
    if keywords:
        parts.append("Từ khoá: " + ", ".join(keywords[:8]) + ".")
    prompt = " ".join(parts)
    if len(prompt) <= _MAX_ASR_PROMPT_CHARS:
        return prompt
    return prompt[:_MAX_ASR_PROMPT_CHARS].rsplit(" ", 1)[0]


def _compose_ranker_context(
    characters: list[str],
    setting: str,
    channel: str | None,
    keywords: list[str],
) -> str:
    lines: list[str] = []
    if characters:
        lines.append("- Nhân vật: " + ", ".join(characters[:8]))
    if setting:
        lines.append("- Bối cảnh: " + setting)
    if channel:
        lines.append("- Kênh: " + channel)
    if keywords:
        lines.append("- Từ khoá nổi bật: " + ", ".join(keywords[:8]))
    if not lines:
        return ""
    return "BỐI CẢNH PHIM (dùng để đặt title/hook chính xác, không bịa):\n" + "\n".join(lines)


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = str(item).strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def _first_nonempty(values: Any) -> str | None:
    if not isinstance(values, list):
        return None
    for value in values:
        cleaned = str(value).strip()
        if cleaned:
            return cleaned
    return None
