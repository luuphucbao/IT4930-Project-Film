"""Pure JSON service functions for the 5 cinema intelligence subsystems (zero Streamlit/Plotly)."""

from __future__ import annotations

import json
import logging
import math
import re
import threading
import time
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

from .crosswalk import (
    GENRE_EN_TO_VI,
    EntityCrosswalk,
    count_genre_group_matches,
    normalize_text,
    translate_genres_to_en,
    translate_genres_to_groups,
)
from .schemas import (
    CinemaDnaRequest,
    MovieHint,
    NextUpRequest,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _safe_float(val: Any) -> Optional[float]:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return None
    try:
        if pd.isna(val):
            return None
        f = float(val)
        return f if math.isfinite(f) else None
    except (ValueError, TypeError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    f = _safe_float(val)
    return int(round(f)) if f is not None else None


def _safe_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except (ValueError, TypeError):
        pass
    s = str(val).strip()
    return s if s and s.lower() not in ("none", "nan") else None


def _meta_to_summary(mk: int, meta: Dict[str, Any]) -> Dict[str, Any]:
    genres_en = sorted(list(meta.get("genres") or []))
    genres_vi = [GENRE_EN_TO_VI.get(g, g) for g in genres_en]
    return {
        "movie_key": int(mk),
        "title": str(meta.get("title") or ""),
        "release_year": _safe_int(meta.get("release_year")),
        "director": str(meta.get("director") or ""),
        "top_cast": list(meta.get("top_cast") or [])[:5],
        "genres": genres_en,
        "genres_vi": genres_vi,
        "collection_name": str(meta.get("collection_name") or ""),
        "imdb_id": meta.get("imdb_id"),
        "imdb_rating": _safe_float(meta.get("imdb_rating")),
        "metascore": _safe_float(meta.get("metascore")),
        "bayesian_rating": round(_safe_float(meta.get("bayesian_rating")) or 3.5, 2),
        "rating_count": _safe_int(meta.get("rating_count")) or 0,
        "overview": str(meta.get("overview_display") or meta.get("overview") or "")[:320],
        "is_oscar_winner": bool(meta.get("is_oscar_winner")),
    }


# ---------------------------------------------------------------------------
# Subsystem 1: Hybrid Next-Up Recommender & Semantic Search
# ---------------------------------------------------------------------------
_GROUP_LABELS_VI: Dict[str, str] = {
    "plot_semantics": "Nội dung & chủ đề tương đồng",
    "director_cast_genre": "Cùng đạo diễn, diễn viên hoặc thể loại",
    "cowatch_franchise": "Thường được xem nối tiếp / cùng vũ trụ",
    "collaborative_svd": "Khán giả có gu tương tự yêu thích",
    "quality_prestige": "Chất lượng & đánh giá cộng đồng",
    "community_tags": "Nhãn cảm xúc & sắc thái phim",
}


def _build_reason_pills(
    rec: Dict[str, Any],
    seed_title: Optional[str],
    *,
    seed_director: Optional[str] = None,
    seed_genres: Optional[Set[str]] = None,
    seed_cast: Optional[Set[str]] = None,
) -> List[str]:
    pills: List[str] = []
    gp = rec.get("group_percentages") or {}
    rec_dir = (rec.get("director") or "").strip()
    same_dir = bool(
        seed_director
        and rec_dir
        and seed_director != "Unknown"
        and rec_dir != "Unknown"
        and rec_dir.lower() == seed_director.strip().lower()
    )
    shared_cast = [
        c for c in (rec.get("top_cast") or []) if c and seed_cast and c.strip().lower() in seed_cast
    ]

    if gp.get("cowatch_franchise", 0) >= 12.0:
        if rec.get("collection_name"):
            pills.append(f"Cùng vũ trụ {rec['collection_name']}")
        else:
            pills.append("Thường được xem tiếp")

    if same_dir and gp.get("director_cast_genre", 0) >= 5.0:
        pills.append(f"Cùng đạo diễn {rec_dir}")
    elif shared_cast and gp.get("director_cast_genre", 0) >= 8.0:
        pills.append(f"Chung diễn viên {shared_cast[0]}")
    elif gp.get("director_cast_genre", 0) >= 15.0:
        seed_g_lower = {g.strip().lower() for g in (seed_genres or set()) if g}
        rec_genres = list(rec.get("genres") or [])
        shared_genres_vi = list(
            dict.fromkeys(
                GENRE_EN_TO_VI.get(g, g) for g in rec_genres if g and g.strip().lower() in seed_g_lower
            )
        )
        imdb_val = rec.get("imdb_rating")
        ry = rec.get("release_year")
        if shared_genres_vi:
            g0 = shared_genres_vi[0]
            if rec.get("is_oscar_winner"):
                pills.append(f"Đoạt giải Oscar • {g0}")
            elif imdb_val is not None and float(imdb_val) >= 7.8:
                pills.append(f"IMDb {float(imdb_val):.1f} • {g0}")
            elif len(shared_genres_vi) >= 2:
                pills.append(f"Cùng thể loại {', '.join(shared_genres_vi[:2])}")
            elif gp.get("plot_semantics", 0) >= 28.0:
                pills.append(f"Nội dung gần gũi • {g0}")
            elif ry:
                pills.append(f"{g0} • {ry}")
            else:
                pills.append(f"Cùng thể loại {g0}")
        elif rec.get("genres_vi"):
            pills.append(f"Thể loại {', '.join(rec['genres_vi'][:2])}")
        else:
            pills.append("Thể loại tương đồng")

    if gp.get("plot_semantics", 0) >= 22.0:
        pills.append("Cốt truyện gần gũi")
    if gp.get("collaborative_svd", 0) >= 18.0:
        pills.append("Khán giả cùng gu chọn xem")
    if not pills:
        rating = rec.get("bayesian_rating") or 0
        if rating >= 3.9:
            pills.append(f"Điểm cộng đồng cao ({rating:.1f}/5)")
        elif seed_title:
            pills.append(f"Tương đồng với {seed_title}")
        else:
            pills.append("Phù hợp sở thích của bạn")
    return pills[:2]


_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "he", "her", "his", "in", "is", "it", "its", "of", "on", "or", "she", "that",
    "the", "their", "them", "they", "this", "to", "was", "were", "who", "will", "with",
})


def _fast_ascii_tokens(text: str) -> frozenset[str]:
    if not text:
        return frozenset()
    s = text.replace("đ", "d").replace("Đ", "d").lower()
    ascii_s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return frozenset(t for t in _TOKEN_RE.findall(ascii_s) if len(t) >= 2 and t not in _STOPWORDS)


class _FallbackIndex:
    """Prebuilt in-memory inverted + genre/director/collection index for sub-50ms fallback scoring."""

    def __init__(self, gw: Any) -> None:
        self.doc_tokens: Dict[int, frozenset[str]] = {}
        self.inverted: Dict[str, List[int]] = {}
        self.by_genre: Dict[str, List[int]] = {}
        self.by_director: Dict[str, List[int]] = {}
        self.by_collection: Dict[str, List[int]] = {}
        self.pop_pool: List[int] = []

        # Order movies by (rating_count >= 200, bayesian_rating, rating_count) desc so truncated slices keep top films
        ordered_items = sorted(
            gw.movie_meta.items(),
            key=lambda kv: (
                int(kv[1].get("rating_count") or 0) >= 200,
                float(_safe_float(kv[1].get("bayesian_rating")) or 3.5),
                int(_safe_int(kv[1].get("rating_count")) or 0),
            ),
            reverse=True,
        )

        for mk, meta in ordered_items:
            rc = _safe_int(meta.get("rating_count")) or 0
            if rc >= 200 or len(ordered_items) < 500:
                self.pop_pool.append(mk)

            m_genres = meta.get("genres") or ()
            for g in m_genres:
                if g:
                    self.by_genre.setdefault(str(g).lower(), []).append(mk)

            d_val = (meta.get("director") or "").strip().lower()
            if d_val and d_val != "unknown":
                self.by_director.setdefault(d_val, []).append(mk)

            c_val = (meta.get("collection_name") or "").strip().lower()
            if c_val:
                self.by_collection.setdefault(c_val, []).append(mk)

            cast_str = " ".join(str(c) for c in (meta.get("top_cast") or ())[:4] if c)
            dir_str = str(meta.get("director") or "") if meta.get("director") != "Unknown" else ""
            raw_ov = str(meta.get("overview") or "")[:240]
            raw_txt = (
                f"{meta.get('title') or ''} {raw_ov} "
                f"{dir_str} {cast_str} {meta.get('collection_name') or ''} {' '.join(m_genres)}"
            )
            toks = _fast_ascii_tokens(raw_txt)
            self.doc_tokens[mk] = toks
            for tok in toks:
                self.inverted.setdefault(tok, []).append(mk)

    def candidate_pool(
        self,
        *,
        q_tokens: Set[str],
        filter_genres: Set[str],
        seed_dir: str,
        seed_col: str,
        cowatch_keys: Iterable[int] if False else Any,
        seed_key: Optional[int],
    ) -> List[int]:
        pool_set: Set[int] = set(cowatch_keys)
        if seed_dir and seed_dir != "Unknown":
            pool_set.update(self.by_director.get(seed_dir.lower(), [])[:100])
        if seed_col:
            pool_set.update(self.by_collection.get(seed_col.lower(), [])[:100])

        meaningful_q = [t for t in q_tokens if len(t) >= 2 and t not in _STOPWORDS] or list(q_tokens)
        if meaningful_q:
            token_hits: Counter[int] = Counter()
            for tok in meaningful_q[:12]:
                for mk in self.inverted.get(tok, ())[:700]:
                    token_hits[mk] += 1
            for mk, _ in token_hits.most_common(1200):
                pool_set.add(mk)

        if filter_genres:
            if not meaningful_q or len(pool_set) < 300:
                per_genre_cap = 500 if len(filter_genres) > 1 else 900
                for g in filter_genres:
                    pool_set.update(self.by_genre.get(g, ())[:per_genre_cap])
        elif not pool_set or (seed_key is None and not meaningful_q):
            pool_set.update(self.pop_pool[:1200])

        # Guarantee popular pool fallback when query tokens didn't match anything
        if not pool_set:
            pool_set.update(self.pop_pool[:1000])

        return list(pool_set)


_INDEX_LOCK = threading.Lock()
_INDEX_CACHE: Tuple[int, int, Optional[_FallbackIndex]] = (0, -1, None)


def get_fallback_index(gw: Any) -> _FallbackIndex:
    """Return cached _FallbackIndex for the active gateway, rebuilding only if movie_meta changed."""
    global _INDEX_CACHE
    gw_id = id(gw)
    meta_len = len(gw.movie_meta)
    cached_id, cached_len, cached_idx = _INDEX_CACHE
    if cached_idx is not None and cached_id == gw_id and cached_len == meta_len:
        return cached_idx
    with _INDEX_LOCK:
        cached_id, cached_len, cached_idx = _INDEX_CACHE
        if cached_idx is not None and cached_id == gw_id and cached_len == meta_len:
            return cached_idx
        idx = _FallbackIndex(gw)
        _INDEX_CACHE = (gw_id, meta_len, idx)
        return idx


def _score_fallback_candidates(
    gw: Any,
    *,
    seed_key: Optional[int],
    query_text: Optional[str],
    genres_en: List[str],
    genre_groups: Optional[List[Set[str]]] = None,
    year_min: Optional[int],
    year_max: Optional[int],
    exclude_keys: Set[int],
    top_k: int,
) -> List[Dict[str, Any]]:
    seed_meta = gw.movie_meta.get(seed_key) if seed_key else None
    seed_genres = set(seed_meta.get("genres") or []) if seed_meta else set(genres_en)
    seed_dir = (seed_meta.get("director") or "") if seed_meta else ""
    seed_col = (seed_meta.get("collection_name") or "") if seed_meta else ""

    q_tokens = _fast_ascii_tokens(query_text or "")
    if not q_tokens and query_text:
        q_tokens = set(_TOKEN_RE.findall(normalize_text(query_text)))
    filter_genres = {g.lower() for g in genres_en}
    active_groups = genre_groups or []

    scored: List[Tuple[int, int, float, Dict[str, float]]] = []
    # Also incorporate P08 rules if seed_key matches
    cowatch_boost: Dict[int, float] = {}
    if seed_key is not None and not gw.df_p08_rules.empty:
        for row in gw.df_p08_rules.itertuples(index=False):
            ant = getattr(row, "antecedent_keys", None)
            con = getattr(row, "consequent_keys", None)
            ant_list = [int(x) for x in (ant.split(",") if isinstance(ant, str) else (ant or [])) if str(x).strip()]
            con_list = [int(x) for x in (con.split(",") if isinstance(con, str) else (con or [])) if str(x).strip()]
            if seed_key in ant_list:
                lift = float(getattr(row, "lift", 1.0) or 1.0)
                for ck in con_list:
                    cowatch_boost[ck] = max(cowatch_boost.get(ck, 0.0), min(lift / 10.0, 0.45))

    index = get_fallback_index(gw)
    candidates = index.candidate_pool(
        q_tokens=set(q_tokens),
        filter_genres=filter_genres,
        seed_dir=seed_dir,
        seed_col=seed_col,
        cowatch_keys=cowatch_boost.keys(),
        seed_key=seed_key,
    )

    for mk in candidates:
        meta = gw.movie_meta.get(mk)
        if not meta or mk in exclude_keys:
            continue
        ry = _safe_int(meta.get("release_year"))
        if year_min is not None and (ry is None or ry < year_min):
            continue
        if year_max is not None and (ry is None or ry > year_max):
            continue

        m_genres = meta.get("genres") or set()
        matched_groups = count_genre_group_matches(m_genres, active_groups) if active_groups else 0
        if filter_genres and not any(g.lower() in filter_genres for g in m_genres):
            continue

        rc = _safe_int(meta.get("rating_count")) or 0
        if (
            not q_tokens
            and seed_key is None
            and not filter_genres
            and year_min is None
            and len(gw.movie_meta) >= 500
            and rc < 200
        ):
            continue

        genre_overlap = 0.0
        if seed_genres and m_genres:
            inter = len(seed_genres & m_genres)
            union = len(seed_genres | m_genres)
            genre_overlap = inter / max(union, 1)

        same_dir = 1.0 if (seed_dir and seed_dir != "Unknown" and meta.get("director") == seed_dir) else 0.0
        same_fran = 1.0 if (seed_col and meta.get("collection_name") == seed_col) else 0.0
        cw = cowatch_boost.get(mk, 0.0)

        text_sim = 0.0
        if q_tokens:
            hay_tokens = index.doc_tokens.get(mk, frozenset())
            if hay_tokens:
                text_sim = len(q_tokens & hay_tokens) / max(len(q_tokens), 1)
                if text_sim == 0.0 and not seed_genres:
                    continue

        qual = min(max(((_safe_float(meta.get("bayesian_rating")) or 3.5) - 2.5) / 2.5, 0.0), 1.0)
        pop = min(math.log1p(rc) / 11.0, 1.0)

        score = (
            0.30 * text_sim
            + 0.25 * genre_overlap
            + 0.18 * same_dir
            + 0.18 * max(same_fran, cw)
            + 0.12 * qual
            + 0.06 * pop
        )
        if score <= 0.05 and (q_tokens or seed_genres):
            continue

        parts = {
            "plot_semantics": round(max(text_sim * 0.30, genre_overlap * 0.14), 4),
            "director_cast_genre": round((same_dir * 0.18 + genre_overlap * 0.22), 4),
            "cowatch_franchise": round(max(same_fran, cw) * 0.20, 4),
            "quality_prestige": round(qual * 0.12 + pop * 0.06, 4),
        }
        scored.append((matched_groups, mk, float(score), parts))

    # Strict AND matches (higher matched_groups) first, then OR fallback ordered by score
    scored.sort(key=lambda t: (t[0], t[2]), reverse=True)
    results: List[Dict[str, Any]] = []
    seed_title = seed_meta.get("title") if seed_meta else None
    seed_cast_lower = {str(c).strip().lower() for c in (seed_meta.get("top_cast") or []) if c} if seed_meta else set()

    for rank, (_, mk, score, parts) in enumerate(scored[:top_k], 1):
        meta = gw.movie_meta[mk]
        total_p = max(sum(parts.values()), 1e-6)
        group_pct = {k: round((v / total_p) * 100.0, 1) for k, v in parts.items()}
        breakdown = [
            {"group": k, "label_vi": _GROUP_LABELS_VI[k], "shap_value": round(v, 4), "pct": group_pct[k]}
            for k, v in sorted(parts.items(), key=lambda kv: kv[1], reverse=True)
        ]
        summary = _meta_to_summary(mk, meta)
        summary.update(
            {
                "rank": rank,
                "predicted_score": round(score, 4),
                "group_percentages": group_pct,
                "feature_breakdown": breakdown,
            }
        )
        summary["reason_pills"] = _build_reason_pills(
            summary,
            seed_title,
            seed_director=seed_dir,
            seed_genres=seed_genres,
            seed_cast=seed_cast_lower,
        )
        results.append(summary)
    return results


def recommend_next_up(
    gw: Any,
    crosswalk: EntityCrosswalk,
    req: NextUpRequest,
) -> Dict[str, Any]:
    """Subsystem 1: Hybrid Next-Up Recommendations + TreeSHAP attribution."""
    t0 = time.perf_counter()

    seed_key: Optional[int] = None
    seed_match_method = "none"
    exclude_keys: Set[int] = set()

    if req.seed is not None:
        seed_key, seed_match_method = crosswalk.resolve(
            tmdb_id=req.seed.tmdb_id,
            imdb_id=req.seed.imdb_id,
            original_title=req.seed.original_title,
            title=req.seed.title,
            year=req.seed.year,
        )
        if seed_key is not None:
            exclude_keys.add(seed_key)

    history_keys: List[int] = []
    for item in req.history[:10]:
        hk, _ = crosswalk.resolve(
            tmdb_id=item.tmdb_id,
            imdb_id=item.imdb_id,
            original_title=item.original_title,
            title=item.title,
            year=item.year,
        )
        if hk is not None:
            if hk not in exclude_keys:
                history_keys.append(hk)
                exclude_keys.add(hk)

    # Only promote history as primary seed when caller allows it and no explicit movie metadata seed was provided
    has_explicit_movie_context = bool(
        req.seed is not None and (req.seed.genres or req.seed.description or req.seed.title or req.seed.original_title)
    )
    can_promote_history = bool(req.allow_history_seed_fallback) and not (
        req.seed is not None and (req.seed.genres or req.seed.description)
    )
    primary_seed = (
        seed_key
        if seed_key is not None
        else (history_keys[0] if (history_keys and can_promote_history) else None)
    )
    raw_filter_genres = req.genres if req.genres else (req.seed.genres if req.seed and req.seed.genres else [])
    genres_en = translate_genres_to_en(raw_filter_genres)
    genre_groups = translate_genres_to_groups(raw_filter_genres)

    # Build text query fallback when seed didn't match Lakehouse (e.g. Asian dramas)
    effective_query = (req.query_text or "").strip() or None
    if seed_key is None and not effective_query and has_explicit_movie_context and req.seed is not None:
        parts_q = [
            req.seed.original_title or "",
            req.seed.title or "",
            " ".join(genres_en),
            (req.seed.description or "")[:180],
        ]
        effective_query = " ".join(p for p in parts_q if p).strip() or None

    year_range = (
        (
            req.year_min if req.year_min is not None else 1888,
            req.year_max if req.year_max is not None else 2030,
        )
        if (req.year_min is not None or req.year_max is not None)
        else None
    )

    def _format_p09_batch(seed_mk: int, raw_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        s_meta = gw.movie_meta.get(seed_mk)
        s_title = s_meta["title"] if s_meta else (req.seed.title if req.seed else None)
        s_dir = (s_meta.get("director") or "") if s_meta else ""
        s_genres = set(s_meta.get("genres") or []) if s_meta else set(genres_en)
        s_cast = (
            {str(c).strip().lower() for c in (s_meta.get("top_cast") or []) if c}
            if s_meta
            else set()
        )
        formatted: List[Dict[str, Any]] = []
        for idx, r in enumerate(raw_items, 1):
            mk = int(r["movie_key"])
            meta = gw.movie_meta.get(mk, {})
            summary = _meta_to_summary(mk, meta) if meta else {
                "movie_key": mk,
                "title": r.get("title", ""),
                "release_year": _safe_int(r.get("release_year")),
                "director": r.get("director", ""),
                "top_cast": [],
                "genres": list(r.get("genres") or []),
                "genres_vi": [GENRE_EN_TO_VI.get(g, g) for g in (r.get("genres") or [])],
                "collection_name": r.get("collection_name", ""),
                "imdb_id": None,
                "imdb_rating": None,
                "metascore": None,
                "bayesian_rating": round(_safe_float(r.get("bayesian_rating")) or 3.5, 2),
                "rating_count": 0,
                "overview": "",
                "is_oscar_winner": False,
            }
            gp = {
                k: round(_safe_float(v) or 0.0, 1)
                for k, v in (r.get("group_percentages") or {}).items()
            }
            fb = [
                {
                    "group": str(f.get("feature", "")),
                    "label_vi": str(f.get("label_vi", f.get("feature", ""))),
                    "shap_value": round(_safe_float(f.get("shap_value")) or 0.0, 4),
                    "pct": round(
                        gp.get(str(f.get("group", "")), 0.0), 1
                    ),
                }
                for f in (r.get("feature_breakdown") or [])[:6]
            ]
            summary.update(
                {
                    "rank": idx,
                    "predicted_score": round(_safe_float(r.get("predicted_score")) or 0.0, 4),
                    "group_percentages": gp,
                    "feature_breakdown": fb,
                    "explanation_text": str(r.get("shap_explanation") or ""),
                }
            )
            summary["reason_pills"] = _build_reason_pills(
                summary,
                s_title,
                seed_director=s_dir,
                seed_genres=s_genres,
                seed_cast=s_cast,
            )
            formatted.append(summary)
        return formatted

    recs: List[Dict[str, Any]] = []
    engine_source = "lakehouse_heuristic"

    # Build multi-history seed pool only when caller allows history blending (e.g. Home shelf)
    seed_pool: List[int] = []
    if primary_seed is not None:
        seed_pool.append(primary_seed)
    if can_promote_history:
        for hk in history_keys:
            if hk not in seed_pool:
                seed_pool.append(hk)
            if len(seed_pool) >= 3:
                break

    # Try P09 Hybrid API when we have at least one matched seed movie in Lakehouse
    caller_query = (req.query_text or "").strip() or None
    if seed_pool and gw.p09_api is not None:
        try:
            if len(seed_pool) == 1:
                fetch_k = min(24, max(req.top_k, req.top_k + 8)) if len(genre_groups) >= 2 else req.top_k
                res = gw.p09_api.recommend(
                    seed_title_or_key=seed_pool[0],
                    query_text=caller_query,
                    top_k=fetch_k,
                    genre_filter=set(genres_en) if genres_en else None,
                    year_range=year_range,
                    exclude_movie_keys=exclude_keys if exclude_keys else None,
                    include_shap=True,
                    use_mmr=True,
                )
                recs = _format_p09_batch(seed_pool[0], (res or {}).get("recommendations") or [])
                if recs:
                    if len(genre_groups) >= 2:
                        recs.sort(
                            key=lambda item: count_genre_group_matches(item.get("genres") or [], genre_groups),
                            reverse=True,
                        )
                        recs = recs[: req.top_k]
                        for idx, item in enumerate(recs, 1):
                            item["rank"] = idx
                    engine_source = "p09_hybrid_gbdt"
            else:
                per_seed_k = max(5, math.ceil(req.top_k / len(seed_pool)) + 2)
                per_seed_lists: List[List[Dict[str, Any]]] = []
                # If latest seed was unmatched in Lakehouse, include its fast heuristic matches first
                if seed_key is None and effective_query:
                    unmatched_hits = _score_fallback_candidates(
                        gw,
                        seed_key=None,
                        query_text=effective_query,
                        genres_en=genres_en,
                        genre_groups=genre_groups,
                        year_min=req.year_min,
                        year_max=req.year_max,
                        exclude_keys=exclude_keys,
                        top_k=4,
                    )
                    if unmatched_hits:
                        per_seed_lists.append(unmatched_hits)

                for s_mk in seed_pool:
                    res = gw.p09_api.recommend(
                        seed_title_or_key=s_mk,
                        query_text=caller_query,
                        top_k=per_seed_k,
                        genre_filter=set(genres_en) if genres_en else None,
                        year_range=year_range,
                        exclude_movie_keys=exclude_keys if exclude_keys else None,
                        include_shap=True,
                        use_mmr=True,
                    )
                    batch = _format_p09_batch(s_mk, (res or {}).get("recommendations") or [])
                    if batch:
                        per_seed_lists.append(batch)

                # Round-robin interleave across multiple seeds so all recent tastes appear
                seen_mks: Set[int] = set(exclude_keys)
                max_len = max((len(lst) for lst in per_seed_lists), default=0)
                for pos in range(max_len):
                    for lst in per_seed_lists:
                        if pos < len(lst):
                            cand = lst[pos]
                            mk_val = int(cand["movie_key"])
                            if mk_val not in seen_mks:
                                seen_mks.add(mk_val)
                                cand["rank"] = len(recs) + 1
                                recs.append(cand)
                                if len(recs) >= req.top_k:
                                    break
                    if len(recs) >= req.top_k:
                        break
                if recs:
                    if len(genre_groups) >= 2:
                        recs.sort(
                            key=lambda item: count_genre_group_matches(item.get("genres") or [], genre_groups),
                            reverse=True,
                        )
                        for idx, item in enumerate(recs, 1):
                            item["rank"] = idx
                    engine_source = "p09_multi_history_blend"
        except Exception as exc:
            logger.warning("P09 recommend_next_up failed, falling back to heuristic: %s", exc)
            recs = []

    if not recs:
        recs = _score_fallback_candidates(
            gw,
            seed_key=primary_seed,
            query_text=effective_query,
            genres_en=genres_en,
            genre_groups=genre_groups,
            year_min=req.year_min,
            year_max=req.year_max,
            exclude_keys=exclude_keys,
            top_k=req.top_k,
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "status": "success",
        "engine_source": engine_source,
        "seed_matched": primary_seed is not None,
        "seed_match_method": seed_match_method,
        "seed_movie": _meta_to_summary(primary_seed, gw.movie_meta[primary_seed])
        if primary_seed and primary_seed in gw.movie_meta
        else None,
        "recommendations": recs,
        "latency_ms": elapsed_ms,
    }


def semantic_search(
    gw: Any,
    crosswalk: EntityCrosswalk,
    query: str,
    *,
    top_k: int = 12,
    genres: Optional[List[str]] = None,
    year_min: Optional[int] = None,
    year_max: Optional[int] = None,
) -> Dict[str, Any]:
    """Subsystem 1: Natural-language plot/mood search via P06 or Lakehouse fallback."""
    t0 = time.perf_counter()
    clean_q = (query or "").strip()
    if not clean_q:
        return {"status": "empty", "items": [], "latency_ms": 0.0, "engine_source": "none"}

    genres_en = translate_genres_to_en(genres or [])
    genre_groups = translate_genres_to_groups(genres or [])
    year_range = (
        (
            year_min if year_min is not None else 1888,
            year_max if year_max is not None else 2030,
        )
        if (year_min is not None or year_max is not None)
        else None
    )

    items: List[Dict[str, Any]] = []
    engine_source = "lakehouse_lexical"

    # Try P06 SemanticSearchEngine via P09 catalog if available
    p06_retriever = getattr(getattr(gw.p09_api, "catalog", None), "p06_retriever", None)
    if p06_retriever is not None:
        try:
            fetch_k = min(150, top_k * 6) if len(genre_groups) >= 2 else top_k
            df = p06_retriever.search_text(
                clean_q,
                top_k=fetch_k,
                genres_filter=genres_en or None,
                year_range=year_range,
            )
            for idx, row in enumerate(df.to_dict(orient="records"), 1):
                mk = int(row["movie_key"])
                meta = gw.movie_meta.get(mk, {})
                summary = _meta_to_summary(mk, meta) if meta else {
                    "movie_key": mk,
                    "title": str(row.get("title") or ""),
                    "release_year": _safe_int(row.get("release_year")),
                    "genres": list(row.get("genres") or []),
                    "overview": str(row.get("overview") or "")[:280],
                }
                summary["rank"] = idx
                summary["score"] = round(_safe_float(row.get("score")) or 0.0, 4)
                items.append(summary)
            if items:
                if len(genre_groups) >= 2:
                    items.sort(
                        key=lambda item: count_genre_group_matches(item.get("genres") or [], genre_groups),
                        reverse=True,
                    )
                    items = items[:top_k]
                    for idx, item in enumerate(items, 1):
                        item["rank"] = idx
                engine_source = "p06_sbert"
        except Exception as exc:
            logger.warning("P06 semantic_search failed, falling back to lexical: %s", exc)
            items = []

    if not items:
        fallback = _score_fallback_candidates(
            gw,
            seed_key=None,
            query_text=clean_q,
            genres_en=genres_en,
            genre_groups=genre_groups,
            year_min=year_min,
            year_max=year_max,
            exclude_keys=set(),
            top_k=top_k,
        )
        for item in fallback:
            item["score"] = item.get("predicted_score", 0.0)
        items = fallback

    return {
        "status": "success",
        "query": clean_q,
        "engine_source": engine_source,
        "items": items,
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


# ---------------------------------------------------------------------------
# Subsystem 2: Tag Semantics, 5-Axis Aspect Sentiment, Prestige Paradox & Cinema DNA
# ---------------------------------------------------------------------------
_ASPECT_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "Kịch bản & Chiều sâu": (
        "plot", "story", "twist", "thought", "mind", "complex", "script", "writing",
        "philosophical", "psychological", "drama", "deep", "predictable", "cliche", "ending",
    ),
    "Kỹ xảo & Hình ảnh": (
        "visual", "cgi", "3d", "effect", "cinematography", "effects", "vfx", "animation",
        "scenery", "imax", "beautiful", "stunning", "space", "world", "photography",
    ),
    "Diễn xuất & Đạo diễn": (
        "acting", "actor", "actress", "cast", "performance", "director", "nolan", "cameron",
        "coppola", "brando", "dicaprio", "oscars", "oscar", "masterpiece", "brilliant",
    ),
    "Âm nhạc & Không khí": (
        "music", "soundtrack", "score", "zimmer", "atmosphere", "atmospheric", "sound",
        "dark", "tense", "suspense", "emotional", "epic", "haunting",
    ),
    "Tính Giải trí": (
        "action", "fun", "entertaining", "adventure", "thriller", "exciting", "paced",
        "classic", "rewatchable", "boring", "slow", "overrated", "blockbuster",
    ),
}

_POSITIVE_HINTS = (
    "masterpiece", "brilliant", "stunning", "great", "good", "amazing", "best",
    "classic", "oscar", "mind-bending", "visually", "beautiful", "emotional",
    "epic", "smart", "funny", "entertaining", "3d", "cgi", "zimmer", "nolan",
)
_NEGATIVE_HINTS = (
    "boring", "slow", "overrated", "predictable", "weak", "bad", "cliche",
    "convoluted", "disappointing", "shallow", "poor", "terrible", "mediocre",
)


_NEGATED_POSITIVE_RE = re.compile(r"\b(?:not|never|hardly|barely)\s+(?:good|great|amazing|best|funny|smart|entertaining|worth)\b")


def _contains_term(text_low: str, term: str) -> bool:
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text_low))


def _classify_tag_sentiment(tag: str, p05_sentiment_map: Dict[str, str]) -> str:
    t_low = tag.strip().lower()
    if t_low in p05_sentiment_map:
        return p05_sentiment_map[t_low]
    if _NEGATED_POSITIVE_RE.search(t_low):
        return "Negative"
    if any(_contains_term(t_low, tok) for tok in _NEGATIVE_HINTS):
        return "Negative"
    if any(_contains_term(t_low, tok) for tok in _POSITIVE_HINTS):
        return "Positive"
    return "Neutral"


def get_movie_sentiment_prestige(gw: Any, movie_key: int) -> Dict[str, Any]:
    """Subsystem 2: Extract 5-axis aspect sentiment, community tags, and prestige paradox."""
    meta = gw.movie_meta.get(movie_key, {})
    p05_rec = gw.p05_prestige_by_key.get(movie_key, {})

    imdb_val = _safe_float(p05_rec.get("imdb_rating"))
    if imdb_val is None:
        imdb_val = _safe_float(meta.get("imdb_rating"))
    rating_count = _safe_int(meta.get("rating_count")) or 0
    b_rating_5 = _safe_float(meta.get("bayesian_rating")) if rating_count > 0 else None
    imdb_scaled = (
        round(imdb_val * 10.0, 1)
        if imdb_val is not None
        else (round(b_rating_5 * 20.0, 1) if b_rating_5 is not None else 68.0)
    )

    metascore_val = _safe_float(p05_rec.get("metascore"))
    if metascore_val is None:
        metascore_val = _safe_float(meta.get("metascore"))

    p05_wins = _safe_int(p05_rec.get("oscar_wins_used"))
    p05_noms = _safe_int(p05_rec.get("oscar_nonwinning_nominations_used"))
    oscar_wins = p05_wins if p05_wins is not None else (_safe_int(meta.get("awards_count")) or 0)
    oscar_noms = p05_noms if p05_noms is not None else (_safe_int(meta.get("nominations_count")) or 0)
    has_evidence = bool(
        p05_rec.get("has_award_evidence")
        or meta.get("is_oscar_winner")
        or oscar_wins > 0
        or oscar_noms > 0
    )

    raw_pi = _safe_float(p05_rec.get("prestige_index"))
    is_oscar = bool(meta.get("is_oscar_winner") or oscar_wins > 0)
    if raw_pi is not None:
        cpi_score: Optional[float] = round(min(max((raw_pi / 20.0) * 100.0, 0.0), 100.0), 1)
    elif has_evidence and is_oscar:
        cpi_score = round(
            min(70.0 + 4.5 * float(np.log1p(max(oscar_wins, 0))) + 2.5 * float(np.log1p(max(oscar_noms, 0))), 99.0),
            1,
        )
    elif has_evidence:
        raw_non_oscar = min(
            15.0 + 7.0 * float(np.log1p(max(oscar_wins, 0))) + 3.5 * float(np.log1p(max(oscar_noms, 0))),
            58.0,
        )
        if metascore_val is not None:
            quality_factor = 0.45 + 0.55 * (min(max(metascore_val, 0.0), 100.0) / 100.0)
            cpi_score = round(raw_non_oscar * quality_factor, 1)
        else:
            cpi_score = round(raw_non_oscar * 0.75, 1)
    else:
        cpi_score = None  # NULL != 0 contract

    raw_tags = gw.get_movie_tags_p05(movie_key, limit=15) if hasattr(gw, "get_movie_tags_p05") else []
    max_cnt = max((cnt for _, cnt in raw_tags), default=1)
    top_tags: List[Dict[str, Any]] = []
    aspect_buckets: Dict[str, List[Tuple[float, float]]] = {k: [] for k in _ASPECT_KEYWORDS}

    for tag_str, cnt in raw_tags:
        sentiment = _classify_tag_sentiment(tag_str, getattr(gw, "p05_tag_sentiment", {}))
        weight_pct = int(round(max(30.0, min(99.0, 45.0 + (cnt / max_cnt) * 54.0))))
        if len(top_tags) < 10:
            top_tags.append({"tag": tag_str, "sentiment": sentiment, "weight_pct": weight_pct, "count": cnt})

        polarity_score = 92.0 if sentiment == "Positive" else (38.0 if sentiment == "Negative" else 74.0)
        tag_weight = float(max(1, cnt))
        t_low = tag_str.lower()
        for aspect_name, keywords in _ASPECT_KEYWORDS.items():
            if any(_contains_term(t_low, kw) for kw in keywords):
                aspect_buckets[aspect_name].append((polarity_score, tag_weight))

    base_quality = float(np.clip(imdb_scaled * 0.96, 40.0, 96.0))
    aspects: List[Dict[str, Any]] = []
    aspects_map: Dict[str, float] = {}
    for aspect_name, scores in aspect_buckets.items():
        if scores:
            vals_arr = np.array([s for s, _ in scores], dtype=np.float64)
            wts_arr = np.array([w for _, w in scores], dtype=np.float64)
            tag_mean = float(np.average(vals_arr, weights=wts_arr))
            val = round(0.65 * tag_mean + 0.35 * base_quality, 1)
        else:
            val = round(base_quality, 1)
        aspects_map[aspect_name] = val
        aspects.append({"axis": aspect_name, "score": val, "baseline": 68.0})

    # Concise expectation summary
    sorted_axes = sorted(aspects, key=lambda x: x["score"], reverse=True)
    top_axis = sorted_axes[0]
    low_axis = sorted_axes[-1]
    if top_axis["score"] - low_axis["score"] >= 8.0:
        expectation_summary = (
            f"Điểm mạnh: {top_axis['axis']} ({top_axis['score']:.0f}/100) • "
            f"Cân nhắc: {low_axis['axis']} ({low_axis['score']:.0f}/100)"
        )
    else:
        expectation_summary = (
            f"Cân bằng ở mức {np.mean([a['score'] for a in aspects]):.0f}/100, "
            f"nổi bật nhất ở {top_axis['axis']}."
        )

    paradox_badge: Optional[str] = None
    paradox_detail: str = ""
    topic_label = getattr(gw, "p05_topic_by_key", {}).get(movie_key)

    if metascore_val is not None:
        diff = imdb_scaled - metascore_val
        if diff >= 12.0:
            paradox_badge = "Khán giả thích hơn giới phê bình"
            paradox_detail = (
                f"IMDb ({imdb_scaled:.0f}/100) cao hơn Metascore ({metascore_val:.0f}/100) tới {diff:.0f} điểm."
            )
        elif diff <= -12.0:
            paradox_badge = "Được giới phê bình đánh giá cao"
            paradox_detail = (
                f"Metascore ({metascore_val:.0f}/100) cao hơn IMDb ({imdb_scaled:.0f}/100) {abs(diff):.0f} điểm."
            )
        else:
            paradox_detail = (
                f"Đồng thuận giữa khán giả (IMDb {imdb_scaled:.0f}) và phê bình (Metascore {metascore_val:.0f})."
            )
    elif has_evidence:
        paradox_badge = f"Đạt {oscar_wins} giải" if oscar_wins > 0 else f"{oscar_noms} đề cử giải thưởng"
        paradox_detail = f"Chỉ số uy tín giải thưởng CPI = {cpi_score:.1f}/100." if cpi_score is not None else ""

    return {
        "movie_key": movie_key,
        "title": meta.get("title", ""),
        "imdb_scaled": imdb_scaled,
        "metascore": metascore_val,
        "metascore_available": metascore_val is not None,
        "cpi_score": cpi_score,
        "oscar_wins": oscar_wins,
        "oscar_noms": oscar_noms,
        "has_evidence": has_evidence,
        "topic_label": topic_label,
        "aspects": aspects,
        "aspects_map": aspects_map,
        "top_tags": top_tags,
        "expectation_summary": expectation_summary,
        "paradox_badge": paradox_badge,
        "paradox_detail": paradox_detail,
    }


def compute_user_cinema_dna(
    gw: Any,
    crosswalk: EntityCrosswalk,
    req: CinemaDnaRequest,
) -> Dict[str, Any]:
    """Subsystem 2 (User Profile): Aggregate 5-axis taste & tags across watched/liked movies."""
    resolved_keys: List[int] = []
    seen: Set[int] = set()
    for item in req.items[:30]:
        mk, _ = crosswalk.resolve(
            tmdb_id=item.tmdb_id,
            imdb_id=item.imdb_id,
            original_title=item.original_title,
            title=item.title,
            year=item.year,
        )
        if mk is not None and mk not in seen:
            seen.add(mk)
            resolved_keys.append(mk)

    if not resolved_keys:
        return {
            "matched_count": 0,
            "total_submitted": len(req.items),
            "aspects": [
                {"axis": k, "score": 68.0, "baseline": 68.0}
                for k in _ASPECT_KEYWORDS
            ],
            "top_tags": [],
            "favorite_genres": [],
            "summary": "Xem thêm hoặc lưu phim để hệ thống tổng hợp hồ sơ gu phim của bạn.",
        }

    axis_sums: Dict[str, List[float]] = {k: [] for k in _ASPECT_KEYWORDS}
    tag_counts: Dict[str, Dict[str, Any]] = {}
    genre_counts: Dict[str, int] = {}

    for mk in resolved_keys:
        prof = get_movie_sentiment_prestige(gw, mk)
        for a in prof["aspects"]:
            axis_sums[a["axis"]].append(float(a["score"]))
        for t in prof["top_tags"][:6]:
            key = t["tag"].lower()
            entry = tag_counts.setdefault(key, {"tag": t["tag"], "sentiment": t["sentiment"], "count": 0})
            entry["count"] += 1
        for g in (gw.movie_meta.get(mk, {}).get("genres") or []):
            g_vi = GENRE_EN_TO_VI.get(g, g)
            genre_counts[g_vi] = genre_counts.get(g_vi, 0) + 1

    aspects = [
        {
            "axis": axis,
            "score": round(float(np.mean(vals)), 1) if vals else 68.0,
            "baseline": 68.0,
        }
        for axis, vals in axis_sums.items()
    ]
    top_tags = sorted(tag_counts.values(), key=lambda x: x["count"], reverse=True)[:10]
    fav_genres = [
        {"genre": g, "count": c}
        for g, c in sorted(genre_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    ]
    best_axis = max(aspects, key=lambda x: x["score"])["axis"]
    return {
        "matched_count": len(resolved_keys),
        "total_submitted": len(req.items),
        "aspects": aspects,
        "top_tags": top_tags,
        "favorite_genres": fav_genres,
        "summary": f"Dựa trên {len(resolved_keys)} phim đối soát, bạn thiên về yếu tố {best_axis}.",
    }


# ---------------------------------------------------------------------------
# Benchmarks, AFI 100, Oscars & 20 Franchises (P03 + P08)
# ---------------------------------------------------------------------------
_REGIME_VI: Dict[str, str] = {
    "Post-Peak Sequel Decay": "Suy giảm sau đỉnh (thường giảm nhiệt từ phần 4–5)",
    "Cyclic Reboot Resilience": "Bền bỉ qua các đợt tái khởi động",
    "Compact Trilogy / Quadrilogy": "Chuỗi ngắn gọn hiệu suất cao",
    "Compounding / Event Universe": "Tăng trưởng cộng hưởng theo vũ trụ",
}


def get_franchise_roadmap(
    gw: Any,
    *,
    movie_key: Optional[int] = None,
    title_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """Subsystem 4: Return ordered franchise installments and sequel dynamics for a film."""
    franchise_name: Optional[str] = None
    seq_df = gw.df_p08_sequels

    if not seq_df.empty:
        if movie_key is not None and "movie_key" in seq_df.columns:
            hit = seq_df[seq_df["movie_key"] == int(movie_key)]
            if not hit.empty:
                franchise_name = str(hit.iloc[0]["franchise_name"])
        if not franchise_name and title_hint:
            norm_hint = normalize_text(title_hint)
            if norm_hint:
                if "franchise_name" in seq_df.columns:
                    for fname in seq_df["franchise_name"].dropna().unique():
                        nf = normalize_text(str(fname))
                        if nf and (nf in norm_hint or norm_hint in nf):
                            franchise_name = str(fname)
                            break
                if not franchise_name:
                    for col_name in ("title_matched", "title_source", "title"):
                        if col_name in seq_df.columns:
                            for row in seq_df.itertuples(index=False):
                                val = getattr(row, col_name, None)
                                n_val = normalize_text(str(val)) if val is not None else ""
                                if n_val and (n_val == norm_hint or (len(norm_hint) >= 5 and norm_hint in n_val)):
                                    franchise_name = str(getattr(row, "franchise_name"))
                                    break
                        if franchise_name:
                            break

    if not franchise_name and movie_key is None and title_hint and normalize_text(title_hint):
        resolved_mk = gw.resolve_movie(title_hint) if hasattr(gw, "resolve_movie") else None
        if resolved_mk is not None and resolved_mk in gw.movie_meta:
            movie_key = resolved_mk

    if not franchise_name and movie_key is not None and movie_key in gw.movie_meta:
        col = str(gw.movie_meta[movie_key].get("collection_name") or "").strip()
        if col:
            franchise_name = col

    if not franchise_name:
        return {"found": False, "franchise_name": None, "installments": []}

    installments: List[Dict[str, Any]] = []
    if not seq_df.empty and "franchise_name" in seq_df.columns:
        sub = seq_df[seq_df["franchise_name"] == franchise_name].copy()
        order_col = (
            "installment_order"
            if "installment_order" in sub.columns
            else ("installment_number" if "installment_number" in sub.columns else None)
        )
        if order_col:
            sub = sub.sort_values(by=[order_col, "release_year"], na_position="last")
        for row in sub.to_dict(orient="records"):
            mk = _safe_int(row.get("movie_key"))
            meta = gw.movie_meta.get(mk, {}) if mk else {}
            inst_title = (
                _safe_str(row.get("title"))
                or _safe_str(meta.get("title"))
                or _safe_str(row.get("title_matched"))
                or _safe_str(row.get("title_source"))
                or ""
            )
            inst_num = _safe_int(
                row.get("installment_order")
                if row.get("installment_order") is not None
                else row.get("installment_number")
            )
            installments.append(
                {
                    "movie_key": mk,
                    "title": inst_title,
                    "release_year": _safe_int(row.get("release_year") or meta.get("release_year")),
                    "installment_number": inst_num,
                    "gross_real_musd": round(float(row["worldwide_gross_real_usd"]) / 1e6, 1)
                    if _safe_float(row.get("worldwide_gross_real_usd")) is not None
                    else None,
                    "imdb_id": _safe_str(meta.get("imdb_id")),
                }
            )

    if not installments and not gw.df_movies.empty:
        col_matches = gw.df_movies[gw.df_movies["collection_name"] == franchise_name].sort_values(
            by="release_year", na_position="last"
        )
        for idx, row in enumerate(col_matches.to_dict(orient="records"), 1):
            installments.append(
                {
                    "movie_key": _safe_int(row.get("movie_key")),
                    "title": _safe_str(row.get("title")) or "",
                    "release_year": _safe_int(row.get("release_year")),
                    "installment_number": idx,
                    "gross_real_musd": None,
                    "imdb_id": _safe_str(row.get("imdb_id")),
                }
            )

    regime = None
    total_gross_b = None
    if not gw.df_p08_franchises.empty and "franchise_name" in gw.df_p08_franchises.columns:
        f_hit = gw.df_p08_franchises[gw.df_p08_franchises["franchise_name"] == franchise_name]
        if not f_hit.empty:
            r0 = f_hit.iloc[0]
            raw_regime = _safe_str(r0.get("dynamics_regime")) or ""
            if raw_regime:
                regime = _REGIME_VI.get(raw_regime, raw_regime)
            else:
                slope = _safe_float(r0.get("sequel_decay_slope_log_real"))
                if slope is None:
                    slope = _safe_float(r0.get("sequel_decay_slope_log"))
                if slope is not None:
                    pct_per_film = (math.exp(slope) - 1.0) * 100.0
                    if pct_per_film >= 5.0:
                        regime = f"Tăng trưởng theo phần mới (+{pct_per_film:.1f}%/phần)"
                    elif pct_per_film >= -5.0:
                        regime = f"Ổn định qua các phần ({pct_per_film:+.1f}%/phần)"
                    else:
                        regime = f"Suy giảm theo phần mới ({pct_per_film:.1f}%/phần)"
            total_col = next(
                (
                    c
                    for c in (
                        "total_real_gross_usd",
                        "total_worldwide_gross_usd",
                        "total_nominal_gross_usd",
                    )
                    if c in r0
                ),
                None,
            )
            tg = _safe_float(r0.get(total_col)) if total_col else None
            if tg is not None:
                total_gross_b = round(tg / 1e9, 2)

    return {
        "found": len(installments) > 0,
        "franchise_name": franchise_name,
        "regime": regime,
        "total_gross_busd": total_gross_b,
        "installments": installments,
    }
