# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/visualizations.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Tạo và xuất 5 biểu đồ chất lượng công bố khoa học (PNG 300 DPI và PDF vector) cho đối sánh mô hình, tầm quan trọng TreeSHAP, thác nước cục bộ, định tuyến cold-start và giải thích doanh thu.
# ==============================================================================

"""Publication-Quality 300-DPI Academic Visualizations for Module 9.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .config import (
    FEATURE_LABELS_VI,
    FIGURES_DIR,
    HYBRID_FEATURE_COLUMNS,
)
from .corpus_bridge import UnifiedMovieCatalog
from .hybrid_ranker import Stage2GBDTRanker, extract_candidate_features_df
from .shap_explainer import DualTreeSHAPExplainer

# Set style for IEEE / ACM publication quality
plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.size"] = 11
plt.rcParams["axes.titlesize"] = 13
plt.rcParams["axes.labelsize"] = 12
plt.rcParams["xtick.labelsize"] = 10
plt.rcParams["ytick.labelsize"] = 10
plt.rcParams["legend.fontsize"] = 10
plt.rcParams["figure.titlesize"] = 14


# Xuất một đối tượng biểu đồ Matplotlib đồng thời ra tệp PNG 300 DPI và PDF vector rồi đóng cửa sổ đồ thị.
def export_figure(fig: plt.Figure, base_filename: str) -> None:
    """Export a Matplotlib figure in both high-res PNG (300 DPI) and vector PDF."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    png_path = FIGURES_DIR / f"{base_filename}.png"
    pdf_path = FIGURES_DIR / f"{base_filename}.pdf"

    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(pdf_path, format="pdf", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Figure 1: 5-Model Ablation Benchmark Metrics
# ---------------------------------------------------------------------------
# Vẽ biểu đồ cột nhóm so sánh 5 cấu hình gợi ý trên 4 chỉ số HitRate@10, NDCG@10, MRR@10 và ILD@10.
def plot_model_ablation_metrics(benchmark_data: Dict[str, Any]) -> None:
    models_dict = benchmark_data.get("models_comparison", {})
    if not models_dict:
        return

    metrics = ["hr_at_10", "ndcg_at_10", "mrr_at_10", "ild_at_10"]
    metric_labels = ["HitRate@10", "NDCG@10", "MRR@10", "Diversity (ILD)"]

    model_names_short = [
        "Popularity",
        "P06 SBERT",
        "P07 SVD",
        "P08 Co-Watch",
        "P09 Two-Stage Hybrid",
    ]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    x = np.arange(len(metric_labels))
    width = 0.16

    colors = ["#95a5a6", "#3498db", "#9b59b6", "#e67e22", "#2ecc71"]

    unavailable = []
    for i, (scores, model_name) in enumerate(zip(models_dict.values(), model_names_short)):
        if scores.get("status") == "unavailable":
            unavailable.append(model_name)
            continue
        vals = [scores[name] for name in metrics]
        label = model_name
        if scores.get("status") == "partial":
            label += f" ({scores['num_cases_scored']}/{benchmark_data['num_test_cases']} ca)"
        offset = (i - 2) * width
        rects = ax.bar(x + offset, vals, width, label=label, color=colors[i], edgecolor="black", linewidth=0.7)
        # Add value label on bars
        for rect in rects:
            height = rect.get_height()
            if height > 0.05:
                ax.annotate(
                    f"{height:.2f}",
                    xy=(rect.get_x() + rect.get_width() / 2, height),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center", va="bottom", fontsize=8,
                )

    ax.set_ylabel("Giá trị Thước đo (Score)")
    title = "Đối sánh hiệu năng khuyến nghị P09"
    if unavailable:
        title += "\nThiếu dữ liệu cho " + ", ".join(unavailable)
    ax.set_title(title, pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels(metric_labels, fontweight="bold")
    ax.set_ylim(0, 1.15)
    if ax.containers:
        ax.legend(frameon=True, facecolor="white", edgecolor="#bdc3c7", loc="upper left")
    ax.grid(axis="y", linestyle="--", alpha=0.7)

    export_figure(fig, "fig01_two_stage_ablation_metrics")


# ---------------------------------------------------------------------------
# Figure 2: Global TreeSHAP Summary (Feature Importance)
# ---------------------------------------------------------------------------
# Tính giá trị tuyệt đối SHAP trung bình trên tập phim mỏ neo và vẽ biểu đồ xếp hạng tầm quan trọng toàn cục của 14 đặc trưng lai ghép.
def plot_global_shap_summary(explainer: DualTreeSHAPExplainer, catalog: UnifiedMovieCatalog) -> None:
    # Sample 50 pairs to compute mean absolute SHAP values
    anchors = [27205, 157336, 155, 238, 862, 11]
    valid_anchors = [a for a in anchors if a in catalog.movies]

    all_shap_rows: List[np.ndarray] = []
    for a in valid_anchors:
        cand_keys = [k for k in catalog.all_movie_keys if k != a][:20]
        df_feat = extract_candidate_features_df(catalog, a, cand_keys)
        shap_res = explainer.recsys_explainer(df_feat).values
        all_shap_rows.append(shap_res)

    if not all_shap_rows:
        return

    stacked = np.vstack(all_shap_rows)
    mean_abs_shap = np.mean(np.abs(stacked), axis=0)

    # Sort features
    sorted_idx = np.argsort(mean_abs_shap)
    sorted_feats = [HYBRID_FEATURE_COLUMNS[i] for i in sorted_idx]
    sorted_vals = mean_abs_shap[sorted_idx]
    sorted_labels = [FEATURE_LABELS_VI.get(f, f) for f in sorted_feats]

    fig, ax = plt.subplots(figsize=(10, 6.5))
    y_pos = np.arange(len(sorted_labels))

    colors = plt.cm.viridis(np.linspace(0.3, 0.9, len(sorted_labels)))
    bars = ax.barh(y_pos, sorted_vals, color=colors, edgecolor="black", linewidth=0.6)

    for bar in bars:
        width = bar.get_width()
        ax.annotate(
            f"{width:.4f}",
            xy=(width, bar.get_y() + bar.get_height() / 2),
            xytext=(4, 0),
            textcoords="offset points",
            ha="left", va="center", fontsize=9,
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(sorted_labels)
    ax.set_xlabel("Đóng góp Tuyệt đối Trung bình |SHAP Value| (Mean Absolute Feature Attribution)")
    ax.set_title("Xếp hạng Tầm quan trọng Toàn cục 14 Đặc trưng Lai ghép bằng TreeSHAP (P09)", pad=15)
    ax.grid(axis="x", linestyle="--", alpha=0.7)

    export_figure(fig, "fig02_shap_global_beeswarm_summary")


# ---------------------------------------------------------------------------
# Figure 3: Local TreeSHAP Waterfall Case Study
# ---------------------------------------------------------------------------
# Vẽ biểu đồ thác nước TreeSHAP cục bộ minh họa đóng góp của 8 đặc trưng nổi bật nhất khi gợi ý Interstellar từ phim mồi Inception.
def plot_local_shap_waterfall(explainer: DualTreeSHAPExplainer, catalog: UnifiedMovieCatalog) -> None:
    # Case study: Inception (27205) -> Interstellar (157336)
    seed_k, cand_k = 27205, 157336
    if seed_k not in catalog.movies or cand_k not in catalog.movies:
        return

    res = explainer.explain_recommendation(seed_k, cand_k)
    feats = res["feature_breakdown"]

    # Filter top contributing features
    feats_sorted = sorted(feats, key=lambda x: abs(x["shap_value"]), reverse=True)[:8]
    feats_sorted.reverse()

    labels = [x["label_vi"] for x in feats_sorted]
    shap_vals = [x["shap_value"] for x in feats_sorted]

    fig, ax = plt.subplots(figsize=(9, 5.5))
    y_pos = np.arange(len(labels))

    colors = ["#e74c3c" if v < 0 else "#2ecc71" for v in shap_vals]
    bars = ax.barh(y_pos, shap_vals, color=colors, edgecolor="black", linewidth=0.7)

    ax.axvline(0, color="black", linestyle="-", linewidth=0.8)

    for bar in bars:
        width = bar.get_width()
        ha = "left" if width >= 0 else "right"
        offset = 4 if width >= 0 else -4
        ax.annotate(
            f"{width:+.4f}",
            xy=(width, bar.get_y() + bar.get_height() / 2),
            xytext=(offset, 0),
            textcoords="offset points",
            ha=ha, va="center", fontsize=9, fontweight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Đóng góp Giá trị Shapley (SHAP Value φ_j)")
    ax.set_title(
        f"Phân tích Thác nước TreeSHAP Cục bộ: Gợi ý 'Interstellar' cho Phim mồi 'Inception'\n"
        f"Base Value = {res['base_value']:.3f} | Dự báo = {res['predicted_score']:.3f} (Sai số cục bộ: {res['local_additivity_error']:.1e})",
        pad=15,
    )
    ax.grid(axis="x", linestyle="--", alpha=0.7)

    export_figure(fig, "fig03_shap_local_waterfall_case_study")


# ---------------------------------------------------------------------------
# Figure 4: 3-Tier Cold-Start Performance & Signal Weights
# ---------------------------------------------------------------------------
# Vẽ biểu đồ thanh xếp chồng thể hiện tỷ trọng phân bổ 5 kênh tín hiệu cho 3 chế độ định tuyến khởi động lạnh của P09.
def plot_cold_start_performance() -> None:
    modes = ["WARM_HYBRID\n(Người dùng quen)", "COLD_USER_WITH_SEED\n(Khách mới + Phim mồi)", "COLD_NEW_RELEASE\n(Phim mới 2024-2026)"]

    signals = [
        "P06 SBERT Cốt truyện",
        "P05 Tag & BERTopic",
        "P07 SVD Lọc cộng tác",
        "P08 Co-Watch & Thương hiệu",
        "Siêu dữ liệu (Đạo diễn/Diễn viên/CPI)",
    ]

    # Proportions according to routing design
    weights = np.array([
        [0.25, 0.15, 0.35, 0.15, 0.10],
        [0.35, 0.20, 0.10, 0.20, 0.15],
        [0.45, 0.10, 0.05, 0.15, 0.25],
    ])

    fig, ax = plt.subplots(figsize=(10, 5.5))
    y_pos = np.arange(len(modes))
    colors = ["#3498db", "#1abc9c", "#9b59b6", "#e67e22", "#f39c12"]

    left = np.zeros(len(modes))
    for i in range(len(signals)):
        vals = weights[:, i]
        rects = ax.barh(y_pos, vals, left=left, label=signals[i], color=colors[i], edgecolor="black", linewidth=0.6)
        # annotate percentage
        for r in rects:
            w = r.get_width()
            if w >= 0.08:
                ax.annotate(
                    f"{w * 100:.0f}%",
                    xy=(r.get_x() + w / 2, r.get_y() + r.get_height() / 2),
                    ha="center", va="center", color="white", fontweight="bold", fontsize=9,
                )
        left += vals

    ax.set_yticks(y_pos)
    ax.set_yticklabels(modes, fontweight="bold")
    ax.set_xlabel("Tỷ trọng Đóng góp Tín hiệu (Signal Contribution Ratio)")
    ax.set_title("Chiến lược Dự phòng Khởi động Lạnh 3 Tầng: Phân bổ Tín hiệu Động (P09 Cold-Start Router)", pad=15)
    ax.legend(bbox_to_anchor=(0.5, -0.15), loc="upper center", ncol=3, frameon=True, facecolor="white")
    ax.set_xlim(0, 1.0)
    ax.grid(axis="x", linestyle="--", alpha=0.7)

    export_figure(fig, "fig04_cold_start_fallback_performance")


# ---------------------------------------------------------------------------
# Figure 5: Box Office TreeSHAP Attribution (P04 Integration)
# ---------------------------------------------------------------------------
# Vẽ biểu đồ đóng góp TreeSHAP cho từng yếu tố dự báo doanh thu phòng vé trên một hồ sơ phim bom tấn mẫu.
def plot_box_office_shap_attribution(explainer: DualTreeSHAPExplainer) -> None:
    sample_movie_payload = {
        "log_budget": 8.2,                    # $160M blockbuster budget
        "star_power_score": 0.88,             # Leonardo DiCaprio / Matthew McConaughey
        "director_power_score": 0.95,         # Christopher Nolan
        "is_franchise": 0.0,
        "genre_action_adventure": 1.0,
        "genre_animation_family": 0.0,
        "release_month_summer_holiday": 1.0,  # July summer tentpole
        "popularity_score": 0.92,
    }

    res = explainer.explain_box_office(sample_movie_payload)
    drivers = res["feature_breakdown"]

    drivers_sorted = sorted(drivers, key=lambda x: abs(x["shap_value"]))
    labels = [d["label_vi"] for d in drivers_sorted]
    shap_vals = [d["shap_value"] for d in drivers_sorted]

    fig, ax = plt.subplots(figsize=(9, 5.5))
    y_pos = np.arange(len(labels))

    colors = ["#2ecc71" if v >= 0 else "#e74c3c" for v in shap_vals]
    bars = ax.barh(y_pos, shap_vals, color=colors, edgecolor="black", linewidth=0.7)

    for bar in bars:
        w = bar.get_width()
        ha = "left" if w >= 0 else "right"
        offset = 4 if w >= 0 else -4
        ax.annotate(
            f"{w:+.3f}",
            xy=(w, bar.get_y() + bar.get_height() / 2),
            xytext=(offset, 0),
            textcoords="offset points",
            ha=ha, va="center", fontsize=9, fontweight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Đóng góp Doanh thu Shapley (log10 Revenue Impact)")
    ax.set_title(
        f"Phân tích TreeSHAP Dự báo Doanh thu Phòng vé (Tích hợp P04 & P09)\n"
        f"Doanh thu Dự báo = ${res['predicted_revenue_usd'] / 1e6:.1f}M USD (Base: ${10 ** res['base_value'] / 1e6:.1f}M USD)",
        pad=15,
    )
    ax.axvline(0, color="black", linestyle="-", linewidth=0.8)
    ax.grid(axis="x", linestyle="--", alpha=0.7)

    export_figure(fig, "fig05_box_office_shap_attribution")


# ---------------------------------------------------------------------------
# Master Visualization Runner
# ---------------------------------------------------------------------------
# Điều phối vẽ và xuất toàn bộ 5 biểu đồ đánh giá và giải thích XAI của phân hệ P09.
def generate_all_p09_figures(
    catalog: UnifiedMovieCatalog,
    ranker: Stage2GBDTRanker,
    explainer: DualTreeSHAPExplainer,
    benchmark_data: Dict[str, Any],
) -> None:
    """Generate all 5 publication-ready 300-DPI figures."""
    plot_model_ablation_metrics(benchmark_data)
    plot_global_shap_summary(explainer, catalog)
    plot_local_shap_waterfall(explainer, catalog)
    plot_cold_start_performance()
    plot_box_office_shap_attribution(explainer)
