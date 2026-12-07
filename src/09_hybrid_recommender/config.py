# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/config.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Khai báo đường dẫn dữ liệu/artifact, 14 đặc trưng lai ghép, nhãn song ngữ, nhóm giải thích XAI, ngưỡng SLA và siêu tham số GBDT/MMR.
# ==============================================================================

"""Configuration and constants for Module 9: Two-Stage Hybrid RecSys & Explainable AI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

# ---------------------------------------------------------------------------
# Project Paths
# ---------------------------------------------------------------------------
P09_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = P09_DIR.parent.parent

# Data Lakehouse Paths
DATA_DIR = PROJECT_ROOT / "data"
GOLD_DIR = DATA_DIR / "03_gold"
SILVER_DIR = DATA_DIR / "02_silver"
BRONZE_DIR = DATA_DIR / "01_bronze"

# Upstream Module Artifacts
P05_DELIVERY_ZIP = PROJECT_ROOT / "deliveries" / "p05" / "p05-release-01-team.zip"
P06_ARTIFACTS_DIR = PROJECT_ROOT / "src" / "06_semantic_search" / "artifacts"
P07_ARTIFACTS_DIR = PROJECT_ROOT / "src" / "07_collaborative_svd" / "artifacts"
P08_ARTIFACTS_DIR = PROJECT_ROOT / "src" / "08_association_franchise" / "artifacts"

# P09 Local Artifacts & Figures
P09_ARTIFACTS_DIR = P09_DIR / "artifacts"
P05_CACHE_DIR = P09_ARTIFACTS_DIR / "p05_cache"
DOCS_DIR = PROJECT_ROOT / "docs" / "09_p09"
FIGURES_DIR = DOCS_DIR / "figures"

# ---------------------------------------------------------------------------
# Stage 1 Retrieval Configuration
# ---------------------------------------------------------------------------
STAGE1_CANDIDATE_POOL_SIZE = 60
STAGE1_P06_LIMIT = 35
STAGE1_P05_LIMIT = 20
STAGE1_P08_LIMIT = 20
STAGE1_METADATA_LIMIT = 20

# ---------------------------------------------------------------------------
# Stage 2 Hybrid Feature Definitions (14 Explanatory Features)
# ---------------------------------------------------------------------------
HYBRID_FEATURE_COLUMNS: List[str] = [
    "p06_semantic_cosine",      # 1. SBERT plot embedding similarity [-1, 1]
    "p05_tag_cosine",          # 2. P05 tag semantic similarity [0, 1]
    "p05_same_bertopic",       # 3. Same BERTopic cluster {0, 1}
    "p07_svd_pred_norm",       # 4. Normalized SVD predicted rating [0, 1]
    "p07_user_item_affinity",  # 5. SVD latent factor cosine affinity [0, 1]
    "p08_cowatch_score",       # 6. P08 Co-watching combined score [0, 1]
    "p08_cowatch_lift",        # 7. Co-watching Lift (clipped to [0, 15])
    "p08_same_franchise",      # 8. Same franchise indicator {0, 1}
    "genre_jaccard",           # 9. Genre set Jaccard coefficient [0, 1]
    "same_director",           # 10. Same primary director {0, 1}
    "cast_overlap_score",      # 11. Lead cast overlap score [0, 1]
    "release_year_proximity",  # 12. Decadal release proximity (0, 1]
    "bayesian_rating_norm",    # 13. Normalized Bayesian weighted rating [0, 1]
    "p05_cpi_prestige_norm",   # 14. CPI awards & Oscar prestige index [0, 1]
]

# Feature labels in Vietnamese and English for UI & XAI plots
FEATURE_LABELS_VI: Dict[str, str] = {
    "p06_semantic_cosine": "Đồng điệu cốt truyện (SBERT)",
    "p05_tag_cosine": "Tương đồng nhãn cộng đồng",
    "p05_same_bertopic": "Cùng cụm chủ đề BERTopic",
    "p07_svd_pred_norm": "Dự báo sở thích người dùng (SVD)",
    "p07_user_item_affinity": "Tương đồng nhân tử ẩn (SVD Affinity)",
    "p08_cowatch_score": "Thói quen xem cùng (P08)",
    "p08_cowatch_lift": "Mức độ gắn kết xem cùng (Lift)",
    "p08_same_franchise": "Cùng chuỗi thương hiệu / vũ trụ",
    "genre_jaccard": "Độ tương đồng thể loại (Jaccard)",
    "same_director": "Cùng đạo diễn",
    "cast_overlap_score": "Giao thoa diễn viên chính",
    "release_year_proximity": "Gần gũi thời kỳ phát hành",
    "bayesian_rating_norm": "Chất lượng cộng đồng (Bayesian Rating)",
    "p05_cpi_prestige_norm": "Chỉ số uy tín giải thưởng (CPI / Oscar)",
}

FEATURE_LABELS_EN: Dict[str, str] = {
    "p06_semantic_cosine": "Plot Semantic Similarity (SBERT)",
    "p05_tag_cosine": "Community Tag Similarity",
    "p05_same_bertopic": "Same BERTopic Theme",
    "p07_svd_pred_norm": "Collaborative SVD Preference",
    "p07_user_item_affinity": "SVD Latent Factor Affinity",
    "p08_cowatch_score": "Co-Watching Affinity Score",
    "p08_cowatch_lift": "Co-Watching Lift Ratio",
    "p08_same_franchise": "Franchise Continuity",
    "genre_jaccard": "Genre Jaccard Overlap",
    "same_director": "Shared Director",
    "cast_overlap_score": "Lead Cast Overlap",
    "release_year_proximity": "Release Era Proximity",
    "bayesian_rating_norm": "Bayesian Quality Rating",
    "p05_cpi_prestige_norm": "Awards & Prestige (CPI)",
}

# 6 High-Level Group Explanations for End-User Display (P10 Web Platform)
FEATURE_GROUP_MAPPING: Dict[str, List[str]] = {
    "plot_semantics": ["p06_semantic_cosine"],
    "community_tags": ["p05_tag_cosine", "p05_same_bertopic"],
    "collaborative_svd": ["p07_svd_pred_norm", "p07_user_item_affinity"],
    "cowatch_franchise": ["p08_cowatch_score", "p08_cowatch_lift", "p08_same_franchise"],
    "director_cast_genre": ["genre_jaccard", "same_director", "cast_overlap_score", "release_year_proximity"],
    "quality_prestige": ["bayesian_rating_norm", "p05_cpi_prestige_norm"],
}

GROUP_LABELS_VI: Dict[str, str] = {
    "plot_semantics": "Tương đồng Cốt truyện & Ngữ nghĩa (P06)",
    "community_tags": "Nhãn & Chủ đề Cộng đồng (P05)",
    "collaborative_svd": "Khán giả Tương đồng & Sở thích (P07)",
    "cowatch_franchise": "Xem cùng & Chuỗi Thương hiệu (P08)",
    "director_cast_genre": "Đạo diễn, Diễn viên & Thể loại",
    "quality_prestige": "Đánh giá & Uy tín Giải thưởng (CPI / Oscar)",
}

# Latency Service Level Agreements (SLAs in milliseconds)
SLA_RECOMMENDATION_MS = 45.0
SLA_TREESHAP_EXPLANATION_MS = 15.0

# GBDT Training Hyperparameters
GBDT_PARAMS = {
    "n_estimators": 120,
    "max_depth": 5,
    "learning_rate": 0.05,
    "subsample": 0.85,
    "random_state": 42,
}

# Diversity Reranking (MMR) Parameters
MMR_LAMBDA = 0.85
