# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/09_season_analysis.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích tính mùa vụ phòng vé theo 12 tháng và 3 mùa (Hè, Lễ, Thường),
#            tách hiệu ứng mùa khỏi hiệu ứng chọn lọc kinh phí bằng kiểm định t-test và OLS.
# ==============================================================================
"""
P03 - 09: Mùa phát hành (Q5 factor effect, Q10 time signal) — t-test mùa vụ

Tháng phát hành thật được khôi phục từ Bronze (Gold để mọi phim archive ở ngày 01/01).
Mùa theo dim_date của P01: Hè = tháng 5–7, Lễ = tháng 11–12, còn lại = Other.

Câu hỏi: phim mùa cao điểm có doanh thu cao hơn vì MÙA, hay vì hãng phim xếp phim
lớn (budget cao) vào mùa cao điểm (hiệu ứng chọn lọc)? → kiểm định 3 biến:
log(revenue), log(budget), log(revenue/budget), rồi OLS có kiểm soát budget.
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter
from scipy import stats

from config import COLORS, apply_style, record_findings, save_fig
from data_loader import load_main
from stats_utils import compare_groups, compare_two, design_matrix, ols

MONTHS = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12"]


# Tính trung bình hình học và khoảng tin cậy 95% từ chuỗi giá trị đã lấy log tự nhiên.
def geo_mean_ci(v):
    m, se = v.mean(), v.std(ddof=1) / np.sqrt(len(v))
    return np.exp(m), np.exp(m - 1.96 * se), np.exp(m + 1.96 * se)


# [P03-SEASONALITY-OLS] Tách hiệu ứng mùa phát hành Hè/Lễ khỏi thiên lệch chọn lọc ngân sách bằng OLS kiểm soát & Welch test
# Lập hồ sơ doanh thu/ngân sách/tỷ lệ lỗ theo 12 tháng, kiểm định mùa vụ thô và có kiểm soát OLS, vẽ biểu đồ và lưu JSON.
def main():
    apply_style()
    fin = load_main().dropna(subset=["season"])
    fin["release_month"] = fin["release_month"].astype(int)
    print(f"Phim có tháng phát hành: {len(fin):,}\n")

    # Biểu đồ 22: hồ sơ 12 tháng
    monthly = fin.groupby("release_month")
    rev = np.array([geo_mean_ci(g["log_revenue"] - np.log(1e6)) for _, g in monthly])
    bud = np.array([geo_mean_ci(g["log_budget"] - np.log(1e6)) for _, g in monthly])
    p_loss = monthly["is_loss"].mean().values
    m = np.arange(1, 13)

    fig, axes = plt.subplots(2, 1, figsize=(14, 9), sharex=True)
    for ax in axes:
        for lo, hi in ((4.5, 7.5), (10.5, 12.5)):
            ax.axvspan(lo, hi, color=COLORS["gold"], alpha=0.12)
    axes[0].errorbar(m, rev[:, 0], yerr=[rev[:, 0] - rev[:, 1], rev[:, 2] - rev[:, 0]], color=COLORS["navy"],
                     lw=2.5, marker="o", markersize=7, capsize=4, label="Revenue (trung bình hình học, 95% CI)")
    axes[0].errorbar(m, bud[:, 0], yerr=[bud[:, 0] - bud[:, 1], bud[:, 2] - bud[:, 0]], color=COLORS["gold"],
                     lw=2.5, marker="s", markersize=7, capsize=4, label="Budget (trung bình hình học, 95% CI)")
    axes[0].set_ylabel("Triệu USD (danh nghĩa)")
    axes[0].set_ylim(bottom=0)
    axes[0].legend(fontsize=11, loc="upper left")
    axes[0].set_title("Doanh thu và budget theo tháng (nền vàng = mùa Hè T5–7 và mùa Lễ T11–12)")

    bars = axes[1].bar(m, p_loss * 100, color=COLORS["red"], alpha=0.75, width=0.7)
    best, worst = p_loss.argmin(), p_loss.argmax()
    for i in (best, worst):
        bars[i].set_alpha(1)
        axes[1].text(m[i], p_loss[i] * 100 + 1.2, f"{p_loss[i]:.0%}", ha="center", fontsize=11,
                     fontweight="bold", color=COLORS["ink"])
    axes[1].axhline(fin["is_loss"].mean() * 100, color=COLORS["gray"], ls=":", lw=1.5)
    axes[1].set_ylabel("% phim lỗ (ROI < 0)")
    axes[1].set_xticks(m)
    axes[1].set_xticklabels(MONTHS)
    axes[1].set_xlabel("Tháng phát hành")
    axes[1].set_title(f"Xác suất lỗ: thấp nhất {MONTHS[best]} ({p_loss[best]:.0%}), "
                      f"cao nhất {MONTHS[worst]} ({p_loss[worst]:.0%})")
    save_fig(fig, "09_month_profile.png")

    # Kiểm định Peak vs Off-peak, Summer/Holiday vs Other
    tests = {}
    other = fin[fin["season"] == "Other"]
    groups = {"Cao điểm (Hè+Lễ)": fin[fin["season"] != "Other"],
              "Hè (T5–7)": fin[fin["season"] == "Summer"], "Lễ (T11–12)": fin[fin["season"] == "Holiday"]}
    outcomes = {"log_revenue": "Revenue", "log_budget": "Budget", "log_multiple": "Revenue/Budget"}
    for gname, g in groups.items():
        for col in outcomes:
            r = compare_two(g[col], other[col])
            tests[f"{gname} | {outcomes[col]}"] = {
                "ratio": np.exp(r["diff"]), "ci95": [np.exp(v) for v in r["diff_ci95"]],
                "welch_t": r["welch_t"], "welch_p": r["welch_p"], "mw_p": r["mw_p"],
                "cohen_d": r["cohen_d"], "n_group": r["n_a"], "n_other": r["n_b"]}

    X = design_matrix(fin, ["log_budget", "year"], ["season"], {"season": "Other"})
    adj = ols(fin["log_revenue"], X)["table"]
    adjusted = {s: {"ratio": np.exp(adj.loc[f"season[{s}]", "coef"]),
                    "ci95": [np.exp(adj.loc[f"season[{s}]", "ci_low"]), np.exp(adj.loc[f"season[{s}]", "ci_high"])],
                    "p": adj.loc[f"season[{s}]", "p"]} for s in ("Summer", "Holiday")}

    # Biểu đồ 23: forest plot
    out_colors = {"Budget": COLORS["gold"], "Revenue": COLORS["blue"], "Revenue/Budget": COLORS["blue"]}
    rows = []
    for gname in ("Hè (T5–7)", "Lễ (T11–12)"):
        for out in ("Budget", "Revenue", "Revenue/Budget"):
            t = tests[f"{gname} | {out}"]
            rows.append((f"{gname} — {out}", t["ratio"], *t["ci95"], t["welch_p"], out_colors[out]))
        key = "Summer" if gname.startswith("Hè") else "Holiday"
        rows.append((f"{gname} — Revenue, cùng budget & năm", adjusted[key]["ratio"],
                     *adjusted[key]["ci95"], adjusted[key]["p"], COLORS["navy"]))

    fig, ax = plt.subplots(figsize=(13, 7.5))
    for i, (label, est, lo, hi, p, color) in enumerate(rows):
        ax.errorbar(est, i, xerr=[[est - lo], [hi - est]], fmt="o", color=color, ecolor=color,
                    elinewidth=2.5, capsize=6, markersize=9)
        ax.text(hi * 1.03, i, f"x{est:.2f}  (p = {p:.1e})", va="center", fontsize=10)
    ax.axvline(1, color=COLORS["red"], ls=":", lw=1.5)
    ax.axhline(3.5, color="#E5E7EB", lw=1)
    ax.set_xscale("log")
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xticks([0.8, 1, 1.5, 2, 3])
    ax.set_xticklabels(["0.8x", "1x", "1.5x", "2x", "3x"])
    ax.set_xlim(0.8, 4.2)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlabel("So với phim phát hành ngoài mùa cao điểm (tỷ lệ trung bình hình học, 95% CI)")
    ax.set_title("t-test mùa vụ: hãng xếp phim lớn vào mùa cao điểm, nhưng mùa vẫn có hiệu ứng riêng")
    save_fig(fig, "09_season_ttest.png")

    anova_rev = compare_groups({k: g["log_revenue"].values for k, g in monthly})
    anova_mult = compare_groups({k: g["log_multiple"].values for k, g in monthly})
    record_findings("09_season", {
        "n": len(fin), "tests_vs_other": tests, "adjusted_for_budget_year": adjusted,
        "month_anova_log_revenue": anova_rev, "month_anova_log_multiple": anova_mult,
        "loss_share_by_month": dict(zip(MONTHS, p_loss)),
        "median_roi_by_month": dict(zip(MONTHS, monthly["roi"].median().values)),
        "geo_mean_revenue_by_month_musd": dict(zip(MONTHS, rev[:, 0])),
        "release_country_non_us_share": (fin["release_country"] != "United States").mean(),
    })
    for k in ("Cao điểm (Hè+Lễ) | Revenue", "Cao điểm (Hè+Lễ) | Budget", "Cao điểm (Hè+Lễ) | Revenue/Budget"):
        t = tests[k]
        print(f"  {k}: x{t['ratio']:.2f}  Welch t={t['welch_t']:.2f} p={t['welch_p']:.1e}  MW p={t['mw_p']:.1e}")
    for s, a in adjusted.items():
        print(f"  {s} (cùng budget & năm): x{a['ratio']:.2f} [{a['ci95'][0]:.2f}, {a['ci95'][1]:.2f}] p={a['p']:.1e}")
    print(f"  ANOVA 12 tháng: log revenue p={anova_rev['anova_p']:.1e}, "
          f"log multiple Kruskal p={anova_mult['kruskal_p']:.1e}")


if __name__ == "__main__":
    main()
