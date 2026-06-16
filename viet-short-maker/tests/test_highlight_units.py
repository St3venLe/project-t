from dataclasses import replace
from pathlib import Path

from backend.app.config import settings
from backend.app.highlights import signal_analyzer
from backend.app.highlights.candidate_generator import generate_candidates
from backend.app.highlights.selection import select_highlights
from backend.app.models import ClipCandidate, TranscriptSegment


def _candidate(cid: str, start: float, end: float, score: float) -> ClipCandidate:
    return ClipCandidate(
        candidate_id=cid,
        start=start,
        end=end,
        text="Bà ra khỏi nhà tui ngay lập tức. Cả nhà đứng nhìn căng thẳng.",
        heuristic_score=score,
        signals=["argument"],
    )


def test_select_keeps_above_threshold_and_caps():
    cfg = replace(settings, clip_score_threshold=6.0, max_clips=2)
    candidates = [
        _candidate("c001", 0, 40, 9.0),
        _candidate("c002", 60, 100, 7.0),
        _candidate("c003", 120, 160, 6.5),  # would qualify, but cap is 2
        _candidate("c004", 200, 240, 3.0),  # below bar, never padded in
    ]
    highlights = select_highlights(candidates, cfg)
    assert [h.source_candidate_id for h in highlights] == ["c001", "c002"]


def test_select_does_not_pad_below_threshold():
    cfg = replace(settings, clip_score_threshold=6.0, max_clips=12)
    candidates = [_candidate("c001", 0, 40, 8.0), _candidate("c002", 60, 100, 2.0)]
    highlights = select_highlights(candidates, cfg)
    assert len(highlights) == 1  # the weak clip is not added just to hit a number


def test_select_floor_keeps_best_when_none_clear_bar():
    cfg = replace(settings, clip_score_threshold=6.0, max_clips=12)
    candidates = [_candidate("c001", 0, 40, 4.0), _candidate("c002", 60, 100, 3.0)]
    highlights = select_highlights(candidates, cfg)
    assert len(highlights) == 1  # never empty when candidates exist
    assert highlights[0].source_candidate_id == "c001"  # the best available


def test_select_uses_llm_draft_title_hook_score():
    cfg = replace(settings, clip_score_threshold=6.0)
    candidate = ClipCandidate(
        candidate_id="c001",
        start=0,
        end=40,
        text="Một câu chuyện căng thẳng trong gia đình.",
        heuristic_score=9.0,
        metadata={"draft": {"title": "Tiêu đề LLM", "hook": "Hook LLM", "reason": "Lý do", "score": 9}},
    )
    (highlight,) = select_highlights([candidate], cfg)
    assert highlight.title == "Tiêu đề LLM"
    assert highlight.hook == "Hook LLM"
    assert highlight.score == 9


def test_candidate_generation_and_heuristic_selection_fallback():
    text = (
        "Lúc đó mình mắc một sai lầm rất lớn trong kinh doanh. "
        "Mình nghĩ ai cũng nên biết chuyện này vì nó làm mình mất rất nhiều tiền. "
        "Sau đó mình nhận ra sự thật là không ai cứu mình ngoài chính mình. "
    )
    segments = [TranscriptSegment(start=i * 3.0, end=i * 3.0 + 2.5, text=text) for i in range(40)]

    candidates = generate_candidates(segments)
    assert candidates
    assert candidates[0].signals

    highlights = select_highlights(candidates, replace(settings, openai_api_key=None))
    assert highlights
    assert all(highlight.hook for highlight in highlights)


def test_media_signal_enrichment_boosts_dramatic_candidates(monkeypatch, tmp_path):
    candidates = [
        ClipCandidate(
            candidate_id="calm",
            start=0,
            end=40,
            text="Hai người nói chuyện bình thường trong nhà.",
            heuristic_score=4,
            signals=["dialogue"],
        ),
        ClipCandidate(
            candidate_id="fight",
            start=45,
            end=95,
            text="Bà ra khỏi nhà tui ngay lập tức. Cả nhà đứng nhìn căng thẳng.",
            heuristic_score=4,
            signals=["argument"],
        ),
    ]

    def fake_audio(source_video, candidate, cfg):
        if candidate.candidate_id == "fight":
            return {
                "score": 7,
                "signals": ["audio_loud_peak", "audio_sudden_spike"],
                "summary": "có đoạn lớn tiếng.",
            }
        return {"score": 0, "signals": [], "summary": "Audio ổn định."}

    def fake_visual(source_video, candidate, cfg, root, use_openai):
        if candidate.candidate_id == "fight":
            return {
                "score": 8,
                "signals": ["visual_motion", "visual_shot_change"],
                "summary": "có đối đầu và đổi cảnh mạnh.",
            }
        return {"score": 0, "signals": [], "summary": "Hình ảnh khá tĩnh."}

    monkeypatch.setattr(signal_analyzer, "_analyze_audio", fake_audio)
    monkeypatch.setattr(signal_analyzer, "_analyze_visual", fake_visual)

    cfg = replace(
        settings,
        multimodal_scoring=True,
        multimodal_candidate_limit=2,
        vision_candidate_limit=1,
    )
    enriched = signal_analyzer.enrich_candidates_with_media_signals(
        Path("source.mp4"),
        candidates,
        cfg=cfg,
        work_dir=tmp_path,
    )

    assert enriched[0].candidate_id == "fight"
    assert enriched[0].metadata["media_boost"] > 0
    assert "audio_loud_peak" in enriched[0].signals
    assert "visual_shot_change" in enriched[0].signals
