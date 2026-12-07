# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/10_budget_paradox.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm chứng nghịch lý kinh phí - ROI dạng chữ U qua 10 thập phân vị ngân sách
#            bằng Chi-square, Fisher exact, Levene và mô hình xác suất tuyến tính bậc 2.
# ==============================================================================
"""
P03 - 10: Nghịch lý kinh phí – ROI (Q4, Q9 best settings)

1. Tuyến tính: Spearman(budget, ROI) ≈ 0 và độ co giãn log-log ≈ 1 → không có quan hệ
   "càng nhiều tiền càng lãi/lỗ" trung bình.
2. Theo thập phân vị budget (USD 2001): ROI trung vị, % lỗ, % siêu lãi, độ phân tán.
   Kiểm định: chi-square (% lỗ ~ decile), Fisher (giữa vs 2 đầu), Levene (phân tán ~ decile),
   mô hình xác suất tuyến tính P(lỗ) ~ log budget + log budget² (dấu hình chữ U ngược).

Lưu ý thiên lệch sống sót: phim kinh phí thấp thất bại thường không phát hành rạp nên
không có doanh thu trong dữ liệu → ROI nhóm budget thấp có thể bị đánh giá cao.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, record_findings, save_fig
from data_loader import load_main
from stats_utils import design_matrix, ols

MID_DECILES = (5, 6, 7)  # 0-indexed: deciles 6-8


# [P03-BUDGET-PARADOX] Kiểm chứng nghịch lý Ngân sách-ROI hình chữ U qua 10 phân vị ngân sách (Chi-square, Levene, LPM bậc 2)
# Phân tích ROI trung vị, tỷ lệ lỗ, độ phân tán theo 10 thập phân vị kinh phí, vẽ biểu đồ 3 tầng và lưu kết quả JSON.
def main():
    apply_style()
    fin = load_main()
    fin["decile"] = pd.qcut(fin["budget_real"], 10, labels=False)
    d = fin.groupby("decile").agg(
        n=("roi", "size"), bmin=("budget_real", "min"), bmax=("budget_real", "max"),
        med_roi=("roi", "median"), mean_roi=("roi", "mean"), p_loss=("is_loss", "mean"),
        p_hit=("is_hit_5x", "mean"), sd_lm=("log_multiple", "std"), med_profit=("profit", "median"))
    labels = [f"${lo / 1e6:.0f}–{hi / 1e6:.0f}M" for lo, hi in zip(d["bmin"], d["bmax"])]
    labels[0] = f"<${d['bmax'].iloc[0] / 1e6:.0f}M"
    labels[-1] = f">${d['bmin'].iloc[-1] / 1e6:.0f}M"

    chi = stats.chi2_contingency(pd.crosstab(fin["decile"], fin["is_loss"]))
    lev = stats.levene(*[g["log_multiple"] for _, g in fin.groupby("decile")], center="median")
    rho_sd = stats.spearmanr(range(10), d["sd_lm"])
    mid = fin["decile"].isin(MID_DECILES)
    ext = fin["decile"].isin([0, 9])
    fisher = stats.fisher_exact(pd.crosstab(mid[mid | ext], fin.loc[mid | ext, "is_loss"]))
    fin["lb"] = fin["log_budget"] - fin["log_budget"].mean()
    fin["lb2"] = fin["lb"] ** 2
    lpm = ols(fin["is_loss"].astype(float), design_matrix(fin, ["lb", "lb2"]))["table"]

    # Biểu đồ 24: 3 tầng theo decile budget
    x = np.arange(10)
    fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)
    for ax in axes:
        ax.axvspan(MID_DECILES[0] - 0.5, MID_DECILES[-1] + 0.5, color=COLORS["red"], alpha=0.07)

    axes[0].bar(x, d["med_roi"], color=[COLORS["red"] if v < 0 else COLORS["navy"] for v in d["med_roi"]],
                alpha=0.85, width=0.65)
    for i, v in enumerate(d["med_roi"]):
        axes[0].text(i, v + (0.04 if v >= 0 else -0.1), f"{v:.2f}", ha="center", fontsize=10)
    axes[0].axhline(0, color=COLORS["ink"], lw=1)
    axes[0].set_ylabel("ROI trung vị")
    axes[0].set_title("Hình chữ U: hai đầu lãi hơn, vùng giữa (nền đỏ) gần như hòa vốn")

    axes[1].plot(x, d["p_loss"] * 100, color=COLORS["red"], lw=2.5, marker="o", markersize=8, label="% phim lỗ")
    axes[1].plot(x, d["p_hit"] * 100, color=COLORS["blue"], lw=2.5, marker="s", markersize=8,
                 label="% phim siêu lãi (ROI ≥ 5)")
    for col, color in (("p_loss", COLORS["red"]), ("p_hit", COLORS["blue"])):
        for i in (0, 9):
            axes[1].annotate(f"{d[col].iloc[i]:.0%}", xy=(i, d[col].iloc[i] * 100), xytext=(0, 9),
                             textcoords="offset points", ha="center", fontsize=10, color=COLORS["ink"])
    axes[1].set_ylabel("% phim")
    axes[1].set_ylim(0, 60)
    axes[1].legend(fontsize=11, loc="upper left", ncol=2)
    axes[1].set_title(f"% lỗ khác nhau giữa các decile (χ² = {chi.statistic:.1f}, p = {chi.pvalue:.1e}); "
                      f"vùng giữa lỗ nhiều gấp {fisher.statistic:.1f} lần (odds, Fisher p = {fisher.pvalue:.1e})",
                      fontsize=12)

    axes[2].bar(x, d["sd_lm"], color=COLORS["gold"], alpha=0.9, width=0.65)
    axes[2].set_ylabel("Độ lệch chuẩn\nlog(revenue/budget)")
    axes[2].set_title(f"Rủi ro giảm đều khi budget tăng (Spearman ρ = {rho_sd.statistic:.2f}, "
                      f"Levene p = {lev.pvalue:.1e})")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(labels, rotation=30, ha="right")
    axes[2].set_xlabel("Thập phân vị budget (USD giá 2001), mỗi nhóm ≈ 246 phim")
    save_fig(fig, "10_budget_deciles.png")

    findings = {
        "deciles": [{"label": lbl, **{k: float(v) for k, v in row.items()}}
                    for lbl, (_, row) in zip(labels, d.iterrows())],
        "chi2_loss_by_decile": chi.statistic, "chi2_p": chi.pvalue,
        "fisher_mid_vs_extremes_odds_ratio": fisher.statistic, "fisher_p": fisher.pvalue,
        "loss_share_mid": fin.loc[mid, "is_loss"].mean(), "loss_share_extremes": fin.loc[ext, "is_loss"].mean(),
        "levene_dispersion_p": lev.pvalue, "spearman_decile_sd": rho_sd.statistic, "spearman_decile_sd_p": rho_sd.pvalue,
        "lpm_quadratic_coef": lpm.loc["lb2", "coef"], "lpm_quadratic_p": lpm.loc["lb2", "p"],
        "spearman_budget_roi": stats.spearmanr(fin["budget_real"], fin["roi"]).statistic,
    }
    print(d.assign(bmin=d["bmin"] / 1e6, bmax=d["bmax"] / 1e6, med_profit=d["med_profit"] / 1e6).round(3).to_string())
    print(f"\n  χ² p={chi.pvalue:.1e} | Fisher OR={fisher.statistic:.2f} p={fisher.pvalue:.1e} | "
          f"Levene p={lev.pvalue:.1e} | lb² coef={lpm.loc['lb2', 'coef']:.4f} p={lpm.loc['lb2', 'p']:.1e}")
    record_findings("10_budget_paradox", findings)


if __name__ == "__main__":
    main()
