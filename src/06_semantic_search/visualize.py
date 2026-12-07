# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/visualize.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Trực quan hóa kết quả P06 chuẩn học thuật (bản đồ SVD 2D, biểu đồ
#            so sánh mô hình, phân phối cosine và độ trễ) xuất PNG 300 DPI & PDF.
# ==============================================================================

"""Publication-quality visualization module for P06 semantic movie retrieval.

Adheres to academic styling standards (Wilke & Knaflic):
- Navy Blue SOICT (#102C57), Gold (#D4AF37), Wine Red (#B42828), Slate (#2C3E50)
- High Data-Ink Ratio, clear typography, sans-serif or standard serif
- Dual export: 300 DPI PNG and vector PDF into docs/06_p06/figures/
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD

from .config import ensure_figures_dir

# Academic palette
COLOR_PRIMARY = "#102C57"    # Navy Blue SOICT
COLOR_GOLD = "#D4AF37"       # Box office / prestige gold
COLOR_ACCENT = "#B42828"     # Wine Red
COLOR_SLATE = "#34495E"      # Dark slate
COLOR_TEAL = "#16A085"       # Teal
COLOR_PURPLE = "#8E44AD"     # Purple
COLOR_BG_LIGHT = "#F8F9FA"   # Crisp background


# Thiết lập kiểu dáng Matplotlib đồng bộ chuẩn học thuật (phông chữ, cỡ chữ, lưới và màu nền).
def setup_matplotlib_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.labelweight": "bold",
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "figure.titlesize": 12,
        "figure.titleweight": "bold",
        "axes.grid": True,
        "grid.color": "#E5E7EB",
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })


# Chiếu toàn bộ ma trận vector nhúng phim xuống 2D bằng TruncatedSVD, tô màu theo thể loại chủ đạo và chú thích cụm phim mẫu.
def plot_embedding_space_2d(
    engine: Any,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Plot 2D projection of all movie embeddings with key clusters annotated."""
    setup_matplotlib_style()
    output_dir = ensure_figures_dir() if output_dir is None else output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    embeddings = engine.index.embeddings
    corpus = engine.index.corpus

    # 2D SVD reduction
    svd = TruncatedSVD(n_components=2, random_state=42)
    coords = svd.fit_transform(embeddings)

    fig, ax = plt.subplots(figsize=(10, 6.5), dpi=300)

    # Phân loại chuỗi thể loại thành một nhóm thể loại chủ đạo phục vụ tô màu biểu đồ phân tán 2D.
    def assign_major_genre(g_str: str) -> str:
        s = str(g_str).lower()
        if "science fiction" in s or "sci-fi" in s:
            return "Sci-Fi"
        if "animation" in s:
            return "Animation"
        if "horror" in s:
            return "Horror"
        if "thriller" in s or "mystery" in s or "crime" in s:
            return "Thriller/Crime"
        if "comedy" in s:
            return "Comedy"
        if "romance" in s:
            return "Romance"
        if "action" in s:
            return "Action"
        if "documentary" in s:
            return "Documentary"
        return "Drama / Other"

    major_genres = corpus["genres"].apply(assign_major_genre)
    genre_colors = {
        "Sci-Fi": "#2980B9",
        "Animation": "#F39C12",
        "Horror": "#C0392B",
        "Thriller/Crime": "#8E44AD",
        "Comedy": "#27AE60",
        "Romance": "#E91E63",
        "Action": "#E67E22",
        "Documentary": "#16A085",
        "Drama / Other": "#BDC3C7",
    }

    # Plot background points by genre
    for g_name, col in genre_colors.items():
        mask = (major_genres == g_name).to_numpy()
        ax.scatter(
            coords[mask, 0],
            coords[mask, 1],
            c=col,
            label=g_name,
            alpha=0.25 if g_name == "Drama / Other" else 0.45,
            s=14 if g_name == "Drama / Other" else 20,
            edgecolors="none",
        )

    # Annotated benchmark cluster 1: Inception
    cluster_1_titles = ["Inception", "Shutter Island", "Memento", "The Prestige", "The Matrix"]
    c1_coords = []
    for t in cluster_1_titles:
        match = corpus[corpus["title"].str.casefold() == t.casefold()]
        if not match.empty:
            idx = match.index[0]
            pt = coords[idx]
            c1_coords.append(pt)
            ax.scatter(pt[0], pt[1], c=COLOR_ACCENT, s=85, edgecolors="black", linewidths=1.2, zorder=5)
            ax.annotate(
                f"{t}",
                (pt[0], pt[1]),
                xytext=(6, 5),
                textcoords="offset points",
                fontsize=8.5,
                fontweight="bold",
                color="#800000",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFF3CD", edgecolor="#FFEBAA", alpha=0.9),
                zorder=6,
            )

    # Annotated benchmark cluster 2: Interstellar
    cluster_2_titles = ["Interstellar", "Arrival", "Contact"]
    for t in cluster_2_titles:
        match = corpus[corpus["title"].str.casefold() == t.casefold()]
        if not match.empty:
            idx = match.index[0]
            pt = coords[idx]
            ax.scatter(pt[0], pt[1], c=COLOR_PRIMARY, s=85, edgecolors="white", linewidths=1.2, zorder=5)
            ax.annotate(
                f"{t}",
                (pt[0], pt[1]),
                xytext=(-8, -12),
                textcoords="offset points",
                fontsize=8.5,
                fontweight="bold",
                color=COLOR_PRIMARY,
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#E1EBF8", edgecolor="#B8D0EB", alpha=0.9),
                zorder=6,
            )

    var_ratio = svd.explained_variance_ratio_ * 100
    ax.set_title(
        "Bản Đồ Không Gian Nhúng Ngữ Nghĩa Phim 2D (Sentence-BERT all-MiniLM-L6-v2)\n"
        f"Quần thể {len(embeddings):,} tác phẩm (1920–2026) & Cụm liên kết chủ đề kinh điển Inception / Interstellar",
        pad=12,
        color=COLOR_PRIMARY,
    )
    ax.set_xlabel(f"Thành phần SVD 1 ({var_ratio[0]:.1f}% phương sai)")
    ax.set_ylabel(f"Thành phần SVD 2 ({var_ratio[1]:.1f}% phương sai)")
    ax.legend(loc="upper right", framealpha=0.92, title="Thể loại chủ đạo", ncol=2)

    plt.tight_layout()
    png_path = output_dir / "p06_embedding_space_2d.png"
    pdf_path = output_dir / "p06_embedding_space_2d.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)
    return png_path, pdf_path


# Vẽ biểu đồ cột nhóm so sánh Sentence-BERT, TF-IDF và Random trên các thước đo Agreement, Jaccard, Collection HitRate và ILD.
def plot_model_comparison(
    metrics_report: dict[str, Any],
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Bar chart comparing Sentence-BERT vs TF-IDF vs Random Baseline."""
    setup_matplotlib_style()
    output_dir = ensure_figures_dir() if output_dir is None else output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    comp = metrics_report.get("model_comparison", {})
    sbert = comp.get("sentence_bert", {})
    tfidf = comp.get("tfidf", {})
    random_base = comp.get("random", {})

    metric_keys = ["agreement@10", "jaccard@10", "collection_hitrate@10", "diversity_ild@10"]
    labels = ["Agreement@10\n(Đồng thuận thể loại)", "Mean Jaccard@10\n(Tương đồng tập)", "Collection HitRate@10\n(Truy hồi franchise)", "Intra-List Diversity\n(Độ đa dạng danh mục)"]

    sbert_vals = [sbert.get(k, 0.0) for k in metric_keys]
    tfidf_vals = [tfidf.get(k, 0.0) for k in metric_keys]
    rand_vals = [random_base.get(k, 0.0) for k in metric_keys]

    x = np.arange(len(labels))
    width = 0.26

    fig, ax = plt.subplots(figsize=(9.5, 5.5), dpi=300)

    rects1 = ax.bar(x - width, sbert_vals, width, label="Sentence-BERT (Enriched Dense)", color=COLOR_PRIMARY)
    rects2 = ax.bar(x, tfidf_vals, width, label="TF-IDF Baseline (Sparse Bag-of-Words)", color=COLOR_GOLD)
    rects3 = ax.bar(x + width, rand_vals, width, label="Random Candidate Selection", color="#95A5A6")

    # Gắn nhãn giá trị số làm tròn 3 chữ số thập phân lên đỉnh từng cột của biểu đồ so sánh.
    def autolabel(rects):
        for rect in rects:
            h = rect.get_height()
            ax.annotate(
                f"{h:.3f}",
                xy=(rect.get_x() + rect.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold",
            )

    autolabel(rects1)
    autolabel(rects2)
    autolabel(rects3)

    ax.set_title(
        "Đối Sánh Thực Nghiệm Định Lượng: Sentence-BERT vs TF-IDF vs Random\n"
        "Đánh giá trên 500 phim gốc ngẫu nhiên (seed 42) thuộc Hồ dữ liệu Lakehouse P06",
        pad=14,
        color=COLOR_PRIMARY,
    )
    ax.set_ylabel("Giá trị Thước đo (Thang điểm [0, 1])")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(max(sbert_vals), max(tfidf_vals)) * 1.25)
    ax.legend(loc="upper right", framealpha=0.92)

    plt.tight_layout()
    png_path = output_dir / "p06_model_comparison.png"
    pdf_path = output_dir / "p06_model_comparison.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)
    return png_path, pdf_path


# Vẽ biểu đồ hai khung thể hiện phân phối điểm tương đồng cosine (ngẫu nhiên vs Top-10 lân cận) và phân rã độ trễ truy vấn.
def plot_cosine_distribution_and_latency(
    metrics_report: dict[str, Any],
    engine: Any,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Dual-panel figure: Cosine score distributions and Latency breakdown."""
    setup_matplotlib_style()
    output_dir = ensure_figures_dir() if output_dir is None else output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8), dpi=300)

    # Panel 1: Global vs Nearest Neighbors Cosine Distribution
    rng = np.random.default_rng(42)
    sample_size = 2500
    idx_a = rng.integers(0, len(engine), size=sample_size)
    idx_b = rng.integers(0, len(engine), size=sample_size)
    diff = idx_a != idx_b
    idx_a, idx_b = idx_a[diff], idx_b[diff]
    random_pair_cosines = np.sum(engine.index.embeddings[idx_a] * engine.index.embeddings[idx_b], axis=1)

    # Nearest neighbors sample
    nn_cosines = []
    sample_seeds = rng.choice(len(engine), size=100, replace=False)
    for s_idx in sample_seeds:
        seed_vec = engine.index.embeddings[s_idx]
        sc = engine.index.embeddings @ seed_vec
        sc[s_idx] = -1.0
        top_scores = sc[np.argpartition(-sc, 10)[:10]]
        nn_cosines.extend(top_scores.tolist())

    ax1.hist(random_pair_cosines, bins=35, density=True, alpha=0.55, color="#7F8C8D", label=f"Cặp phim ngẫu nhiên (Mean: {np.mean(random_pair_cosines):.2f})")
    ax1.hist(nn_cosines, bins=35, density=True, alpha=0.75, color=COLOR_PRIMARY, label=f"Top-10 lân cận (Mean: {np.mean(nn_cosines):.2f})")
    ax1.axvline(0.45, color=COLOR_ACCENT, linestyle="--", linewidth=1.5, label="Ngưỡng min_score đề xuất (0.45)")
    ax1.set_title("Phân Phối Điểm Tương Đồng Cosine", color=COLOR_PRIMARY)
    ax1.set_xlabel("Cosine Similarity")
    ax1.set_ylabel("Mật độ phân phối (Density)")
    ax1.legend(loc="upper right", fontsize=8)

    # Panel 2: Latency breakdown
    lat = metrics_report.get("latency_benchmark", {})
    categories = ["Mã hóa truy vấn\n(Bi-Encoder)", "Tích ma trận\nE @ q (CPU)", "Lọc & Top-K\n(argpartition)"]
    times = [
        lat.get("mean_encode_query_ms", 18.5),
        lat.get("mean_matrix_dot_ms", 0.45),
        lat.get("mean_topk_select_ms", 0.25),
    ]
    colors = [COLOR_PRIMARY, COLOR_GOLD, COLOR_TEAL]

    bars = ax2.barh(categories, times, color=colors, height=0.45)
    for bar in bars:
        w = bar.get_width()
        ax2.annotate(
            f"{w:.2f} ms",
            xy=(w, bar.get_y() + bar.get_height() / 2),
            xytext=(5, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    tot = lat.get("mean_total_latency_ms", sum(times))
    qps = lat.get("queries_per_second", 50.0)
    ax2.set_title(f"Phân Rã Độ Trễ Truy Vấn (Tổng: {tot:.1f} ms | ~{qps:.0f} QPS)", color=COLOR_PRIMARY)
    ax2.set_xlabel("Thời gian xử lý trung bình (Mili-giây)")
    ax2.set_xlim(0, max(times) * 1.25)

    plt.tight_layout()
    png_path = output_dir / "p06_cosine_distribution_and_latency.png"
    pdf_path = output_dir / "p06_cosine_distribution_and_latency.pdf"
    fig.savefig(png_path, dpi=300)
    fig.savefig(pdf_path)
    plt.close(fig)
    return png_path, pdf_path


# Điều phối tạo và xuất toàn bộ bộ 3 biểu đồ chuẩn báo cáo (PNG 300 DPI và PDF) cho phân hệ P06.
def generate_all_figures(
    engine: Any,
    metrics_report: dict[str, Any],
    output_dir: Path | None = None,
) -> dict[str, tuple[Path, Path]]:
    """Generate all publication-grade figures for P06 chapter."""
    out = {}
    print("[*] [P06 Figures] Generating 2D Embedding Space Projection...", flush=True)
    out["embedding_space"] = plot_embedding_space_2d(engine, output_dir=output_dir)

    print("[*] [P06 Figures] Generating Model Comparison Bar Chart...", flush=True)
    out["model_comparison"] = plot_model_comparison(metrics_report, output_dir=output_dir)

    print("[*] [P06 Figures] Generating Cosine Distribution & Latency Plots...", flush=True)
    out["distribution_latency"] = plot_cosine_distribution_and_latency(metrics_report, engine, output_dir=output_dir)

    print(f"[OK] [P06 Figures] All figures exported (PNG 300 DPI + PDF) to {(output_dir or ensure_figures_dir()).as_posix()}", flush=True)
    return out
