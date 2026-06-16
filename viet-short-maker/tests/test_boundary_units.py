from backend.app.config import settings
from backend.app.highlights.boundary import (
    _snap_end,
    _snap_start,
    refine_boundaries,
)
from backend.app.models import Highlight, TranscriptSegment


def _segments() -> list[TranscriptSegment]:
    # 41 sentences, each 4s long, starting every 5s: starts 0,5,10,...,200.
    return [TranscriptSegment(start=i * 5.0, end=i * 5.0 + 4.0, text=f"line {i}") for i in range(41)]


def _highlight(start: float, end: float) -> Highlight:
    return Highlight(start=start, end=end, title="T", hook="H", reason="R", score=8, source_candidate_id="c001")


def test_snap_helpers_land_on_sentence_edges():
    segs = _segments()
    assert _snap_start(12.3, segs) == 10.0  # latest start <= 12.3
    assert _snap_start(2.0, segs) == 0.0  # before first -> first start
    assert _snap_end(82.1, segs) == 84.0  # earliest end >= 82.1
    assert _snap_end(1000.0, segs) == 204.0  # past last -> last end


def test_end_snaps_to_current_sentence_not_next_line():
    segs = _segments()
    # 107 sits inside the sentence 105-109; finish it, do NOT roll to 110-114.
    assert _snap_end(107.0, segs) == 109.0


def test_too_short_clip_extends_the_start_and_keeps_end():
    segs = _segments()
    refined = refine_boundaries([_highlight(100.0, 110.0)], segs, settings)[0]
    # end stays on its cliffhanger sentence (109 -> wait, 110 lands in 110-114): preserved + pad
    assert refined.end == round(114.0 + 0.25, 3)
    # start moved earlier to satisfy the 35s minimum
    assert refined.start < 100.0
    duration = refined.end - refined.start
    assert settings.min_clip_seconds <= duration <= settings.max_clip_seconds


def test_too_long_clip_trims_the_start_and_keeps_end():
    segs = _segments()
    refined = refine_boundaries([_highlight(0.0, 200.0)], segs, settings)[0]
    # end preserved (clamped to last segment end, no extra padding beyond audio)
    assert refined.end == 204.0
    # start pushed later to fit max; end untouched
    assert refined.start > 0.0
    duration = refined.end - refined.start
    assert duration <= settings.max_clip_seconds


def test_padding_applied_and_clamped():
    segs = _segments()
    refined = refine_boundaries([_highlight(10.0, 84.0)], segs, settings)[0]
    assert refined.start == round(10.0 - 0.15, 3)  # start pad, not below 0
    assert refined.end == round(84.0 + 0.25, 3)  # end pad within audio


def test_no_transcript_returns_unchanged():
    h = [_highlight(10.0, 84.0)]
    assert refine_boundaries(h, [], settings) == h


def test_short_clip_dropped_when_min_needs_crossing_scene_gap():
    # Scene 1 ends at 29s; scene 2 starts at 45s (a 16s silence gap). A short
    # highlight inside scene 2 (only ~14s of content) can't reach min length without
    # crossing the gap into scene 1, so it is dropped rather than opening on a foreign
    # scene.
    scene1 = [TranscriptSegment(start=i * 5.0, end=i * 5.0 + 4.0, text=f"a{i}.") for i in range(6)]
    scene2 = [TranscriptSegment(start=45.0 + i * 5.0, end=45.0 + i * 5.0 + 4.0, text=f"b{i}.") for i in range(3)]
    segs = scene1 + scene2

    refined = refine_boundaries([_highlight(45.0, 52.0)], segs, settings)
    assert refined == []
