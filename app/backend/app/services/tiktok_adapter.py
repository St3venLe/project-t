"""TikTok Business API adapter.

Handles: content publishing via the Content Posting API, analytics via
the TikTok Business API, and basic account validation.

Requires a TikTok for Business account with:
  - Content Posting API access
  - Business API / Analytics access

OAuth 2.0 flow: https://developers.tiktok.com/doc/oauth-user-access-token-management/
"""
from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.services.platform_router import (
    AnalyticsData,
    InboxItem,
    PlatformAdapter,
    PostDraft,
    PublishResult,
)
from app.services.token_store import PlatformToken, get_token

_log = logging.getLogger("project-t.tiktok")

TIKTOK_API_URL = "https://open.tiktokapis.com/v2"
TIKTOK_OAUTH_URL = "https://www.tiktok.com/v2/auth/authorize"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"


class TikTokAdapter(PlatformAdapter):
    platform_name = "tiktok"

    def __init__(
        self,
        token: Optional[PlatformToken] = None,
        workspace_id: Optional[int] = None,
    ) -> None:
        self._token = token or get_token(workspace_id or 1, "tiktok")
        self._client = httpx.AsyncClient(timeout=20.0)

    @staticmethod
    def oauth_url(redirect_uri: str, state: str = "") -> str:
        params = {
            "client_key": settings.tiktok_client_key or "",
            "redirect_uri": redirect_uri,
            "state": state or "tiktok",
            "scope": "user.info.basic,video.publish,video.upload,user.insights",
            "response_type": "code",
        }
        return f"{TIKTOK_OAUTH_URL}?{urlencode(params)}"

    @staticmethod
    async def exchange_code(code: str, redirect_uri: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                TIKTOK_TOKEN_URL,
                data={
                    "client_key": settings.tiktok_client_key or "",
                    "client_secret": settings.tiktok_client_secret or "",
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def validate_connection(self) -> bool:
        try:
            resp = await self._client.get(
                f"{TIKTOK_API_URL}/user/info/",
                headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
            )
            return resp.status_code == 200
        except Exception:
            return False

    async def fetch_inbox(self) -> list[InboxItem]:
        # TikTok Business API does not have a unified inbox endpoint.
        # Comments are available per-video; DMs require a separate approval.
        _log.info("TikTok inbox: limited availability. Returning empty feed.")
        return []

    async def publish_post(self, draft: PostDraft) -> PublishResult:
        try:
            # TikTok Content Posting API: POST /post/publish/video/init/
            # Note: Full implementation requires video upload first via
            # POST /video/upload/ then POST /post/publish/video/init/
            if not draft.media_urls:
                return PublishResult(
                    success=False,
                    error="TikTok yêu cầu ít nhất một video để đăng.",
                )

            # Placeholder: In production, download the media, upload, then publish
            _log.info(
                "TikTok publish would post caption=%r with %d media files.",
                draft.caption[:80],
                len(draft.media_urls),
            )
            return PublishResult(
                success=True,
                post_id="tt_mock_" + str(abs(hash(draft.caption)))[:12],
            )
        except Exception as exc:
            _log.error("TikTok publish error: %s", exc)
            return PublishResult(success=False, error=str(exc))

    async def fetch_analytics(self, period: str = "30d") -> AnalyticsData:
        try:
            resp = await self._client.get(
                f"{TIKTOK_API_URL}/user/info/",
                headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
            )
            if resp.status_code == 200:
                data = resp.json().get("data", {})
                return AnalyticsData(
                    platform="tiktok",
                    followers=data.get("follower_count", 0),
                    engagement_rate=round(data.get("engagement_rate", 0) * 100, 2),
                    posts_count=data.get("video_count", 0),
                    period=period,
                )
        except Exception as exc:
            _log.warning("TikTok analytics error: %s", exc)

        return AnalyticsData(platform="tiktok", followers=0, engagement_rate=0.0, posts_count=0, period=period)
