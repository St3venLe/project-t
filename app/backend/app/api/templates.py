"""Templates API: list and create post templates."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings
from app.models import TemplateCreateRequest, TemplateResponse
from app.storage.db import get_db

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("", response_model=list[TemplateResponse])
def list_templates(
    _current_user: dict = Depends(get_current_user),
    category: str | None = None,
) -> list[TemplateResponse]:
    try:
        db = get_db(settings.database_url)
        if category:
            rows = db.execute(
                "SELECT * FROM templates WHERE category = ? ORDER BY name ASC", (category,)
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM templates ORDER BY category, name ASC").fetchall()

        return [
            TemplateResponse(
                id=r["id"],
                name=r["name"],
                caption=r["caption"],
                platforms=json.loads(r["platforms"] or "[]"),
                category=r["category"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to list templates", "code": "TEMPLATES_LIST_ERROR"},
        ) from exc


@router.post("", response_model=dict)
def create_template(
    payload: TemplateCreateRequest,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(settings.database_url)
        cursor = db.execute(
            "INSERT INTO templates (name, caption, platforms, category) VALUES (?, ?, ?, ?)",
            (payload.name, payload.caption, json.dumps(payload.platforms), payload.category),
        )
        db.commit()
        return {"success": True, "id": cursor.lastrowid}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to create template", "code": "TEMPLATES_CREATE_ERROR"},
        ) from exc
