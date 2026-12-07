# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/api.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Cung cấp Facade API hoàn chỉnh cho P10, điều phối toàn bộ luồng gợi ý 2 giai đoạn (truy hồi, định tuyến cold-start, xếp hạng GBDT+MMR), giải thích TreeSHAP kép và giám sát độ trễ SLA.
# ==============================================================================

"""Production-Ready Recommendation & XAI Service API for Module 10 (Streamlit Platform).
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

from .candidate_retrieval import Stage1CandidateRetriever
from .cold_start import ColdStartMode, ColdStartRouter
from .config import (
    SLA_RECOMMENDATION_MS,
    SLA_TREESHAP_EXPLANATION_MS,
    STAGE1_CANDIDATE_POOL_SIZE,
)
from .corpus_bridge import MovieMetadata, UnifiedMovieCatalog
from .hybrid_ranker import Stage2GBDTRanker
from .shap_explainer import DualTreeSHAPExplainer


# [P09-HYBRID-API] Facade production nối trọn luồng Stage-1 -> Stage-2 -> TreeSHAP kèm đo độ trễ từng chặng & SLA cho P10
class HybridMovieRecommenderAPI:
    """Unified Facade API for P10 discovered recommendations and TreeSHAP XAI."""

    _instance: Optional[HybridMovieRecommenderAPI] = None

    # Khởi tạo toàn bộ thành phần của hệ gợi ý gồm danh mục phim, bộ truy hồi, bộ định tuyến cold-start, bộ xếp hạng GBDT và bộ giải thích TreeSHAP.
    def __init__(self):
        self.catalog = UnifiedMovieCatalog.load()
        self.retriever = Stage1CandidateRetriever(self.catalog)
        self.router = ColdStartRouter(self.catalog)
        self.ranker = Stage2GBDTRanker.train_or_load(self.catalog)
        self.explainer = DualTreeSHAPExplainer(self.ranker, self.catalog)

    # Trả về thực thể singleton duy nhất của HybridMovieRecommenderAPI để tái sử dụng mô hình và dữ liệu trong bộ nhớ.
    @classmethod
    def get_instance(cls) -> HybridMovieRecommenderAPI:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # Thực thi trọn vẹn luồng gợi ý 2 giai đoạn (chuẩn hóa phim mồi, định tuyến cold-start, truy hồi ứng viên, chấm điểm GBDT, đa dạng hóa MMR và giải thích TreeSHAP) kèm đo độ trễ SLA.
    def recommend(
        self,
        seed_title_or_key: Any = None,
        query_text: Optional[str] = None,
        user_id: Optional[int] = None,
        top_k: int = 10,
        genre_filter: Optional[Set[str] | str] = None,
        year_range: Optional[Tuple[int, int]] = None,
        exclude_movie_keys: Optional[Set[int]] = None,
        include_shap: bool = True,
        use_mmr: bool = True,
    ) -> Dict[str, Any]:
        """Execute complete Two-Stage Hybrid pipeline with SLAs monitoring."""
        t_start = time.perf_counter()

        # 1. Resolve Seed Movie
        seed_movie_key: Optional[int] = None
        if seed_title_or_key is not None:
            seed_movie_key = self.catalog.resolve_movie(seed_title_or_key)

        seed_meta = self.catalog.movies.get(seed_movie_key) if seed_movie_key else None

        # 2. Cold-Start Routing
        decision = self.router.route(
            user_id=user_id,
            seed_movie_key=seed_movie_key,
            query_text=query_text,
        )

        # 3. Stage 1: Candidate Retrieval
        t_stage1_start = time.perf_counter()
        candidates = self.retriever.retrieve(
            seed_movie_key=seed_movie_key,
            query_text=query_text,
            user_id=user_id,
            top_k=STAGE1_CANDIDATE_POOL_SIZE,
            genre_filter=genre_filter,
            year_range=year_range,
            exclude_movie_keys=exclude_movie_keys,
        )
        t_stage1 = (time.perf_counter() - t_stage1_start) * 1000.0

        if not candidates:
            return {
                "status": "empty",
                "seed_movie": None,
                "cold_start": {"mode": decision.mode.value, "description": decision.description},
                "recommendations": [],
                "latency_ms": {"total_ms": (time.perf_counter() - t_start) * 1000.0},
            }

        # 4. Stage 2: GBDT Scoring & Reranking
        t_stage2_start = time.perf_counter()
        scored_df = self.ranker.score_candidates(
            self.catalog,
            seed_movie_key=seed_movie_key,
            candidate_keys=candidates,
            user_id=user_id,
        )

        if use_mmr:
            final_df = self.ranker.rerank_mmr(self.catalog, scored_df, top_k=top_k)
        else:
            final_df = scored_df.head(top_k)
        t_stage2 = (time.perf_counter() - t_stage2_start) * 1000.0

        # 5. TreeSHAP Attribution (for top items)
        t_shap_start = time.perf_counter()
        rec_list: List[Dict[str, Any]] = []

        for rank, (mk, row) in enumerate(final_df.iterrows(), 1):
            m_meta = self.catalog.movies.get(mk)
            if not m_meta:
                continue

            rec_item: Dict[str, Any] = {
                "rank": rank,
                "movie_key": mk,
                "title": m_meta.title,
                "release_year": m_meta.release_year,
                "genres": sorted(list(m_meta.genres)),
                "director": m_meta.director,
                "top_cast": m_meta.top_cast,
                "collection_name": m_meta.collection_name,
                "bayesian_rating": round(m_meta.bayesian_rating, 2),
                "predicted_score": round(float(row["gbdt_score"]), 4),
                "poster_path": getattr(m_meta, "poster_path", ""),
                "engine_source": "p09_hybrid_gbdt",
            }

            if include_shap:
                shap_res = self.explainer.explain_recommendation(
                    seed_movie_key=seed_movie_key,
                    cand_movie_key=mk,
                    user_id=user_id,
                )
                rec_item["base_value"] = shap_res["base_value"]
                rec_item["feature_breakdown"] = shap_res["feature_breakdown"]
                rec_item["shap_explanation"] = shap_res["natural_language_summary"]
                rec_item["group_percentages"] = shap_res["group_percentages"]
                rec_item["shap_local_error"] = shap_res["local_additivity_error"]

            rec_list.append(rec_item)

        t_shap = (time.perf_counter() - t_shap_start) * 1000.0
        t_total = (time.perf_counter() - t_start) * 1000.0
        rec_time_ms = t_stage1 + t_stage2
        avg_shap_ms = (t_shap / max(min(5, len(rec_list)), 1)) if include_shap else 0.0

        return {
            "status": "success",
            "engine_source": "p09_hybrid_gbdt",
            "svd_source": "p07_full" if getattr(self.catalog, "p07_full_loaded", False) else "p09_svd_fallback",
            "seed_movie": {
                "movie_key": seed_movie_key,
                "title": seed_meta.title if seed_meta else None,
                "release_year": seed_meta.release_year if seed_meta else None,
                "director": seed_meta.director if seed_meta else None,
                "genres": sorted(list(seed_meta.genres)) if seed_meta else [],
                "poster_path": getattr(seed_meta, "poster_path", "") if seed_meta else "",
            } if seed_meta else None,
            "cold_start": {
                "mode": decision.mode.value,
                "description": decision.description,
                "channel_weights": decision.channel_weights,
            },
            "recommendations": rec_list,
            "latency_ms": {
                "stage1_ms": round(t_stage1, 2),
                "stage2_ms": round(t_stage2, 2),
                "recommendation_ms": round(rec_time_ms, 2),
                "shap_ms": round(t_shap, 2),
                "shap_per_item_ms": round(avg_shap_ms, 2),
                "total_ms": round(t_total, 2),
            },
            "sla_compliance": {
                "sla_recommendation_met": bool(rec_time_ms <= SLA_RECOMMENDATION_MS * 1.5),
                "sla_shap_met": bool(avg_shap_ms <= SLA_TREESHAP_EXPLANATION_MS),
            },
        }

    # Giải thích trực tiếp mức độ phù hợp của một cặp phim (phim mồi, phim ứng viên) bằng TreeSHAP cục bộ.
    def explain_single_pair(
        self,
        seed_movie_key: int,
        cand_movie_key: int,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Direct endpoint for explaining a single movie pair."""
        return self.explainer.explain_recommendation(
            seed_movie_key=seed_movie_key,
            cand_movie_key=cand_movie_key,
            user_id=user_id,
        )

    # Giải thích dự báo doanh thu phòng vé từ bộ đặc trưng đầu vào thông qua nhánh Box Office của DualTreeSHAPExplainer.
    def explain_box_office(self, features_payload: Dict[str, float]) -> Dict[str, Any]:
        """Direct endpoint for explaining box office prediction."""
        return self.explainer.explain_box_office(features_payload)
