# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/05_relationships.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích mối quan hệ giữa các biến tài chính và đánh giá gồm hồi quy
#            log-log kinh phí - doanh thu, mật độ hexbin, điểm IMDb và ma trận tương quan Pearson/Spearman.
# ==============================================================================
"""
P03 - 05: Mối quan hệ giữa các biến (Q4 tác động, Q8 hàm phù hợp nhất, Q11 cấu trúc đa biến)
- Budget vs Revenue trên thang log-log: revenue ≈ A * budget^b (b = độ co giãn).
- IMDb score vs Revenue (score là biến SAU phát hành).
- Ma trận tương quan Pearson vs Spearman: chênh lệch lớn = tương quan bị outlier chi phối.
Chỉ dùng các cột có đủ dữ liệu trong cohort archive (popularity/metascore chỉ có ở cohort 2026).
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, money_tick, record_findings, save_fig
from data_loader import load_main
from stats_utils import design_matrix, ols


# Quy đổi nhãn trục tọa độ từ lũy thừa log10 về giá trị tiền tệ thực bằng hàm money_tick.
def log_axis_labels(ax, axis):
    ticks = (ax.get_xticks if axis == "x" else ax.get_yticks)()
    (ax.set_xticks if axis == "x" else ax.set_yticks)(ticks)
    (ax.set_xticklabels if axis == "x" else ax.set_yticklabels)([money_tick(10 ** t) for t in ticks])


# Ước lượng độ co giãn kinh phí - doanh thu, vẽ 4 biểu đồ tương quan/mật độ và ghi nhận kết quả vào JSON.
def main():
    apply_style()
    fin = load_main()
    print(f"Tổng phim: {len(fin):,}\n")

    # Biểu đồ 12: Budget vs Revenue (log-log, USD 2001)
    lb, lr = np.log10(fin["budget_real"].clip(lower=1) / 1e6), np.log10(fin["revenue_real"].clip(lower=1) / 1e6)
    fit = ols(lr, design_matrix(fin.assign(lb=lb), ["lb"]))
    b, a = fit["table"].loc["lb", "coef"], fit["table"].loc["const", "coef"]
    b_lo, b_hi = fit["table"].loc["lb", ["ci_low", "ci_high"]]
    rho = stats.spearmanr(fin["budget_real"], fin["revenue_real"]).statistic

    fig, ax = plt.subplots(figsize=(11, 8))
    ax.scatter(lb, lr, s=10, alpha=0.3, color=COLORS["navy"], edgecolors="none")
    xs = np.linspace(lb.min(), lb.max(), 100)
    ax.plot(xs, a + b * xs, color=COLORS["red"], lw=2.5,
            label=f"Hồi quy log-log: Revenue ∝ Budget^{b:.2f} (95% CI {b_lo:.2f}–{b_hi:.2f})")
    ax.plot(xs, xs, color=COLORS["gray"], lw=1.8, ls=":", label="Hòa vốn trên giấy (Revenue = Budget)")
    ax.plot(xs, xs + np.log10(2.5), color=COLORS["gold"], lw=1.8, ls="--",
            label="Hòa vốn thật ước tính (Revenue = 2.5 × Budget)")
    ax.set_xlim(lb.min() - 0.1, lb.max() + 0.1)
    ax.set_ylim(max(lr.min(), -3) - 0.1, lr.max() + 0.2)
    log_axis_labels(ax, "x")
    log_axis_labels(ax, "y")
    ax.set_xlabel("Budget (triệu USD giá 2001, thang log)")
    ax.set_ylabel("Revenue (triệu USD giá 2001, thang log)")
    ax.set_title(f"Budget vs Revenue: độ co giãn b ≈ {b:.2f} ≈ 1 → ROI trung bình không phụ thuộc budget")
    ax.annotate(f"R² = {fit['r2']:.2f}  |  Spearman ρ = {rho:.2f}\nn = {len(fin):,} phim",
                xy=(0.02, 0.97), xycoords="axes fraction", va="top", fontsize=11,
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=COLORS["gray"]))
    ax.legend(fontsize=10, loc="lower right")
    save_fig(fig, "05_budget_vs_revenue.png")

    # Biểu đồ 12b: Hexbin density — Budget vs Revenue (log-log)
    fig, ax = plt.subplots(figsize=(11, 8))
    hb = ax.hexbin(lb, lr, gridsize=30, cmap="YlOrRd", mincnt=1)
    ax.plot(xs, a + b * xs, color=COLORS["navy"], lw=2.5, ls="--",
            label=f"OLS log-log: b = {b:.2f}")
    ax.plot(xs, xs, color=COLORS["gray"], lw=1.5, ls=":", label="Revenue = Budget")
    ax.set_xlim(lb.min() - 0.1, lb.max() + 0.1)
    ax.set_ylim(max(lr.min(), -3) - 0.1, lr.max() + 0.2)
    log_axis_labels(ax, "x")
    log_axis_labels(ax, "y")
    ax.set_xlabel("Budget (triệu USD giá 2001, thang log)")
    ax.set_ylabel("Revenue (triệu USD giá 2001, thang log)")
    ax.set_title("Mật độ Budget–Revenue (Hexbin): vùng tập trung và vùng ngoại lai")
    cb = fig.colorbar(hb, ax=ax, label="Số phim trong ô")
    ax.legend(fontsize=10, loc="lower right")
    save_fig(fig, "05_hexbin_budget_revenue.png")

    # Biểu đồ 13: IMDb score vs Revenue
    rated = fin[fin["imdb_score"].notna()]
    rho_s = stats.spearmanr(rated["imdb_score"], rated["revenue_real"])
    r_log = stats.pearsonr(rated["imdb_score"], np.log10(rated["revenue_real"].clip(lower=1)))
    fig, ax = plt.subplots(figsize=(11, 7))
    ax.scatter(rated["imdb_score"], np.log10(rated["revenue_real"].clip(lower=1) / 1e6), s=10, alpha=0.3,
               color=COLORS["navy"], edgecolors="none")
    bins = np.arange(np.floor(rated["imdb_score"].min()), 10, 0.5)
    grp = rated.groupby(np.digitize(rated["imdb_score"], bins))
    centers = grp["imdb_score"].median()
    meds = grp["revenue_real"].median()
    keep = grp.size() >= 15
    ax.plot(centers[keep], np.log10(meds[keep] / 1e6), color=COLORS["gold"], lw=3, marker="o",
            label="Trung vị doanh thu theo nhóm điểm (≥ 15 phim/nhóm)")
    log_axis_labels(ax, "y")
    ax.set_xlabel("Điểm IMDb (Kaggle score, đo SAU khi phát hành)")
    ax.set_ylabel("Revenue (triệu USD giá 2001, thang log)")
    ax.set_title(f"Điểm IMDb vs Doanh thu: Spearman ρ = {rho_s.statistic:.2f} (yếu–trung bình)")
    ax.legend(fontsize=10, loc="lower right")
    save_fig(fig, "05_rating_vs_revenue.png")

    # Biểu đồ 14: Pearson vs Spearman
    cols = {"budget_real": "Budget", "revenue_real": "Revenue", "profit": "Profit", "roi": "ROI",
            "imdb_score": "IMDb score", "imdb_votes_k": "IMDb votes", "runtime_min": "Runtime",
            "year": "Year", "nominations_count": "Oscar noms"}
    data = fin[list(cols)].rename(columns=cols)
    pear, spear = data.corr("pearson"), data.corr("spearman")

    fig, axes = plt.subplots(1, 2, figsize=(19, 8))
    for ax, mat, name in ((axes[0], pear, "Pearson (nhạy với outlier)"),
                          (axes[1], spear, "Spearman (theo thứ hạng, bền vững)")):
        im = ax.imshow(mat, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(cols)))
        ax.set_xticklabels(mat.columns, rotation=45, ha="right", fontsize=10)
        ax.set_yticks(range(len(cols)))
        ax.set_yticklabels(mat.columns, fontsize=10)
        for i in range(len(cols)):
            for j in range(len(cols)):
                v = mat.iloc[i, j]
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8.5,
                        color="white" if abs(v) > 0.6 else COLORS["ink"])
        ax.set_title(name)
        ax.spines[:].set_visible(False)
    fig.colorbar(im, ax=axes, shrink=0.8, label="Hệ số tương quan")
    fig.suptitle(f"Ma trận tương quan — n = {len(fin):,} phim (archive 1980–2001)", fontsize=15)
    save_fig(fig, "05_correlation_heatmap.png")

    gap = (spear - pear).abs()
    gap_arr = gap.to_numpy(copy=True)
    np.fill_diagonal(gap_arr, 0)
    i, j = np.unravel_index(gap_arr.argmax(), gap.shape)
    findings = {
        "elasticity": b, "elasticity_ci95": [b_lo, b_hi], "loglog_r2": fit["r2"],
        "spearman_budget_revenue": rho,
        "spearman_budget_roi": stats.spearmanr(fin["budget_real"], fin["roi"]).statistic,
        "spearman_budget_roi_p": stats.spearmanr(fin["budget_real"], fin["roi"]).pvalue,
        "pearson_budget_roi": stats.pearsonr(fin["budget_real"], fin["roi"]).statistic,
        "spearman_imdb_revenue": rho_s.statistic, "pearson_imdb_logrevenue": r_log.statistic,
        "spearman_votes_revenue": spear.loc["IMDb votes", "Revenue"],
        "spearman_runtime_revenue": spear.loc["Runtime", "Revenue"],
        "largest_pearson_spearman_gap": {"pair": [gap.index[i], gap.columns[j]],
                                         "pearson": pear.iloc[i, j], "spearman": spear.iloc[i, j]},
    }
    print(f"  Độ co giãn b = {b:.3f} [{b_lo:.3f}, {b_hi:.3f}] | R² = {fit['r2']:.3f}")
    print(f"  Spearman budget-ROI = {findings['spearman_budget_roi']:.3f} "
          f"(p={findings['spearman_budget_roi_p']:.2f}) | IMDb-revenue ρ = {rho_s.statistic:.3f}")
    print(f"  Chênh Pearson/Spearman lớn nhất: {gap.index[i]} × {gap.columns[j]}")
    record_findings("05_relationships", findings)


if __name__ == "__main__":
    main()
