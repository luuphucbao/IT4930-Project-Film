# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/12_revenue_drivers.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích các yếu tố quyết định doanh thu bằng hồi quy OLS HC3 và 5-fold CV,
#            tách bạch đóng góp của thông tin tiền phát hành với thông tin hậu phát hành.
# ==============================================================================
"""
P03 - 12: Yếu tố nào quyết định doanh thu? (Q6 important factors, Q8 best function, Q11 multivariate)

OLS log(revenue) ~ log(budget) + năm + thời lượng + thể loại + mùa + MPAA (sai số HC3).
- Chỉ dùng biến biết TRƯỚC khi phát hành → đo "trần" giải thích của thông tin tiền phát hành.
- Độ quan trọng: R² khi đứng một mình và R² riêng phần (R² giảm khi bỏ khối đó khỏi mô hình đầy đủ).
- R² ngoài mẫu: 5-fold cross-validation.
- So sánh: thêm biến SAU phát hành (điểm IMDb, số vote, Oscar) → phần R² tăng thêm chính là
  thông tin chỉ có sau khi phim ra rạp (rò rỉ dữ liệu nếu đưa vào mô hình dự báo P04).
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import COLORS, OUTPUT_DIR, apply_style, record_findings, save_fig
from data_loader import load_main
from stats_utils import cv_r2, design_matrix, ols

BLOCKS = {
    "Budget (log)": (["log_budget"], []),
    "Thể loại": ([], ["genre_grp"]),
    "Thời lượng": (["runtime_min"], []),
    "Mùa phát hành": ([], ["season"]),
    "MPAA": ([], ["mpaa"]),
    "Năm": (["year"], []),
}
POST_RELEASE = ["imdb_score", "log_votes", "oscar"]
BASELINES = {"genre_grp": "Comedy", "season": "Other", "mpaa": "R"}


# Dựng ma trận thiết kế hồi quy từ danh sách các khối biến tiền phát hành và biến bổ sung (nếu có).
def build_X(df, blocks, extra=()):
    num = [c for b in blocks for c in BLOCKS[b][0]] + list(extra)
    cat = [c for b in blocks for c in BLOCKS[b][1]]
    return design_matrix(df, num, cat, BASELINES)


# Ước lượng độ quan trọng từng khối yếu tố, so sánh R^2 trước/sau phát hành, vẽ 3 biểu đồ và xuất CSV/JSON hệ số.
def main():
    apply_style()
    fin = load_main()
    fin["genre_grp"] = np.where(fin.groupby("genre")["genre"].transform("size") >= 30, fin["genre"], "Other")
    pre_df = fin.dropna(subset=["season", "mpaa", "runtime_min"]).copy()
    post_df = pre_df.dropna(subset=["imdb_score"]).copy()
    post_df["log_votes"] = np.log1p(post_df["imdb_votes_k"])
    post_df["oscar"] = post_df["is_oscar_winner"].astype(float)

    y_pre = pre_df["log_revenue"]
    full = ols(y_pre, build_X(pre_df, BLOCKS))
    full_cv = cv_r2(y_pre, build_X(pre_df, BLOCKS))
    importance = pd.DataFrame({
        "alone": {b: ols(y_pre, build_X(pre_df, [b]))["r2"] for b in BLOCKS},
        "unique": {b: full["r2"] - ols(y_pre, build_X(pre_df, [x for x in BLOCKS if x != b]))["r2"] for b in BLOCKS},
    }).sort_values("alone")

    y_post = post_df["log_revenue"]
    post = ols(y_post, build_X(post_df, BLOCKS, POST_RELEASE))
    post_cv = cv_r2(y_post, build_X(post_df, BLOCKS, POST_RELEASE))
    full_on_post = cv_r2(y_post, build_X(post_df, BLOCKS))
    df = post_df

    print(f"n_pre = {full['n']:,} | n_post = {post['n']:,} | "
          f"R² tiền phát hành = {full['r2']:.3f} (CV {full_cv:.3f}) | "
          f"+ hậu phát hành = {post['r2']:.3f} (CV {post_cv:.3f})")
    print(importance.round(4).to_string())

    # Biểu đồ 27: độ quan trọng
    fig, ax = plt.subplots(figsize=(12, 6.5))
    yy = np.arange(len(importance))
    ax.barh(yy + 0.2, importance["alone"] * 100, height=0.38, color=COLORS["navy"], label="R² khi đứng một mình")
    ax.barh(yy - 0.2, importance["unique"] * 100, height=0.38, color=COLORS["gold"],
            label="R² riêng phần (mất đi khi bỏ khỏi mô hình đầy đủ)")
    for i, (a, u) in enumerate(importance.itertuples(index=False)):
        ax.text(a * 100 + 0.3, i + 0.2, f"{a:.1%}", va="center", fontsize=10)
        ax.text(u * 100 + 0.3, i - 0.2, f"{u:.1%}", va="center", fontsize=10)
    ax.set_yticks(yy)
    ax.set_yticklabels(importance.index)
    ax.set_xlabel("% biến thiên của log(revenue) được giải thích")
    ax.set_title(f"Budget áp đảo mọi yếu tố tiền phát hành (mô hình đầy đủ R² = {full['r2']:.1%})")
    ax.legend(fontsize=10, loc="lower right")
    save_fig(fig, "12_driver_importance.png")

    # Biểu đồ 28: trước vs sau phát hành
    pre_r2, add_r2 = full_on_post, post_cv - full_on_post
    parts = [(pre_r2, COLORS["navy"], f"Biết TRƯỚC khi ra rạp\n{pre_r2:.0%}"),
             (add_r2, COLORS["gold"], f"Chỉ biết SAU khi ra rạp\n(điểm IMDb, số vote, Oscar)\n+{add_r2:.0%}"),
             (1 - post_cv, COLORS["slate"], f"Chưa giải thích được\n{1 - post_cv:.0%}")]
    fig, ax = plt.subplots(figsize=(14, 3.6))
    left = 0
    for val, color, label in parts:
        ax.barh(0, val * 100, left=left * 100, color=color, height=0.55, edgecolor="white", linewidth=2)
        ax.text((left + val / 2) * 100, 0, label, ha="center", va="center", fontsize=11,
                color="white" if color != COLORS["slate"] else COLORS["ink"], fontweight="bold")
        left += val
    ax.set_xlim(0, 100)
    ax.set_yticks([])
    ax.set_xlabel("% biến thiên của log(revenue), R² ngoài mẫu (5-fold CV)")
    ax.spines["left"].set_visible(False)
    ax.set_title("\"Nobody knows anything\": thông tin trước khi ra rạp chỉ giải thích khoảng 1/3 doanh thu")
    save_fig(fig, "12_variance_explained.png")

    # Biểu đồ 29: hệ số (tác động %)
    tab = full["table"].drop(index=["const"])
    elasticity = tab.loc["log_budget"]
    labels = {"runtime_min": "Thời lượng +10 phút", "year": "Năm +1"}
    effects = []
    for name, r in tab.drop(index="log_budget").iterrows():
        scale = 10 if name == "runtime_min" else 1
        pretty = labels.get(name, name.replace("genre_grp", "Thể loại").replace("season", "Mùa")
                            .replace("mpaa", "MPAA").replace("[", ": ").replace("]", ""))
        effects.append((pretty, *[(np.exp(r[c] * scale) - 1) * 100 for c in ("coef", "ci_low", "ci_high")], r["p"]))
    eff = pd.DataFrame(effects, columns=["term", "est", "lo", "hi", "p"]).sort_values("est")
    fig, ax = plt.subplots(figsize=(12, 9))
    for i, r in enumerate(eff.itertuples(index=False)):
        color = COLORS["navy"] if r.p < 0.05 else COLORS["slate"]
        ax.errorbar(r.est, i, xerr=[[r.est - r.lo], [r.hi - r.est]], fmt="o", color=color, ecolor=color,
                    elinewidth=2, capsize=4, markersize=7)
    ax.axvline(0, color=COLORS["red"], ls=":", lw=1.5)
    ax.set_yticks(range(len(eff)))
    ax.set_yticklabels(eff["term"])
    ax.set_xlabel("% thay đổi doanh thu khi các yếu tố khác giữ nguyên (95% CI)")
    ax.set_title(f"Tác động riêng khi CÙNG budget (độ co giãn budget = {elasticity['coef']:.2f}: budget +10% → "
                 f"revenue +{(1.1 ** elasticity['coef'] - 1) * 100:.0f}%)\nđậm = p < 0.05; mốc so sánh: Comedy, "
                 f"mùa thường, R-rated", fontsize=13)
    save_fig(fig, "12_coefficients.png")

    tab.assign(pct_effect=(np.exp(tab["coef"]) - 1) * 100).to_csv(OUTPUT_DIR / "revenue_driver_coefficients.csv")
    print("[saved] revenue_driver_coefficients.csv")
    record_findings("12_revenue_drivers", {
        "n_pre": full["n"], "n_post": post["n"],
        "pre_release_r2": full["r2"], "pre_release_cv_r2": full_cv,
        "with_post_release_r2": post["r2"], "with_post_release_cv_r2": post_cv,
        "importance_alone": importance["alone"].to_dict(), "importance_unique": importance["unique"].to_dict(),
        "budget_elasticity": elasticity["coef"],
        "budget_elasticity_ci95": [elasticity["ci_low"], elasticity["ci_high"]],
        "effects_pct": eff.set_index("term")[["est", "lo", "hi", "p"]].round(4).to_dict("index"),
        "post_release_features": POST_RELEASE,
    })


if __name__ == "__main__":
    main()
