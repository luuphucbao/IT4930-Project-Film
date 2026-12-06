"""Pydantic v2 request and response schemas for the MyCine Intelligence API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class MovieHint(BaseModel):
    slug: Optional[str] = None
    title: Optional[str] = None
    original_title: Optional[str] = None
    year: Optional[int] = None
    tmdb_id: Optional[str] = None
    imdb_id: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    description: Optional[str] = None


class ResolveEntityRequest(MovieHint):
    pass


class ResolveEntityResponse(BaseModel):
    matched: bool
    match_method: str
    movie_key: Optional[int] = None
    title: Optional[str] = None
    release_year: Optional[int] = None
    genres: List[str] = Field(default_factory=list)
    collection_name: Optional[str] = None
    imdb_id: Optional[str] = None


class NextUpRequest(BaseModel):
    seed: Optional[MovieHint] = None
    history: List[MovieHint] = Field(default_factory=list)
    query_text: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    year_min: Optional[int] = None
    year_max: Optional[int] = None
    top_k: int = Field(default=10, ge=1, le=24)
    allow_history_seed_fallback: bool = True


class CinemaDnaRequest(BaseModel):
    items: List[MovieHint] = Field(default_factory=list)
