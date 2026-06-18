"""Platform connection API — OAuth flows and connection management.

Endpoints:
  GET  /api/platforms                 List connected platforms + status
  GET  /api/platforms/{name}/auth     Get OAuth authorization URL
  GET  /api/platforms/callback        OAuth callback handler
  POST /api/platforms/{name}/disconnect  Disconnect a platform
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from app.api.auth import get_current_user
from app.services.token_store import (
    PlatformToken,
    disconnect_token,
    get_token,
    list_tokens,
    store_token,
)

_log = logging.getLogger("project-t.platforms")

router = APIRouter(prefix="/api/platforms", tags=["platforms"])


# ── Response models ──
class PlatformStatus(BaseModel):
    platform: str
    account_name: Optional[str] = None
    is_connected: bool
    token_expires_at: Optional[str] = None


class PlatformAuthUrl(BaseModel):
    url: str


class DisconnectResponse(BaseModel):
    success: bool
    message: str


# ── Endpoints ──
@router.get("", response_model=list[PlatformStatus])
def list_platforms(user=Depends(get_current_user)) -> list[PlatformStatus]:
    """Return connection status for all supported platforms."""
    workspace_id = _workspace_id(user)
    connected = list_tokens(workspace_id)
    connected_map: dict[str, PlatformToken] = {t.platform: t for t in connected}

    all_platforms = ["facebook", "instagram", "tiktok", "youtube"]
    return [
        PlatformStatus(
            platform=p,
            account_name=connected_map[p].account_name if p in connected_map else None,
            is_connected=p in connected_map,
            token_expires_at=connected_map[p].token_expires_at if p in connected_map else None,
        )
        for p in all_platforms
    ]


@router.get("/{platform}/auth", response_model=PlatformAuthUrl)
def get_auth_url(
    platform: str,
    request: Request,
    user=Depends(get_current_user),
) -> PlatformAuthUrl:
    """Generate an OAuth authorization URL for a platform."""
    from app.services.facebook_adapter import FacebookAdapter
    from app.services.instagram_adapter import InstagramAdapter
    from app.services.tiktok_adapter import TikTokAdapter
    from app.services.youtube_adapter import YouTubeAdapter

    adapters = {
        "facebook": FacebookAdapter,
        "instagram": InstagramAdapter,
        "tiktok": TikTokAdapter,
        "youtube": YouTubeAdapter,
    }

    if platform not in adapters:
        raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")

    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/platforms/callback?platform={platform}"

    url = adapters[platform].oauth_url(redirect_uri, state=platform)
    return PlatformAuthUrl(url=url)


@router.get("/callback")
async def oauth_callback(
    code: str = Query(...),
    platform: str = Query(...),
    state: str = Query(""),
    request: Request = None,
) -> dict:
    """Handle OAuth callback. Exchanges code for tokens and stores them."""
    from app.services.facebook_adapter import FacebookAdapter
    from app.services.instagram_adapter import InstagramAdapter
    from app.services.tiktok_adapter import TikTokAdapter
    from app.services.youtube_adapter import YouTubeAdapter

    adapters = {
        "facebook": FacebookAdapter,
        "instagram": InstagramAdapter,
        "tiktok": TikTokAdapter,
        "youtube": YouTubeAdapter,
    }

    if platform not in adapters:
        raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")

    base_url = str(request.base_url).rstrip("/") if request else "http://127.0.0.1:8100"
    redirect_uri = f"{base_url}/api/platforms/callback?platform={platform}"

    adapter_cls = adapters[platform]

    try:
        token_data = await adapter_cls.exchange_code(code, redirect_uri)
    except Exception as exc:
        _log.error("OAuth exchange failed for %s: %s", platform, exc)
        raise HTTPException(status_code=400, detail=f"Token exchange failed: {exc}")

    workspace_id = 1  # Default workspace; in production, derive from session
    token = PlatformToken(
        workspace_id=workspace_id,
        platform=platform,
        access_token=token_data.get("access_token", ""),
        refresh_token=token_data.get("refresh_token"),
        token_expires_at=token_data.get("expires_at"),
        scope=token_data.get("scope", ""),
        account_name=_extract_account_name(platform, token_data),
    )

    store_token(token)
    _log.info("Platform connected: %s (workspace %d)", platform, workspace_id)

    return {"success": True, "platform": platform, "message": f"{platform} đã được kết nối thành công."}


@router.post("/{platform}/disconnect", response_model=DisconnectResponse)
def disconnect_platform(
    platform: str,
    user=Depends(get_current_user),
) -> DisconnectResponse:
    """Disconnect a platform (soft-deletes the token)."""
    if platform not in ("facebook", "instagram", "tiktok", "youtube"):
        raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")

    workspace_id = _workspace_id(user)
    disconnect_token(workspace_id, platform)

    return DisconnectResponse(success=True, message=f"{platform} đã được ngắt kết nối.")


# ── Helpers ──
def _workspace_id(user: dict) -> int:
    """Get the current user's workspace ID."""
    return user.get("workspace_id", 1) if user else 1


def _extract_account_name(platform: str, token_data: dict) -> str:
    """Extract a human-readable account name from OAuth token response."""
    if platform == "facebook":
        return token_data.get("name", "Facebook Page")
    elif platform == "tiktok":
        return token_data.get("display_name", "TikTok Account")
    elif platform == "youtube":
        return token_data.get("channel_title", "YouTube Channel")
    return f"{platform.capitalize()} Account"
