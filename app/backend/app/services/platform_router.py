"""Unified platform adapter protocol and router.

Defines the contract every platform adapter must fulfill, and provides
a router that delegates to the correct adapter based on platform name.

To add a new platform: implement PlatformAdapter and register it here.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable


# ── Data transfer objects ──
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class InboxItem:
    id: str
    platform: str
    author: str
    kind: str  # "comment" | "dm" | "mention"
    time: str
    snippet: str
    is_liked: bool = False
    is_archived: bool = False
    thread_url: Optional[str] = None


@dataclass(frozen=True)
class PostDraft:
    caption: str
    platforms: list[str]
    media_urls: list[str] = field(default_factory=list)
    scheduled_at: Optional[str] = None
    hashtags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PublishResult:
    success: bool
    post_id: Optional[str] = None
    post_url: Optional[str] = None
    error: Optional[str] = None


@dataclass(frozen=True)
class AnalyticsData:
    platform: str
    followers: int
    engagement_rate: float
    posts_count: int
    period: str  # "7d" | "30d" | "90d"


# ── Protocol ──
@runtime_checkable
class PlatformAdapter(Protocol):
    """Every platform adapter must implement this interface."""

    @property
    def platform_name(self) -> str: ...

    async def validate_connection(self) -> bool:
        """Check that the current token is valid and the API is reachable."""
        ...

    async def fetch_inbox(self) -> list[InboxItem]:
        """Retrieve the latest inbox items (comments, DMs, mentions)."""
        ...

    async def publish_post(self, draft: PostDraft) -> PublishResult:
        """Publish a post to this platform."""
        ...

    async def fetch_analytics(self, period: str = "30d") -> AnalyticsData:
        """Fetch analytics for the connected account."""
        ...


# ── Router ──
class PlatformRouter:
    """Delegates to the correct adapter for each platform."""

    def __init__(self) -> None:
        self._adapters: dict[str, PlatformAdapter] = {}

    def register(self, adapter: PlatformAdapter) -> None:
        self._adapters[adapter.platform_name] = adapter

    def get(self, platform: str) -> Optional[PlatformAdapter]:
        return self._adapters.get(platform)

    def list_platforms(self) -> list[str]:
        return sorted(self._adapters.keys())

    def has(self, platform: str) -> bool:
        return platform in self._adapters


# Global singleton
platform_router = PlatformRouter()
