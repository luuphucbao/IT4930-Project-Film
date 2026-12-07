# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/03_time_trend.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích xu hướng theo thời gian (1980-2001) của số phim, kinh phí,
#            doanh thu quy đổi CPI-U, ROI trung vị và tỷ lệ phim lỗ bằng Kendall tau và OLS.
# ==============================================================================
"""
P03 - 03: Tín hiệu thời gian (Q10)
- Tiền được quy về USD năm 2001 bằng CPI-U (BLS) trước khi so sánh giữa các năm.
- Dùng TRUNG VỊ theo năm: tổng doanh thu/năm phụ thuộc số phim có trong dataset,
  không phản ánh quy mô ngành.
- Kiểm định xu hướng: Kendall tau (năm vs trung vị) + hồi quy log theo năm ở mức phim.
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, record_findings, save_fig
from data_loader import load_main
from stats_utils import design_matrix, ols


# Ước lượng tốc độ tăng trưởng phần trăm hàng năm của một biến tài chính bằng hồi quy OLS trên log giá trị theo năm.
def growth_per_year(df, col):
    r = ols(np.log(df[col].clip(lower=1)), design_matrix(df, ["year"]))["table"].loc["year"]
    return {"pct_per_year": (np.exp(r["coef"]) - 1) * 100, "p": r["p"],
            "ci95_pct": [(np.exp(r["ci_low"]) - 1) * 100, (np.exp(r["ci_high"]) - 1) * 100]}


# Tổng hợp chỉ số tài chính theo năm, kiểm định xu hướng thời gian, xuất 3 biểu đồ xu hướng và lưu kết quả JSON.
def main():
    apply_style()
    fin = load_main()
    yearly = fin.groupby("year").agg(
        n=("roi", "size"), med_bud=("budget_real", "median"), med_rev=("revenue_real", "median"),
        med_roi=("roi", "median"), p_loss=("is_loss", "mean")).reset_index()
    years = yearly["year"]

    # Biểu đồ 7: Số phim theo năm
    fig, ax = plt.subplots(figsize=(14, 5.5))
    ax.bar(years, yearly["n"], color=COLORS["navy"], alpha=0.85, width=0.8)
    ax.set_title(f"Số phim có dữ liệu tài chính theo năm — n = {len(fin):,} (1980–2001)")
    ax.set_xlabel("Năm phát hành")
    ax.set_ylabel("Số phim")
    ax.annotate("Số phim/năm phản ánh độ phủ của dataset,\nkhông phải sản lượng của ngành điện ảnh",
                xy=(0.01, 0.97), xycoords="axes fraction", va="top", fontsize=10, color=COLORS["gray"])
    save_fig(fig, "03_films_per_year.png")

    # Biểu đồ 8: Budget & Revenue thực (USD 2001)
    g_bud = growth_per_year(fin, "budget_real")
    g_rev = growth_per_year(fin, "revenue_real")
    g_bud_nom = growth_per_year(fin, "budget")
    g_rev_nom = growth_per_year(fin, "revenue")

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(years, yearly["med_rev"] / 1e6, color=COLORS["navy"], lw=2.5, marker="o", markersize=5,
            label=f"Revenue trung vị (+{g_rev['pct_per_year']:.1f}%/năm thực)")
    ax.plot(years, yearly["med_bud"] / 1e6, color=COLORS["gold"], lw=2.5, marker="s", markersize=5,
            label=f"Budget trung vị (+{g_bud['pct_per_year']:.1f}%/năm thực)")
    for col, color in (("med_rev", COLORS["navy"]), ("med_bud", COLORS["gold"])):
        ax.annotate(f"${yearly[col].iloc[-1] / 1e6:.0f}M", xy=(years.iloc[-1], yearly[col].iloc[-1] / 1e6),
                    xytext=(6, 0), textcoords="offset points", va="center", fontsize=10, color=COLORS["ink"])
    ax.set_title("Budget tăng nhanh gấp đôi Revenue (USD thực, quy về giá 2001)")
    ax.set_xlabel("Năm phát hành")
    ax.set_ylabel("Triệu USD (giá 2001)")
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=11, loc="upper left")
    ax.annotate("Tăng trưởng %/năm: hồi quy log(giá trị thực) theo năm trên từng phim",
                xy=(0.99, 0.02), xycoords="axes fraction", ha="right", fontsize=9, color=COLORS["gray"])
    ax.annotate("Năm đầu ít phim (38–68 phim/năm) → trung vị dao động;\n"
                "dữ liệu phim cũ có thể thiên về phim thành công (survivorship)",
                xy=(0.01, 0.02), xycoords="axes fraction", fontsize=9, color=COLORS["gray"])
    save_fig(fig, "03_revenue_budget_trend.png")

    # Biểu đồ 9: ROI trung vị & tỷ lệ phim lỗ
    tau_roi = stats.kendalltau(years, yearly["med_roi"])
    tau_loss = stats.kendalltau(years, yearly["p_loss"])
    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    axes[0].plot(years, yearly["med_roi"], color=COLORS["navy"], lw=2.5, marker="o", markersize=5)
    axes[0].axhline(0, color=COLORS["red"], lw=1.2)
    axes[0].set_ylabel("ROI trung vị")
    axes[0].set_title(f"ROI trung vị giảm dần theo thời gian (Kendall τ = {tau_roi.statistic:.2f}, "
                      f"p = {tau_roi.pvalue:.4f})")
    axes[1].bar(years, yearly["p_loss"] * 100, color=COLORS["red"], alpha=0.8, width=0.8)
    axes[1].set_ylabel("% phim lỗ (ROI < 0)")
    axes[1].set_xlabel("Năm phát hành")
    axes[1].set_title(f"Tỷ lệ phim lỗ tăng (Kendall τ = {tau_loss.statistic:.2f}, p = {tau_loss.pvalue:.4f})")
    save_fig(fig, "03_roi_trend.png")

    lm = ols(fin["log_multiple"], design_matrix(fin, ["year"]))["table"].loc["year"]
    findings = {
        "years": [int(years.min()), int(years.max())],
        "budget_real_growth": g_bud, "revenue_real_growth": g_rev,
        "budget_nominal_growth": g_bud_nom, "revenue_nominal_growth": g_rev_nom,
        "inflation_share_of_nominal_revenue_growth":
            1 - g_rev["pct_per_year"] / g_rev_nom["pct_per_year"],
        "median_roi_kendall_tau": tau_roi.statistic, "median_roi_kendall_p": tau_roi.pvalue,
        "loss_share_kendall_tau": tau_loss.statistic, "loss_share_kendall_p": tau_loss.pvalue,
        "revenue_multiple_change_pct_per_year": (np.exp(lm["coef"]) - 1) * 100,
        "revenue_multiple_change_p": lm["p"],
        "loss_share_1980_1985": fin[fin["year"] <= 1985]["is_loss"].mean(),
        "loss_share_1992_1999": fin[fin["year"].between(1992, 1999)]["is_loss"].mean(),
        "median_budget_real_1980_musd": yearly["med_bud"].iloc[0] / 1e6,
        "median_budget_real_2001_musd": yearly["med_bud"].iloc[-1] / 1e6,
    }
    print(f"  Budget thực +{g_bud['pct_per_year']:.1f}%/năm | Revenue thực +{g_rev['pct_per_year']:.1f}%/năm "
          f"| danh nghĩa +{g_rev_nom['pct_per_year']:.1f}%/năm")
    print(f"  ROI trung vị: tau={tau_roi.statistic:.2f} p={tau_roi.pvalue:.4f} | "
          f"% lỗ: tau={tau_loss.statistic:.2f} p={tau_loss.pvalue:.4f}")
    record_findings("03_time_trend", findings)


if __name__ == "__main__":
    main()
