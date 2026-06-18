"""Inbox API: list messages, update like/archive state."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings
from app.models import InboxMessage, InboxUpdate
from app.storage.db import get_db

router = APIRouter(prefix="/api/inbox", tags=["inbox"])


@router.get("")
def list_messages(
    _current_user: dict = Depends(get_current_user),
    platform: str | None = None,
) -> list[InboxMessage]:
    try:
        db = get_db(settings.database_url)
        if platform and platform != "all":
            rows = db.execute(
                "SELECT id, platform, author, kind, time_label as time, snippet FROM messages WHERE platform = ? ORDER BY id DESC",
                (platform,),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT id, platform, author, kind, time_label as time, snippet FROM messages ORDER BY id DESC"
            ).fetchall()

        return [
            InboxMessage(
                id=r["id"],
                platform=r["platform"],
                author=r["author"],
                kind=r["kind"],
                time=r["time"],
                snippet=r["snippet"],
            )
            for r in rows
        ]
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to list messages", "code": "INBOX_LIST_ERROR"},
        ) from exc


@router.patch("/{message_id}")
def update_message(
    message_id: int,
    update: InboxUpdate,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(settings.database_url)

        # Verify message exists
        existing = db.execute("SELECT id FROM messages WHERE id = ?", (message_id,)).fetchone()
        if not existing:
            raise HTTPException(
                status_code=404,
                detail={"error": True, "message": f"Message {message_id} not found", "code": "NOT_FOUND"},
            )

        if update.liked is not None:
            db.execute(
                "UPDATE messages SET is_liked = ? WHERE id = ?",
                (1 if update.liked else 0, message_id),
            )
        if update.archived is not None:
            db.execute(
                "UPDATE messages SET is_archived = ? WHERE id = ?",
                (1 if update.archived else 0, message_id),
            )
        db.commit()
        return {"success": True, "id": message_id}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to update message", "code": "INBOX_UPDATE_ERROR"},
        ) from exc
