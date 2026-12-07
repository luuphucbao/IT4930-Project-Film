# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e1_portfolio_simulation.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Mô phỏng Monte Carlo danh mục phim (slate) theo quy mô N và phân khúc
#            kinh phí để định lượng tác dụng đa dạng hóa rủi ro dưới phân phối đuôi dày.
# ==============================================================================
"""
EXTRA 1 — Mô phỏng Monte Carlo danh mục phim (slate) của một hãng

Câu hỏi: nếu hãng phát hành N phim một năm (rút ngẫu nhiên từ 2,461 phim thật, USD 2001),
xác suất cả danh mục lỗ là bao nhiêu? ROI điển hình của danh mục thay đổi thế nào theo N?

ROI danh mục = Σ revenue / Σ budget − 1. Với phân phối đuôi dày, trung vị ROI của 1 phim (0.37)
thấp hơn nhiều ROI tổng thể (Σrevenue/Σbudget − 1); danh mục càng lớn thì trung vị ROI danh mục
càng tiến dần về ROI tổng thể → lợi thế cấu trúc của hãng lớn.
So sánh 3 chiến lược cùng số phim: chỉ phim rẻ (2 thập phân vị đầu), chỉ phim kinh phí trung bình
(thập phân vị 6–8), chỉ phim đắt (thập phân vị cuối).
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from extra_config import COLORS, apply_style, record, save
from data_loader import load_main

SLATE_SIZES = [1, 2, 3, 5, 8, 10, 15, 20, 30, 50, 100]
N_SIM = 20_000
REAL_BREAKEVEN = 1.5


# [P03-SLATE-MONTECARLO] Mô phỏng Monte Carlo 20.000 danh mục đầu tư phim chứng minh lợi thế quy mô trước phân phối đuôi béo
# Rút mẫu có hoàn lại N_SIM danh mục cho từng quy mô N và tính tỷ lệ lỗ, dưới hòa vốn thật cùng các phân vị ROI.
def simulate(rev, bud, sizes, rng):
    out = {}
    for n in sizes:
        idx = rng.integers(0, len(rev), size=(N_SIM, n))
        roi = rev[idx].sum(axis=1) / bud[idx].sum(axis=1) - 1
        out[n] = {"p_loss": (roi < 0).mean(), "p_below_real_be": (roi < REAL_BREAKEVEN).mean(),
                  "p5": np.percentile(roi, 5), "p25": np.percentile(roi, 25), "median": np.median(roi),
                  "p75": np.percentile(roi, 75), "p95": np.percentile(roi, 95)}
    return pd.DataFrame(out).T


# Chạy mô phỏng cho toàn thị trường và 3 phân khúc kinh phí (rẻ, trung bình, đắt), vẽ biểu đồ 3 panel và lưu JSON.
def main():
    apply_style()
    fin = load_main()
    rng = np.random.default_rng(2026)
    rev, bud = fin["revenue_real"].to_numpy(), fin["budget_real"].to_numpy()
    aggregate_roi = rev.sum() / bud.sum() - 1
    allf = simulate(rev, bud, SLATE_SIZES, rng)

    dec = pd.qcut(fin["budget_real"], 10, labels=False)
    bands = {"Phim rẻ (< $9M)": dec.isin([0, 1]), "Kinh phí trung bình ($23–46M)": dec.isin([5, 6, 7]),
             "Phim đắt (> $65M)": dec.isin([9])}
    by_band = {name: simulate(rev[m.to_numpy()], bud[m.to_numpy()], SLATE_SIZES, rng) for name, m in bands.items()}
    band_agg = {name: rev[m.to_numpy()].sum() / bud[m.to_numpy()].sum() - 1 for name, m in bands.items()}

    # Biểu đồ: 3 panel
    fig, axes = plt.subplots(1, 3, figsize=(21, 6.5))
    x = allf.index.to_numpy()
    ax = axes[0]
    ax.fill_between(x, allf["p5"], allf["p95"], color=COLORS["navy"], alpha=0.12, label="5%–95%")
    ax.fill_between(x, allf["p25"], allf["p75"], color=COLORS["navy"], alpha=0.25, label="25%–75%")
    ax.plot(x, allf["median"], color=COLORS["navy"], lw=2.8, marker="o", label="Trung vị ROI danh mục")
    ax.axhline(aggregate_roi, color=COLORS["gold"], lw=2, ls="--", label=f"ROI tổng thể = {aggregate_roi:.2f}")
    ax.axhline(0, color=COLORS["red"], lw=1.2)
    ax.set_xscale("log")
    ax.set_xticks(SLATE_SIZES)
    ax.set_xticklabels(SLATE_SIZES)
    ax.set_ylim(-1, 4)
    ax.set_xlabel("Số phim trong danh mục (N)")
    ax.set_ylabel("ROI danh mục")
    ax.set_title(f"ROI điển hình tăng từ {allf.loc[1, 'median']:.2f} (1 phim) lên "
                 f"{allf.loc[100, 'median']:.2f} (100 phim)", fontsize=13)
    ax.legend(fontsize=10, loc="upper right")

    ax = axes[1]
    ax.plot(x, allf["p_loss"] * 100, color=COLORS["red"], lw=2.8, marker="o", label="P(danh mục lỗ trên giấy)")
    ax.plot(x, allf["p_below_real_be"] * 100, color=COLORS["gold"], lw=2.8, marker="s",
            label="P(dưới hòa vốn thật, ROI < 1.5)")
    for n in (1, 10, 50):
        ax.annotate(f"{allf.loc[n, 'p_loss']:.0%}", xy=(n, allf.loc[n, "p_loss"] * 100), xytext=(0, 10),
                    textcoords="offset points", ha="center", fontsize=10, color=COLORS["ink"])
        ax.annotate(f"{allf.loc[n, 'p_below_real_be']:.0%}", xy=(n, allf.loc[n, "p_below_real_be"] * 100),
                    xytext=(0, 10), textcoords="offset points", ha="center", fontsize=10, color=COLORS["ink"])
    ax.set_xscale("log")
    ax.set_xticks(SLATE_SIZES)
    ax.set_xticklabels(SLATE_SIZES)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Số phim trong danh mục (N)")
    ax.set_ylabel("Xác suất (%)")
    ax.set_title("Đa dạng hóa giảm rủi ro lỗ, nhưng hòa vốn thật vẫn khó", fontsize=13)
    ax.legend(fontsize=10, loc="upper right")

    ax = axes[2]
    band_colors = [COLORS["blue"], COLORS["red"], COLORS["gold"]]
    markers = ["o", "s", "^"]
    for (name, res), color, mk in zip(by_band.items(), band_colors, markers):
        ax.plot(x, res["p_loss"] * 100, color=color, lw=2.5, marker=mk, label=f"{name}")
    ax.set_xscale("log")
    ax.set_xticks(SLATE_SIZES)
    ax.set_xticklabels(SLATE_SIZES)
    ax.set_ylim(0, 60)
    ax.set_xlabel("Số phim trong danh mục (N)")
    ax.set_ylabel("P(danh mục lỗ trên giấy) (%)")
    ax.set_title("Danh mục toàn phim kinh phí trung bình rủi ro nhất", fontsize=13)
    ax.legend(fontsize=10, loc="upper right")
    fig.suptitle(f"Mô phỏng Monte Carlo {N_SIM:,} danh mục cho mỗi N (rút có hoàn lại từ 2,461 phim, USD 2001)",
                 fontsize=15, y=1.02)
    save(fig, "e1_portfolio_simulation.png")

    record("e1_portfolio", {
        "n_sim": N_SIM, "aggregate_roi": aggregate_roi,
        "all_films": allf.round(4).to_dict("index"),
        "by_budget_band": {k: v[["p_loss", "p_below_real_be", "median"]].round(4).to_dict("index")
                           for k, v in by_band.items()},
        "band_aggregate_roi": band_agg,
    })
    print(f"ROI tổng thể (Σrev/Σbud − 1) = {aggregate_roi:.2f}")
    print(allf[["p_loss", "p_below_real_be", "median", "p5", "p95"]].round(3).to_string())
    for k, v in by_band.items():
        print(f"  {k}: P(lỗ) N=1 {v.loc[1, 'p_loss']:.1%} → N=10 {v.loc[10, 'p_loss']:.1%} → "
              f"N=50 {v.loc[50, 'p_loss']:.1%} | ROI tổng thể nhóm {band_agg[k]:.2f}")


if __name__ == "__main__":
    main()
