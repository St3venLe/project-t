import json
from dataclasses import replace

from backend.app.config import settings
from backend.app.evaluation.evaluate import evaluate_jobs
from backend.app.learning.dataset import build_labeled_dataset, record_segmentation_example
from backend.app.models import Highlight


def _transcript_file(job_dir):
    job_dir.mkdir(parents=True, exist_ok=True)
    segs = [{"start": i * 5.0, "end": i * 5.0 + 4.0, "text": "Bà ra khỏi nhà tui ngay."} for i in range(20)]
    (job_dir / "transcript.json").write_text(json.dumps(segs), encoding="utf-8")


def _highlights():
    return [
        Highlight(start=0.0, end=30.0, title="A", hook="hA", reason="r", score=9, source_candidate_id="c001"),
        Highlight(start=60.0, end=95.0, title="B", hook="hB", reason="r", score=5, source_candidate_id="c002"),
    ]


def test_record_segmentation_example_writes_valid_row(tmp_path):
    job_dir = tmp_path / "outputs" / "job_test"
    _transcript_file(job_dir)
    cfg = replace(settings, finetune_logging=True, finetune_dir=tmp_path / "finetune")

    record_segmentation_example(job_dir, "Phim", "Bối cảnh", _highlights(), cfg)

    rows = (tmp_path / "finetune" / "segmentation.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 1
    row = json.loads(rows[0])
    assert row["job_id"] == "job_test"
    assert row["labeled"] is False
    roles = [m["role"] for m in row["messages"]]
    assert roles == ["user", "assistant"]
    assistant = json.loads(row["messages"][1]["content"])
    assert len(assistant["clips"]) == 2  # both chosen clips recorded


def test_record_segmentation_example_skipped_when_logging_off(tmp_path):
    job_dir = tmp_path / "outputs" / "job_test"
    _transcript_file(job_dir)
    cfg = replace(settings, finetune_logging=False, finetune_dir=tmp_path / "finetune")

    record_segmentation_example(job_dir, "Phim", None, _highlights(), cfg)

    assert not (tmp_path / "finetune" / "segmentation.jsonl").exists()


def test_build_labeled_dataset_keeps_only_good_clips(tmp_path):
    job_dir = tmp_path / "outputs" / "job_test"
    _transcript_file(job_dir)
    cfg = replace(settings, finetune_logging=True, finetune_dir=tmp_path / "finetune")
    record_segmentation_example(job_dir, "Phim", None, _highlights(), cfg)

    labels = tmp_path / "labels.jsonl"
    labels.write_text(
        "\n".join(
            [
                json.dumps({"job_id": "job_test", "candidate_id": "c001", "label": "good"}),
                json.dumps({"job_id": "job_test", "candidate_id": "c002", "label": "bad"}),
            ]
        ),
        encoding="utf-8",
    )

    summary = build_labeled_dataset(cfg, labels_path=labels)

    assert summary["rows"] == 1
    assert summary["clips"] == 1  # only the good clip c001 promoted
    out = (tmp_path / "finetune" / "segmentation_labeled.jsonl").read_text(encoding="utf-8").splitlines()
    assistant = json.loads(json.loads(out[0])["messages"][1]["content"])
    assert len(assistant["clips"]) == 1
    assert assistant["clips"][0]["title"] == "A"


def test_evaluate_jobs_reports_sane_metrics(tmp_path):
    cfg = replace(settings, data_dir=tmp_path)
    job_dir = tmp_path / "outputs" / "job_eval"
    job_dir.mkdir(parents=True, exist_ok=True)
    # Predicted: one clip lines up well with gold, one is spurious.
    predicted = [
        {"start": 10.0, "end": 40.0, "title": "x", "hook": "x", "reason": "x", "score": 8},
        {"start": 200.0, "end": 230.0, "title": "y", "hook": "y", "reason": "y", "score": 6},
    ]
    (job_dir / "highlights.json").write_text(json.dumps(predicted), encoding="utf-8")

    gold = tmp_path / "gold.jsonl"
    gold.write_text(
        json.dumps({"job_id": "job_eval", "clips": [{"start": 11.0, "end": 41.0}]}),
        encoding="utf-8",
    )

    result = evaluate_jobs(gold, cfg)

    assert result["gold_clips"] == 1
    assert result["predicted_clips"] == 2
    assert result["matches"] == 1
    assert result["recall"] == 1.0
    assert result["precision"] == 0.5
    assert 0.5 <= result["mean_iou"] <= 1.0
