# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/01_distribution.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích và trực quan hóa phân phối kinh phí (budget), doanh thu
#            (revenue) và lợi nhuận (profit) của cohort archive 1980-2001.
# ==============================================================================
"""
P03 - 01: Phân phối Budget, Revenue, Profit (Q1 giá trị điển hình, Q2 độ bất định)
Tập chính: 2,461 phim 1980-2001, USD danh nghĩa (đúng như ghi nhận).
"""
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, record_findings, save_fig
from data_loader import load_main


# Vẽ biểu đồ histogram phân phối tài chính kèm trung vị, trung bình, dải ±1 độ lệch chuẩn và trả về thống kê mô tả.
def plot_distribution(data, col, title, filename, xlim=None):
    values = data[col] / 1e6
    median_val, mean_val, std_val = values.median(), values.mean(), values.std()

    fig, ax = plt.subplots(figsize=(12, 6))
    plot_values = values.clip(*xlim) if xlim else values
    ax.hist(plot_values, bins=80, color=COLORS["navy"], alpha=0.85, edgecolor="white", linewidth=0.5)

    ax.axvline(median_val, color=COLORS["red"], ls="--", lw=2.5, label=f"Trung vị: ${median_val:,.0f}M")
    ax.axvline(mean_val, color=COLORS["gold"], ls="--", lw=2.5, label=f"Trung bình: ${mean_val:,.0f}M")
    ax.axvspan(mean_val - std_val, mean_val + std_val, alpha=0.1, color=COLORS["light_blue"],
               label=f"Trung bình ± 1 Std (Std = ${std_val:,.0f}M)")

    if xlim:
        ax.set_xlim(xlim)
        n_outside = ((values < xlim[0]) | (values > xlim[1])).sum()
        if n_outside:
            ax.annotate(f"+ {n_outside} phim ngoài vùng hiển thị (dồn vào cột mép)",
                        xy=(0.98, 0.70), xycoords="axes fraction", ha="right",
                        fontsize=10, color=COLORS["gray"])

    ax.set_title(f"{title} — n = {len(values):,} phim (1980–2001)")
    ax.set_xlabel(f"{col.capitalize()} (triệu USD danh nghĩa)")
    ax.set_ylabel("Số phim")
    ax.legend(fontsize=11, loc="upper right")
    save_fig(fig, filename)

    return {"median_musd": median_val, "mean_musd": mean_val, "std_musd": std_val,
            "min_musd": values.min(), "max_musd": values.max(),
            "skewness": stats.skew(values), "excess_kurtosis": stats.kurtosis(values),
            "mean_over_median": mean_val / median_val}


# Chạy phân tích phân phối budget, revenue, profit, xuất 3 biểu đồ PNG và lưu kết quả vào p03_key_findings.json.
def main():
    apply_style()
    fin = load_main()
    print(f"Tổng phim: {len(fin):,}\n")

    findings = {
        "n": len(fin),
        "budget": plot_distribution(fin, "budget", "Phân phối Budget (kinh phí sản xuất)",
                                    "01_budget_distribution.png"),
        "revenue": plot_distribution(fin, "revenue", "Phân phối Revenue (doanh thu phòng vé)",
                                     "01_revenue_distribution.png", xlim=(0, 400)),
        "profit": plot_distribution(fin, "profit", "Phân phối Profit (lợi nhuận = revenue − budget)",
                                    "01_profit_distribution.png", xlim=(-150, 300)),
    }
    for k in ("budget", "revenue", "profit"):
        f = findings[k]
        print(f"  {k:8s} median ${f['median_musd']:.1f}M | mean ${f['mean_musd']:.1f}M | "
              f"std ${f['std_musd']:.1f}M | skew {f['skewness']:.2f}")
    record_findings("01_distribution", findings)


if __name__ == "__main__":
    main()
