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
        """Upload a video to YouTube using the Google API client (resumable upload)."""
        if not draft.media_urls:
            return PublishResult(success=False, error="YouTube yêu cầu một file video để đăng.")
        if not self._token:
            return PublishResult(success=False, error="Phiên đăng nhập YouTube hết hạn — vui lòng kết nối lại.")

        try:
            import tempfile
            import os
            import asyncio
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload
            from google.oauth2.credentials import Credentials

            creds = Credentials(
                token=self._token.access_token,
                refresh_token=self._token.refresh_token,
                token_uri=YOUTUBE_TOKEN_URL,
                client_id=settings.youtube_client_id,
                client_secret=settings.youtube_client_secret,
            )

            video_url = draft.media_urls[0]
            title = draft.caption[:100] if draft.caption else "Untitled"
            description = draft.caption or ""

            # Download video to a temp file for the Google SDK (requires a file path)
            video_bytes, content_type = await _fetch_video_bytes(video_url)

            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
                tmp.write(video_bytes)
                tmp_path = tmp.name

            try:
                # Run synchronous Google SDK call in a thread to avoid blocking the event loop
                def _upload() -> dict:
                    youtube = build("youtube", "v3", credentials=creds)
                    body = {
                        "snippet": {
                            "title": title,
                            "description": description,
                            "categoryId": "22",  # People & Blogs
                        },
                        "status": {"privacyStatus": "public"},
                    }
                    media = MediaFileUpload(
                        tmp_path,
                        mimetype=content_type or "video/mp4",
                        resumable=True,
                    )
                    request = youtube.videos().insert(
                        part="snippet,status",
                        body=body,
                        media_body=media,
                    )
                    response = None
                    while response is None:
                        _, response = request.next_chunk()
                    return response

                response = await asyncio.get_event_loop().run_in_executor(None, _upload)
            finally:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

            video_id = response.get("id", "")
            return PublishResult(
                success=True,
                post_id=video_id,
                post_url=f"https://www.youtube.com/watch?v={video_id}",
            )

        except Exception as exc:
            _log.error("YouTube publish error: %s", exc)
            return PublishResult(success=False, error=str(exc))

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


async def _fetch_video_bytes(url: str) -> tuple[bytes, str]:
    """Fetch video from a URL and return (bytes, content_type)."""
    async with httpx.AsyncClient(timeout=300.0, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "video/mp4").split(";")[0].strip()
        return resp.content, content_type
