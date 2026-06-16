from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class VideoAsset:
    path: Path
    title: str
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["path"] = str(self.path)
        return data


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str
    # Optional per-word timing ``{"start", "end", "word"}`` when the ASR backend
    # returns it. Empty when unavailable; downstream degrades to segment timing.
    words: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ClipCandidate:
    candidate_id: str
    start: float
    end: float
    text: str
    heuristic_score: float
    signals: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 3)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["duration"] = self.duration
        return data


@dataclass
class Highlight:
    start: float
    end: float
    title: str
    hook: str
    reason: str
    score: int
    source_candidate_id: str | None = None

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 3)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["duration"] = self.duration
        return data
