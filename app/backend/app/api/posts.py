"""Posts API: publish, schedule, list, delete, bulk schedule."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings
from app.models import BulkScheduleRequest, PublishRequest, ScheduleRequest, PostResponse
from app.storage.db import get_db

router = APIRouter(prefix="/api/posts", tags=["posts"])


@router.get("")
def list_posts(
    _current_user: dict = Depends(get_current_user),
    status: str | None = None,
    search: str | None = None,
    limit: int | None = None,
) -> list[PostResponse]:
    try:
        db = get_db(settings.database_url)
        query = "SELECT * FROM posts"
        params: list = []
        conditions = []

        if status and status != "all":
            conditions.append("status = ?")
            params.append(status)

        if search:
            conditions.append("caption LIKE ?")
            params.append(f"%{search}%")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY created_at DESC"

        if limit:
            query += " LIMIT ?"
            params.append(limit)

        rows = db.execute(query, params).fetchall()

        return [
            PostResponse(
                id=r["id"],
                caption=r["caption"],
                platforms=json.loads(r["platforms"] or "[]"),
                status=r["status"],
                scheduled_at=r["scheduled_at"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to list posts", "code": "POSTS_LIST_ERROR"},
        ) from exc


@router.post("/publish", response_model=dict)
def publish(
    payload: PublishRequest,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(settings.database_url)
        cursor = db.execute(
            "INSERT INTO posts (workspace_id, caption, platforms, media_url, status) VALUES (1, ?, ?, ?, 'published')",
            (payload.caption, json.dumps(payload.platforms), payload.media_url),
        )
        db.commit()
        return {"success": True, "id": cursor.lastrowid, "platforms": payload.platforms}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to publish post", "code": "POSTS_PUBLISH_ERROR"},
        ) from exc


@router.post("/schedule", response_model=dict)
def schedule(
    payload: ScheduleRequest,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(settings.database_url)
        cursor = db.execute(
            "INSERT INTO posts (workspace_id, caption, platforms, media_url, status, scheduled_at) VALUES (1, ?, ?, ?, 'scheduled', ?)",
            (payload.caption, json.dumps(payload.platforms), payload.media_url, payload.scheduled_at),
        )
        db.commit()
        return {"success": True, "id": cursor.lastrowid, "scheduledAt": payload.scheduled_at}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to schedule post", "code": "POSTS_SCHEDULE_ERROR"},
        ) from exc


@router.post("/bulk", response_model=dict)
def bulk_schedule(
    payload: BulkScheduleRequest,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(settings.database_url)
        ids = []
        for item in payload.posts:
            cursor = db.execute(
                "INSERT INTO posts (workspace_id, caption, platforms, status, scheduled_at) VALUES (1, ?, ?, ?, ?)",
                (item.caption, json.dumps(item.platforms), "scheduled" if item.scheduled_at else "draft", item.scheduled_at),
            )
            ids.append(cursor.lastrowid)
        db.commit()
        return {"success": True, "count": len(ids), "ids": ids}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to bulk schedule posts", "code": "POSTS_BULK_ERROR"},
        ) from exc


@router.delete("/{post_id}")
def delete_post(
    post_id: int,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(settings.database_url)
        cursor = db.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail={"error": True, "message": f"Post {post_id} not found", "code": "NOT_FOUND"},
            )
        db.commit()
        return {"success": True}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to delete post", "code": "POSTS_DELETE_ERROR"},
        ) from exc
