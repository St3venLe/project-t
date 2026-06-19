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
        """Publish a video to TikTok using the two-phase Content Posting API.

        Phase 1: POST /post/publish/video/init/ — get upload_url + publish_id
        Phase 2: PUT video bytes to upload_url, then poll until PUBLISH_COMPLETE
        """
        if not draft.media_urls:
            return PublishResult(success=False, error="TikTok yêu cầu ít nhất một video để đăng.")
        if not self._token:
            return PublishResult(success=False, error="Phiên đăng nhập TikTok hết hạn — vui lòng kết nối lại.")

        try:
            video_url = draft.media_urls[0]
            video_bytes, content_type = await _fetch_video_bytes(video_url)
            video_size = len(video_bytes)

            max_size = 4 * 1024 * 1024 * 1024  # 4 GB
            if video_size > max_size:
                return PublishResult(success=False, error="Video vượt quá giới hạn 4 GB của TikTok.")

            # Phase 1: init upload
            init_resp = await self._client.post(
                f"{TIKTOK_API_URL}/post/publish/video/init/",
                headers={
                    "Authorization": f"Bearer {self._token.access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json={
                    "post_info": {
                        "title": draft.caption[:150],
                        "privacy_level": "PUBLIC_TO_EVERYONE",
                        "disable_duet": False,
                        "disable_comment": False,
                        "disable_stitch": False,
                        "video_cover_timestamp_ms": 1000,
                    },
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": video_size,
                        "chunk_size": video_size,
                        "total_chunk_count": 1,
                    },
                },
            )

            if init_resp.status_code != 200:
                err = init_resp.json()
                return PublishResult(
                    success=False,
                    error=err.get("error", {}).get("message", "Lỗi khởi tạo upload TikTok."),
                )

            init_data = init_resp.json().get("data", {})
            upload_url = init_data.get("upload_url", "")
            publish_id = init_data.get("publish_id", "")

            if not upload_url or not publish_id:
                return PublishResult(success=False, error="TikTok không trả về upload URL.")

            # Phase 2: upload video bytes
            upload_resp = await self._client.put(
                upload_url,
                content=video_bytes,
                headers={
                    "Content-Type": content_type or "video/mp4",
                    "Content-Range": f"bytes 0-{video_size - 1}/{video_size}",
                },
            )

            if upload_resp.status_code not in (200, 201, 206):
                return PublishResult(success=False, error=f"Lỗi tải video lên TikTok (HTTP {upload_resp.status_code}).")

            # Poll for publish status (up to 60s)
            import asyncio
            for _ in range(12):
                await asyncio.sleep(5)
                status_resp = await self._client.post(
                    f"{TIKTOK_API_URL}/post/publish/status/fetch/",
                    headers={"Authorization": f"Bearer {self._token.access_token}"},
                    json={"publish_id": publish_id},
                )
                if status_resp.status_code == 200:
                    status = status_resp.json().get("data", {}).get("status", "")
                    if status == "PUBLISH_COMPLETE":
                        return PublishResult(success=True, post_id=publish_id)
                    if status == "FAILED":
                        fail_reason = status_resp.json().get("data", {}).get("fail_reason", "Không rõ lý do.")
                        return PublishResult(success=False, error=f"TikTok đăng thất bại: {fail_reason}")

            return PublishResult(success=False, error="TikTok upload timeout — vui lòng thử lại.")

        except Exception as exc:
            _log.error("TikTok publish error: %s", exc)
            return PublishResult(success=False, error=str(exc))

    async def fetch_analytics(self, period: str = "30d") -> AnalyticsData:
        try:
            resp = await self._client.get(
                f"{TIKTOK_API_URL}/user/info/",
                params={"fields": "follower_count,following_count,likes_count,video_count"},
                headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
            )
            if resp.status_code == 200:
                data = resp.json().get("data", {}).get("user", {})
                followers = data.get("follower_count", 0)
                likes = data.get("likes_count", 0)
                video_count = data.get("video_count", 0)
                # Engagement proxy: total likes / followers
                engagement_rate = round(likes / max(followers, 1) * 100, 2) if followers else 0.0
                return AnalyticsData(
                    platform="tiktok",
                    followers=followers,
                    engagement_rate=min(engagement_rate, 100.0),
                    posts_count=video_count,
                    period=period,
                )
        except Exception as exc:
            _log.warning("TikTok analytics error: %s", exc)

        return AnalyticsData(platform="tiktok", followers=0, engagement_rate=0.0, posts_count=0, period=period)


async def _fetch_video_bytes(url: str) -> tuple[bytes, str]:
    """Fetch video from a URL and return (bytes, content_type)."""
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "video/mp4").split(";")[0].strip()
        return resp.content, content_type
