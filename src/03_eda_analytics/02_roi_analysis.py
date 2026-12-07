# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/02_roi_analysis.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích phân phối ROI, phân nhóm theo ngưỡng hòa vốn trên giấy
#            và hòa vốn thực (ROI = 1.5), đồng thời nhận diện top phim ngoại lai ROI cao.
# ==============================================================================
"""
P03 - 02: ROI Analysis (Q1, Q12 Outliers)
ROI = (revenue - budget) / budget, revenue = doanh thu phòng vé (gross).

Gross chưa phải tiền hãng nhận: rạp giữ khoảng một nửa và chi phí marketing không nằm
trong budget. Quy tắc kinh nghiệm của ngành: gross ~ 2.5 x budget mới hòa vốn thật
(ROI ~ 1.5). Ngưỡng này là ước lượng ngành, dùng như phân tích độ nhạy.
"""
import numpy as np
import matplotlib.pyplot as plt

from config import COLORS, apply_style, record_findings, save_fig
from data_loader import load_main

REAL_BREAKEVEN_ROI = 1.5


# Phân loại phim theo 4 vùng ROI, vẽ biểu đồ tròn, histogram, violin/boxplot kèm top 15 outlier và ghi kết quả JSON.
def main():
    apply_style()
    fin = load_main()
    roi = fin["roi"]
    n = len(fin)
    print(f"Tổng phim: {n:,}\n")

    bins = [
        ("Lỗ trên giấy\n(ROI < 0)", roi < 0, COLORS["red"]),
        ("Lãi trên giấy, có thể lỗ thật\n(0 ≤ ROI < 1.5)", (roi >= 0) & (roi < REAL_BREAKEVEN_ROI), COLORS["slate"]),
        ("Lãi thật\n(1.5 ≤ ROI < 5)", (roi >= REAL_BREAKEVEN_ROI) & (roi < 5), COLORS["light_blue"]),
        ("Siêu lãi\n(ROI ≥ 5)", roi >= 5, COLORS["navy"]),
    ]
    counts = [int(mask.sum()) for _, mask, _ in bins]

    # Biểu đồ 4: Pie chart 4 vùng ROI
    fig, ax = plt.subplots(figsize=(9, 9))
    _, _, autotexts = ax.pie(
        counts, labels=[f"{lbl}\n{c:,} phim" for (lbl, _, _), c in zip(bins, counts)],
        colors=[c for _, _, c in bins], autopct="%1.1f%%", startangle=90, counterclock=False,
        textprops={"fontsize": 11}, pctdistance=0.72,
        wedgeprops={"edgecolor": "white", "linewidth": 2})
    for t in autotexts:
        t.set_color("white")
        t.set_fontweight("bold")
    ax.set_title(f"Phân loại {n:,} phim theo ROI\n(ngưỡng 1.5 ≈ hòa vốn thật khi gross ≈ 2.5 × budget)")
    save_fig(fig, "02_roi_pie.png")

    # Biểu đồ 5: Histogram ROI
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.hist(roi.clip(-1, 20), bins=84, color=COLORS["navy"], alpha=0.85, edgecolor="white", linewidth=0.5)
    ax.axvline(0, color=COLORS["red"], lw=2.5, label="Hòa vốn trên giấy (ROI = 0)")
    ax.axvline(REAL_BREAKEVEN_ROI, color=COLORS["gray"], ls=":", lw=2.5,
               label="Hòa vốn thật ước tính (ROI = 1.5)")
    ax.axvline(roi.median(), color=COLORS["gold"], ls="--", lw=2.5, label=f"Trung vị: {roi.median():.2f}")
    ax.axvline(roi.mean(), color=COLORS["light_blue"], ls="--", lw=2.5, label=f"Trung bình: {roi.mean():.2f}")
    ax.annotate(f"+ {(roi > 20).sum()} phim ROI > 20 (dồn vào cột cuối)", xy=(0.98, 0.60),
                xycoords="axes fraction", ha="right", fontsize=10, color=COLORS["gray"])
    ax.set_title("Phân phối ROI (hiển thị -1 đến 20)")
    ax.set_xlabel("ROI")
    ax.set_ylabel("Số phim")
    ax.legend(fontsize=11)
    save_fig(fig, "02_roi_histogram.png")

    # Biểu đồ 6: Violin + Box (zoom) + Top outliers
    fig, axes = plt.subplots(1, 2, figsize=(14, 7), gridspec_kw={"width_ratios": [1.2, 1]})
    roi_zoom = roi[roi.between(-1, 10)]
    vp = axes[0].violinplot(roi_zoom, positions=[0], showmedians=False, showextrema=False)
    for body in vp["bodies"]:
        body.set_facecolor(COLORS["light_blue"])
        body.set_alpha(0.35)
    axes[0].boxplot(roi_zoom, positions=[0], widths=0.12, patch_artist=True, showfliers=False,
                    boxprops=dict(facecolor=COLORS["navy"], alpha=0.6),
                    medianprops=dict(color=COLORS["gold"], linewidth=3))
    jitter = np.random.default_rng(42).normal(0, 0.015, size=len(roi_zoom))
    axes[0].scatter(jitter, roi_zoom, s=4, alpha=0.15, color=COLORS["navy"], zorder=2)
    axes[0].axhline(0, color=COLORS["red"], lw=1.5, alpha=0.6)
    axes[0].set_ylim(-1.5, 10.5)
    axes[0].set_xticks([])
    axes[0].set_ylabel("ROI")
    axes[0].set_title("Phân phối ROI (zoom -1 → 10)")
    q1, q3 = roi.quantile([0.25, 0.75])
    axes[0].annotate(f"Q1 = {q1:.2f}  |  Median = {roi.median():.2f}  |  Q3 = {q3:.2f}\n"
                     f"+ {(roi > 10).sum()} phim ROI > 10 (không hiển thị)",
                     xy=(0.5, 0.02), xycoords="axes fraction", ha="center", fontsize=9.5,
                     color=COLORS["gray"],
                     bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=COLORS["gray"], alpha=0.8))

    top15 = fin.nlargest(15, "roi")
    y_pos = range(len(top15))
    axes[1].barh(y_pos, top15["roi"], color=COLORS["gold"], alpha=0.9)
    axes[1].set_yticks(y_pos)
    axes[1].set_yticklabels([f"{r.title[:28]} ({r.year})" for r in top15.itertuples()], fontsize=9.5)
    axes[1].invert_yaxis()
    for i, r in enumerate(top15.itertuples()):
        axes[1].text(r.roi + top15["roi"].max() * 0.01, i,
                     f"{r.roi:.1f}x  (\\${r.budget / 1e6:.1f}M → \\${r.revenue / 1e6:.0f}M)",
                     va="center", fontsize=8.5)
    axes[1].set_xlim(0, top15["roi"].max() * 1.55)
    axes[1].set_xlabel("ROI")
    axes[1].set_title("Top 15 phim ROI cao nhất (outliers)")
    save_fig(fig, "02_roi_boxplot_outliers.png")

    shares = {lbl.split("\n")[0]: c / n for (lbl, _, _), c in zip(bins, counts)}
    findings = {
        "n": n, "median_roi": roi.median(), "mean_roi": roi.mean(), "std_roi": roi.std(),
        "q1": q1, "q3": q3, "share_loss": (roi < 0).mean(),
        "share_below_real_breakeven": (roi < REAL_BREAKEVEN_ROI).mean(),
        "share_hit_5x": (roi >= 5).mean(), "category_shares": shares,
        "top5": [{"title": r.title, "year": int(r.year), "budget_musd": r.budget / 1e6,
                  "revenue_musd": r.revenue / 1e6, "roi": r.roi} for r in top15.head(5).itertuples()],
    }
    print(f"  Lỗ trên giấy: {findings['share_loss']:.1%} | dưới hòa vốn thật: "
          f"{findings['share_below_real_breakeven']:.1%} | siêu lãi: {findings['share_hit_5x']:.1%}")
    print(f"  ROI median {roi.median():.2f} | mean {roi.mean():.2f} | std {roi.std():.2f}")
    record_findings("02_roi", findings)


if __name__ == "__main__":
    main()
