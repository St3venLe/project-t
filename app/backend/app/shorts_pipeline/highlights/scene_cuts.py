"""Best-effort visual scene-cut detection for cleaner clip boundaries.

We only probe the few seconds *around* a candidate cut (not the whole movie), so a
job stays cheap. Every failure mode — missing filter, bad ffmpeg, unreadable video —
returns an empty list so boundary refinement silently keeps its sentence-aligned cut.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from app.shorts_pipeline.config import Settings, settings

# ffmpeg's showinfo prints one line per selected frame; we read its pts_time.
_PTS_RE = re.compile(r"pts_time:([0-9]+\.?[0-9]*)")


def detect_scene_cuts_in_window(
    source_video: Path,
    start: float,
    end: float,
    cfg: Settings = settings,
) -> list[float]:
    """Absolute timestamps (seconds) of scene changes within ``[start, end]``.

    Returns ``[]`` on any failure. Timestamps are offset back to the source timeline
    (``-ss`` before ``-i`` resets frame pts to zero).
    """
    if end <= start:
        return []
    duration = end - start
    threshold = min(0.99, max(0.05, cfg.scene_snap_threshold))
    cmd = [
        cfg.ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-ss",
        f"{start:.3f}",
        "-i",
        str(source_video),
        "-t",
        f"{duration:.3f}",
        "-vf",
        f"select='gt(scene,{threshold})',showinfo",
        "-an",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError:
        return []
    if result.returncode != 0:
        return []

    cuts: list[float] = []
    for match in _PTS_RE.finditer(result.stderr):
        offset = float(match.group(1))
        # Ignore the first decoded frame after the seek (pts ~0): not a real cut.
        if offset <= 0.05:
            continue
        cuts.append(round(start + offset, 3))
    return cuts
