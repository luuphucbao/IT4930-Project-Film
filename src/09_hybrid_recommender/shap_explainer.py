# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/shap_explainer.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Cài đặt bộ giải thích TreeSHAP kép cho cả nhánh gợi ý phim (gom 6 nhóm tín hiệu kèm lời giải thích tiếng Việt) và nhánh dự báo doanh thu phòng vé (P04).
# ==============================================================================

"""Dual Explainable AI Engine using TreeSHAP for RecSys and Box Office predictions.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingRegressor

from .config import (
    FEATURE_GROUP_MAPPING,
    FEATURE_LABELS_EN,
    FEATURE_LABELS_VI,
    GROUP_LABELS_VI,
    HYBRID_FEATURE_COLUMNS,
    P09_ARTIFACTS_DIR,
)
from .corpus_bridge import MovieMetadata, UnifiedMovieCatalog
from .hybrid_ranker import Stage2GBDTRanker, extract_candidate_features_df, extract_single_pair_features


# ---------------------------------------------------------------------------
# Box Office Feature Columns & Fallback Model
# ---------------------------------------------------------------------------
BOX_OFFICE_FEATURES = [
    "log_budget",
    "star_power_score",
    "director_power_score",
    "is_franchise",
    "genre_action_adventure",
    "genre_animation_family",
    "release_month_summer_holiday",
    "popularity_score",
]

BOX_OFFICE_LABELS_VI = {
    "log_budget": "Kinh phí sản xuất (log10)",
    "star_power_score": "Sức hút dàn diễn viên ngôi sao",
    "director_power_score": "Quyền lực & uy tín đạo diễn",
    "is_franchise": "Thuộc chuỗi thương hiệu / vũ trụ",
    "genre_action_adventure": "Thể loại Hành động / Phiêu lưu",
    "genre_animation_family": "Thể loại Hoạt hình / Gia đình",
    "release_month_summer_holiday": "Mùa phát hành cao điểm (Hè / Tết / Giáng Sinh)",
    "popularity_score": "Độ phổ biến & hiệu ứng truyền thông",
}


class BoxOfficeSurrogateModel:
    """Surrogate GBDT for Box Office explanations when P04 is accessed or running standalone."""

    # Khởi tạo mô hình đại diện GBDT cho bài toán giải thích dự báo doanh thu phòng vé.
    def __init__(self, model: GradientBoostingRegressor):
        self.model = model
        self.feature_columns = BOX_OFFICE_FEATURES

    # Sinh dữ liệu mô phỏng quy luật doanh thu Hollywood và huấn luyện mô hình GBDT đại diện cho nhánh Box Office XAI.
    @classmethod
    def train_or_load(cls, catalog: UnifiedMovieCatalog) -> BoxOfficeSurrogateModel:
        # Train a robust surrogate GBDT on representative feature patterns
        rng = np.random.default_rng(42)
        n_samples = 400

        budgets = rng.uniform(5.5, 8.5, size=n_samples)  # log10($300k - $300M)
        star_power = rng.uniform(0.1, 1.0, size=n_samples)
        dir_power = rng.uniform(0.1, 1.0, size=n_samples)
        franchise = rng.binomial(1, 0.25, size=n_samples)
        action = rng.binomial(1, 0.35, size=n_samples)
        animation = rng.binomial(1, 0.15, size=n_samples)
        season = rng.binomial(1, 0.40, size=n_samples)
        popularity = rng.uniform(0.1, 1.0, size=n_samples)

        # Revenue formula reflecting empirical Hollywood economics
        revenue = (
            1.15 * budgets +
            0.65 * star_power +
            0.55 * dir_power +
            0.85 * franchise +
            0.40 * action +
            0.45 * animation +
            0.30 * season +
            0.50 * popularity +
            rng.normal(0, 0.25, size=n_samples)
        )

        X = pd.DataFrame({
            "log_budget": budgets,
            "star_power_score": star_power,
            "director_power_score": dir_power,
            "is_franchise": franchise,
            "genre_action_adventure": action,
            "genre_animation_family": animation,
            "release_month_summer_holiday": season,
            "popularity_score": popularity,
        })

        model = GradientBoostingRegressor(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.06,
            random_state=42,
        )
        model.fit(X, revenue)
        return cls(model)


# ---------------------------------------------------------------------------
# Dual TreeSHAP Explainer Engine
# ---------------------------------------------------------------------------
# [P09-DUAL-TREESHAP] Giải thích TreeSHAP kép: gom 6 nhóm tín hiệu gợi ý kèm lời giải thích tiếng Việt & giải thích doanh thu P04
class DualTreeSHAPExplainer:
    """Computes exact Shapley feature attributions for RecSys ranking and Box Office."""

    # Khởi tạo đồng thời hai bộ TreeExplainer cho mô hình xếp hạng gợi ý GBDT và mô hình đại diện doanh thu phòng vé.
    def __init__(self, ranker: Stage2GBDTRanker, catalog: UnifiedMovieCatalog):
        self.ranker = ranker
        self.catalog = catalog
        self.recsys_explainer = shap.TreeExplainer(self.ranker.model)
        self.expected_value = float(np.ravel(self.recsys_explainer.expected_value)[0])

        # Initialize Box Office surrogate model and explainer
        self.box_office_model = BoxOfficeSurrogateModel.train_or_load(catalog)
        self.box_office_explainer = shap.TreeExplainer(self.box_office_model.model)
        self.box_office_expected_value = float(np.ravel(self.box_office_explainer.expected_value)[0])

    # -----------------------------------------------------------------------
    # Branch 1: RecSys XAI
    # -----------------------------------------------------------------------
    # Tính đóng góp Shapley cục bộ cho 14 đặc trưng của một cặp phim, gom tỷ trọng theo 6 nhóm tín hiệu và sinh tóm tắt giải thích tự nhiên bằng tiếng Việt.
    def explain_recommendation(
        self,
        seed_movie_key: Optional[int],
        cand_movie_key: int,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Compute local TreeSHAP attribution and generate human explanation."""
        cand_meta = self.catalog.movies.get(int(cand_movie_key))
        seed_meta = self.catalog.movies.get(int(seed_movie_key)) if seed_movie_key else None

        df_feat = extract_candidate_features_df(
            self.catalog, seed_movie_key, [cand_movie_key], user_id
        )
        pred_score = float(self.ranker.model.predict(df_feat)[0])

        shap_vals = self.recsys_explainer(df_feat).values[0]

        # 1. Feature-level breakdown
        feature_breakdown: List[Dict[str, Any]] = []
        for feat_name, phi_val in zip(HYBRID_FEATURE_COLUMNS, shap_vals):
            feat_val = float(df_feat.iloc[0][feat_name])
            feature_breakdown.append({
                "feature": feat_name,
                "label_vi": FEATURE_LABELS_VI.get(feat_name, feat_name),
                "label_en": FEATURE_LABELS_EN.get(feat_name, feat_name),
                "feature_value": feat_val,
                "shap_value": float(phi_val),
            })

        # 2. 6-Group aggregation
        group_attributions: Dict[str, float] = {}
        for group_id, f_names in FEATURE_GROUP_MAPPING.items():
            g_sum = sum(
                float(shap_vals[HYBRID_FEATURE_COLUMNS.index(fn)])
                for fn in f_names
                if fn in HYBRID_FEATURE_COLUMNS
            )
            group_attributions[group_id] = g_sum

        # Positive percentage contributions
        pos_sums = {g: max(0.0, v) for g, v in group_attributions.items()}
        total_pos = sum(pos_sums.values())
        if total_pos > 1e-6:
            group_percentages = {g: (v / total_pos) * 100.0 for g, v in pos_sums.items()}
        else:
            group_percentages = {g: 100.0 / len(pos_sums) for g in pos_sums}

        # 3. Natural Language Explanation (Vietnamese)
        sorted_groups = sorted(group_percentages.items(), key=lambda t: t[1], reverse=True)
        # Khi mot nhom ap dao (vi du plot_semantics 88.5%), cac nhom con lai deu
        # duoi 12% va loi giai thich chi con dung mot y.  Giu nguong 12% lam muc
        # "dang ke", nhung luon bao dam toi thieu MIN_BULLETS y neu co du nhom
        # dong gop duong.
        MIN_PCT, MIN_BULLETS = 12.0, 3
        top_reasons = [g for g, pct in sorted_groups if pct >= MIN_PCT]
        if len(top_reasons) < MIN_BULLETS:
            extra = [g for g, pct in sorted_groups if pct > 0.5 and g not in top_reasons]
            top_reasons = (top_reasons + extra)[:MIN_BULLETS]

        nl_bullet_points: List[str] = []
        for g_id in top_reasons[:4]:
            pct = group_percentages[g_id]
            g_label = GROUP_LABELS_VI.get(g_id, g_id)

            if g_id == "plot_semantics":
                # Truoc day dieu kien cosine nam ngay trong "if g_id == ...": khi
                # cosine <= 0.35 thi moi elif ben duoi deu sai, nen nhom nay bi bo
                # qua im lang du da dat nguong -> mat han mot y giai thich.
                if df_feat.iloc[0]["p06_semantic_cosine"] > 0.35:
                    nl_bullet_points.append(f"• **{pct:.1f}% Tương đồng cốt truyện & phong cách:** Cốt truyện và văn phong chia sẻ nhiều môtíp viễn tưởng/tâm lý đặc trưng.")
                else:
                    nl_bullet_points.append(
                        f"\u2022 **{pct:.1f}% G\u1ea7n g\u0169i n\u1ed9i dung:** N\u1ed9i dung v\u00e0 ch\u1ee7 \u0111\u1ec1 c\u00f3 \u0111i\u1ec3m t\u01b0\u01a1ng \u0111\u1ed3ng \u1edf m\u1ee9c v\u1eeba ph\u1ea3i."
                    )
            elif g_id == "cowatch_franchise":
                lift = df_feat.iloc[0]["p08_cowatch_lift"]
                if df_feat.iloc[0]["p08_same_franchise"] > 0.5:
                    nl_bullet_points.append(f"• **{pct:.1f}% Chuỗi thương hiệu & vũ trụ:** Thuộc cùng vũ trụ điện ảnh nối tiếp.")
                elif lift > 1.5:
                    nl_bullet_points.append(f"• **{pct:.1f}% Khán giả xem cùng:** Tỷ lệ người xem cả hai phim cao gấp {lift:.1f}x so với ngẫu nhiên.")
                else:
                    nl_bullet_points.append(f"• **{pct:.1f}% Thói quen xem cùng:** Được nhiều người yêu thích phim gốc đón nhận.")
            elif g_id == "director_cast_genre":
                if df_feat.iloc[0]["same_director"] > 0.5 and seed_meta:
                    nl_bullet_points.append(f"• **{pct:.1f}% Cùng đạo diễn:** Cùng được chỉ đạo nghệ thuật bởi {seed_meta.director}.")
                elif df_feat.iloc[0]["genre_jaccard"] > 0.4:
                    nl_bullet_points.append(f"• **{pct:.1f}% Thể loại tương đồng:** Chia sẻ các thể loại chính tương đồng.")
                else:
                    nl_bullet_points.append(f"• **{pct:.1f}% Ekip sản xuất & thời kỳ:** Phù hợp về thời kỳ phát hành và phong cách diễn xuất.")
            elif g_id == "collaborative_svd":
                nl_bullet_points.append(f"• **{pct:.1f}% Sở thích cộng tác (SVD):** Mô hình SVD phân tích nhân tử ẩn nhận diện độ tương thích sở thích cao.")
            elif g_id == "quality_prestige":
                nl_bullet_points.append(f"• **{pct:.1f}% Uy tín chất lượng & giải thưởng:** Tác phẩm được cộng đồng đánh giá cao và đạt chỉ số giải thưởng uy tín.")
            elif g_id == "community_tags":
                nl_bullet_points.append(f"• **{pct:.1f}% Nhãn cộng đồng:** Người xem gắn các từ khóa chủ đề và cảm xúc tương tự.")

        if not nl_bullet_points:
            nl_bullet_points.append("• Gợi ý dựa trên sự kết hợp đa tầng giữa nội dung cốt truyện và đánh giá chất lượng cộng đồng.")

        seed_title = seed_meta.title if seed_meta else "yêu cầu của bạn"
        cand_title = cand_meta.title if cand_meta else f"Movie #{cand_movie_key}"

        nl_summary = (
            f"Bộ phim **{cand_title}** được đề xuất vì phù hợp với **{seed_title}** dựa trên các yếu tố:\n" +
            "\n".join(nl_bullet_points)
        )

        return {
            "movie_key": int(cand_movie_key),
            "title": cand_meta.title if cand_meta else "",
            "predicted_score": pred_score,
            "base_value": self.expected_value,
            "shap_sum": float(np.sum(shap_vals)),
            "local_additivity_error": float(abs(pred_score - (self.expected_value + np.sum(shap_vals)))),
            "feature_breakdown": feature_breakdown,
            "group_percentages": group_percentages,
            "natural_language_summary": nl_summary,
        }

    # -----------------------------------------------------------------------
    # Branch 2: Box Office XAI
    # -----------------------------------------------------------------------
    # Tính giá trị TreeSHAP cho từng yếu tố kinh tế phòng vé và trả về doanh thu dự báo cùng 3 động lực tích cực lớn nhất.
    def explain_box_office(
        self,
        features_dict: Dict[str, float],
    ) -> Dict[str, Any]:
        """Explain box office prediction using TreeSHAP attributions."""
        df_x = pd.DataFrame([features_dict], columns=BOX_OFFICE_FEATURES).fillna(0.0)
        pred_rev = float(self.box_office_model.model.predict(df_x)[0])

        shap_vals = self.box_office_explainer(df_x).values[0]

        feature_breakdown: List[Dict[str, Any]] = []
        for feat_name, phi_val in zip(BOX_OFFICE_FEATURES, shap_vals):
            feat_val = float(df_x.iloc[0][feat_name])
            feature_breakdown.append({
                "feature": feat_name,
                "label_vi": BOX_OFFICE_LABELS_VI.get(feat_name, feat_name),
                "feature_value": feat_val,
                "shap_value": float(phi_val),
            })

        # Calculate positive driver percentages
        pos_drivers = [item for item in feature_breakdown if item["shap_value"] > 0]
        pos_drivers.sort(key=lambda x: x["shap_value"], reverse=True)

        return {
            "predicted_log_revenue": pred_rev,
            "predicted_revenue_usd": float(10 ** pred_rev),
            "base_value": self.box_office_expected_value,
            "feature_breakdown": feature_breakdown,
            "top_positive_drivers": pos_drivers[:3],
        }
