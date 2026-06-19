from __future__ import annotations

from app.shorts_pipeline.models import Highlight


def timestamp_overlap_score(predicted: Highlight, expected_start: float, expected_end: float) -> float:
    overlap = max(0, min(predicted.end, expected_end) - max(predicted.start, expected_start))
    union = max(predicted.end, expected_end) - min(predicted.start, expected_start)
    return round(overlap / union, 4) if union > 0 else 0.0

