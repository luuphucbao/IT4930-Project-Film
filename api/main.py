"""FastAPI entry point serving all 5 MyCine intelligence subsystems."""

from __future__ import annotations

import logging
import os
import sys
import threading
from contextlib import asynccontextmanager
from importlib import import_module
from pathlib import Path
from typing import Any, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

# Ensure backend root is on sys.path for src.* imports
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from .crosswalk import EntityCrosswalk
from .schemas import (
    CinemaDnaRequest,
    NextUpRequest,
    ResolveEntityRequest,
    ResolveEntityResponse,
)
from .services import (
    _meta_to_summary,
    compute_user_cinema_dna,
    get_fallback_index,
    get_franchise_roadmap,
    get_movie_sentiment_prestige,
    recommend_next_up,
    semantic_search,
)


class _AppState:
    gateway: Any = None
    crosswalk: Optional[EntityCrosswalk] = None
    lock: threading.Lock = threading.Lock()


state = _AppState()


def get_runtime() -> tuple[Any, EntityCrosswalk]:
    """Lazily initialize or return singleton PlatformDataGateway + EntityCrosswalk."""
    if state.gateway is None:
        with state.lock:
            if state.gateway is None:
                gw_mod = import_module("src.10_web_dashboard.data_gateway")
                state.gateway = gw_mod.get_gateway()
                state.crosswalk = EntityCrosswalk(state.gateway)
    assert state.crosswalk is not None
    return state.gateway, state.crosswalk


@asynccontextmanager
async def lifespan(_app: FastAPI):
    gw, _ = get_runtime()
    _ = gw.p09_api
    get_fallback_index(gw)
    yield


app = FastAPI(
    title="MyCine Data & Recommendation API",
    version="2.0.0",
    description="DuckDB Lakehouse + P01-P09 ML/RecSys inference backend for MyCine Next.js frontend.",
    lifespan=lifespan,
)

_CORS_ENV = os.environ.get("MYCINE_CORS_ORIGINS", "")
_ALLOW_ORIGINS = [
    origin.strip()
    for origin in _CORS_ENV.split(",")
    if origin.strip()
] or [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    gw, _ = get_runtime()
    return {
        "status": "ok",
        "movies_indexed": len(gw.movie_meta),
        "p09_ready": gw.p09_api is not None,
        "p08_franchises": len(gw.df_p08_franchises),
    }


@app.post("/api/v1/resolve-entity", response_model=ResolveEntityResponse)
def api_resolve_entity(req: ResolveEntityRequest):
    gw, cw = get_runtime()
    mk, method = cw.resolve(
        tmdb_id=req.tmdb_id,
        imdb_id=req.imdb_id,
        original_title=req.original_title,
        title=req.title,
        year=req.year,
    )
    if mk is None or mk not in gw.movie_meta:
        return ResolveEntityResponse(matched=False, match_method="unmatched")
    meta = gw.movie_meta[mk]
    return ResolveEntityResponse(
        matched=True,
        match_method=method,
        movie_key=int(mk),
        title=str(meta.get("title") or ""),
        release_year=meta.get("release_year"),
        genres=sorted(list(meta.get("genres") or [])),
        collection_name=meta.get("collection_name") or None,
        imdb_id=meta.get("imdb_id"),
    )


@app.get("/api/v1/movies/search-lakehouse")
def api_search_lakehouse(q: str = Query(default=""), limit: int = Query(default=15, ge=1, le=50)):
    gw, _ = get_runtime()
    rows = gw.search_movies(q, limit=limit)
    return {
        "items": [_meta_to_summary(int(r["movie_key"]), r) for r in rows if "movie_key" in r]
    }


# ─── Subsystem 1: Next-Up Recommendations & Semantic Search ──────────────────
@app.post("/api/v1/recommend/next-up")
def api_recommend_next_up(req: NextUpRequest):
    gw, cw = get_runtime()
    return recommend_next_up(gw, cw, req)


@app.get("/api/v1/search/semantic")
def api_semantic_search(
    q: str = Query(..., min_length=1),
    top_k: int = Query(default=12, ge=1, le=30),
    genres: Optional[List[str]] = Query(default=None),
    year_min: Optional[int] = Query(default=None),
    year_max: Optional[int] = Query(default=None),
):
    gw, cw = get_runtime()
    return semantic_search(
        gw, cw, q, top_k=top_k, genres=genres, year_min=year_min, year_max=year_max
    )


# ─── Subsystem 2: Aspect Sentiment, Prestige Paradox & User Taste DNA ────────
@app.get("/api/v1/movies/{movie_key}/intelligence")
def api_movie_intelligence(movie_key: int):
    gw, _ = get_runtime()
    if movie_key not in gw.movie_meta:
        raise HTTPException(status_code=404, detail="Movie not found in Lakehouse")
    return {
        "movie": _meta_to_summary(movie_key, gw.movie_meta[movie_key]),
        "sentiment_prestige": get_movie_sentiment_prestige(gw, movie_key),
        "franchise": get_franchise_roadmap(gw, movie_key=movie_key),
    }


@app.post("/api/v1/user/cinema-dna")
def api_user_cinema_dna(req: CinemaDnaRequest):
    gw, cw = get_runtime()
    return compute_user_cinema_dna(gw, cw, req)


# ─── Franchise Roadmap ──────────────────────────────────────────────────────
@app.get("/api/v1/benchmarks/franchise")
def api_franchise_roadmap(
    movie_key: Optional[int] = Query(default=None),
    title: Optional[str] = Query(default=None),
):
    gw, _ = get_runtime()
    return get_franchise_roadmap(gw, movie_key=movie_key, title_hint=title)
