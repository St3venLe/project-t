from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.app.config import settings
from backend.app.learning.feedback import update_from_feedback


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Update the cross-video learning store from labels and/or engagement."
    )
    parser.add_argument("--labels", help="Path to a labels JSONL file (good/bad).")
    parser.add_argument("--engagement", help="Path to an engagement JSON or CSV file.")
    args = parser.parse_args()

    if not args.labels and not args.engagement:
        parser.error("Provide at least one of --labels or --engagement.")

    summary = update_from_feedback(
        settings,
        labels_path=Path(args.labels) if args.labels else None,
        engagement_path=Path(args.engagement) if args.engagement else None,
    )

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nKnowledge store updated at: {settings.knowledge_dir.resolve()}")


if __name__ == "__main__":
    main()
