# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/07_genre_analysis.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm định ANOVA, Alexander-Govern, Kruskal-Wallis và hậu kiểm cặp
#            giữa các thể loại phim chính, đồng thời lập bản đồ rủi ro - lợi nhuận.
# ==============================================================================
"""
P03 - 07: ANOVA theo thể loại (Q5 Factor effect, Q9 Best settings)

Vì sao dùng thể loại chính của Kaggle thay vì 19 thể loại TMDB:
- 19 thể loại TMDB (bridge_movie_genre) chỉ phủ 158 phim có tài chính, và là đa nhãn
  (1 phim nhiều thể loại) → vi phạm giả định các nhóm độc lập của one-way ANOVA.
- Kaggle gán 1 thể loại chính cho mỗi phim, phủ 100% 2,461 phim archive.
Chỉ giữ thể loại có >= 30 phim (8 nhóm, 2,410 phim).

Kiểm định: Levene (đồng nhất phương sai), one-way ANOVA + η², Alexander-Govern
(bền với phương sai không đều), Kruskal-Wallis + ε², Tukey HSD hậu kiểm.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, money_tick, record_findings, save_fig
from data_loader import load_main
from stats_utils import compare_groups, pairwise_welch

MIN_GROUP = 30


# Tính ma trận p-value hậu kiểm giữa các thể loại bằng Tukey HSD (khi phương sai đồng nhất) hoặc pairwise Welch + BH.
def posthoc_matrix(df, col, order, levene_p):
    """Tukey HSD nếu phương sai đồng nhất (Levene p >= 0.05), pairwise Welch + BH nếu không."""
    groups = {g: df.loc[df["genre"] == g, col].values for g in order}
    if levene_p >= 0.05:
        res = stats.tukey_hsd(*[groups[g] for g in order])
        return pd.DataFrame(res.pvalue, index=order, columns=order), "Tukey HSD"
    return pairwise_welch(groups).loc[order, order], "Pairwise Welch t + BH"


# Chạy kiểm định đa nhóm theo thể loại chính (>= 30 phim), xuất 3 biểu đồ ANOVA/hậu kiểm/rủi ro-lợi nhuận và lưu JSON.
def main():
    apply_style()
    fin = load_main()
    gdf = fin.groupby("genre").filter(lambda d: len(d) >= MIN_GROUP)
    order = gdf.groupby("genre")["revenue_real"].median().sort_values(ascending=False).index.tolist()
    print(f"{gdf['genre'].nunique()} thể loại, {len(gdf):,} phim\n")

    tests = {col: compare_groups({g: gdf.loc[gdf["genre"] == g, col].values for g in order})
             for col in ("log_revenue", "log_multiple")}
    for col, r in tests.items():
        print(f"  {col}: F={r['anova_F']:.2f} p={r['anova_p']:.1e} η²={r['eta_sq']:.3f} | "
              f"Levene p={r['levene_p']:.3f} | AG p={r['alexander_govern_p']:.1e} | "
              f"Kruskal p={r['kruskal_p']:.1e}")

    # Biểu đồ 16: box plot log-revenue theo thể loại
    t = tests["log_revenue"]
    fig, ax = plt.subplots(figsize=(14, 7))
    data = [np.log10(gdf.loc[gdf["genre"] == g, "revenue_real"] / 1e6) for g in order]
    bp = ax.boxplot(data, patch_artist=True, widths=0.55, showfliers=True,
                    flierprops=dict(marker="o", markersize=3, alpha=0.3, markeredgecolor=COLORS["gray"]),
                    medianprops=dict(color=COLORS["gold"], linewidth=3))
    for patch in bp["boxes"]:
        patch.set_facecolor(COLORS["navy"])
        patch.set_alpha(0.7)
    ax.set_xticks(range(1, len(order) + 1))
    ax.set_xticklabels([f"{g}\n(n={(gdf['genre'] == g).sum()})" for g in order], fontsize=10)
    ticks = ax.get_yticks()
    ax.set_yticks(ticks)
    ax.set_yticklabels([money_tick(10 ** v) for v in ticks])
    ax.set_ylabel("Revenue (triệu USD giá 2001, thang log)")
    ax.set_title(f"ANOVA thể loại: F = {t['anova_F']:.1f}, p = {t['anova_p']:.1e}, "
                 f"η² = {t['eta_sq']:.3f} → khác biệt CÓ ý nghĩa nhưng thể loại chỉ giải thích "
                 f"{t['eta_sq']:.1%} biến thiên", fontsize=13)
    save_fig(fig, "07_genre_anova.png")

    # Biểu đồ 17: Post-hoc pairwise p-values
    fig, axes = plt.subplots(1, 2, figsize=(18, 7.5))
    sig_counts = {}
    posthoc_methods = {}
    for ax, col, name in ((axes[0], "log_revenue", "Doanh thu (log)"),
                          (axes[1], "log_multiple", "Hệ số thu hồi revenue/budget (log)")):
        pv, method = posthoc_matrix(gdf, col, order, tests[col]["levene_p"])
        posthoc_methods[col] = method
        k = len(order)
        lower = np.where(np.tril(np.ones((k, k), dtype=bool), -1), pv.values, np.nan)[1:, :-1]
        ax.imshow(np.where(np.isnan(lower), np.nan, lower < 0.05), cmap="Blues", vmin=0, vmax=1.6)
        for i in range(k - 1):
            for j in range(i + 1):
                p = lower[i, j]
                ax.text(j, i, f"{p:.3f}" if p >= 0.001 else "<0.001", ha="center", va="center",
                        fontsize=9, color="white" if p < 0.05 else COLORS["ink"],
                        fontweight="bold" if p < 0.05 else "normal")
        ax.set_xticks(range(k - 1))
        ax.set_xticklabels(order[:-1], rotation=40, ha="right")
        ax.set_yticks(range(k - 1))
        ax.set_yticklabels(order[1:])
        ax.spines[:].set_visible(False)
        sig = int((pv.values[np.tril_indices(len(order), -1)] < 0.05).sum())
        sig_counts[col] = sig
        ax.set_title(f"{name} ({method}): {sig}/{len(order) * (len(order) - 1) // 2} cặp khác biệt")
    fig.suptitle("Post-hoc pairwise — cặp thể loại nào thật sự khác nhau?", fontsize=15)
    save_fig(fig, "07_genre_tukey.png")

    # Biểu đồ 18: bản đồ rủi ro – lợi nhuận
    rr = gdf.groupby("genre").agg(n=("roi", "size"), p_loss=("is_loss", "mean"), med_roi=("roi", "median"),
                                  p_hit=("is_hit_5x", "mean"), med_budget=("budget_real", "median"),
                                  sd_lm=("log_multiple", "std"))
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.scatter(rr["p_loss"] * 100, rr["med_roi"], s=rr["n"] * 2.2, color=COLORS["navy"], alpha=0.55,
               edgecolors="white", linewidths=2)
    offsets = {"Adventure": (-14, 12, "right"), "Drama": (14, 6, "left"), "Crime": (14, -10, "left")}
    for g, r in rr.iterrows():
        dx, dy, ha = offsets.get(g, (12, 4, "left"))
        ax.annotate(f"{g}\n{r.p_hit:.0%} phim ≥5x, budget ${r.med_budget / 1e6:.0f}M",
                    xy=(r.p_loss * 100, r.med_roi), xytext=(dx, dy), textcoords="offset points",
                    fontsize=10, ha=ha)
    ax.axhline(fin["roi"].median(), color=COLORS["gray"], ls=":", lw=1.5)
    ax.axvline(fin["is_loss"].mean() * 100, color=COLORS["gray"], ls=":", lw=1.5)
    ax.annotate("Lãi cao, rủi ro thấp", xy=(0.02, 0.97), xycoords="axes fraction", va="top",
                fontsize=11, color=COLORS["blue"], fontweight="bold")
    ax.annotate("Lãi thấp, rủi ro cao", xy=(0.98, 0.25), xycoords="axes fraction", ha="right",
                fontsize=11, color=COLORS["red"], fontweight="bold")
    ax.set_xlabel("Rủi ro: % phim lỗ (ROI < 0)")
    ax.set_ylabel("Lợi nhuận điển hình: ROI trung vị")
    ax.set_title("Bản đồ rủi ro – lợi nhuận theo thể loại (kích thước = số phim; "
                 "đường chấm = mức chung)")
    ax.set_xlim(rr["p_loss"].min() * 100 - 3, rr["p_loss"].max() * 100 + 9)
    save_fig(fig, "07_genre_risk_return.png")

    record_findings("07_genre_anova", {
        "groups": order, "n": len(gdf), "min_group_size": MIN_GROUP,
        "log_revenue": tests["log_revenue"], "log_multiple": tests["log_multiple"],
        "posthoc_method": posthoc_methods,
        "posthoc_significant_pairs": sig_counts,
        "by_genre": rr.assign(med_budget_musd=rr["med_budget"] / 1e6).drop(columns="med_budget")
                      .round(4).to_dict("index"),
        "tmdb_genre_coverage_with_financials": 158,
    })
    print("\n" + rr.sort_values("med_roi", ascending=False).round(3).to_string())


if __name__ == "__main__":
    main()
