from __future__ import annotations

import re
from pathlib import Path

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.highlights.candidate_generator import HIGH_RETENTION_WORDS
from app.shorts_pipeline.models import TranscriptSegment
from app.shorts_pipeline.utils import timestamp_to_ass

# Longest phrases first so multi-word triggers match before their sub-words.
_KEYWORDS = sorted(HIGH_RETENTION_WORDS, key=len, reverse=True)
_WHITE_ASS = "&H00FFFFFF&"


def build_caption_events(
    transcript: list[TranscriptSegment],
    clip_start: float,
    clip_end: float,
) -> list[tuple[float, float, str]]:
    clip_len = clip_end - clip_start
    events: list[tuple[float, float, str]] = []
    for segment in transcript:
        if segment.end < clip_start or segment.start > clip_end:
            continue
        if segment.words:
            events.extend(_word_timed_events(segment, clip_start, clip_len))
            continue
        # No word timing: distribute the segment's chunks evenly across its span.
        start = max(0, segment.start - clip_start)
        end = max(start + 0.4, min(clip_len, segment.end - clip_start))
        chunks = _split_caption_chunks(segment.text)
        chunk_duration = max(0.6, (end - start) / max(1, len(chunks)))
        for index, chunk in enumerate(chunks):
            chunk_start = min(end - 0.25, start + index * chunk_duration)
            chunk_end = min(end, chunk_start + chunk_duration)
            events.append((chunk_start, min(end, max(chunk_start + 0.4, chunk_end)), _wrap_caption(chunk)))
    return events


def _word_timed_events(
    segment: TranscriptSegment,
    clip_start: float,
    clip_len: float,
    max_chars: int = 34,
) -> list[tuple[float, float, str]]:
    """Caption chunks timed to actual word boundaries, clamped to the clip window."""
    events: list[tuple[float, float, str]] = []
    chunk_words: list[dict] = []

    def flush() -> None:
        if not chunk_words:
            return
        raw_start = float(chunk_words[0]["start"]) - clip_start
        raw_end = float(chunk_words[-1]["end"]) - clip_start
        start = max(0.0, min(clip_len - 0.4, raw_start))
        end = max(start + 0.4, min(clip_len, raw_end))
        text = " ".join(str(word.get("word", "")).strip() for word in chunk_words)
        events.append((start, end, _wrap_caption(text)))

    for word in segment.words:
        proposed = " ".join([*(str(w.get("word", "")).strip() for w in chunk_words), str(word.get("word", "")).strip()])
        if len(proposed) > max_chars and chunk_words:
            flush()
            chunk_words = [word]
        else:
            chunk_words.append(word)
    flush()
    return events


def write_ass_captions(
    transcript: list[TranscriptSegment],
    clip_start: float,
    clip_end: float,
    output_path: Path,
    cfg: Settings = settings,
) -> Path:
    accent = _hex_to_ass_bgr(cfg.render_accent_color)
    lines = []
    for start, end, text in build_caption_events(transcript, clip_start, clip_end):
        styled = _highlight_keywords(text, accent)
        lines.append(
            f"Dialogue: 0,{timestamp_to_ass(start)},{timestamp_to_ass(end)},Default,,0,0,0,,{styled}"
        )

    fontsize = cfg.render_caption_fontsize
    ass = f"""[Script Info]
Title: Viet Short Maker Captions
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{cfg.caption_font},{fontsize},{_WHITE_ASS},&H000000FF,&H00101010,&H64000000,-1,0,0,0,100,100,1,0,1,4,2,2,80,80,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
{chr(10).join(lines)}
"""
    output_path.write_text(ass, encoding="utf-8")
    return output_path


def _hex_to_ass_bgr(hex_color: str) -> str:
    """#RRGGBB (or 0xRRGGBB) -> ASS &HBBGGRR& override colour."""
    clean = hex_color.strip()
    if clean.startswith("0x"):
        clean = "#" + clean[2:]
    if not clean.startswith("#") or len(clean) != 7:
        return "&H5FF0D7&"  # default accent
    red, green, blue = clean[1:3], clean[3:5], clean[5:7]
    return f"&H{blue}{green}{red}&".upper()


def _highlight_keywords(text: str, accent_ass: str) -> str:
    """Wrap drama keywords in the accent colour, per line so tags never span \\N."""
    parts = text.split(r"\N")
    return r"\N".join(_highlight_line(part, accent_ass) for part in parts)


def _highlight_line(line: str, accent_ass: str) -> str:
    for keyword in _KEYWORDS:
        pattern = re.compile(rf"\b({re.escape(keyword)})\b", re.IGNORECASE | re.UNICODE)
        if pattern.search(line):
            line = pattern.sub(
                lambda match: f"{{\\1c{accent_ass}}}{match.group(1)}{{\\1c{_WHITE_ASS}}}",
                line,
                count=1,
            )
    return line


def _wrap_caption(text: str, max_chars: int = 18) -> str:
    clean = _clean_caption_text(text)
    words = clean.split()
    lines: list[str] = []
    line: list[str] = []
    for word in words:
        proposed = " ".join([*line, word])
        if len(proposed) > max_chars and line:
            lines.append(" ".join(line))
            line = [word]
        else:
            line.append(word)
    if line:
        lines.append(" ".join(line))
    return r"\N".join(lines[:2])


def _split_caption_chunks(text: str, max_chars: int = 34) -> list[str]:
    clean = _clean_caption_text(text)
    words = clean.split()
    chunks: list[str] = []
    chunk: list[str] = []
    for word in words:
        proposed = " ".join([*chunk, word])
        if len(proposed) > max_chars and chunk:
            chunks.append(" ".join(chunk))
            chunk = [word]
        else:
            chunk.append(word)
    if chunk:
        chunks.append(" ".join(chunk))
    return chunks or [clean]


def _clean_caption_text(text: str) -> str:
    clean = re.sub(r"\s+", " ", text.strip())
    return clean.replace("{", "").replace("}", "")
