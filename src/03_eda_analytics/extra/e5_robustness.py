# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e5_robustness.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm tra độ bền vững của các kết luận chính P03 qua 6 biến thể giả định
#            dữ liệu, khoảng tin cậy bootstrap 95% và phân tích độ nhạy ngưỡng hòa vốn thực.
# ==============================================================================
"""
EXTRA 5 — Kết luận có đứng vững khi đổi giả định? (phân tích độ nhạy + bootstrap CI)

Tính lại 8 chỉ số chính dưới nhiều biến thể dữ liệu/giả định:
- Gốc (budget >= $100K) · budget >= $1M · bỏ 23 phim nối nhầm tmdb_id · cắt 1% ROI hai đầu ·
  mùa hè = T5–8 thay vì T5–7 · chỉ phim phát hành tại Mỹ.
Kèm khoảng tin cậy bootstrap 95% (1,000 lần) cho các con số tiêu đề trên tập gốc,
và độ nhạy của "% phim chưa hòa vốn thật" theo ngưỡng 2.0 / 2.5 / 3.0 × budget.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from extra_config import COLORS, apply_style, record, save
from data_loader import load_main
from er_audit import title_check
from stats_utils import compare_groups, design_matrix, fit_powerlaw, gini, ols

BASELINES = {"genre_grp": "Comedy", "season": "Other", "mpaa": "R"}
N_BOOT = 1000


# Tính trọn bộ 9 chỉ số thống kê tiêu đề của P03 (tỷ lệ lỗ, ROI, Spearman, OR, ANOVA, Hè, Oscar, alpha, Gini) trên một biến thể dữ liệu.
def headline(df, summer=(5, 6, 7)):
    df = df.copy()
    m = df["release_month"]
    df["season"] = np.select([m.isin(summer), m.isin([11, 12]), m.notna()], ["Summer", "Holiday", "Other"], None)
    df["genre_grp"] = np.where(df.groupby("genre")["genre"].transform("size") >= 30, df["genre"], "Other")
    dec = pd.qcut(df["budget_real"], 10, labels=False)
    mid, ext = dec.isin([5, 6, 7]), dec.isin([0, 9])
    odds = stats.fisher_exact(pd.crosstab(mid[mid | ext], df.loc[mid | ext, "is_loss"])).statistic
    g = df.groupby("genre").filter(lambda d: len(d) >= 30)
    eta = compare_groups({k: v["log_revenue"].values for k, v in g.groupby("genre")})["eta_sq"]
    m_df = df.dropna(subset=["season", "mpaa"])
    Xs = design_matrix(m_df, ["log_budget", "year"], ["season"], {"season": "Other"})
    summer_ratio = np.exp(ols(m_df["log_revenue"], Xs)["table"].loc["season[Summer]", "coef"])
    Xo = design_matrix(m_df, ["log_budget", "year"], ["genre_grp", "season", "mpaa"], BASELINES)
    Xo["oscar"] = m_df["is_oscar_winner"].astype(float)
    oscar_ratio = np.exp(ols(m_df["log_revenue"], Xo)["table"].loc["oscar", "coef"])
    return {
        "n": len(df), "% lỗ": df["is_loss"].mean() * 100, "ROI trung vị": df["roi"].median(),
        "ρ(budget, ROI)": stats.spearmanr(df["budget_real"], df["roi"]).statistic,
        "OR lỗ: giữa vs 2 đầu": odds, "η² thể loại": eta, "Hè × (cùng budget)": summer_ratio,
        "Oscar × (có kiểm soát)": oscar_ratio,
        "α revenue/budget": fit_powerlaw(np.exp(df["log_multiple"].to_numpy()))["alpha"],
        "Gini doanh thu": gini(df["revenue_real"]),
    }


# Chạy kiểm tra độ nhạy trên 6 biến thể dữ liệu, tính bootstrap 95% CI (1.000 lần), vẽ bảng tổng hợp và lưu JSON.
def main():
    apply_style()
    base = load_main()
    suspects = set(title_check(base).query("er_suspect")["movie_key"])
    lo, hi = base["roi"].quantile([0.01, 0.99])
    variants = {
        "Gốc": (base, (5, 6, 7)),
        "Budget ≥ $1M": (base[base["budget"] >= 1e6], (5, 6, 7)),
        "Bỏ 23 phim nối nhầm": (base[~base["movie_key"].isin(suspects)], (5, 6, 7)),
        "Cắt 1% ROI hai đầu": (base[base["roi"].between(lo, hi)], (5, 6, 7)),
        "Hè = T5–8": (base, (5, 6, 7, 8)),
        "Chỉ phát hành tại Mỹ": (base[base["release_country"] == "United States"], (5, 6, 7)),
    }
    table = pd.DataFrame({name: headline(df, summer) for name, (df, summer) in variants.items()}).T
    print(table.round(3).to_string())

    rng = np.random.default_rng(5)
    boot = {"% lỗ": [], "ROI trung vị": [], "Gini doanh thu": [], "Top 10% lợi nhuận (%)": []}
    for _ in range(N_BOOT):
        s = base.sample(len(base), replace=True, random_state=rng.integers(1e9))
        p = np.sort(s["profit"].to_numpy())[::-1]
        boot["% lỗ"].append(s["is_loss"].mean() * 100)
        boot["ROI trung vị"].append(s["roi"].median())
        boot["Gini doanh thu"].append(gini(s["revenue_real"]))
        boot["Top 10% lợi nhuận (%)"].append(p[: int(round(len(p) * 0.1))].sum() / p.sum() * 100)
    ci = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in boot.items()}
    breakeven = {f"{m}× budget": float((base["revenue"] < m * base["budget"]).mean() * 100) for m in (2.0, 2.5, 3.0)}
    print("Bootstrap 95% CI:", {k: [round(a, 3), round(b, 3)] for k, (a, b) in ci.items()})
    print("% phim chưa hòa vốn thật:", {k: round(v, 1) for k, v in breakeven.items()})

    # Biểu đồ: bảng độ nhạy
    cols = [c for c in table.columns if c != "n"]
    fmt = {"% lỗ": "{:.1f}%", "ROI trung vị": "{:.2f}", "ρ(budget, ROI)": "{:+.2f}", "OR lỗ: giữa vs 2 đầu": "{:.2f}",
           "η² thể loại": "{:.3f}", "Hè × (cùng budget)": "×{:.2f}", "Oscar × (có kiểm soát)": "×{:.2f}",
           "α revenue/budget": "{:.2f}", "Gini doanh thu": "{:.2f}"}
    cell = [[f"{int(table.loc[r, 'n']):,}"] + [fmt[c].format(table.loc[r, c]) for c in cols] for r in table.index]
    fig, ax = plt.subplots(figsize=(22, 4.6))
    ax.axis("off")
    headers = {"% lỗ": "% lỗ", "ROI trung vị": "ROI\ntrung vị", "ρ(budget, ROI)": "ρ(budget,\nROI)",
               "OR lỗ: giữa vs 2 đầu": "OR lỗ\ngiữa / 2 đầu", "η² thể loại": "η²\nthể loại",
               "Hè × (cùng budget)": "Hè ×\n(cùng budget)", "Oscar × (có kiểm soát)": "Oscar ×\n(có kiểm soát)",
               "α revenue/budget": "α\nrevenue/budget", "Gini doanh thu": "Gini\ndoanh thu"}
    t = ax.table(cellText=cell, rowLabels=table.index, colLabels=["n"] + [headers[c] for c in cols], loc="center",
                 cellLoc="center", rowLoc="left")
    t.auto_set_font_size(False)
    t.set_fontsize(11.5)
    t.scale(1, 2.1)
    for (r, c), cel in t.get_celld().items():
        cel.set_edgecolor("#E5E7EB")
        if r == 0:
            cel.set_text_props(fontweight="bold", color="white")
            cel.set_facecolor(COLORS["navy"])
            cel.set_height(cel.get_height() * 1.7)
        elif r == 1:
            cel.set_facecolor("#FDF6E3")
    ci_text = " · ".join(f"{k}: [{a:.2f}, {b:.2f}]" for k, (a, b) in ci.items())
    be_text = " · ".join(f"doanh thu < {k}: {v:.0f}%" for k, v in breakeven.items())
    ax.set_title("Độ nhạy của các kết luận chính — mọi biến thể giữ nguyên hướng và độ lớn tương tự",
                 fontsize=15, pad=18)
    fig.text(0.5, 0.02, f"Bootstrap 95% CI (tập gốc, {N_BOOT:,} lần): {ci_text}\nNgưỡng hòa vốn thật: {be_text}",
             ha="center", fontsize=11, color=COLORS["ink"])
    save(fig, "e5_robustness.png")

    record("e5_robustness", {"variants": table.round(4).to_dict("index"), "bootstrap_ci95": ci,
                             "share_below_breakeven_pct": breakeven, "n_boot": N_BOOT})


if __name__ == "__main__":
    main()
