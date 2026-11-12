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
