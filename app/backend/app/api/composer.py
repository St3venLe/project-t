"""Composer API: AI caption generation, hashtag suggestions, tone rewriting."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.config import settings
from app.models import (
    GenerateCaptionRequest,
    GenerateCaptionResponse,
    SuggestHashtagsRequest,
    SuggestHashtagsResponse,
    RewriteToneRequest,
    RewriteToneResponse,
)
from app.services.ai_provider import AIProvider

router = APIRouter(prefix="/api/composer", tags=["composer"])

_provider = AIProvider(settings)


@router.post("/generate", response_model=GenerateCaptionResponse)
def generate_caption(
    payload: GenerateCaptionRequest,
    _current_user: dict = Depends(get_current_user),
) -> GenerateCaptionResponse:
    try:
        caption = _provider.generate_caption(payload.context)
        return GenerateCaptionResponse(caption=caption)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to generate caption", "code": "COMPOSER_GENERATE_ERROR"},
        ) from exc


@router.post("/hashtags", response_model=SuggestHashtagsResponse)
def suggest_hashtags(
    payload: SuggestHashtagsRequest,
    _current_user: dict = Depends(get_current_user),
) -> SuggestHashtagsResponse:
    try:
        hashtags = _provider.suggest_hashtags(payload.text)
        return SuggestHashtagsResponse(hashtags=hashtags)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to suggest hashtags", "code": "COMPOSER_HASHTAGS_ERROR"},
        ) from exc


@router.post("/rewrite", response_model=RewriteToneResponse)
def rewrite_tone(
    payload: RewriteToneRequest,
    _current_user: dict = Depends(get_current_user),
) -> RewriteToneResponse:
    try:
        text = _provider.rewrite_tone(payload.text, payload.tone)
        return RewriteToneResponse(text=text)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to rewrite tone", "code": "COMPOSER_REWRITE_ERROR"},
        ) from exc
