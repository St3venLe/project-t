"""Pydantic request/response models for all Project T API endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ---- Auth ----
class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    success: bool
    token: str | None = None
    error: str | None = None


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    confirm_password: str


class UserResponse(BaseModel):
    name: str
    role: str
    initials: str


# ---- Dashboard ----
class DashboardStat(BaseModel):
    label: str
    value: str
    delta: str
    trend: str  # "up" | "down"


class TrendingTopic(BaseModel):
    title: str
    vol: str


class ConnectedAccount(BaseModel):
    platform: str
    name: str
    connected: bool


class DashboardResponse(BaseModel):
    stats: list[DashboardStat]
    trending: list[TrendingTopic]
    accounts: list[ConnectedAccount]


# ---- Inbox ----
class InboxMessage(BaseModel):
    id: int
    platform: str
    author: str
    kind: str  # "comment" | "dm" | "mention"
    time: str
    snippet: str


class InboxUpdate(BaseModel):
    liked: bool | None = None
    archived: bool | None = None


# ---- Composer / Posts ----
class GenerateCaptionRequest(BaseModel):
    context: str = ""


class GenerateCaptionResponse(BaseModel):
    caption: str


class SuggestHashtagsRequest(BaseModel):
    text: str = ""


class SuggestHashtagsResponse(BaseModel):
    hashtags: str


class RewriteToneRequest(BaseModel):
    text: str
    tone: str  # "Professional" | "Casual" | "Bold"


class RewriteToneResponse(BaseModel):
    text: str


class PublishRequest(BaseModel):
    caption: str
    platforms: list[str]
    media_url: str | None = None


class ScheduleRequest(BaseModel):
    caption: str
    platforms: list[str]
    scheduled_at: str  # ISO 8601
    media_url: str | None = None


class PostResponse(BaseModel):
    id: int
    caption: str
    platforms: list[str]
    status: str  # "draft" | "scheduled" | "published"
    scheduled_at: str | None = None
    created_at: str


# ---- Shorts ----
class ShortsJobRequest(BaseModel):
    source: str  # "url" | "upload"
    url: str | None = None


class ShortsJobResponse(BaseModel):
    job_id: str
    status: str  # "queued" | "running" | "completed" | "failed"


class ShortsJobStatus(BaseModel):
    job_id: str
    status: str
    progress: int = 0  # 0-100
    clips: list[dict[str, Any]] | None = None


# ---- Settings ----
class SettingsUpdate(BaseModel):
    workspace_name: str | None = None
    timezone: str | None = None
    language: str | None = None


class SettingsResponse(BaseModel):
    workspace_name: str
    timezone: str
    language: str = "vi"


# ---- Media ----
class MediaUploadResponse(BaseModel):
    success: bool
    url: str | None = None
    error: str | None = None


# ---- Dashboard Insights ----
class EngagementTrendPoint(BaseModel):
    date: str
    rate: float


class BestPostingTime(BaseModel):
    day_of_week: str
    hour: int
    avg_engagement: float


class PlatformBreakdown(BaseModel):
    platform: str
    posts: int
    avg_engagement: float
    followers: int


class TopPost(BaseModel):
    id: int
    caption: str
    platform: str
    engagement: int
    date: str


class ContentMix(BaseModel):
    images: float
    videos: float
    text: float
    links: float


class InsightsResponse(BaseModel):
    engagement_trend: list[EngagementTrendPoint]
    best_posting_times: list[BestPostingTime]
    platform_breakdown: list[PlatformBreakdown]
    top_posts: list[TopPost]
    content_mix: ContentMix


# ---- Templates ----
class TemplateResponse(BaseModel):
    id: int
    name: str
    caption: str
    platforms: list[str]
    category: str
    created_at: str | None = None


class TemplateCreateRequest(BaseModel):
    name: str
    caption: str
    platforms: list[str] = []
    category: str = "custom"


# ---- Bulk Scheduling ----
class BulkScheduleItem(BaseModel):
    caption: str
    platforms: list[str] = []
    scheduled_at: str | None = None  # ISO 8601


class BulkScheduleRequest(BaseModel):
    posts: list[BulkScheduleItem]


# ---- Media Files ----
class MediaFileResponse(BaseModel):
    id: int
    filename: str
    url: str
    size_bytes: int = 0
    content_type: str = ""
    created_at: str | None = None


# ---- Common ----
class ErrorResponse(BaseModel):
    success: bool = False
    error: str
