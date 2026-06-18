"""Background scheduler — publishes due scheduled posts."""
from __future__ import annotations

import json
import threading
import time

from app.config import Settings
from app.storage.db import get_db


class Scheduler:
    """Background thread that checks for due scheduled posts and publishes them."""

    def __init__(self, cfg: Settings):
        self._cfg = cfg
        self._thread: threading.Thread | None = None
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while self._running:
            try:
                self._tick()
            except Exception:
                pass  # Never crash the scheduler loop
            time.sleep(self._cfg.scheduler_interval_seconds)

    def _tick(self) -> None:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        db = get_db(self._cfg.database_url)

        rows = db.execute(
            "SELECT id, caption, platforms FROM posts WHERE status = 'scheduled' AND scheduled_at <= ?",
            (now,),
        ).fetchall()

        for row in rows:
            db.execute(
                "UPDATE posts SET status = 'published', published_at = ? WHERE id = ?",
                (now, row["id"]),
            )
        if rows:
            db.commit()
