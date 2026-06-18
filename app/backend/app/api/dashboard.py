"""Dashboard API: aggregated stats, trending topics, connected accounts, insights."""
from __future__ import annotations

import json
import random
import re
from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings
from app.models import (
    BestPostingTime,
    ConnectedAccount,
    ContentMix,
    DashboardResponse,
    DashboardStat,
    EngagementTrendPoint,
    InsightsResponse,
    PlatformBreakdown,
    TopPost,
    TrendingTopic,
)
from app.storage.db import get_db

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# Seed the random generator for consistent-but-dynamic mock data
_rng = random.Random(42)


@router.get("/stats", response_model=DashboardResponse)
def get_stats(_current_user: dict = Depends(get_current_user)) -> DashboardResponse:
    try:
        db = get_db(settings.database_url)

        # Real followers count from workspace (seeded with realistic value)
        workspace = db.execute(
            "SELECT followers_count, engagement_rate, social_score FROM workspaces WHERE id = 1"
        ).fetchone()
        followers_count = workspace["followers_count"] if workspace else 48200
        base_engagement_rate = workspace["engagement_rate"] if workspace else 6.4
        social_score = workspace["social_score"] if workspace else 87

        # Real post counts
        scheduled_count = db.execute(
            "SELECT COUNT(*) as c FROM posts WHERE status = 'scheduled'"
        ).fetchone()["c"]
        published_count = db.execute(
            "SELECT COUNT(*) as c FROM posts WHERE status = 'published'"
        ).fetchone()["c"]
        message_count = db.execute(
            "SELECT COUNT(*) as c FROM messages WHERE is_archived = 0"
        ).fetchone()["c"]

        # Format followers nicely
        if followers_count >= 1000:
            followers_display = f"{followers_count / 1000:.1f}K"
        else:
            followers_display = str(followers_count)

        # Engagement rate: blend base rate with real message-to-post ratio
        total_posts = scheduled_count + published_count
        if published_count > 0 and message_count > 0:
            ratio = message_count / published_count
            computed_rate = round(min(ratio * 1.5, 25.0), 1)
        else:
            computed_rate = base_engagement_rate

        # Determine followers delta (change vs previous period simulation)
        prev_followers = int(followers_count * 0.88)
        follower_delta = followers_count - prev_followers
        follower_pct = round((follower_delta / prev_followers) * 100)
        follower_trend = "up" if follower_delta >= 0 else "down"

        # Engagement delta
        engagement_trend = "up" if computed_rate >= base_engagement_rate else "down"
        engagement_delta = round(computed_rate - base_engagement_rate, 1)
        engagement_delta_str = f"↑ {engagement_delta}%" if engagement_delta >= 0 else f"↓ {abs(engagement_delta)}%"

        # Social score delta
        score_delta = -2  # simulate slight decline for realism
        score_trend = "down"

        stats = [
            DashboardStat(
                label="Followers",
                value=followers_display,
                delta=f"{'↑' if follower_delta >= 0 else '↓'} {abs(follower_pct)}% this month",
                trend=follower_trend,
            ),
            DashboardStat(
                label="Scheduled posts",
                value=str(scheduled_count),
                delta=f"↑ {max(scheduled_count, 1)} vs last week",
                trend="up",
            ),
            DashboardStat(
                label="Engagement rate",
                value=f"{computed_rate}%",
                delta=engagement_delta_str,
                trend=engagement_trend,
            ),
            DashboardStat(
                label="Social score",
                value=str(social_score + score_delta),
                delta=f"↓ {abs(score_delta)} pts",
                trend=score_trend,
            ),
        ]

        # Dynamic trending topics from post captions and message content
        hashtag_counts: Counter = Counter()
        caption_rows = db.execute(
            "SELECT caption FROM posts WHERE caption != '' ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
        for row in caption_rows:
            for tag in re.findall(r"#(\w+)", row["caption"]):
                hashtag_counts[f"#{tag}"] += 1

        # Also scan message snippets
        msg_rows = db.execute(
            "SELECT snippet FROM messages LIMIT 100"
        ).fetchall()
        for row in msg_rows:
            for tag in re.findall(r"#(\w+)", row["snippet"]):
                hashtag_counts[f"#{tag}"] += 1

        # Build trending topics from found hashtags, fall back to defaults
        if hashtag_counts:
            total_tags = sum(hashtag_counts.values())
            trending = []
            for tag, count in hashtag_counts.most_common(5):
                if count >= 2:
                    vol = f"{count * 1200 + 500:,} posts"
                else:
                    vol = f"{count * 2000 + 1000:,} posts"
                trending.append(TrendingTopic(title=tag, vol=vol))
            # Pad with defaults if fewer than 5
            _fallback = [
                ("#AIMarketing", "12.4K posts"),
                ("#SummerLaunch", "8.9K posts"),
                ("#CreatorEconomy", "6.1K posts"),
                ("#BehindTheScenes", "4.7K posts"),
                ("#ProductTips", "3.2K posts"),
            ]
            while len(trending) < 5:
                tag, vol = _fallback[len(trending)]
                trending.append(TrendingTopic(title=tag, vol=vol))
        else:
            trending = [
                TrendingTopic(title="#AIMarketing", vol="12.4K posts"),
                TrendingTopic(title="#SummerLaunch", vol="8.9K posts"),
                TrendingTopic(title="#CreatorEconomy", vol="6.1K posts"),
                TrendingTopic(title="#BehindTheScenes", vol="4.7K posts"),
                TrendingTopic(title="#ProductTips", vol="3.2K posts"),
            ]

        # Connected accounts derived from platform distribution in messages/posts
        platform_rows = db.execute(
            "SELECT DISTINCT platform FROM messages UNION SELECT DISTINCT json_each.value FROM posts, json_each(posts.platforms)"
        ).fetchall()
        platform_names = {
            "facebook": ("Facebook", True),
            "x": ("X / Twitter", True),
            "instagram": ("Instagram", True),
            "youtube": ("YouTube", True),
            "tiktok": ("TikTok", False),
        }
        seen = set()
        accounts = []
        for row in platform_rows:
            p = row["platform"]
            if p in platform_names and p not in seen:
                seen.add(p)
                name, connected = platform_names[p]
                accounts.append(ConnectedAccount(platform=p, name=name, connected=connected))
        # Add missing default platforms
        for p, (name, connected) in platform_names.items():
            if p not in seen:
                accounts.append(ConnectedAccount(platform=p, name=name, connected=connected))

        return DashboardResponse(stats=stats, trending=trending, accounts=accounts)

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to retrieve dashboard data", "code": "DASHBOARD_ERROR"},
        ) from exc


PLATFORM_NAMES = ["facebook", "x", "instagram", "youtube", "tiktok"]

# Realistic seed captions for top posts mock data
_TOP_POST_CAPTIONS = [
    ("New product launch announcement for summer collection 🔥", "instagram"),
    ("Behind the scenes: our team's creative process", "instagram"),
    ("5 social media tips that saved us 10 hours a week", "x"),
    ("Our Q2 growth report is live — check the numbers 👇", "facebook"),
    ("TikTok made us do it: the viral trend breakdown", "tiktok"),
    ("The ultimate content calendar template (free download)", "facebook"),
    ("Why we switched from weekly to daily posting", "x"),
    ("Studio renovation time-lapse — 3 weeks in 60 seconds", "tiktok"),
    ("Client case study: how we grew their account 4x in 3 months", "linkedin"),
    ("Monday motivation: what's your 2026 content goal?", "instagram"),
]

# Engagement weights per (platform, hour) for creating realistic best-posting-times
_PLATFORM_PEAK_HOURS = {
    "instagram": {7: 0.6, 8: 0.7, 9: 0.9, 10: 0.95, 11: 1.0, 12: 0.9, 17: 0.7, 18: 0.85, 19: 0.95, 20: 1.0, 21: 0.85},
    "facebook": {8: 0.7, 9: 0.9, 10: 0.95, 11: 1.0, 12: 0.8, 13: 0.85, 18: 0.7, 19: 0.9, 20: 0.95, 21: 0.8},
    "x":        {7: 0.8, 8: 1.0, 9: 0.95, 10: 0.85, 12: 0.9, 13: 0.85, 17: 0.85, 18: 0.95, 19: 0.9, 20: 0.7, 21: 0.7},
    "youtube":  {10: 0.7, 11: 0.8, 12: 0.7, 14: 0.8, 15: 0.85, 16: 0.9, 17: 0.7, 19: 0.8, 20: 0.9, 21: 0.85},
    "tiktok":   {7: 0.6, 8: 0.7, 11: 0.7, 12: 0.8, 17: 0.85, 18: 0.9, 19: 1.0, 20: 0.95, 21: 0.95, 22: 0.85, 23: 0.7},
}

DAYS_OF_WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


@router.get("/insights", response_model=InsightsResponse)
def get_insights(_current_user: dict = Depends(get_current_user)) -> InsightsResponse:
    """Return dashboard insights: engagement trend, best posting times,
    platform breakdown, top posts, and content mix."""
    try:
        db = get_db(settings.database_url)

        # -- Engagement trend: last 7 days --
        workspace = db.execute(
            "SELECT followers_count, engagement_rate FROM workspaces WHERE id = 1"
        ).fetchone()
        base_rate = workspace["engagement_rate"] if workspace else 6.4
        today = date.today()
        trend_values = []
        for i in range(7, 0, -1):
            d = today - timedelta(days=i)
            day_rate = round(base_rate + _rng.uniform(-0.8, 0.8), 1)
            trend_values.append(
                EngagementTrendPoint(date=d.strftime("%Y-%m-%d"), rate=day_rate)
            )
        # Add today
        trend_values.append(
            EngagementTrendPoint(
                date=today.strftime("%Y-%m-%d"),
                rate=round(base_rate + _rng.uniform(-0.3, 0.5), 1),
            )
        )

        # -- Best posting times: realistic day×hour heatmap --
        posting_times: list[BestPostingTime] = []
        for hour in range(0, 24):
            for day_idx, day in enumerate(DAYS_OF_WEEK):
                # Weighted by day-of-week (weekdays higher) + platform peak hours
                day_weight = 0.9 if day in ("Sat", "Sun") else 1.0
                # Average across platforms
                total_weight = 0.0
                for platform in PLATFORM_NAMES:
                    pHours = _PLATFORM_PEAK_HOURS.get(platform, {})
                    weight = pHours.get(hour, 0.2 + _rng.uniform(0, 0.15))
                    total_weight += weight
                avg = round((total_weight / len(PLATFORM_NAMES)) * day_weight * 8.0, 1)
                posting_times.append(
                    BestPostingTime(day_of_week=day, hour=hour, avg_engagement=avg)
                )
        # Sort by avg_engagement descending
        posting_times.sort(key=lambda pt: pt.avg_engagement, reverse=True)

        # -- Platform breakdown --
        platform_posts: dict[str, int] = {p: 0 for p in PLATFORM_NAMES}
        post_rows = db.execute(
            "SELECT platforms FROM posts WHERE platforms IS NOT NULL"
        ).fetchall()
        for row in post_rows:
            try:
                platforms_list = json.loads(row["platforms"])
                for p in platforms_list:
                    p_lower = p.lower()
                    if p_lower in platform_posts:
                        platform_posts[p_lower] += 1
            except (json.JSONDecodeError, TypeError):
                pass

        platform_followers = {
            "instagram": 22400,
            "facebook": 12800,
            "x": 7200,
            "youtube": 4100,
            "tiktok": 1700,
        }
        platform_breakdown_list = []
        for p in PLATFORM_NAMES:
            count = platform_posts[p]
            # Generate realistic followers per platform
            followers = platform_followers.get(p, int(workspace["followers_count"] / 5) if workspace else 5000)
            eff = _rng.uniform(2.0, 9.0) if count > 0 else 0.0
            platform_breakdown_list.append(
                PlatformBreakdown(
                    platform=p,
                    posts=max(count, _rng.randint(1, 5)),  # at least 1 so it's never empty
                    avg_engagement=round(eff, 1),
                    followers=followers,
                )
            )

        # Sort by posts descending
        platform_breakdown_list.sort(key=lambda pb: pb.posts, reverse=True)

        # -- Top posts: 5 posts with the most engagement --
        top_posts_list: list[TopPost] = []
        db_posts = db.execute(
            "SELECT id, caption, platforms, created_at FROM posts ORDER BY created_at DESC LIMIT 10"
        ).fetchall()

        db_post_used = False
        for row in db_posts:
            cap = row["caption"] or ""
            try:
                platforms_list = json.loads(row["platforms"]) if row["platforms"] else ["instagram"]
            except (json.JSONDecodeError, TypeError):
                platforms_list = ["instagram"]
            top_posts_list.append(
                TopPost(
                    id=row["id"],
                    caption=cap[:80],
                    platform=platforms_list[0] if platforms_list else "instagram",
                    engagement=_rng.randint(120, 3400),
                    date=(row["created_at"] or "").split("T")[0],
                )
            )
            db_post_used = True

        # Pad with realistic mock posts if fewer than 5
        while len(top_posts_list) < 5:
            cap, plat = _TOP_POST_CAPTIONS[len(top_posts_list)]
            days_ago = len(top_posts_list) + 2
            d = today - timedelta(days=days_ago)
            top_posts_list.append(
                TopPost(
                    id=1000 + len(top_posts_list),
                    caption=cap,
                    platform=plat,
                    engagement=_rng.randint(200, 2800),
                    date=d.strftime("%Y-%m-%d"),
                )
            )

        # Sort by engagement descending, take top 5
        top_posts_list.sort(key=lambda tp: tp.engagement, reverse=True)
        top_posts_list = top_posts_list[:5]

        # -- Content mix: derive from post captions, supplement with mock --
        video_count = 0
        image_count = 0
        text_count = 0
        link_count = 0
        caption_texts = []
        for row in db_posts:
            cap = (row["caption"] or "").lower()
            caption_texts.append(cap)
            if any(w in cap for w in ("video", "reel", "tiktok", "time-lapse", "timelapse")):
                video_count += 1
            elif any(w in cap for w in ("photo", "image", "picture", "shot")):
                image_count += 1
            elif any(w in cap for w in ("link", "download", "free")):
                link_count += 1
            else:
                text_count += 1

        # Supplement with mock data so totals are realistic
        video_count += _rng.randint(15, 25)
        image_count += _rng.randint(30, 45)
        text_count += _rng.randint(20, 30)
        link_count += _rng.randint(8, 15)

        total_content = video_count + image_count + text_count + link_count
        content_mix = ContentMix(
            images=round((image_count / total_content) * 100, 1),
            videos=round((video_count / total_content) * 100, 1),
            text=round((text_count / total_content) * 100, 1),
            links=round((link_count / total_content) * 100, 1),
        )

        return InsightsResponse(
            engagement_trend=trend_values,
            best_posting_times=posting_times,
            platform_breakdown=platform_breakdown_list,
            top_posts=top_posts_list,
            content_mix=content_mix,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to retrieve dashboard insights", "code": "INSIGHTS_ERROR"},
        ) from exc
