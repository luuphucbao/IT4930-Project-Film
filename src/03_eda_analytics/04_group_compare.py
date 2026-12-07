# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/04_group_compare.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : So sánh phân phối tài chính và đặc trưng đầu vào giữa hai nhóm
#            Oscar vs Non-Oscar và Blockbuster vs Non-Blockbuster kèm kiểm định phi tham số.
# ==============================================================================
"""
P03 - 04: So sánh nhóm mô tả (Q5 Factor effect)
- Oscar Winner vs Non-Oscar: revenue, budget, hệ số thu hồi (revenue/budget).
- Blockbuster: gold_builder định nghĩa is_blockbuster = ROI >= 2.5, nên so sánh ROI/revenue
  giữa 2 nhóm là vòng tròn (luôn khác biệt theo định nghĩa). Chỉ so sánh ĐẦU VÀO.
"""
import numpy as np
import matplotlib.pyplot as plt

from config import COLORS, apply_style, money_tick, record_findings, save_fig
from data_loader import load_main
from stats_utils import compare_two, stars

GROUP_COLORS = (COLORS["gray"], COLORS["gold"])


# Vẽ cặp biểu đồ violin kết hợp boxplot và nhãn trung vị so sánh hai nhóm trên thang tuyến tính hoặc thang log10.
def violin_pair(ax, data_ref, data_focus, labels, ylabel, log=True, ref_line=None):
    vals = [np.log10(d) if log else d for d in (data_ref, data_focus)]
    vp = ax.violinplot(vals, positions=[0, 1], showmedians=False, showextrema=False, widths=0.8)
    for body, c in zip(vp["bodies"], GROUP_COLORS):
        body.set_facecolor(c)
        body.set_alpha(0.35)
    bp = ax.boxplot(vals, positions=[0, 1], widths=0.22, patch_artist=True, showfliers=False,
                    medianprops=dict(color=COLORS["ink"], linewidth=2.5))
    for patch, c in zip(bp["boxes"], GROUP_COLORS):
        patch.set_facecolor(c)
        patch.set_alpha(0.75)
    for i, d in enumerate((data_ref, data_focus)):
        med = np.median(d)
        ax.text(i + 0.14, np.log10(med) if log else med, f" {med:,.1f}", va="center", fontsize=10,
                fontweight="bold", color=COLORS["ink"])
    if ref_line is not None:
        ax.axhline(np.log10(ref_line) if log else ref_line, color=COLORS["red"], lw=1.2, ls=":")
    if log:
        ticks = ax.get_yticks()
        ax.set_yticks(ticks)
        ax.set_yticklabels([money_tick(10 ** t) for t in ticks])
    ax.set_xticks([0, 1])
    ax.set_xticklabels(labels, fontsize=11)
    ax.set_ylabel(ylabel)


# Thực hiện so sánh nhóm Oscar và các đặc trưng đầu vào của Blockbuster, xuất 2 biểu đồ đối chiếu và lưu kết quả JSON.
def main():
    apply_style()
    fin = load_main()
    fin = fin.assign(multiple=np.exp(fin["log_multiple"]))
    print(f"Tổng phim: {len(fin):,}\n")

    # Biểu đồ 10: Oscar Winner vs Non-Oscar
    osc, non = fin[fin["is_oscar_winner"]], fin[~fin["is_oscar_winner"]]
    labels = [f"Non-Oscar\n(n={len(non):,})", f"Oscar Winner\n(n={len(osc):,})"]
    metrics = [("revenue", "Revenue (triệu USD, thang log)", 1e6, None),
               ("budget", "Budget (triệu USD, thang log)", 1e6, None),
               ("multiple", "Revenue / Budget (thang log)", 1, 1)]

    fig, axes = plt.subplots(1, 3, figsize=(17, 6.5))
    oscar_findings = {}
    for ax, (col, ylabel, scale, ref) in zip(axes, metrics):
        violin_pair(ax, non[col] / scale, osc[col] / scale, labels, ylabel, ref_line=ref)
        res = compare_two(np.log(osc[col]), np.log(non[col]))
        ax.set_title(f"{ylabel.split(' (')[0]}: gấp {np.exp(res['diff']):.1f} lần {stars(res['mw_p'])}")
        oscar_findings[col] = {"median_oscar": osc[col].median(), "median_non": non[col].median(),
                               "geo_mean_ratio": np.exp(res["diff"]), "mw_p": res["mw_p"],
                               "cohen_d_log": res["cohen_d"]}
    axes[2].annotate("đường chấm = hòa vốn trên giấy", xy=(0.02, 0.02), xycoords="axes fraction",
                     fontsize=9, color=COLORS["gray"])
    fig.suptitle("Oscar Winner vs Non-Oscar (trung vị ghi trên hộp; tỷ lệ = trung bình hình học; "
                 "*** = Mann-Whitney p < 0.001)", fontsize=13, y=1.02)
    save_fig(fig, "04_oscar_comparison.png")

    # Biểu đồ 11: Blockbuster (ROI >= 2.5) khác gì ở ĐẦU VÀO
    bb, nbb = fin[fin["is_blockbuster"]], fin[~fin["is_blockbuster"]]
    labels_bb = [f"Không phải BB\n(n={len(nbb):,})", f"Blockbuster\n(n={len(bb):,})"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 6.5))
    violin_pair(axes[0], nbb["budget"] / 1e6, bb["budget"] / 1e6, labels_bb, "Budget (triệu USD, thang log)")
    r_bud = compare_two(np.log(bb["budget"]), np.log(nbb["budget"]))
    axes[0].set_title(f"Budget: Blockbuster RẺ hơn ({stars(r_bud['mw_p'])})")
    violin_pair(axes[1], nbb["runtime_min"], bb["runtime_min"], labels_bb, "Thời lượng (phút)", log=False)
    r_run = compare_two(bb["runtime_min"], nbb["runtime_min"])
    axes[1].set_title(f"Thời lượng ({stars(r_run['mw_p'])})")

    season_rate = fin.dropna(subset=["season"]).groupby("season")["is_blockbuster"].agg(["mean", "size"])
    season_rate = season_rate.reindex(["Summer", "Holiday", "Other"])
    axes[2].bar(range(3), season_rate["mean"] * 100, color=COLORS["navy"], alpha=0.85, width=0.6)
    for i, (rate, size) in enumerate(season_rate.itertuples(index=False)):
        axes[2].text(i, rate * 100 + 0.8, f"{rate:.0%}\n(n={size})", ha="center", fontsize=10)
    axes[2].set_xticks(range(3))
    axes[2].set_xticklabels(["Hè (T5–7)", "Lễ (T11–12)", "Còn lại"])
    axes[2].set_ylabel("% phim đạt Blockbuster")
    axes[2].set_ylim(0, season_rate["mean"].max() * 100 * 1.3)
    axes[2].set_title("Tỷ lệ Blockbuster theo mùa phát hành")
    fig.suptitle("is_blockbuster = ROI ≥ 2.5 (gold_builder) → so sánh doanh thu/ROI là vòng tròn; "
                 "ở đây chỉ so sánh ĐẦU VÀO", fontsize=13, y=1.02)
    save_fig(fig, "04_blockbuster_inputs.png")

    findings = {
        "oscar": oscar_findings, "n_oscar": len(osc),
        "blockbuster_definition": "is_blockbuster = ROI >= 2.5 (src/01_data_pipeline/gold_builder.py)",
        "blockbuster_share": fin["is_blockbuster"].mean(),
        "blockbuster_median_budget_musd": bb["budget"].median() / 1e6,
        "non_blockbuster_median_budget_musd": nbb["budget"].median() / 1e6,
        "blockbuster_budget_mw_p": r_bud["mw_p"],
        "blockbuster_runtime_median": bb["runtime_min"].median(),
        "non_blockbuster_runtime_median": nbb["runtime_min"].median(),
        "blockbuster_runtime_mw_p": r_run["mw_p"],
        "blockbuster_rate_by_season": season_rate["mean"].to_dict(),
    }
    print(f"  Oscar: revenue gấp {oscar_findings['revenue']['geo_mean_ratio']:.1f}x (geo-mean)")
    print(f"  Blockbuster budget trung vị ${findings['blockbuster_median_budget_musd']:.1f}M vs "
          f"${findings['non_blockbuster_median_budget_musd']:.1f}M (p={r_bud['mw_p']:.2e})")
    record_findings("04_group_compare", findings)


if __name__ == "__main__":
    main()
