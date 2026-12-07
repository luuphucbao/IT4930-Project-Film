# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e4_prediction_uncertainty.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Định lượng độ bất định dự báo doanh thu tiền phát hành bằng phần dư 5-fold CV
#            cục bộ theo kinh phí và xuất tham số mô hình cho công cụ What-if Explorer.
# ==============================================================================
"""
EXTRA 4 — Dự báo trước khi ra rạp rộng đến đâu? (biến "Nobody knows anything" thành con số)

Mô hình tiền phát hành giống 12_revenue_drivers.py: OLS log(revenue) ~ log(budget) + năm + thời lượng
+ thể loại + mùa + MPAA. Phần dư ngoài mẫu (5-fold CV) cho biết sai số thật khi dự báo phim mới.

Rủi ro không đều theo budget (phim rẻ phân tán hơn — xem 10_budget_paradox) nên khoảng dự báo dùng
phân phối phần dư CỤC BỘ: các phim có budget trong khoảng ×/÷ 1.65 quanh budget của kịch bản.
Từ đó tính: khoảng dự báo 80%, P(lỗ trên giấy), P(lãi thật: doanh thu ≥ 2.5 × budget), P(ROI ≥ 5).

Xuất extra/outputs/explorer_model.json cho công cụ tương tác extra/p03_whatif_explorer.html.
"""
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from extra_config import COLORS, EXTRA_OUT, apply_style, record, save
from data_loader import load_main
from stats_utils import design_matrix, ols

BASELINES = {"genre_grp": "Comedy", "season": "Other", "mpaa": "R"}
NUM, CAT = ["log_budget", "year", "runtime_min"], ["genre_grp", "season", "mpaa"]
LOCAL_HALF_WIDTH = 0.5  # ±0.5 log ≈ ×/÷ 1.65
MIN_LOCAL = 150
SCENARIOS = [
    ("Horror $10M, R, tháng 10", 10e6, "Horror", "Other", "R", 92),
    ("Comedy $30M, PG-13, hè", 30e6, "Comedy", "Summer", "PG-13", 100),
    ("Action $80M, PG-13, hè", 80e6, "Action", "Summer", "PG-13", 125),
    ("Drama $25M, R, mùa lễ", 25e6, "Drama", "Holiday", "R", 120),
    ("Animation $60M, G, hè", 60e6, "Animation", "Summer", "G", 85),
    ("Crime $35M, R, tháng 9", 35e6, "Crime", "Other", "R", 110),
]


# Tính phần dư ngoài mẫu của mô hình hồi quy OLS bằng kiểm định chéo k-fold.
def cv_residuals(y, X, log_budget, folds=5, seed=42):
    idx = np.random.default_rng(seed).permutation(len(y))
    res = np.empty(len(y))
    for part in np.array_split(idx, folds):
        train = np.setdiff1d(idx, part)
        beta = np.linalg.lstsq(X[train], y[train], rcond=None)[0]
        res[part] = y[part] - X[part] @ beta
    return res


# Lọc tập phần dư cục bộ của các phim có log kinh phí lân cận kịch bản mục tiêu (đảm bảo tối thiểu MIN_LOCAL phim).
def local(resid, lb_all, lb):
    d = np.abs(lb_all - lb)
    sel = d <= LOCAL_HALF_WIDTH
    if sel.sum() < MIN_LOCAL:
        sel = d <= np.sort(d)[MIN_LOCAL - 1]
    return resid[sel]


# Ước lượng khoảng dự báo 80% và xác suất lỗ/lãi cho 6 kịch bản phim, vẽ biểu đồ và xuất explorer_model.json cùng kết quả JSON.
def main():
    apply_style()
    fin = load_main()
    fin["genre_grp"] = np.where(fin.groupby("genre")["genre"].transform("size") >= 30, fin["genre"], "Other")
    df = fin.dropna(subset=["season", "mpaa", "runtime_min"]).reset_index(drop=True)
    X = design_matrix(df, NUM, CAT, BASELINES)
    model = ols(df["log_revenue"], X)
    beta = model["table"]["coef"]
    resid = cv_residuals(df["log_revenue"].to_numpy(), X.to_numpy(float), df["log_budget"].to_numpy())
    lb_all = df["log_budget"].to_numpy()

    pooled_q = np.percentile(resid, [10, 90])
    terciles = pd.qcut(df["budget"], 3, labels=["Budget thấp", "Budget giữa", "Budget cao"])
    width_by_tercile = {str(t): float(np.exp(np.subtract(*np.percentile(resid[terciles == t], [90, 10]))))
                        for t in terciles.cat.categories}
    local_cover = np.mean([(np.percentile(local(np.delete(resid, i), np.delete(lb_all, i), lb_all[i]), 10)
                            <= resid[i] <= np.percentile(local(np.delete(resid, i), np.delete(lb_all, i), lb_all[i]), 90))
                           for i in range(0, len(resid), 5)])

    rows = []
    for name, budget, genre, season, mpaa, runtime in SCENARIOS:
        x = pd.Series(0.0, index=X.columns)
        x["const"], x["log_budget"], x["year"], x["runtime_min"] = 1, np.log(budget), 2001, runtime
        for col, val in (("genre_grp", genre), ("season", season), ("mpaa", mpaa)):
            if f"{col}[{val}]" in x.index:
                x[f"{col}[{val}]"] = 1
        pred = float(x @ beta)
        r = local(resid, lb_all, np.log(budget))
        draws = np.exp(pred + r)
        rows.append({"scenario": name, "budget": budget, "median": float(np.median(draws)),
                     "p10": float(np.percentile(draws, 10)), "p90": float(np.percentile(draws, 90)),
                     "p_loss": float((draws < budget).mean()), "p_real_profit": float((draws >= 2.5 * budget).mean()),
                     "p_hit5": float((draws >= 6 * budget).mean()), "n_local": int(len(r))})
    sc = pd.DataFrame(rows)
    print(sc.assign(**{c: sc[c] / 1e6 for c in ("budget", "median", "p10", "p90")}).round(2).to_string(index=False))
    print(f"Khoảng 80% gộp: x{np.exp(pooled_q[0]):.2f} → x{np.exp(pooled_q[1]):.2f} quanh dự báo "
          f"(rộng {np.exp(pooled_q[1] - pooled_q[0]):.0f} lần) | theo tercile: {width_by_tercile} | "
          f"độ phủ khoảng cục bộ ≈ {local_cover:.1%}")

    # Biểu đồ
    fig, ax = plt.subplots(figsize=(14, 7.5))
    for i, r in sc.iterrows():
        ax.plot([r["p10"] / 1e6, r["p90"] / 1e6], [i, i], color=COLORS["navy"], lw=6, alpha=0.35,
                solid_capstyle="round")
        ax.plot(r["median"] / 1e6, i, "o", color=COLORS["navy"], ms=11, zorder=3)
        ax.plot(r["budget"] / 1e6, i, "|", color=COLORS["red"], ms=26, mew=3, zorder=4)
        ax.plot(2.5 * r["budget"] / 1e6, i, "|", color=COLORS["gold"], ms=26, mew=3, zorder=4)
        ax.text(r["p90"] / 1e6 * 1.12, i,
                f"P(lỗ) {r['p_loss']:.0%} · P(lãi thật) {r['p_real_profit']:.0%} · P(≥5x) {r['p_hit5']:.0%}",
                va="center", fontsize=10.5)
    ax.set_xscale("log")
    ax.set_yticks(range(len(sc)))
    ax.set_yticklabels(sc["scenario"])
    ax.invert_yaxis()
    ax.set_xlim(sc["p10"].min() / 1e6 / 1.5, sc["p90"].max() / 1e6 * 12)
    ticks = [1, 3, 10, 30, 100, 300, 1000]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"${t}M" for t in ticks])
    ax.plot([], [], "o", color=COLORS["navy"], label="Dự báo trung vị")
    ax.plot([], [], color=COLORS["navy"], lw=6, alpha=0.35, label="Khoảng dự báo 80% (ngoài mẫu)")
    ax.plot([], [], "|", color=COLORS["red"], ms=14, mew=3, label="Budget (hòa vốn trên giấy)")
    ax.plot([], [], "|", color=COLORS["gold"], ms=14, mew=3, label="2.5 × budget (hòa vốn thật)")
    ax.legend(fontsize=10, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4)
    ax.set_xlabel("Doanh thu dự báo (USD 2001, thang log)")
    ax.set_title(f"Kể cả mô hình tốt nhất trước khi ra rạp: khoảng 80% rộng ~{np.exp(pooled_q[1] - pooled_q[0]):.0f} lần "
                 f"(phim budget thấp ~{width_by_tercile['Budget thấp']:.0f} lần, budget cao ~"
                 f"{width_by_tercile['Budget cao']:.0f} lần)", fontsize=13)
    save(fig, "e4_prediction_uncertainty.png")

    levels = {col: sorted(df[col].dropna().unique().tolist()) for col in CAT}
    explorer = {
        "coef": {k: float(v) for k, v in beta.items()}, "baselines": BASELINES, "levels": levels,
        "residuals": np.round(resid, 4).tolist(), "log_budget": np.round(lb_all, 4).tolist(),
        "local_half_width": LOCAL_HALF_WIDTH, "min_local": MIN_LOCAL, "year": 2001,
        "cv_r2": float(1 - (resid ** 2).sum() / ((df["log_revenue"] - df["log_revenue"].mean()) ** 2).sum()),
        "n": int(len(df)),
    }
    (EXTRA_OUT / "explorer_model.json").write_text(json.dumps(explorer), encoding="utf-8")
    print("[saved] explorer_model.json")
    record("e4_prediction", {
        "n": len(df), "cv_r2": explorer["cv_r2"], "pooled_80pct_multipliers": np.exp(pooled_q).tolist(),
        "pooled_80pct_width": float(np.exp(pooled_q[1] - pooled_q[0])), "width_by_budget_tercile": width_by_tercile,
        "local_interval_coverage": float(local_cover), "scenarios": rows,
    })


if __name__ == "__main__":
    main()
