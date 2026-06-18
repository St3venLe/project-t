"""Settings API: get/update workspace settings."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings as cfg
from app.models import SettingsUpdate, SettingsResponse
from app.storage.db import get_db

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsResponse)
def get_settings(
    _current_user: dict = Depends(get_current_user),
) -> SettingsResponse:
    try:
        db = get_db(cfg.database_url)
        row = db.execute("SELECT name, timezone, language FROM workspaces WHERE id = 1").fetchone()
        if row:
            return SettingsResponse(workspace_name=row["name"], timezone=row["timezone"], language=row["language"] or "vi")
        return SettingsResponse(workspace_name="Acme Studio", timezone="GMT+7 · Bangkok", language="vi")
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to load settings", "code": "SETTINGS_LOAD_ERROR"},
        ) from exc


@router.put("", response_model=dict)
def update_settings(
    payload: SettingsUpdate,
    _current_user: dict = Depends(get_current_user),
) -> dict:
    try:
        db = get_db(cfg.database_url)
        if payload.workspace_name is not None:
            db.execute("UPDATE workspaces SET name = ? WHERE id = 1", (payload.workspace_name,))
        if payload.timezone is not None:
            db.execute("UPDATE workspaces SET timezone = ? WHERE id = 1", (payload.timezone,))
        if payload.language is not None:
            db.execute("UPDATE workspaces SET language = ? WHERE id = 1", (payload.language,))
        db.commit()
        return {"success": True}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to update settings", "code": "SETTINGS_UPDATE_ERROR"},
        ) from exc
