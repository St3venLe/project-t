from dataclasses import replace
from pathlib import Path

from backend.app.config import settings
from backend.app.highlights.candidate_generator import score_candidate
from backend.app.highlights.prompts import build_scene_segmentation_prompt
from backend.app.highlights.video_profile import (
    GENERIC_ASR_BASE,
    VideoProfile,
    build_video_profile,
)
from backend.app.learning import knowledge_store as ks
from backend.app.learning.accumulate import accumulate_from_job
from backend.app.learning.feedback import update_from_feedback
from backend.app.learning.recall import recall_for_video
from backend.app.learning.signals import LearnedSignals, load_learned_signals
from backend.app.models import TranscriptSegment, VideoAsset
from backend.app.transcription import vietnamese_asr


def _video(channel="THVL", title="Tập 1", description="") -> VideoAsset:
    return VideoAsset(
        path=Path("source.mp4"),
        title=title,
        source="local",
        metadata={"title": title, "channel": channel, "description": description},
    )


# --- Phase 1: profiling --------------------------------------------------------


def test_profile_falls_back_to_generic_base_without_key():
    cfg = replace(settings, openai_api_key=None, asr_prompt=None, learning_enabled=False)
    profile = build_video_profile(_video(channel=None), [], cfg)
    assert isinstance(profile, VideoProfile)
    assert profile.asr_prompt == GENERIC_ASR_BASE  # base only, nothing appended
    assert "bà Phấn" not in profile.asr_prompt
    assert profile.ranker_context == ""


def test_profile_uses_recalled_knowledge_without_llm():
    cfg = replace(settings, openai_api_key=None, asr_prompt=None)
    recalled = {
        "characters": ["Bà Hai", "Ông Tư"],
        "keywords": ["tranh chấp đất"],
        "setting": "Drama gia đình miền Tây",
        "channel": "THVL",
    }
    profile = build_video_profile(_video(), [], cfg, recalled=recalled)
    assert "Bà Hai" in profile.asr_prompt
    assert "Nhân vật" in profile.ranker_context
    assert "Bà Hai" in profile.ranker_context


def test_segmentation_prompt_includes_context_only_when_provided():
    sentences_block = "[0.0s | 00:00:00,000] Bà ra khỏi nhà ngay."
    without = build_scene_segmentation_prompt("Phim", sentences_block)
    assert "BỐI CẢNH PHIM" not in without
    with_ctx = build_scene_segmentation_prompt(
        "Phim", sentences_block, profile_context="BỐI CẢNH PHIM:\n- Nhân vật: Bà Hai"
    )
    assert "BỐI CẢNH PHIM" in with_ctx
    assert "Bà Hai" in with_ctx


def test_sample_extract_builds_trim_and_uses_generic_prompt(monkeypatch, tmp_path):
    captured = {}

    def fake_run_command(cmd, cwd=None):
        captured["cmd"] = cmd

    def fake_openai(audio_path, cfg, prompt=None):
        captured["prompt"] = prompt
        return [TranscriptSegment(0.0, 2.0, "Xin chào mọi người.")]

    monkeypatch.setattr(vietnamese_asr, "run_command", fake_run_command)
    monkeypatch.setattr(vietnamese_asr, "_transcribe_openai", fake_openai)
    cfg = replace(settings, asr_provider="openai", asr_sample_seconds=120)

    segments = vietnamese_asr.transcribe_audio_sample(Path("source.mp4"), tmp_path, cfg)
    assert segments and segments[0].text
    assert "-t" in captured["cmd"] and "120" in captured["cmd"]
    assert captured["prompt"] == GENERIC_ASR_BASE
    assert (tmp_path / "sample_transcript.json").exists()


def test_sample_returns_empty_on_failure(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise RuntimeError("ffmpeg missing")

    monkeypatch.setattr(vietnamese_asr, "extract_audio", boom)
    cfg = replace(settings, asr_provider="openai")
    assert vietnamese_asr.transcribe_audio_sample(Path("source.mp4"), tmp_path, cfg) == []


# --- Phase 2: knowledge store + recall/accumulate ------------------------------


def _cfg(tmp_path) -> object:
    return replace(settings, data_dir=tmp_path, knowledge_dir=tmp_path / "knowledge")


def test_store_roundtrip_and_empty_defaults(tmp_path):
    cfg = _cfg(tmp_path)
    assert ks.recall_global(cfg)["lexicon"] == {}  # missing store -> defaults
    record = ks.new_global_record()
    record["lexicon"] = ks.increment_counts(record["lexicon"], ["tát", "tát", "phản bội"])
    ks.save_global(cfg, record)
    reloaded = ks.recall_global(cfg)
    assert reloaded["lexicon"]["tát"] == 2
    assert reloaded["updated_at"] is not None


def test_recall_returns_none_for_fresh_series(tmp_path):
    cfg = _cfg(tmp_path)
    assert recall_for_video(_video(channel="Kênh Mới"), cfg) is None


def test_accumulate_then_recall_seeds_next_video(tmp_path):
    cfg = _cfg(tmp_path)
    job_dir = tmp_path / "outputs" / "job_x"
    job_dir.mkdir(parents=True)
    (job_dir / "video_profile.json").write_text(
        '{"characters": ["Bà Hai", "Ông Tư"], "keywords": ["tranh chấp"], "setting": "Miền Tây"}',
        encoding="utf-8",
    )
    accumulate_from_job(_video(channel="THVL"), job_dir, [], cfg)

    recalled = recall_for_video(_video(channel="THVL"), cfg)
    assert recalled is not None
    assert "Bà Hai" in recalled["characters"]
    assert recalled["setting"] == "Miền Tây"


def test_accumulate_disabled_is_noop(tmp_path):
    cfg = replace(_cfg(tmp_path), learning_enabled=False)
    job_dir = tmp_path / "outputs" / "job_y"
    job_dir.mkdir(parents=True)
    accumulate_from_job(_video(), job_dir, [], cfg)
    assert not (cfg.knowledge_dir / "global.json").exists()


# --- Phase 3: supervised learning ---------------------------------------------


def test_score_candidate_unchanged_when_no_learning():
    base = score_candidate("Bà ra khỏi nhà ngay lập tức.", 75, ["conflict"])
    with_empty = score_candidate("Bà ra khỏi nhà ngay lập tức.", 75, ["conflict"], None)
    assert base == with_empty


def test_learned_good_phrase_boosts_score():
    learned = LearnedSignals(good_phrases={"giật mình": 3.0})
    text = "Cả nhà giật mình khi nghe tin."
    boosted = score_candidate(text, 75, ["emotion"], learned)
    baseline = score_candidate(text, 75, ["emotion"], None)
    assert boosted > baseline


def test_feedback_respects_support_threshold(tmp_path):
    cfg = replace(_cfg(tmp_path), learning_min_support=2)
    labels = tmp_path / "labels.jsonl"
    # "đối chất" appears in TWO good clips -> promoted; "trà sữa" in ONE -> ignored.
    labels.write_text(
        "\n".join(
            [
                '{"text": "Màn đối chất khiến cả nhà chết lặng", "label": "good"}',
                '{"text": "Một cuộc đối chất nảy lửa giữa hai người", "label": "good"}',
                '{"text": "Họ ngồi uống trà sữa vui vẻ", "label": "good"}',
            ]
        ),
        encoding="utf-8",
    )
    summary = update_from_feedback(cfg, labels_path=labels)
    good = load_learned_signals(cfg).good_phrases
    assert "đối chất" in good
    assert "trà sữa" not in good
    assert summary["examples"] == 3


def test_feedback_engagement_promotes_top_performers(tmp_path):
    cfg = replace(_cfg(tmp_path), learning_min_support=2)
    engagement = tmp_path / "eng.json"
    engagement.write_text(
        '[{"text": "Cú tát trời giáng giữa bữa ăn", "views": 100000},'
        ' {"text": "Cú tát làm cả nhà đứng hình", "views": 90000},'
        ' {"text": "Hai người trò chuyện nhẹ nhàng", "views": 50},'
        ' {"text": "Một buổi chiều yên bình trôi qua", "views": 30}]',
        encoding="utf-8",
    )
    update_from_feedback(cfg, engagement_path=engagement)
    good = load_learned_signals(cfg).good_phrases
    assert any("tát" in phrase for phrase in good)
    assert load_learned_signals(cfg) is not None
    assert ks.recall_global(cfg)["engagement"]
