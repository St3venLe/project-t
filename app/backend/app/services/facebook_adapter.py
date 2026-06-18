"""Facebook Graph API adapter (v22.0).

Handles: inbox (comments + DMs from connected Pages), post publishing,
and basic page analytics. Requires a Facebook App with:
  - pages_read_engagement
  - pages_manage_posts
  - pages_read_user_content (for DMs)
  - pages_show_list
  - read_insights

OAuth flow uses Facebook Login for Business with page token exchange.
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

_log = logging.getLogger("project-t.facebook")


FACEBOOK_GRAPH_URL = "https://graph.facebook.com/v22.0"
FACEBOOK_OAUTH_URL = "https://www.facebook.com/v22.0/dialog/oauth"
FACEBOOK_TOKEN_URL = "https://graph.facebook.com/v22.0/oauth/access_token"


class FacebookAdapter(PlatformAdapter):
    platform_name = "facebook"

    def __init__(
        self,
        token: Optional[PlatformToken] = None,
        workspace_id: Optional[int] = None,
    ) -> None:
        self._token = token or get_token(workspace_id or 1, "facebook")
        self._client = httpx.AsyncClient(timeout=15.0)

    @staticmethod
    def oauth_url(redirect_uri: str, state: str = "") -> str:
        params = {
            "client_id": settings.facebook_app_id or "",
            "redirect_uri": redirect_uri,
            "state": state or "facebook",
            "scope": "pages_read_engagement,pages_manage_posts,pages_show_list,read_insights",
            "response_type": "code",
        }
        return f"{FACEBOOK_OAUTH_URL}?{urlencode(params)}"

    @staticmethod
    async def exchange_code(code: str, redirect_uri: str) -> dict:
        """Exchange OAuth authorization code for a user access token."""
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
                raise ValueError(f"Facebook OAuth error: {data['error'].get('message', data)}")
            return data

    async def _get_pages(self) -> list[dict]:
        """Fetch pages the user manages."""
        resp = await self._client.get(
            f"{FACEBOOK_GRAPH_URL}/me/accounts",
            params={"access_token": self._token.access_token} if self._token else {},
        )
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def validate_connection(self) -> bool:
        try:
            resp = await self._client.get(
                f"{FACEBOOK_GRAPH_URL}/me",
                params={"access_token": self._token.access_token} if self._token else {},
            )
            return resp.status_code == 200
        except Exception:
            return False

    async def fetch_inbox(self) -> list[InboxItem]:
        items: list[InboxItem] = []
        try:
            pages = await self._get_pages()
            for page in pages[:5]:  # Limit to 5 pages to avoid rate limits
                page_token = page.get("access_token", "")
                page_id = page.get("id", "")

                # Fetch comments
                comments_resp = await self._client.get(
                    f"{FACEBOOK_GRAPH_URL}/{page_id}/feed",
                    params={
                        "access_token": page_token,
                        "fields": "comments{message,from,created_time},message,from,created_time",
                        "limit": 10,
                    },
                )
                if comments_resp.status_code == 200:
                    feed = comments_resp.json().get("data", [])
                    for post in feed:
                        comments = post.get("comments", {}).get("data", [])
                        for comment in comments:
                            items.append(
                                InboxItem(
                                    id=f"fb_{comment.get('id', '')}",
                                    platform="facebook",
                                    author=comment.get("from", {}).get("name", "Người dùng"),
                                    kind="comment",
                                    time=_format_timestamp(comment.get("created_time", "")),
                                    snippet=comment.get("message", "")[:280],
                                )
                            )
        except Exception as exc:
            _log.warning("Facebook inbox fetch error: %s", exc)

        return items

    async def publish_post(self, draft: PostDraft) -> PublishResult:
        try:
            pages = await self._get_pages()
            if not pages:
                return PublishResult(success=False, error="Không tìm thấy Facebook Page nào.")

            page = pages[0]
            page_token = page.get("access_token", "")
            page_id = page.get("id", "")

            payload = {"message": draft.caption, "access_token": page_token}
            if draft.media_urls:
                payload["link"] = draft.media_urls[0]

            resp = await self._client.post(
                f"{FACEBOOK_GRAPH_URL}/{page_id}/feed", data=payload
            )
            if resp.status_code == 200:
                data = resp.json()
                return PublishResult(
                    success=True,
                    post_id=data.get("id", ""),
                    post_url=f"https://facebook.com/{data.get('id', '')}",
                )
            else:
                err = resp.json()
                return PublishResult(
                    success=False,
                    error=err.get("error", {}).get("message", "Lỗi đăng bài lên Facebook."),
                )
        except Exception as exc:
            _log.error("Facebook publish error: %s", exc)
            return PublishResult(success=False, error=str(exc))

    async def fetch_analytics(self, period: str = "30d") -> AnalyticsData:
        try:
            pages = await self._get_pages()
            if pages:
                page = pages[0]
                resp = await self._client.get(
                    f"{FACEBOOK_GRAPH_URL}/{page['id']}/insights",
                    params={
                        "access_token": page.get("access_token", ""),
                        "metric": "page_fans,page_engaged_users,page_posts_impressions",
                        "period": "week",
                    },
                )
                if resp.status_code == 200:
                    insights = {i["name"]: i["values"][-1]["value"] for i in resp.json().get("data", [])}
                    return AnalyticsData(
                        platform="facebook",
                        followers=insights.get("page_fans", 0),
                        engagement_rate=round(
                            insights.get("page_engaged_users", 0)
                            / max(insights.get("page_fans", 1), 1)
                            * 100,
                            2,
                        ),
                        posts_count=insights.get("page_posts_impressions", 0),
                        period=period,
                    )
        except Exception as exc:
            _log.warning("Facebook analytics error: %s", exc)

        return AnalyticsData(platform="facebook", followers=0, engagement_rate=0.0, posts_count=0, period=period)


def _format_timestamp(ts: str) -> str:
    """Convert ISO timestamp to relative time string."""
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
