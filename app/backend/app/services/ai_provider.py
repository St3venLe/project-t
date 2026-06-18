"""AI Provider — abstracts LLM calls for the Composer.

Supports OpenAI, Anthropic, and mock mode.
Mock mode (default) returns varied responses — no API cost.
"""
from __future__ import annotations

import logging
import time

from app.config import Settings

_log = logging.getLogger("project-t.ai_provider")

_AI_REQUEST_TIMEOUT = 30  # seconds
_AI_MAX_RETRIES = 2
_AI_RETRY_BACKOFF = 1.0  # seconds, doubles each retry


class AIProvider:
    def __init__(self, cfg: Settings):
        self._cfg = cfg
        self._mock = cfg.ai_mock
        if self._mock:
            _log.info("AI provider started in MOCK mode — no API calls will be made")

    # ---- Mock response pools (varied per request) ----

    _MOCK_CAPTIONS = [
        (
            "We rebuilt our entire workflow in a weekend — and shipped 3x faster. "
            "Here's the exact system we used, step by step. 👇"
        ),
        (
            "5 tools that saved us 20+ hours this week. No fluff, just what actually works. "
            "Swipe for the full breakdown. 🧵"
        ),
        (
            "Stop overthinking your content strategy. Here's the 3-step framework we use "
            "to go from idea to published in under 30 minutes. 🚀"
        ),
        (
            "Hot take: the algorithm rewards consistency over perfection every time. "
            "Here's what happened when we posted daily for 30 days straight. 📈"
        ),
        (
            "The one metric that matters more than engagement — and how to track it. "
            "Most creators miss this completely. 🔍"
        ),
    ]

    _MOCK_HASHTAGS_POOLS = [
        "#AIMarketing #CreatorEconomy #BuildInPublic #SocialStrategy #ContentTips",
        "#GrowthHacks #DigitalMarketing #ContentCreator #SocialMediaTips #ViralStrategy",
        "#ProductivityHacks #Workflow #Automation #CreatorLife #MarketingTips",
        "#TrendingNow #ContentStrategy #BrandBuilding #AudienceGrowth #SocialSMM",
        "#FutureOfWork #NoCode #IndieCreator #MarketingStrategy #OrganicGrowth",
    ]

    _MOCK_TONES = {
        "Professional": (
            "Our team rebuilt its publishing workflow over a single weekend, resulting in a "
            "3x increase in delivery speed. Below is the framework we followed, broken down step by step."
        ),
        "Casual": (
            "Okay so we basically tore down our whole workflow in one weekend 😅 and now we're "
            "shipping 3x faster. Here's exactly how we pulled it off 👇"
        ),
        "Bold": (
            "We 3x'd our output in ONE weekend. 🚀 Most teams overthink this — here's the "
            "dead-simple system that changed everything. Steal it 👇"
        ),
    }

    @staticmethod
    def _select_variant(pool: list[str], key: str) -> str:
        """Deterministically select a variant from pool based on string content."""
        idx = abs(hash(key)) % len(pool)
        return pool[idx]

    def generate_caption(self, context: str) -> str:
        if self._mock:
            result = self._select_variant(self._MOCK_CAPTIONS, context.strip() or "default")
            _log.debug("Mock caption generated (context=%r)", context[:60])
            return result
        return self._call_llm(
            f"Write a social media caption. Context: {context or 'General social media post'}. "
            "Make it engaging, use emojis naturally, and include a call to action."
        )

    def suggest_hashtags(self, text: str) -> str:
        if self._mock:
            result = self._select_variant(self._MOCK_HASHTAGS_POOLS, text.strip() or "default")
            _log.debug("Mock hashtags generated (text=%r)", text[:60])
            return result
        return self._call_llm(
            f"Suggest 5 trending hashtags for this social media post: {text or 'General post'}. "
            "Return only the hashtags separated by spaces."
        )

    def rewrite_tone(self, text: str, tone: str) -> str:
        if self._mock:
            result = self._MOCK_TONES.get(tone, text)
            _log.debug("Mock tone rewrite (%s) generated", tone)
            return result
        return self._call_llm(
            f"Rewrite this text in a {tone.lower()} tone. Keep the same meaning and length. "
            f"Text: {text}"
        )

    def _call_llm(self, prompt: str) -> str:
        """Real LLM call — OpenAI or Anthropic with retry + backoff."""
        provider = self._cfg.ai_provider

        if provider == "anthropic" and self._cfg.anthropic_api_key:
            return self._call_anthropic(prompt)
        elif self._cfg.openai_api_key:
            return self._call_openai(prompt)
        else:
            _log.warning(
                "No AI provider configured (provider=%s, openai_key=%s, anthropic_key=%s). "
                "Falling back to mock mode.",
                provider,
                "set" if self._cfg.openai_api_key else "unset",
                "set" if self._cfg.anthropic_api_key else "unset",
            )
            return self._select_variant(self._MOCK_CAPTIONS, prompt.strip() or "default")

    def _call_openai(self, prompt: str) -> str:
        last_error: Exception | None = None
        for attempt in range(1, _AI_MAX_RETRIES + 2):  # initial + retries
            try:
                from openai import OpenAI
                from openai import APITimeoutError, APIError

                client = OpenAI(api_key=self._cfg.openai_api_key, timeout=_AI_REQUEST_TIMEOUT)
                response = client.chat.completions.create(
                    model=self._cfg.ai_model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=300,
                )
                content = response.choices[0].message.content or ""
                if content:
                    _log.debug("OpenAI call succeeded (attempt %d)", attempt)
                    return content
            except APITimeoutError:
                _log.warning("OpenAI timeout (attempt %d/%d)", attempt, _AI_MAX_RETRIES + 1)
                last_error = None
            except APIError as exc:
                _log.warning("OpenAI API error (attempt %d/%d): %s", attempt, _AI_MAX_RETRIES + 1, exc)
                last_error = exc
            except Exception as exc:
                _log.error("OpenAI unexpected error (attempt %d/%d): %s", attempt, _AI_MAX_RETRIES + 1, exc)
                last_error = exc

            if attempt <= _AI_MAX_RETRIES:
                backoff = _AI_RETRY_BACKOFF * (2 ** (attempt - 1))
                _log.debug("Retrying OpenAI in %.1fs...", backoff)
                time.sleep(backoff)

        _log.error("OpenAI call failed after %d attempts — falling back to mock", _AI_MAX_RETRIES + 1)
        if last_error:
            _log.error("Last error: %s", last_error)
        return self._select_variant(self._MOCK_CAPTIONS, prompt.strip() or "default")

    def _call_anthropic(self, prompt: str) -> str:
        last_error: Exception | None = None
        for attempt in range(1, _AI_MAX_RETRIES + 2):
            try:
                import anthropic
                from anthropic import APITimeoutError, APIError

                client = anthropic.Anthropic(
                    api_key=self._cfg.anthropic_api_key,
                    timeout=_AI_REQUEST_TIMEOUT,
                )
                response = client.messages.create(
                    model=self._cfg.ai_model,
                    max_tokens=300,
                    messages=[{"role": "user", "content": prompt}],
                )
                content = response.content[0].text
                if content:
                    _log.debug("Anthropic call succeeded (attempt %d)", attempt)
                    return content
            except APITimeoutError:
                _log.warning("Anthropic timeout (attempt %d/%d)", attempt, _AI_MAX_RETRIES + 1)
                last_error = None
            except APIError as exc:
                _log.warning("Anthropic API error (attempt %d/%d): %s", attempt, _AI_MAX_RETRIES + 1, exc)
                last_error = exc
            except Exception as exc:
                _log.error("Anthropic unexpected error (attempt %d/%d): %s", attempt, _AI_MAX_RETRIES + 1, exc)
                last_error = exc

            if attempt <= _AI_MAX_RETRIES:
                backoff = _AI_RETRY_BACKOFF * (2 ** (attempt - 1))
                _log.debug("Retrying Anthropic in %.1fs...", backoff)
                time.sleep(backoff)

        _log.error("Anthropic call failed after %d attempts — falling back to mock", _AI_MAX_RETRIES + 1)
        if last_error:
            _log.error("Last error: %s", last_error)
        return self._select_variant(self._MOCK_CAPTIONS, prompt.strip() or "default")
