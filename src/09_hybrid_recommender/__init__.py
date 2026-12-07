# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/__init__.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Khởi tạo gói P09 và xuất các hằng số cấu hình, danh mục phim hợp nhất cùng các cầu nối dữ liệu cốt lõi.
# ==============================================================================

"""Module 9: Two-Stage Hybrid RecSys & Explainable AI.
"""

from __future__ import annotations

from .config import (
    FEATURE_GROUP_MAPPING,
    FEATURE_LABELS_EN,
    FEATURE_LABELS_VI,
    GROUP_LABELS_VI,
    HYBRID_FEATURE_COLUMNS,
    STAGE1_CANDIDATE_POOL_SIZE,
)
from .corpus_bridge import (
    CoWatchFranchiseBridge,
    MovieMetadata,
    SVDFallbackRecommender,
    UnifiedMovieCatalog,
)

__all__ = [
    "UnifiedMovieCatalog",
    "MovieMetadata",
    "SVDFallbackRecommender",
    "CoWatchFranchiseBridge",
    "HYBRID_FEATURE_COLUMNS",
    "FEATURE_LABELS_VI",
    "FEATURE_LABELS_EN",
    "FEATURE_GROUP_MAPPING",
    "GROUP_LABELS_VI",
    "STAGE1_CANDIDATE_POOL_SIZE",
]
