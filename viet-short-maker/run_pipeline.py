from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.app.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Vietnamese video to short-form clips.")
    parser.add_argument("source", help="YouTube URL or local video path.")
    parser.add_argument(
        "--clips",
        type=int,
        default=None,
        help="Optional max number of shorts (a ceiling, not a target). "
        "Defaults to MAX_CLIPS; count is content-driven.",
    )
    parser.add_argument("--no-render", action="store_true", help="Only produce transcript/highlights JSON.")
    parser.add_argument("--no-captions", action="store_true", help="Render clips without burned captions.")
    parser.add_argument("--job-id", help="Optional stable job id.")
    args = parser.parse_args()

    try:
        result = run_pipeline(
            source=args.source,
            max_clips=args.clips,
            job_id=args.job_id,
            render=not args.no_render,
            captions=not args.no_captions,
        )
    except Exception as exc:
        print("\nPipeline failed.\n")
        print(str(exc))
        raise SystemExit(1) from exc

    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\nDone. Output: {Path(result['job_dir']).resolve()}")


if __name__ == "__main__":
    main()
