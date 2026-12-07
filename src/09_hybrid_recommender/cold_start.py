# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/cold_start.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Cài đặt chiến lược định tuyến khởi động lạnh 3 tầng (WARM_HYBRID, COLD_USER_WITH_SEED, COLD_NEW_RELEASE_ITEM) và phân bổ trọng số động giữa các kênh tín hiệu.
# ==============================================================================

"""3-Tier Cold-Start Routing Strategy for Module 9.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional

import numpy as np

from .corpus_bridge import MovieMetadata, UnifiedMovieCatalog


class ColdStartMode(str, Enum):
    WARM_HYBRID = "WARM_HYBRID"
    COLD_USER_WITH_SEED = "COLD_USER_WITH_SEED"
    COLD_NEW_RELEASE_ITEM = "COLD_NEW_RELEASE_ITEM"


@dataclass
class ColdStartDecision:
    mode: ColdStartMode
    description: str
    channel_weights: Dict[str, float]
    user_known: bool
    seed_known: bool
    is_new_release: bool


# [P09-COLD-START] Bộ định tuyến Cold-Start 3 tầng (WARM_HYBRID, COLD_USER_WITH_SEED, COLD_NEW_RELEASE_ITEM) thích ứng trọng số
class ColdStartRouter:
    """Classifies incoming recommendation requests and configures signal routing."""

    # Khởi tạo bộ định tuyến cold-start sử dụng danh mục phim và mô hình SVD từ UnifiedMovieCatalog.
    def __init__(self, catalog: UnifiedMovieCatalog):
        self.catalog = catalog

    # Phân loại yêu cầu gợi ý vào một trong 3 chế độ khởi động lạnh dựa trên độ quen thuộc của người dùng và năm phát hành phim mồi, rồi trả về bộ trọng số kênh tương ứng.
    def route(
        self,
        user_id: Optional[int] = None,
        seed_movie_key: Optional[int] = None,
        query_text: Optional[str] = None,
    ) -> ColdStartDecision:
        # 1. Determine user familiarity
        user_known = False
        if user_id is not None and self.catalog.svd_model is not None:
            svd = self.catalog.svd_model
            uid = int(user_id)
            if hasattr(svd, "_user_index"):
                user_known = uid in svd._user_index
            elif hasattr(svd, "user_ids") and len(svd.user_ids) > 0:
                pos = int(np.searchsorted(svd.user_ids, uid))
                user_known = pos < len(svd.user_ids) and int(svd.user_ids[pos]) == uid

        # 2. Determine seed movie metadata
        seed_known = False
        seed_meta: Optional[MovieMetadata] = None
        is_new_release = False

        if seed_movie_key is not None:
            seed_meta = self.catalog.movies.get(int(seed_movie_key))
            if seed_meta is not None:
                seed_known = True
                if seed_meta.release_year and seed_meta.release_year >= 2024:
                    is_new_release = True

        # Mode 3: Item Cold-Start for recent releases
        if is_new_release:
            return ColdStartDecision(
                mode=ColdStartMode.COLD_NEW_RELEASE_ITEM,
                description=(
                    "Tác phẩm mới phát hành (2024-2026), chưa có lịch sử đánh giá MovieLens. "
                    "Hệ thống định tuyến sang phân tích tương đồng nội dung SBERT (P06), "
                    "đạo diễn, diễn viên, thể loại và chỉ số kỳ vọng phòng vé (P04)."
                ),
                channel_weights={
                    "p06_semantic": 0.45,
                    "p05_tag": 0.10,
                    "p07_svd": 0.05,
                    "p08_cowatch": 0.15,
                    "metadata": 0.25,
                },
                user_known=user_known,
                seed_known=seed_known,
                is_new_release=True,
            )

        # Mode 1: Fully Warm
        if user_known and (seed_known or query_text):
            return ColdStartDecision(
                mode=ColdStartMode.WARM_HYBRID,
                description=(
                    "Người dùng quen thuộc với lịch sử đánh giá phong phú và có phim mồi rõ ràng. "
                    "Kích hoạt toàn diện cả 4 tầng: Lọc cộng tác SVD (P07), Ngữ nghĩa cốt truyện (P06), "
                    "Nhãn cộng đồng & CPI (P05), Đồng thưởng thức & Thương hiệu (P08)."
                ),
                channel_weights={
                    "p06_semantic": 0.25,
                    "p05_tag": 0.15,
                    "p07_svd": 0.35,
                    "p08_cowatch": 0.15,
                    "metadata": 0.10,
                },
                user_known=True,
                seed_known=seed_known,
                is_new_release=False,
            )

        # Mode 2: Cold User with Seed Movie or Query (Default web search mode)
        return ColdStartDecision(
            mode=ColdStartMode.COLD_USER_WITH_SEED,
            description=(
                "Khách vãng lai / người dùng mới (chưa có hồ sơ SVD). "
                "Hệ thống định tuyến sang tương đồng ngữ nghĩa SBERT (P06), "
                "nhãn cộng đồng (P05), mạng lưới đồng thưởng thức (P08), "
                "uy tín đạo diễn/giải thưởng và điểm đánh giá Bayesian."
            ),
            channel_weights={
                "p06_semantic": 0.35,
                "p05_tag": 0.20,
                "p07_svd": 0.10,  # Uses item-item SVD latent factor cosine affinity
                "p08_cowatch": 0.20,
                "metadata": 0.15,
            },
            user_known=False,
            seed_known=seed_known,
            is_new_release=False,
        )
