"""Calendar API: list scheduled posts grouped by date for the calendar view."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth import get_current_user
from app.config import settings
from app.storage.db import get_db

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get("")
def get_calendar(
    _current_user: dict = Depends(get_current_user),
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
) -> dict:
    """Return all scheduled posts for a given month, grouped by date."""
    try:
        db = get_db(settings.database_url)
        month_str = f"{year:04d}-{month:02d}"
        rows = db.execute(
            """SELECT id, caption, platforms, status, scheduled_at, created_at
               FROM posts
               WHERE status = 'scheduled'
                 AND scheduled_at LIKE ?
               ORDER BY scheduled_at ASC""",
            (month_str + "%",),
        ).fetchall()

        # Group posts by date key (YYYY-MM-DD)
        days_map: dict[str, list[dict]] = {}
        for r in rows:
            date_key = r["scheduled_at"][:10]
            if date_key not in days_map:
                days_map[date_key] = []
            days_map[date_key].append({
                "id": r["id"],
                "caption": r["caption"],
                "platforms": json.loads(r["platforms"] or "[]"),
                "scheduled_at": r["scheduled_at"],
            })

        days = [
            {"date": date_key, "posts": posts}
            for date_key, posts in sorted(days_map.items())
        ]

        return {"year": year, "month": month, "days": days}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to load calendar",
                "code": "CALENDAR_ERROR",
            },
        ) from exc
