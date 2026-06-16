import json
from dataclasses import replace

from backend.app.config import settings
from backend.app.highlights import scene_segmenter
from backend.app.models import TranscriptSegment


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


def _drama_segments() -> list[TranscriptSegment]:
    text = (
        "Bà ra khỏi nhà tui ngay lập tức. Cả nhà đứng nhìn căng thẳng. "
        "Sự thật phản bội cuối cùng cũng bị phơi bày trước mặt mọi người."
    )
    return [TranscriptSegment(start=i * 5.0, end=i * 5.0 + 4.0, text=text) for i in range(20)]


def test_segment_parses_llm_moments_into_natural_candidates(monkeypatch):
    content = json.dumps(
        [
            {"start": 0.0, "end": 30.0, "title": "T1", "hook": "H1", "reason": "R1", "score": 9},
            {"start": 40.0, "end": 80.0, "title": "T2", "hook": "H2", "reason": "R2", "score": 7},
        ]
    )
    monkeypatch.setattr(scene_segmenter, "create_openai_client", lambda cfg: _FakeClient(content))
    cfg = replace(settings, openai_api_key="sk-test")

    candidates = scene_segmenter.segment_candidates("Phim", _drama_segments(), cfg)

    assert [c.candidate_id for c in candidates] == ["c001", "c002"]  # ids assigned, sorted by score
    assert candidates[0].heuristic_score == 9
    assert candidates[0].metadata["draft"]["title"] == "T1"
    assert candidates[0].text  # transcript text pulled from the chosen window


def test_segment_parses_object_with_clips(monkeypatch):
    content = json.dumps(
        {
            "reasoning": "một cảnh đối đầu căng thẳng",
            "clips": [
                {"start": 0.0, "end": 30.0, "title": "T1", "hook": "H1", "reason": "R1", "score": 9},
            ],
        }
    )
    monkeypatch.setattr(scene_segmenter, "create_openai_client", lambda cfg: _FakeClient(content))
    cfg = replace(settings, openai_api_key="sk-test")

    candidates = scene_segmenter.segment_candidates("Phim", _drama_segments(), cfg)

    assert [c.candidate_id for c in candidates] == ["c001"]
    assert candidates[0].metadata["draft"]["title"] == "T1"


def test_segment_backward_compatible_with_bare_array(monkeypatch):
    content = json.dumps(
        [{"start": 0.0, "end": 30.0, "title": "Legacy", "hook": "H", "reason": "R", "score": 8}]
    )
    monkeypatch.setattr(scene_segmenter, "create_openai_client", lambda cfg: _FakeClient(content))
    cfg = replace(settings, openai_api_key="sk-test")

    candidates = scene_segmenter.segment_candidates("Phim", _drama_segments(), cfg)

    assert candidates[0].metadata["draft"]["title"] == "Legacy"


def test_segment_falls_back_to_heuristics_without_api_key():
    cfg = replace(settings, openai_api_key=None)
    candidates = scene_segmenter.segment_candidates("Phim", _drama_segments(), cfg)
    assert candidates  # heuristic generate_candidates ran instead


def test_segment_falls_back_when_llm_errors(monkeypatch):
    def _boom(cfg):
        raise RuntimeError("network down")

    monkeypatch.setattr(scene_segmenter, "create_openai_client", _boom)
    cfg = replace(settings, openai_api_key="sk-test")

    candidates = scene_segmenter.segment_candidates("Phim", _drama_segments(), cfg)
    assert candidates  # degraded to the heuristic path, did not crash
