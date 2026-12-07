# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/13_cross_source.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm tra tính tương đương giữa các nguồn dữ liệu (TMDB vs OMDb/IMDb)
#            trên cohort 2026 bằng Bland-Altman và đối chiếu cohort archive với recent_2026.
# ==============================================================================
"""
P03 - 13: Tương đương giữa các nguồn & giữa 2 cohort (Q7 Cross-source equivalence)

Cohort 2026 là nơi duy nhất có 2 nguồn đo cùng một phim:
- Doanh thu: TMDB revenue (toàn cầu) vs OMDB BoxOffice (nội địa Mỹ). Nội địa > toàn cầu là
  không thể → cờ lỗi dữ liệu.
- Điểm đánh giá: TMDB vote_average vs IMDb rating (OMDB) → Bland-Altman (độ lệch hệ thống,
  giới hạn đồng thuận 95%).
So sánh cohort: archive 1980-2001 vs recent 2026 (doanh thu 2026 có thể chưa chốt vì crawl
ngày 26/09/2026 trong khi phim chiếu đến 17/09/2026).
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, money_tick, record_findings, save_fig
from data_loader import load_all
from stats_utils import compare_two


# Đối chiếu doanh thu TMDB với OMDb, phân tích Bland-Altman điểm TMDB vs IMDb, đánh giá cohort 2026 và xuất biểu đồ/JSON.
def main():
    apply_style()
    allf = load_all()
    rec = allf[allf["cohort"] == "recent_2026"]
    arch = allf[allf["cohort"] == "archive"]

    box = rec[rec["box_office_omdb"].notna() & (rec["box_office_omdb"] > 0)]
    dom_share = box["box_office_omdb"] / box["revenue"]
    impossible = box[dom_share > 1]
    rt = rec[rec["imdb_rating"].notna() & (rec["vote_average"] > 0)]
    diff = rt["vote_average"] - rt["imdb_rating"]
    bias, sd = diff.mean(), diff.std(ddof=1)
    loa = (bias - 1.96 * sd, bias + 1.96 * sd)
    t_bias = stats.ttest_1samp(diff, 0)

    # Biểu đồ 30
    fig, axes = plt.subplots(1, 2, figsize=(17, 7))
    ok = box[dom_share <= 1]
    axes[0].scatter(np.log10(ok["revenue"] / 1e6), np.log10(ok["box_office_omdb"] / 1e6), s=40,
                    color=COLORS["navy"], alpha=0.7, edgecolors="white", label="Hợp lệ (nội địa ≤ toàn cầu)")
    axes[0].scatter(np.log10(impossible["revenue"] / 1e6), np.log10(impossible["box_office_omdb"] / 1e6), s=70,
                    marker="X", color=COLORS["red"], label=f"Vô lý: nội địa > toàn cầu ({len(impossible)} phim)")
    lim = np.log10(np.array([box[["revenue", "box_office_omdb"]].min().min(),
                             box[["revenue", "box_office_omdb"]].max().max()]) / 1e6)
    axes[0].plot(lim, lim, color=COLORS["gray"], ls=":", lw=1.5, label="Nội địa = toàn cầu")
    for ax_name in ("x", "y"):
        ticks = getattr(axes[0], f"get_{ax_name}ticks")()
        getattr(axes[0], f"set_{ax_name}ticks")(ticks)
        getattr(axes[0], f"set_{ax_name}ticklabels")([money_tick(10 ** t) for t in ticks])
    axes[0].set_xlabel("TMDB revenue — toàn cầu (triệu USD, thang log)")
    axes[0].set_ylabel("OMDB BoxOffice — nội địa Mỹ (triệu USD, thang log)")
    axes[0].set_title(f"Doanh thu 2 nguồn (n = {len(box)}): nội địa chiếm trung vị {dom_share.median():.0%} "
                      f"toàn cầu", fontsize=13)
    axes[0].legend(fontsize=10, loc="upper left")

    mean_pair = (rt["vote_average"] + rt["imdb_rating"]) / 2
    axes[1].scatter(mean_pair, diff, s=40, color=COLORS["navy"], alpha=0.7, edgecolors="white")
    axes[1].axhline(bias, color=COLORS["red"], lw=2, label=f"Độ lệch TB = {bias:+.2f} điểm (p = {t_bias.pvalue:.1e})")
    for v in loa:
        axes[1].axhline(v, color=COLORS["gold"], lw=1.8, ls="--")
    axes[1].axhline(0, color=COLORS["gray"], lw=1, ls=":")
    axes[1].plot([], [], color=COLORS["gold"], ls="--", label=f"Giới hạn đồng thuận 95%: [{loa[0]:.2f}, {loa[1]:.2f}]")
    axes[1].set_xlabel("Trung bình 2 nguồn (điểm /10)")
    axes[1].set_ylabel("TMDB − IMDb (điểm)")
    axes[1].set_title(f"Bland–Altman điểm đánh giá (n = {len(rt)}): TMDB cao hơn có hệ thống", fontsize=13)
    axes[1].legend(fontsize=10, loc="upper right")
    fig.suptitle("Q7 — Các nguồn có đo cùng một đại lượng không? (cohort 2026)", fontsize=15, y=1.02)
    save_fig(fig, "13_cross_source.png")

    late = rec["release_month"] >= 8
    censor = compare_two(rec.loc[late, "log_multiple"], rec.loc[~late, "log_multiple"])
    cohort = {name: {"n": len(d), "median_budget_musd": d["budget"].median() / 1e6,
                     "median_revenue_musd": d["revenue"].median() / 1e6, "median_roi": d["roi"].median(),
                     "share_loss": d["is_loss"].mean(), "share_hit_5x": d["is_hit_5x"].mean()}
              for name, d in (("archive_1980_2001", arch), ("recent_2026", rec))}

    findings = {
        "revenue_pairs": len(box), "domestic_share_median": dom_share.median(),
        "domestic_share_iqr": dom_share.quantile([0.25, 0.75]).tolist(),
        "impossible_domestic_gt_worldwide": len(impossible),
        "impossible_titles": impossible["title"].tolist(),
        "spearman_domestic_worldwide": stats.spearmanr(box["box_office_omdb"], box["revenue"]).statistic,
        "rating_pairs": len(rt), "tmdb_minus_imdb_bias": bias, "bias_p": t_bias.pvalue,
        "limits_of_agreement": list(loa), "pearson_tmdb_imdb": stats.pearsonr(rt["vote_average"], rt["imdb_rating"]).statistic,
        "cohorts": cohort,
        "recent_late_release_multiple_ratio": np.exp(censor["diff"]), "recent_late_release_mw_p": censor["mw_p"],
        "recent_n_late": int(late.sum()),
        "vote_average_semantics": "archive: Kaggle IMDb score; recent_2026: TMDB vote_average (same column, different source)",
    }
    print(f"  Doanh thu: {len(box)} cặp, nội địa/toàn cầu trung vị {dom_share.median():.2f}, "
          f"{len(impossible)} phim vô lý: {findings['impossible_titles']}")
    print(f"  Điểm: {len(rt)} cặp, TMDB − IMDb = {bias:+.2f} (p={t_bias.pvalue:.1e}), LoA {loa[0]:.2f}..{loa[1]:.2f}")
    print(f"  Cohort 2026 phát hành T8–9 thu hồi x{np.exp(censor['diff']):.2f} so với T1–7 "
          f"(MW p={censor['mw_p']:.3f}, n={int(late.sum())})")
    for k, v in cohort.items():
        print(f"  {k}: " + ", ".join(f"{kk}={vv:.3g}" for kk, vv in v.items()))
    record_findings("13_cross_source", findings)


if __name__ == "__main__":
    main()
