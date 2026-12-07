# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/06_hypothesis.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm định giả thuyết sự khác biệt doanh thu giữa phim đoạt giải Oscar
#            và không đoạt giải trước và sau khi kiểm soát các biến nhiễu bằng OLS HC3.
# ==============================================================================
"""
P03 - 06: Kiểm định giả thuyết Oscar (Q5)
H0: doanh thu (log) của phim đoạt Oscar và phim không đoạt Oscar như nhau.

- Doanh thu lệch phải nặng → kiểm định trên log(revenue): Welch t-test + Mann-Whitney U.
- Hiệu ứng thô có thể do nhiễu (phim Oscar có budget lớn hơn, thể loại khác...) →
  hồi quy OLS log(revenue) ~ Oscar + log(budget) + năm + thể loại + mùa + MPAA (sai số HC3).
- Oscar là kết quả SAU phát hành → đây là liên hệ, không phải nhân quả, và không dùng làm
  đặc trưng dự báo trước phát hành (P04).

Blockbuster KHÔNG được kiểm định ở đây: is_blockbuster = ROI >= 2.5 nên so sánh doanh thu/ROI
giữa 2 nhóm là vòng tròn (xem 04_group_compare.py).
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter

from config import COLORS, apply_style, record_findings, save_fig
from data_loader import load_main
from stats_utils import compare_two, design_matrix, ols

BASELINES = {"genre_grp": "Comedy", "season": "Other", "mpaa": "R"}


# Thực hiện kiểm định Welch/Mann-Whitney thô và hồi quy OLS kiểm soát nhiễu cho hiệu ứng Oscar, vẽ biểu đồ và lưu JSON.
def main():
    apply_style()
    fin = load_main()
    fin["genre_grp"] = np.where(fin.groupby("genre")["genre"].transform("size") >= 30, fin["genre"], "Other")
    osc, non = fin[fin["is_oscar_winner"]], fin[~fin["is_oscar_winner"]]

    raw = compare_two(osc["log_revenue"], non["log_revenue"])
    model_df = fin.dropna(subset=["season", "mpaa"]).copy()
    n_dropped = len(fin) - len(model_df)
    if n_dropped > 0:
        miss = fin[fin["season"].isna() | fin["mpaa"].isna()]
        print(f"  ⚠ Adjusted model: {n_dropped} phim bị loại do thiếu season/mpaa "
              f"(mean log_rev missing={miss['log_revenue'].mean():.2f} vs full={fin['log_revenue'].mean():.2f})")
    X = design_matrix(model_df, ["log_budget", "year"], ["genre_grp", "season", "mpaa"], BASELINES)
    X["oscar"] = model_df["is_oscar_winner"].astype(float)
    adj = ols(model_df["log_revenue"], X)
    co = adj["table"].loc["oscar"]

    print("H0: log-revenue Oscar = Non-Oscar")
    print(f"  Welch t = {raw['welch_t']:.2f}, p = {raw['welch_p']:.2e} | Mann-Whitney p = {raw['mw_p']:.2e}")
    print(f"  Cohen's d (log) = {raw['cohen_d']:.2f} | tỷ lệ trung bình hình học = {np.exp(raw['diff']):.2f}x")
    print(f"  Sau kiểm soát: x{np.exp(co['coef']):.2f} [{np.exp(co['ci_low']):.2f}, {np.exp(co['ci_high']):.2f}]")

    # Biểu đồ 15: phân phối log + forest plot hiệu ứng
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.5), gridspec_kw={"width_ratios": [1.3, 1]})
    bins = np.linspace(np.log10(fin["revenue"].clip(lower=1).min()), np.log10(fin["revenue"].max()), 50)
    for grp, color, name in ((non, COLORS["gray"], "Non-Oscar"), (osc, COLORS["gold"], "Oscar Winner")):
        axes[0].hist(np.log10(grp["revenue"].clip(lower=1)), bins=bins, density=True, alpha=0.6, color=color,
                     label=f"{name} (n={len(grp):,}, trung vị ${grp['revenue'].median() / 1e6:.0f}M)")
        axes[0].axvline(np.log10(grp["revenue"].median()), color=color, lw=2.5, ls="--")
    ticks = np.arange(3, 10)
    axes[0].set_xticks(ticks)
    axes[0].set_xticklabels(["$1K", "$10K", "$100K", "$1M", "$10M", "$100M", "$1B"])
    axes[0].set_xlabel("Revenue (thang log)")
    axes[0].set_ylabel("Mật độ")
    axes[0].set_title(f"Welch t = {raw['welch_t']:.1f}, p = {raw['welch_p']:.1e}; "
                      f"Mann-Whitney p = {raw['mw_p']:.1e}")
    axes[0].legend(fontsize=10, loc="upper left")

    rows = [("Chênh lệch thô", raw["diff"], *raw["diff_ci95"]),
            ("Sau kiểm soát budget, năm,\nthể loại, mùa, MPAA", co["coef"], co["ci_low"], co["ci_high"])]
    for i, (label, est, lo, hi) in enumerate(rows):
        axes[1].errorbar(np.exp(est), i, xerr=[[np.exp(est) - np.exp(lo)], [np.exp(hi) - np.exp(est)]],
                         fmt="o", color=COLORS["navy"], ecolor=COLORS["navy"], elinewidth=2.5,
                         capsize=8, markersize=10)
        axes[1].text(np.exp(hi) * 1.04, i, f"x{np.exp(est):.1f}  [{np.exp(lo):.1f}–{np.exp(hi):.1f}]",
                     va="center", fontsize=11)
    axes[1].axvline(1, color=COLORS["red"], lw=1.5, ls=":")
    axes[1].set_xscale("log")
    axes[1].xaxis.set_minor_formatter(NullFormatter())
    axes[1].set_xlim(0.8, 14)
    axes[1].set_xticks([1, 2, 4, 8])
    axes[1].set_xticklabels(["1x", "2x", "4x", "8x"])
    axes[1].set_yticks(range(len(rows)))
    axes[1].set_yticklabels([r[0] for r in rows])
    axes[1].set_ylim(-0.6, 1.6)
    axes[1].invert_yaxis()
    axes[1].set_xlabel("Doanh thu phim Oscar gấp bao nhiêu lần (95% CI)")
    axes[1].set_title("Hiệu ứng Oscar còn lại sau khi kiểm soát nhiễu")
    fig.suptitle("Kiểm định: phim đoạt Oscar có doanh thu khác phim không đoạt Oscar?", fontsize=15, y=1.02)
    save_fig(fig, "06_ttest_oscar.png")

    record_findings("06_hypothesis_oscar", {
        "n_oscar": raw["n_a"], "n_non": raw["n_b"],
        "welch_t": raw["welch_t"], "welch_p": raw["welch_p"], "mw_p": raw["mw_p"],
        "cohen_d_log": raw["cohen_d"], "raw_ratio": np.exp(raw["diff"]),
        "raw_ratio_ci95": [np.exp(v) for v in raw["diff_ci95"]],
        "adjusted_ratio": np.exp(co["coef"]),
        "adjusted_ratio_ci95": [np.exp(co["ci_low"]), np.exp(co["ci_high"])],
        "adjusted_p": co["p"], "adjusted_model_r2": adj["r2"],
        "adjusted_model_n": adj["n"], "n_raw": len(fin), "n_dropped_for_adjusted": n_dropped,
        "median_revenue_oscar_musd": osc["revenue"].median() / 1e6,
        "median_revenue_non_musd": non["revenue"].median() / 1e6,
    })


if __name__ == "__main__":
    main()
