from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.app.config import settings
from backend.app.evaluation.evaluate import evaluate_jobs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score produced highlights against hand-labeled gold clip windows."
    )
    parser.add_argument(
        "--gold",
        default="data/eval/gold.jsonl",
        help='Gold JSONL: {"job_id","clips":[{"start","end"}]} per line.',
    )
    args = parser.parse_args()

    summary = evaluate_jobs(Path(args.gold), settings)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(
        f"\nprecision={summary['precision']}  recall={summary['recall']}  "
        f"mean_iou={summary['mean_iou']}  (over {summary['jobs']} job(s))"
    )


if __name__ == "__main__":
    main()
