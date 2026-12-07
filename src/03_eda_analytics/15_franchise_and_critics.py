# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/15_franchise_and_critics.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích động học thương hiệu phim, hiện tượng mệt mỏi phần tiếp theo
#            (Franchise Fatigue) và nghịch lý giữa điểm phê bình Metascore với khán giả/doanh thu.
# ==============================================================================
"""
P03 - 15: Franchise Dynamics, Sequel Fatigue, and Critic vs. Audience Paradox.

Giải quyết trọn vẹn 2 Insight cốt lõi trong KeHoach_BTL_IT4930_Nhom.tex (Mục 4.2 & Phần 3):
- Insight 2: Động học Vũ trụ Điện ảnh, Phim Hoạt hình Top 50 & Hiện tượng Mệt mỏi Thương hiệu (Franchise Fatigue).
- Insight 3: Bóc trần Nghịch lý Phê bình (Metascore vs. IMDb Rating/Votes vs. Revenue vs. Oscar).
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from config import (COLORS, FIGURES_DIR, GOLD_DIR, SILVER_DIR, apply_style,
                    money_tick, record_findings, save_fig)
from data_loader import load_all, load_historical_all
from stats_utils import compare_two


# [P03-FRANCHISE-CRITICS] Phân tích động học Franchise vs. Standalone và Nghịch lý Uy tín (Metascore vs. IMDb vs. Doanh thu)
# So sánh doanh thu và tỷ lệ lỗ giữa phim thương hiệu, phim độc lập và top hoạt hình, vẽ quỹ đạo phần tiếp theo.
def analyze_franchise_dynamics(allf):
    """Phần A: Phân tích động học thương hiệu và hiện tượng Franchise Fatigue."""
    sfm_path = SILVER_DIR / "silver_franchise_movie.parquet"
    wb_path = SILVER_DIR / "silver_wikipedia_benchmarks.parquet"
    
    sfm = pd.read_parquet(sfm_path) if sfm_path.exists() else pd.DataFrame()
    wb = pd.read_parquet(wb_path) if wb_path.exists() else pd.DataFrame()
    
    # Gắn cờ franchise
    franchise_movie_ids = set(sfm["tmdb_id"].dropna().astype(int)) if not sfm.empty else set()
    allf = allf.copy()
    allf["is_franchise"] = allf["movie_key"].isin(franchise_movie_ids) | allf["franchise_key"].notna()
    
    # Top 50 hoạt hình từ Wikipedia
    anim_ids = set(wb[wb["benchmark_type"] == "animated"]["tmdb_id"].dropna().astype(int)) if not wb.empty else set()
    allf["is_top_animated"] = allf["movie_key"].isin(anim_ids)
    
    # Nhóm so sánh
    fr = allf[allf["is_franchise"]]
    st = allf[~allf["is_franchise"]]
    an = allf[allf["is_top_animated"]]
    
    comp_rev = compare_two(fr["revenue_real"], st["revenue_real"])
    comp_roi = compare_two(fr["roi"], st["roi"])
    
    # Phân tích theo số thứ tự phần phim (Sequel order: Part 1, 2, 3, 4, 5+)
    if not sfm.empty:
        m_fr = sfm.merge(allf, left_on="tmdb_id", right_on="movie_key", how="inner")
        m_fr["seq_order"] = m_fr.groupby("franchise_name")["year"].rank(method="first").astype(int)
        m_fr["seq_bucket"] = np.select(
            [m_fr["seq_order"] == 1, m_fr["seq_order"] == 2, m_fr["seq_order"].isin([3, 4])],
            ["Phần 1 (Gốc)", "Phần 2", "Phần 3-4"],
            default="Phần 5+"
        )
        seq_stats = m_fr.groupby("seq_bucket", observed=False).agg(
            n=("movie_key", "count"),
            rev_median=("revenue_real", "median"),
            rev_mean=("revenue_real", "mean"),
            roi_median=("roi", "median"),
            loss_rate=("is_loss", "mean")
        ).reindex(["Phần 1 (Gốc)", "Phần 2", "Phần 3-4", "Phần 5+"]).to_dict(orient="index")
    else:
        m_fr = pd.DataFrame()
        seq_stats = {}
        
    findings_franchise = {
        "n_franchise": int(len(fr)),
        "n_standalone": int(len(st)),
        "n_top_animated": int(len(an)),
        "franchise_rev_real_median": float(fr["revenue_real"].median()),
        "standalone_rev_real_median": float(st["revenue_real"].median()),
        "top_animated_rev_real_median": float(an["revenue_real"].median()) if len(an) > 0 else 0.0,
        "franchise_loss_rate": float(fr["is_loss"].mean()),
        "standalone_loss_rate": float(st["is_loss"].mean()),
        "top_animated_loss_rate": float(an["is_loss"].mean()) if len(an) > 0 else 0.0,
        "franchise_vs_standalone_welch_p": float(comp_rev["welch_p"]),
        "franchise_vs_standalone_mannwhitney_p": float(comp_rev["mw_p"]),
        "franchise_vs_standalone_cohen_d": float(comp_rev["cohen_d"]),
        "sequel_trajectory": seq_stats,
    }
    
    # Vẽ biểu đồ 15_franchise_dynamics.png (300 DPI)
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    
    # Panel 1: Boxplot log10 Doanh thu thực
    data_groups = [
        np.log10(st["revenue_real"].dropna() / 1e6),
        np.log10(fr["revenue_real"].dropna() / 1e6),
        np.log10(an["revenue_real"].dropna() / 1e6)
    ]
    labels = [
        f"Phim Độc lập\n(n={len(st):,})\nLỗ: {st['is_loss'].mean():.1%}",
        f"Thương hiệu (Franchise)\n(n={len(fr)})\nLỗ: {fr['is_loss'].mean():.1%}",
        f"Top 50 Hoạt hình\n(n={len(an)})\nLỗ: {an['is_loss'].mean():.1%}"
    ]
    bp = axes[0].boxplot(data_groups, patch_artist=True, tick_labels=labels, widths=0.5,
                         medianprops=dict(color=COLORS["gold"], lw=2.5))
    colors_box = [COLORS["gray"], COLORS["navy"], COLORS["blue"]]
    for patch, color in zip(bp['boxes'], colors_box):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
        
    axes[0].set_ylabel(r"Doanh thu thực (triệu USD 2001, thang $\log_{10}$)")
    axes[0].set_title(f"Doanh thu: Thương hiệu vs. Độc lập vs. Hoạt hình\n(Mann–Whitney p = {comp_rev['mw_p']:.1e})",
                      fontsize=12, pad=10)
    axes[0].grid(axis="y", ls=":", alpha=0.5)
    
    # Thang đo tiền thực tế cho trục y
    yticks = axes[0].get_yticks()
    axes[0].set_yticks(yticks)
    axes[0].set_yticklabels([f"${10**t:,.0f}M" if t >= 0 else f"${10**t:.2f}M" for t in yticks])

    # Panel 2: Quỹ đạo phần tiếp theo (Sequel Trajectory)
    if not m_fr.empty and seq_stats:
        categories = ["Phần 1\n(Gốc)", "Phần 2", "Phần 3-4", "Phần 5+"]
        rev_vals = [seq_stats[b]["rev_median"] / 1e6 for b in ["Phần 1 (Gốc)", "Phần 2", "Phần 3-4", "Phần 5+"]]
        roi_vals = [seq_stats[b]["roi_median"] for b in ["Phần 1 (Gốc)", "Phần 2", "Phần 3-4", "Phần 5+"]]
        
        ax2 = axes[1]
        line1 = ax2.plot(categories, rev_vals, marker="o", color=COLORS["navy"], lw=2.5, markersize=8, label="Doanh thu trung vị ($M)")
        ax2.set_ylabel("Doanh thu thực trung vị (triệu USD 2001)", color=COLORS["navy"])
        ax2.tick_params(axis="y", labelcolor=COLORS["navy"])
        
        ax2_twin = ax2.twinx()
        line2 = ax2_twin.plot(categories, roi_vals, marker="s", color=COLORS["red"], lw=2.5, markersize=8, ls="--", label="ROI trung vị")
        ax2_twin.set_ylabel("Hệ số Lợi nhuận ROI trung vị", color=COLORS["red"])
        ax2_twin.tick_params(axis="y", labelcolor=COLORS["red"])
        ax2_twin.spines["right"].set_visible(True)
        ax2_twin.spines["right"].set_color(COLORS["red"])
        
        lines = line1 + line2
        lbls = [l.get_label() for l in lines]
        ax2.legend(lines, lbls, loc="upper right", frameon=True)
        ax2.set_title("Quỹ đạo Phần phim & Động học 'Mệt mỏi Thương hiệu'\n(Franchise Fatigue Dynamics)", fontsize=12, pad=10)
        ax2.grid(True, ls=":", alpha=0.5)
    
    plt.tight_layout()
    save_fig(fig, "15_franchise_dynamics.png")
    return findings_franchise


# Phân tích tương quan Metascore và lượt vote IMDb với doanh thu, so sánh điểm IMDb giữa Oscar, Top Grossing và phim thường.
def analyze_critics_vs_audience(allf):
    """Phần B: Bóc trần Nghịch lý Phê bình (Metascore vs. IMDb Rating/Votes vs. Revenue vs. Oscar)."""
    # 1. Metascore vs Doanh thu
    with_meta = allf.dropna(subset=["metascore", "revenue_real"]).copy()
    r_meta, p_r_meta = stats.pearsonr(with_meta["metascore"], with_meta["revenue_real"])
    rho_meta, p_rho_meta = stats.spearmanr(with_meta["metascore"], with_meta["revenue_real"])
    
    # 2. IMDb votes vs Doanh thu
    with_votes = allf.dropna(subset=["imdb_votes", "revenue_real"]).copy()
    r_vote, p_r_vote = stats.pearsonr(np.log10(with_votes["imdb_votes"].clip(lower=1)),
                                       np.log10(with_votes["revenue_real"].clip(lower=1)))
    rho_vote, p_rho_vote = stats.spearmanr(with_votes["imdb_votes"], with_votes["revenue_real"])
    
    # 3. Oscar vs Top Grossing vs General
    osc = allf[allf["is_oscar_winner"] == True]
    top_g = allf[allf["is_top_grossing"] == True]
    gen = allf[(allf["is_oscar_winner"] == False) & (allf["is_top_grossing"] == False)]
    
    comp_osc_imdb = compare_two(osc["imdb_rating"].dropna(), gen["imdb_rating"].dropna())
    comp_top_imdb = compare_two(top_g["imdb_rating"].dropna(), gen["imdb_rating"].dropna())
    
    findings_critics = {
        "n_metascore_financials": int(len(with_meta)),
        "metascore_revenue_spearman_rho": float(rho_meta),
        "metascore_revenue_spearman_p": float(p_rho_meta),
        "metascore_revenue_pearson_r": float(r_meta),
        "n_imdb_votes_financials": int(len(with_votes)),
        "imdb_votes_revenue_spearman_rho": float(rho_vote),
        "imdb_votes_revenue_spearman_p": float(p_rho_vote),
        "imdb_votes_revenue_log_pearson_r": float(r_vote),
        "oscar_imdb_median": float(osc["imdb_rating"].median()),
        "top_grossing_imdb_median": float(top_g["imdb_rating"].median()),
        "general_imdb_median": float(gen["imdb_rating"].median()),
        "oscar_revenue_real_median": float(osc["revenue_real"].median()),
        "top_grossing_revenue_real_median": float(top_g["revenue_real"].median()),
        "general_revenue_real_median": float(gen["revenue_real"].median()),
        "oscar_vs_general_imdb_welch_p": float(comp_osc_imdb["welch_p"]),
        "top_grossing_vs_general_imdb_welch_p": float(comp_top_imdb["welch_p"]),
    }
    
    # Vẽ biểu đồ 15_critic_vs_audience_paradox.png (300 DPI)
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))
    
    # Panel 1: So sánh tương quan Metascore vs IMDb Votes đối với Doanh thu
    ax1 = axes[0]
    ax1.scatter(with_meta["metascore"], np.log10(with_meta["revenue_real"] / 1e6),
                color=COLORS["navy"], alpha=0.6, edgecolors="white", s=45,
                label=f"Hàn lâm: Metascore (n={len(with_meta)}, Spearman ρ = {rho_meta:+.2f}, p={p_rho_meta:.2f})")
    
    # Đường hồi quy OLS cho Metascore
    if len(with_meta) > 1:
        slope, intercept, _, _, _ = stats.linregress(with_meta["metascore"], np.log10(with_meta["revenue_real"] / 1e6))
        xs = np.linspace(with_meta["metascore"].min(), with_meta["metascore"].max(), 100)
        ax1.plot(xs, intercept + slope * xs, color=COLORS["red"], lw=2, ls="--", label="Xu hướng Metascore (gần như phẳng)")
        
    ax1.set_xlabel("Điểm Phê bình Hàn lâm Metascore (0-100)")
    ax1.set_ylabel(r"Doanh thu thực (triệu USD 2001, thang $\log_{10}$)")
    ax1.set_title("Nghịch lý Giới phê bình: Metascore không dự báo được Doanh thu", fontsize=12, pad=10)
    ax1.legend(loc="lower right", fontsize=9.5, frameon=True)
    ax1.grid(True, ls=":", alpha=0.5)
    
    # Panel 2: Điểm đại chúng IMDb Rating theo phân khúc (Oscar vs Top Grossing vs Phim thường)
    ax2 = axes[1]
    rating_groups = [
        gen["imdb_rating"].dropna(),
        osc["imdb_rating"].dropna(),
        top_g["imdb_rating"].dropna()
    ]
    r_labels = [
        f"Phim Thường\n(n={len(gen):,})\nTrung vị: {gen['imdb_rating'].median():.1f}",
        f"Thắng Giải Oscar\n(n={len(osc)})\nTrung vị: {osc['imdb_rating'].median():.1f}",
        f"Top Doanh Thu Kỷ Lục\n(n={len(top_g)})\nTrung vị: {top_g['imdb_rating'].median():.1f}"
    ]
    bp2 = ax2.boxplot(rating_groups, patch_artist=True, tick_labels=r_labels, widths=0.5,
                      medianprops=dict(color=COLORS["gold"], lw=2.5))
    colors_bp2 = [COLORS["gray"], COLORS["gold"], COLORS["blue"]]
    for patch, color in zip(bp2['boxes'], colors_bp2):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
        
    ax2.set_ylabel("Điểm đánh giá đại chúng IMDb (1.0 - 10.0)")
    ax2.set_title("Chất lượng Nghệ thuật vs. Thành công Thương mại trên IMDb\n(Oscar và Blockbuster đều đạt rating đại chúng cao)",
                  fontsize=12, pad=10)
    ax2.grid(axis="y", ls=":", alpha=0.5)
    
    plt.tight_layout()
    save_fig(fig, "15_critic_vs_audience_paradox.png")
    return findings_critics


# Thực thi phân tích thương hiệu và nghịch lý phê bình trên toàn bộ dữ liệu, lưu 2 biểu đồ và ghi kết quả JSON.
def main():
    apply_style()
    allf = load_all()
    print("Executing 15_franchise_and_critics...")
    f_franchise = analyze_franchise_dynamics(allf)
    f_critics = analyze_critics_vs_audience(allf)
    
    combined = {
        **f_franchise,
        **f_critics,
    }
    record_findings("15_franchise_and_critics", combined)
    print("Done 15_franchise_and_critics. Results recorded to p03_key_findings.json")


if __name__ == "__main__":
    main()
