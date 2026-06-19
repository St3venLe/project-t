from __future__ import annotations

import sqlite3
from pathlib import Path

from app.shorts_pipeline.utils import ensure_dir


def connect(db_path: Path) -> sqlite3.Connection:
    ensure_dir(db_path.parent)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            output_dir TEXT
        )
        """
    )
    return conn


def upsert_job(db_path: Path, job_id: str, source: str, status: str, output_dir: Path) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO jobs (id, source, status, output_dir)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET status = excluded.status, output_dir = excluded.output_dir
            """,
            (job_id, source, status, str(output_dir)),
        )


def get_job(db_path: Path, job_id: str) -> dict | None:
    """Return the persisted row for a job, or None if it was never recorded."""
    if not db_path.exists():
        return None
    with connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, source, status, created_at, output_dir FROM jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
    return dict(row) if row else None

