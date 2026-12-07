# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/08_pareto_summary.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích bất bình đẳng thị trường bằng đường cong Lorenz, hệ số Gini,
#            mức độ tập trung lợi nhuận Pareto, bảng thống kê mô tả và dashboard tổng quan.
# ==============================================================================
"""
P03 - 08: Pareto, Gini & tập trung lợi nhuận (Q3 phân phối, Q12 outliers)
- Đường Lorenz + hệ số Gini cho Budget (đầu vào) và Revenue (đầu ra), USD giá 2001.
- Đường tích lũy lợi nhuận: xếp phim theo profit giảm dần, cộng dồn → vượt 100% rồi giảm
  vì phim lỗ "ăn mòn" lợi nhuận của phim thắng.
- Dashboard tổng quan + bảng thống kê mô tả.
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, OUTPUT_DIR, apply_style, record_findings, save_fig
from data_loader import load_main
from stats_utils import gini, lorenz


# Tính tỷ trọng tổng giá trị mà nhóm top phần trăm (frac) quan sát lớn nhất chiếm giữ.
def top_share(x, frac):
    x = np.sort(np.asarray(x, float))[::-1]
    return x[:max(1, int(round(len(x) * frac)))].sum() / x.sum()


# [P03-PARETO-GINI] Đo bất bình đẳng thị trường (Budget Gini -> Revenue Gini, Pareto Top 10%/20% & lợi nhuận tích lũy)
# Vẽ biểu đồ Lorenz, đường tích lũy lợi nhuận, dashboard 6 chỉ số, xuất descriptive_statistics.csv và lưu kết quả JSON.
def main():
    apply_style()
    fin = load_main()
    n = len(fin)
    g_rev, g_bud = gini(fin["revenue_real"]), gini(fin["budget_real"])

    # Biểu đồ 19: Lorenz budget vs revenue
    fig, ax = plt.subplots(figsize=(10, 9))
    ax.plot([0, 1], [0, 1], color=COLORS["gray"], ls=":", lw=1.5, label="Bình đẳng tuyệt đối (Gini = 0)")
    for col, color, name, g in (("budget_real", COLORS["gold"], "Budget (đầu vào)", g_bud),
                                ("revenue_real", COLORS["navy"], "Revenue (đầu ra)", g_rev)):
        px, py = lorenz(fin[col])
        ax.plot(px, py, color=color, lw=2.8, label=f"{name}: Gini = {g:.2f}")
    s20 = top_share(fin["revenue_real"], 0.2)
    ax.plot(0.8, 1 - s20, "o", color=COLORS["red"], markersize=10, zorder=5)
    ax.annotate(f"Top 20% phim chiếm {s20:.0%} doanh thu\n(80% phim còn lại: {1 - s20:.0%})",
                xy=(0.8, 1 - s20), xytext=(0.35, 0.62), fontsize=12, color=COLORS["red"],
                arrowprops=dict(arrowstyle="->", color=COLORS["red"]))
    ax.set_xlabel("% phim (xếp theo giá trị tăng dần)")
    ax.set_ylabel("% tổng giá trị tích lũy")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xticks(np.linspace(0, 1, 6))
    ax.set_xticklabels([f"{v:.0%}" for v in np.linspace(0, 1, 6)])
    ax.set_yticks(np.linspace(0, 1, 6))
    ax.set_yticklabels([f"{v:.0%}" for v in np.linspace(0, 1, 6)])
    ax.set_title(f"Thị trường khuếch đại bất bình đẳng: Gini {g_bud:.2f} (budget) → {g_rev:.2f} (revenue)")
    ax.legend(fontsize=11, loc="upper left")
    save_fig(fig, "08_pareto_revenue.png")

    # Biểu đồ 20: đường tích lũy lợi nhuận
    profit = np.sort(fin["profit"].values)[::-1]
    total = profit.sum()
    cum = np.cumsum(profit) / total
    share_films = np.arange(1, n + 1) / n
    peak_i = cum.argmax()
    k1, k10 = int(round(n * 0.01)), int(round(n * 0.10))

    fig, ax = plt.subplots(figsize=(12, 7))
    ax.fill_between(share_films * 100, cum * 100, color=COLORS["navy"], alpha=0.15)
    ax.plot(share_films * 100, cum * 100, color=COLORS["navy"], lw=2.8)
    ax.axhline(100, color=COLORS["gray"], ls=":", lw=1.5)
    ax.axvline(share_films[peak_i] * 100, color=COLORS["red"], ls="--", lw=1.5)
    ax.annotate(f"Đỉnh {cum[peak_i]:.0%}: {peak_i + 1:,} phim có lãi tạo ra\n"
                f"{cum[peak_i]:.0%} tổng lợi nhuận ròng của cả ngành",
                xy=(share_films[peak_i] * 100, cum[peak_i] * 100), xytext=(share_films[peak_i] * 100 + 3, 75),
                fontsize=11, color=COLORS["red"], arrowprops=dict(arrowstyle="->", color=COLORS["red"]))
    ax.annotate(f"{1 - share_films[peak_i]:.0%} phim còn lại (lỗ)\nxóa sổ {cum[peak_i] - 1:.0%} lợi nhuận",
                xy=(88, 86), ha="center", fontsize=11, color=COLORS["ink"])
    ax.annotate(f"Top 1% ({k1} phim): {cum[k1 - 1]:.0%}\nTop 10% ({k10} phim): {cum[k10 - 1]:.0%}",
                xy=(0.02, 0.97), xycoords="axes fraction", va="top", fontsize=11,
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=COLORS["gray"]))
    ax.set_xlabel("% phim (xếp theo lợi nhuận giảm dần)")
    ax.set_ylabel("% tổng lợi nhuận ròng tích lũy")
    ax.set_xlim(0, 100)
    ax.set_title(f"Lợi nhuận ròng ${total / 1e9:.1f}B (danh nghĩa) của {n:,} phim đến từ đâu?")
    save_fig(fig, "08_profit_concentration.png")

    # Biểu đồ 21: Dashboard tổng quan
    tiles = [
        (f"{n:,}", "phim 1980–2001\n(tập phân tích chính)", COLORS["navy"]),
        (f"{(fin['roi'] < 0).mean():.0%}", "phim lỗ trên giấy\n(ROI < 0)", COLORS["red"]),
        (f"{(fin['roi'] < 1.5).mean():.0%}", "phim dưới ngưỡng hòa vốn thật\n(gross < 2.5 × budget)", COLORS["red"]),
        (f"{fin['roi'].median():.2f}", "ROI trung vị\n(trung bình {:.2f} — bị outlier kéo)".format(fin["roi"].mean()),
         COLORS["navy"]),
        (f"{cum[k10 - 1]:.0%}", "lợi nhuận ròng đến từ\ntop 10% phim", COLORS["gold"]),
        (f"{g_rev:.2f}", "Gini doanh thu\n(budget chỉ {:.2f})".format(g_bud), COLORS["gold"]),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(16, 8))
    for ax, (value, label, color) in zip(axes.flatten(), tiles):
        ax.text(0.5, 0.62, value, ha="center", va="center", fontsize=40, fontweight="bold", color=color,
                transform=ax.transAxes)
        ax.text(0.5, 0.24, label, ha="center", va="center", fontsize=13, color=COLORS["ink"],
                transform=ax.transAxes)
        ax.axis("off")
        ax.add_patch(plt.Rectangle((0.04, 0.04), 0.92, 0.92, fill=False, edgecolor="#D1D5DB",
                                   linewidth=1.5, transform=ax.transAxes))
    fig.suptitle("P03 — Movie Box Office EDA: 6 con số chính", fontsize=18, fontweight="bold")
    save_fig(fig, "08_summary_dashboard.png")

    desc_cols = ["budget", "revenue", "profit", "roi", "budget_real", "revenue_real",
                 "imdb_score", "imdb_votes_k", "runtime_min"]
    desc = fin[desc_cols].describe().T
    desc["median"] = fin[desc_cols].median()
    desc["skewness"] = fin[desc_cols].skew()
    desc["excess_kurtosis"] = fin[desc_cols].kurtosis()
    desc.to_csv(OUTPUT_DIR / "descriptive_statistics.csv")
    print("[saved] descriptive_statistics.csv")

    findings = {
        "gini_revenue_real": g_rev, "gini_budget_real": g_bud,
        "top1_revenue_share": top_share(fin["revenue_real"], 0.01),
        "top10_revenue_share": top_share(fin["revenue_real"], 0.10),
        "top20_revenue_share": s20,
        "total_profit_nominal_busd": total / 1e9,
        "top1_profit_share": cum[k1 - 1], "top10_profit_share": cum[k10 - 1],
        "profit_peak_share": cum[peak_i], "profit_peak_films": int(peak_i + 1),
        "profit_peak_film_share": share_films[peak_i],
        "share_loss": (fin["roi"] < 0).mean(), "share_below_real_breakeven": (fin["roi"] < 1.5).mean(),
        "log_revenue_skew": stats.skew(fin["log_revenue"]),
        "log_revenue_excess_kurtosis": stats.kurtosis(fin["log_revenue"]),
    }
    print(f"  Gini revenue {g_rev:.3f} | budget {g_bud:.3f} | top 20% → {s20:.1%} doanh thu")
    print(f"  Lợi nhuận: top 1% → {cum[k1 - 1]:.1%}, top 10% → {cum[k10 - 1]:.1%}, "
          f"đỉnh {cum[peak_i]:.1%} tại {peak_i + 1} phim")
    record_findings("08_pareto", findings)


if __name__ == "__main__":
    main()
