"""Instagram Graph API adapter.

Handles: feed posts, Reels, Stories, inbox comments, and basic analytics.
Uses the Instagram Graph API via a connected Facebook App.

Requirements:
  - A Facebook App with instagram_basic, instagram_content_publish,
    instagram_manage_comments, instagram_manage_insights permissions
  - An Instagram Professional (Business or Creator) account linked to a Facebook Page
  - INSTAGRAM_ACCOUNT_ID env var set to the IG Business Account ID

OAuth flow reuses the Facebook OAuth flow — the access token from Facebook
is valid for Instagram Graph API calls on the linked account.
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

_log = logging.getLogger("project-t.instagram")

GRAPH_URL = "https://graph.facebook.com/v22.0"
FACEBOOK_OAUTH_URL = "https://www.facebook.com/v22.0/dialog/oauth"
FACEBOOK_TOKEN_URL = "https://graph.facebook.com/v22.0/oauth/access_token"

_IG_SCOPES = ",".join([
    "instagram_basic",
    "instagram_content_publish",
    "instagram_manage_comments",
    "instagram_manage_insights",
    "pages_show_list",
    "pages_read_engagement",
])


class InstagramAdapter(PlatformAdapter):
    platform_name = "instagram"

    def __init__(
        self,
        token: Optional[PlatformToken] = None,
        workspace_id: Optional[int] = None,
    ) -> None:
        self._token = token or get_token(workspace_id or 1, "instagram")
        self._client = httpx.AsyncClient(timeout=30.0)

    @staticmethod
    def oauth_url(redirect_uri: str, state: str = "") -> str:
        params = {
            "client_id": settings.facebook_app_id or "",
            "redirect_uri": redirect_uri,
            "state": state or "instagram",
            "scope": _IG_SCOPES,
            "response_type": "code",
        }
        return f"{FACEBOOK_OAUTH_URL}?{urlencode(params)}"

    @staticmethod
    async def exchange_code(code: str, redirect_uri: str) -> dict:
        """Exchange OAuth code for a user access token, then resolve the IG account ID."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                FACEBOOK_TOKEN_URL,
                params={
                    "client_id": settings.facebook_app_id or "",
                    "client_secret": settings.facebook_app_secret or "",
                    "redirect_uri": redirect_uri,
                    "code": code,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            if "error" in data:
                raise ValueError(f"Instagram OAuth error: {data['error'].get('message', data)}")

            access_token = data.get("access_token", "")

            # Resolve Instagram Business Account ID from the linked Facebook Page
            ig_account_id = await _resolve_ig_account_id(client, access_token)
            if ig_account_id:
                data["ig_account_id"] = ig_account_id
                data["display_name"] = ig_account_id

            return data

    def _account_id(self) -> str:
        """Return the IG account ID from config or stored page_id."""
        if settings.instagram_account_id:
            return settings.instagram_account_id
        if self._token and self._token.page_id:
            return self._token.page_id
        return ""

    def _auth_params(self) -> dict:
        return {"access_token": self._token.access_token} if self._token else {}

    async def validate_connection(self) -> bool:
        account_id = self._account_id()
        if not account_id or not self._token:
            return False
        try:
            resp = await self._client.get(
                f"{GRAPH_URL}/{account_id}",
                params={"fields": "id,name", **self._auth_params()},
            )
            return resp.status_code == 200
        except Exception:
            return False

    async def fetch_inbox(self) -> list[InboxItem]:
        account_id = self._account_id()
        if not account_id:
            return []

        items: list[InboxItem] = []
        try:
            media_resp = await self._client.get(
                f"{GRAPH_URL}/{account_id}/media",
                params={
                    "fields": "id,timestamp,comments{text,username,timestamp}",
                    "limit": 10,
                    **self._auth_params(),
                },
            )
            if media_resp.status_code != 200:
                return items

            for media in media_resp.json().get("data", []):
                for comment in media.get("comments", {}).get("data", []):
                    items.append(
                        InboxItem(
                            id=f"ig_{comment.get('id', '')}",
                            platform="instagram",
                            author=comment.get("username", "Người dùng"),
                            kind="comment",
                            time=_format_timestamp(comment.get("timestamp", "")),
                            snippet=comment.get("text", "")[:280],
                        )
                    )
        except Exception as exc:
            _log.warning("Instagram inbox fetch error: %s", exc)

        return items

    async def publish_post(self, draft: PostDraft) -> PublishResult:
        """Publish a feed post or Reel. Requires at least one media URL."""
        account_id = self._account_id()
        if not account_id:
            return PublishResult(success=False, error="INSTAGRAM_ACCOUNT_ID chưa được cấu hình.")

        if not draft.media_urls:
            return PublishResult(success=False, error="Instagram yêu cầu ít nhất một ảnh hoặc video.")

        try:
            media_url = draft.media_urls[0]
            is_video = _is_video_url(media_url)

            container_params = {
                "caption": draft.caption,
                "access_token": self._token.access_token if self._token else "",
            }

            if is_video:
                container_params["media_type"] = "REELS"
                container_params["video_url"] = media_url
            else:
                container_params["image_url"] = media_url

            # Step 1: create media container
            container_resp = await self._client.post(
                f"{GRAPH_URL}/{account_id}/media",
                data=container_params,
            )
            if container_resp.status_code != 200:
                err = container_resp.json()
                return PublishResult(
                    success=False,
                    error=err.get("error", {}).get("message", "Lỗi tạo media container Instagram."),
                )

            creation_id = container_resp.json().get("id", "")
            if not creation_id:
                return PublishResult(success=False, error="Instagram không trả về container ID.")

            # Step 2: publish the container
            publish_resp = await self._client.post(
                f"{GRAPH_URL}/{account_id}/media_publish",
                data={
                    "creation_id": creation_id,
                    "access_token": self._token.access_token if self._token else "",
                },
            )
            if publish_resp.status_code == 200:
                post_id = publish_resp.json().get("id", "")
                return PublishResult(
                    success=True,
                    post_id=post_id,
                    post_url=f"https://www.instagram.com/p/{post_id}/",
                )

            err = publish_resp.json()
            return PublishResult(
                success=False,
                error=err.get("error", {}).get("message", "Lỗi đăng bài lên Instagram."),
            )

        except Exception as exc:
            _log.error("Instagram publish error: %s", exc)
            return PublishResult(success=False, error=str(exc))

    async def publish_story(self, media_url: str, caption: str = "") -> PublishResult:
        """Publish an Instagram Story (image or video)."""
        account_id = self._account_id()
        if not account_id:
            return PublishResult(success=False, error="INSTAGRAM_ACCOUNT_ID chưa được cấu hình.")

        try:
            is_video = _is_video_url(media_url)
            container_params: dict = {
                "media_type": "STORIES",
                "access_token": self._token.access_token if self._token else "",
            }
            if is_video:
                container_params["video_url"] = media_url
            else:
                container_params["image_url"] = media_url

            container_resp = await self._client.post(
                f"{GRAPH_URL}/{account_id}/media",
                data=container_params,
            )
            if container_resp.status_code != 200:
                err = container_resp.json()
                return PublishResult(
                    success=False,
                    error=err.get("error", {}).get("message", "Lỗi tạo Story container Instagram."),
                )

            creation_id = container_resp.json().get("id", "")
            publish_resp = await self._client.post(
                f"{GRAPH_URL}/{account_id}/media_publish",
                data={
                    "creation_id": creation_id,
                    "access_token": self._token.access_token if self._token else "",
                },
            )
            if publish_resp.status_code == 200:
                return PublishResult(success=True, post_id=publish_resp.json().get("id", ""))

            err = publish_resp.json()
            return PublishResult(
                success=False,
                error=err.get("error", {}).get("message", "Lỗi đăng Story Instagram."),
            )

        except Exception as exc:
            _log.error("Instagram story publish error: %s", exc)
            return PublishResult(success=False, error=str(exc))

    async def fetch_analytics(self, period: str = "30d") -> AnalyticsData:
        account_id = self._account_id()
        if not account_id:
            return AnalyticsData(platform="instagram", followers=0, engagement_rate=0.0, posts_count=0, period=period)

        try:
            resp = await self._client.get(
                f"{GRAPH_URL}/{account_id}",
                params={
                    "fields": "followers_count,media_count",
                    **self._auth_params(),
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                followers = data.get("followers_count", 0)
                media_count = data.get("media_count", 0)

                # Fetch reach/impressions from insights
                insights_resp = await self._client.get(
                    f"{GRAPH_URL}/{account_id}/insights",
                    params={
                        "metric": "reach,impressions",
                        "period": "day",
                        "limit": 30,
                        **self._auth_params(),
                    },
                )
                engagement_rate = 0.0
                if insights_resp.status_code == 200:
                    metrics = {i["name"]: i["values"][-1]["value"] for i in insights_resp.json().get("data", [])}
                    reach = metrics.get("reach", 0)
                    engagement_rate = round(reach / max(followers, 1) * 100, 2) if followers else 0.0

                return AnalyticsData(
                    platform="instagram",
                    followers=followers,
                    engagement_rate=min(engagement_rate, 100.0),
                    posts_count=media_count,
                    period=period,
                )
        except Exception as exc:
            _log.warning("Instagram analytics error: %s", exc)

        return AnalyticsData(platform="instagram", followers=0, engagement_rate=0.0, posts_count=0, period=period)


async def _resolve_ig_account_id(client: httpx.AsyncClient, access_token: str) -> Optional[str]:
    """Resolve the Instagram Business Account ID linked to the user's Facebook Pages."""
    try:
        pages_resp = await client.get(
            f"{GRAPH_URL}/me/accounts",
            params={"access_token": access_token},
        )
        if pages_resp.status_code != 200:
            return None

        for page in pages_resp.json().get("data", []):
            page_id = page.get("id", "")
            page_token = page.get("access_token", "")
            ig_resp = await client.get(
                f"{GRAPH_URL}/{page_id}",
                params={"fields": "instagram_business_account", "access_token": page_token},
            )
            if ig_resp.status_code == 200:
                ig_account = ig_resp.json().get("instagram_business_account", {})
                if ig_account.get("id"):
                    return ig_account["id"]
    except Exception as exc:
        _log.warning("Could not resolve Instagram account ID: %s", exc)

    return None


def _is_video_url(url: str) -> bool:
    lower = url.lower().split("?")[0]
    return any(lower.endswith(ext) for ext in (".mp4", ".mov", ".mkv", ".webm", ".avi"))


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
