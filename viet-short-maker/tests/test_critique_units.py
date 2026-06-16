import json
from dataclasses import replace

from backend.app.config import settings
from backend.app.highlights import critique
from backend.app.models import Highlight, TranscriptSegment


class _FakeCompletions:
    def __init__(self, content: str):
        self._content = content

    def create(self, **kwargs):
        message = type("Msg", (), {"content": self._content})()
        choice = type("Choice", (), {"message": message})()
        return type("Resp", (), {"choices": [choice]})()


class _FakeClient:
    def __init__(self, content: str):
        self.chat = type("Chat", (), {"completions": _FakeCompletions(content)})()


def _transcript() -> list[TranscriptSegment]:
    text = "Bà ra khỏi nhà tui ngay. Cả nhà đứng nhìn. Sự thật bị phơi bày."
    return [TranscriptSegment(start=i * 5.0, end=i * 5.0 + 4.0, text=text) for i in range(40)]


def _highlights() -> list[Highlight]:
    return [
        Highlight(start=0.0, end=30.0, title="A", hook="hA", reason="r", score=8, source_candidate_id="c001"),
        Highlight(start=60.0, end=95.0, title="B", hook="hB", reason="r", score=7, source_candidate_id="c002"),
        Highlight(start=120.0, end=150.0, title="C", hook="hC", reason="r", score=6, source_candidate_id="c003"),
    ]


def _enabled_cfg():
    return replace(settings, openai_api_key="sk-test", critique_enabled=True)


def test_critique_applies_keep_adjust_drop(monkeypatch):
    content = json.dumps(
        [
            {"id": "c001", "verdict": "keep", "start": 0.0, "end": 30.0, "reason": "ok"},
            {"id": "c002", "verdict": "adjust", "start": 62.0, "end": 90.0, "reason": "tighten"},
            {"id": "c003", "verdict": "drop", "start": 0, "end": 0, "reason": "mid-scene"},
        ]
    )
    monkeypatch.setattr(critique, "create_openai_client", lambda cfg: _FakeClient(content))

    result = critique.critique_highlights(_highlights(), _transcript(), _enabled_cfg())

    assert [h.source_candidate_id for h in result] == ["c001", "c002"]  # c003 dropped
    keep, adjust = result
    assert (keep.start, keep.end) == (0.0, 30.0)  # unchanged
    assert (adjust.start, adjust.end) == (62.0, 90.0)  # boundaries replaced


def test_critique_keeps_clip_when_adjust_payload_invalid(monkeypatch):
    content = json.dumps([{"id": "c001", "verdict": "adjust", "start": 30.0, "end": 10.0}])
    monkeypatch.setattr(critique, "create_openai_client", lambda cfg: _FakeClient(content))

    result = critique.critique_highlights(_highlights()[:1], _transcript(), _enabled_cfg())

    assert (result[0].start, result[0].end) == (0.0, 30.0)  # invalid end<=start ignored


def test_critique_no_api_key_returns_unchanged():
    highlights = _highlights()
    cfg = replace(settings, openai_api_key=None, critique_enabled=True)
    assert critique.critique_highlights(highlights, _transcript(), cfg) == highlights


def test_critique_disabled_returns_unchanged():
    highlights = _highlights()
    cfg = replace(settings, openai_api_key="sk-test", critique_enabled=False)
    assert critique.critique_highlights(highlights, _transcript(), cfg) == highlights


def test_critique_failure_returns_unchanged(monkeypatch):
    def _boom(cfg):
        raise RuntimeError("network down")

    monkeypatch.setattr(critique, "create_openai_client", _boom)
    highlights = _highlights()

    result = critique.critique_highlights(highlights, _transcript(), _enabled_cfg())
    assert result == highlights  # degraded, did not crash
