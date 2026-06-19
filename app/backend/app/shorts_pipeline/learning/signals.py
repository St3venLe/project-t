"""Learned selection signals read back into candidate scoring.

Kept free of any ``candidate_generator`` import so the generator can import this
without a cycle. Values are produced by :mod:`app.shorts_pipeline.learning.feedback`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.shorts_pipeline.config import Settings, settings
from app.shorts_pipeline.learning import knowledge_store as ks


@dataclass(frozen=True)
class LearnedSignals:
    good_phrases: dict[str, float] = field(default_factory=dict)
    bad_phrases: dict[str, float] = field(default_factory=dict)
    signal_weights: dict[str, float] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return not (self.good_phrases or self.bad_phrases or self.signal_weights)


EMPTY_LEARNED = LearnedSignals()


def load_learned_signals(cfg: Settings = settings) -> LearnedSignals:
    if not cfg.learning_enabled:
        return EMPTY_LEARNED
    try:
        record = ks.recall_global(cfg)
    except Exception as exc:  # noqa: BLE001 - learned nudges are optional
        print(f"Could not load learned signals ({exc}); using base heuristics only.")
        return EMPTY_LEARNED
    return LearnedSignals(
        good_phrases={str(k): float(v) for k, v in (record.get("good_phrases") or {}).items()},
        bad_phrases={str(k): float(v) for k, v in (record.get("bad_phrases") or {}).items()},
        signal_weights={str(k): float(v) for k, v in (record.get("signal_weights") or {}).items()},
    )
