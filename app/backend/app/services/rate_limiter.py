"""Token-bucket rate limiter for external API calls.

Each platform gets its own bucket to avoid hitting rate limits.
Facebook: 200 calls/hour per user
TikTok: 100 calls/day per app
YouTube: 10,000 units/day (each call costs 1-300 units)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class TokenBucket:
    capacity: float
    refill_rate: float  # tokens per second
    tokens: float = field(default=0.0)
    last_refill: float = field(default_factory=time.monotonic)

    def __post_init__(self) -> None:
        self.tokens = self.capacity

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

    def consume(self, tokens: float = 1.0) -> bool:
        self._refill()
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False

    @property
    def available(self) -> float:
        self._refill()
        return self.tokens


class RateLimiter:
    """Per-platform rate limiter using token buckets."""

    _BUCKETS: dict[str, TokenBucket] = {}

    @classmethod
    def _ensure_bucket(cls, platform: str) -> TokenBucket:
        if platform not in cls._BUCKETS:
            # Default: 10 calls/second, burst 20
            cls._BUCKETS[platform] = TokenBucket(capacity=20, refill_rate=10)
        return cls._BUCKETS[platform]

    @classmethod
    def check(cls, platform: str) -> bool:
        """Return True if a call can proceed."""
        return cls._ensure_bucket(platform).consume(1)

    @classmethod
    def available(cls, platform: str) -> float:
        return cls._ensure_bucket(platform).available

    @classmethod
    def wait_seconds(cls, platform: str) -> float:
        """Estimated seconds until a token is available."""
        available = cls.available(platform)
        if available >= 1:
            return 0.0
        return (1 - available) / cls._ensure_bucket(platform).refill_rate
