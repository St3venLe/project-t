"""YouTube Data API v3 adapter.

Handles: channel analytics, video comments (inbox), and basic channel info.
For content publishing, YouTube uses the YouTube Studio API which requires
a different OAuth scope and approval process.

OAuth 2.0 flow: https://developers.google.com/youtube/v3/guides/auth/server-side-web-apps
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

_log = logging.getLogger("project-t.youtube")

YOUTUBE_API_URL = "https://www.googleapis.com/youtube/v3"
YOUTUBE_OAUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
YOUTUBE_TOKEN_URL = "https://oauth2.googleapis.com/token"


class YouTubeAdapter(PlatformAdapter):
    platform_name = "youtube"

    def __init__(
        self,
        token: Optional[PlatformToken] = None,
        workspace_id: Optional[int] = None,
    ) -> None:
        self._token = token or get_token(workspace_id or 1, "youtube")
        self._client = httpx.AsyncClient(timeout=15.0)

    @staticmethod
    def oauth_url(redirect_uri: str, state: str = "") -> str:
        params = {
            "client_id": settings.youtube_client_id or "",
            "redirect_uri": redirect_uri,
            "state": state or "youtube",
            "scope": " ".join([
                "https://www.googleapis.com/auth/youtube.readonly",
                "https://www.googleapis.com/auth/youtube.force-ssl",
                "https://www.googleapis.com/auth/yt-analytics.readonly",
            ]),
            "response_type": "code",
            "access_type": "offline",
            "prompt": "consent",
        }
        return f"{YOUTUBE_OAUTH_URL}?{urlencode(params)}"

    @staticmethod
    async def exchange_code(code: str, redirect_uri: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                YOUTUBE_TOKEN_URL,
                data={
                    "client_id": settings.youtube_client_id or "",
                    "client_secret": settings.youtube_client_secret or "",
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            if "error" in data:
                raise ValueError(f"YouTube OAuth error: {data.get('error_description', data)}")
            return data

    async def _get_channel_id(self) -> Optional[str]:
        resp = await self._client.get(
            f"{YOUTUBE_API_URL}/channels",
            params={
                "part": "id",
                "mine": "true",
            },
            headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
        )
        if resp.status_code == 200:
            items = resp.json().get("items", [])
            return items[0]["id"] if items else None
        return None

    async def validate_connection(self) -> bool:
        try:
            channel_id = await self._get_channel_id()
            return channel_id is not None
        except Exception:
            return False

    async def fetch_inbox(self) -> list[InboxItem]:
        """Fetch recent comments across the channel's videos."""
        items: list[InboxItem] = []
        try:
            channel_id = await self._get_channel_id()
            if not channel_id:
                return items

            # Get recent videos
            videos_resp = await self._client.get(
                f"{YOUTUBE_API_URL}/search",
                params={
                    "part": "id",
                    "channelId": channel_id,
                    "maxResults": 10,
                    "order": "date",
                    "type": "video",
                },
                headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
            )
            if videos_resp.status_code != 200:
                return items

            video_ids = [
                item.get("id", {}).get("videoId", "")
                for item in videos_resp.json().get("items", [])
            ]
            video_ids = [vid for vid in video_ids if vid]

            # Get comment threads for those videos
            for vid in video_ids[:5]:
                comments_resp = await self._client.get(
                    f"{YOUTUBE_API_URL}/commentThreads",
                    params={
                        "part": "snippet",
                        "videoId": vid,
                        "maxResults": 5,
                    },
                    headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
                )
                if comments_resp.status_code == 200:
                    for thread in comments_resp.json().get("items", []):
                        snippet = thread.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
                        items.append(
                            InboxItem(
                                id=f"yt_{thread.get('id', '')}",
                                platform="youtube",
                                author=snippet.get("authorDisplayName", "Người dùng"),
                                kind="comment",
                                time=_format_timestamp(snippet.get("publishedAt", "")),
                                snippet=snippet.get("textDisplay", "")[:280],
                            )
                        )
        except Exception as exc:
            _log.warning("YouTube inbox fetch error: %s", exc)

        return items

    async def publish_post(self, draft: PostDraft) -> PublishResult:
        # YouTube video upload requires the YouTube Data API v3 videos.insert
        # endpoint with resumable upload. This is a heavyweight operation.
        return PublishResult(
            success=False,
            error="Đăng video YouTube yêu cầu tải lên qua YouTube Studio. Vui lòng dùng Shorts Maker.",
        )

    async def fetch_analytics(self, period: str = "30d") -> AnalyticsData:
        try:
            channel_id = await self._get_channel_id()
            if not channel_id:
                return AnalyticsData(platform="youtube", followers=0, engagement_rate=0.0, posts_count=0, period=period)

            # Channel statistics
            stats_resp = await self._client.get(
                f"{YOUTUBE_API_URL}/channels",
                params={"part": "statistics", "id": channel_id},
                headers={"Authorization": f"Bearer {self._token.access_token}"} if self._token else {},
            )
            if stats_resp.status_code == 200:
                stats = stats_resp.json().get("items", [{}])[0].get("statistics", {})
                subscribers = int(stats.get("subscriberCount", 0))
                video_count = int(stats.get("videoCount", 0))
                view_count = int(stats.get("viewCount", 0))

                # Engagement = views per subscriber (simplified)
                eng = round(view_count / max(subscribers, 1) * 100, 2) if subscribers else 0.0

                return AnalyticsData(
                    platform="youtube",
                    followers=subscribers,
                    engagement_rate=min(eng, 100.0),
                    posts_count=video_count,
                    period=period,
                )
        except Exception as exc:
            _log.warning("YouTube analytics error: %s", exc)

        return AnalyticsData(platform="youtube", followers=0, engagement_rate=0.0, posts_count=0, period=period)


def _format_timestamp(ts: str) -> str:
    if not ts:
        return ""
    try:
        from datetime import datetime, timezone

        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        diff = now - dt
        if diff.days > 0:
            return f"{diff.days}d"
        if diff.seconds >= 3600:
            return f"{diff.seconds // 3600}h"
        if diff.seconds >= 60:
            return f"{diff.seconds // 60}m"
        return "vừa xong"
    except Exception:
        return ""
