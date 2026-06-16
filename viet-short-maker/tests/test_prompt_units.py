from backend.app.highlights.prompts import (
    build_critique_prompt,
    build_scene_segmentation_prompt,
)


def test_segmentation_prompt_has_fewshot_and_chain_of_thought():
    prompt = build_scene_segmentation_prompt("Phim", "[0.0s | 00:00:00,000] xin chào")
    assert "Ví dụ" in prompt  # few-shot exemplar block
    assert "CÁCH SUY LUẬN" in prompt  # explicit chain-of-thought instruction
    assert "SAI" in prompt  # annotated rejected boundary


def test_segmentation_prompt_requests_reasoning_clips_object():
    prompt = build_scene_segmentation_prompt("Phim", "transcript")
    assert '"reasoning"' in prompt
    assert '"clips"' in prompt


def test_critique_prompt_lists_clips_and_verdicts():
    prompt = build_critique_prompt("Phim", "[id=c001] start=0.0s end=30.0s", "Bối cảnh")
    assert "c001" in prompt
    for verdict in ("keep", "adjust", "drop"):
        assert verdict in prompt
    assert "Bối cảnh" in prompt  # profile context threaded in
