# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e2_star_director_power.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Đánh giá tác động của thành tích quá khứ đạo diễn và ngôi sao (không rò rỉ
#            dữ liệu) đến doanh thu, tỷ lệ lỗ, độ phân tán rủi ro và R^2 ngoài mẫu.
# ==============================================================================
"""
EXTRA 2 — "Star power có làm giảm nỗi sợ phòng vé?" (De Vany & Walls 1999)

Đo "thành tích quá khứ" KHÔNG rò rỉ dữ liệu: với mỗi phim, chỉ nhìn các phim TRƯỚC đó
(phát hành sớm hơn) của cùng đạo diễn / diễn viên chính trong toàn bộ 3,831 phim Kaggle có gross
(kể cả phim thiếu budget). "Hit" = phim thuộc top 10% doanh thu thực (USD 2001) của dữ liệu.

Chỉ phân tích phim phát hành 1986–2001 để mỗi người có ít nhất 6 năm lịch sử quan sát
(dữ liệu bắt đầu từ 1980 nên sự nghiệp trước 1980 không nhìn thấy được).

Câu hỏi:
1. Phim có đạo diễn/diễn viên từng có hit: doanh thu, ROI, % lỗ khác gì?
2. Rủi ro (độ phân tán log(revenue/budget)) có giảm không? — câu hỏi chính của De Vany & Walls.
3. Thêm thành tích quá khứ vào mô hình tiền phát hành tăng R² ngoài mẫu bao nhiêu?
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from extra_config import BASE_CPI_YEAR, BRONZE_DIR, COLORS, CPI_U, SILVER_DIR, apply_style, record, save
from data_loader import load_main, _parse_release_month
from stats_utils import compare_two, cv_r2, design_matrix, ols

START_YEAR = 1986
BASELINES = {"genre_grp": "Comedy", "season": "Other", "mpaa": "R"}


# Nạp toàn bộ phim Kaggle có doanh thu, quy đổi doanh thu thực về USD 2001 và gắn cờ phim hit (top 10%).
def history_table():
    k = pd.read_parquet(SILVER_DIR / "silver_kaggle_movie.parquet")
    bronze = pd.read_parquet(BRONZE_DIR / "bronze_raw_kaggle_movies_dataset.parquet").reset_index(drop=True)
    k["released"] = bronze.loc[k["kaggle_key"].astype(int) - 1, "released"].values
    k["date"], _ = _parse_release_month(k["released"])
    k["date"] = k["date"].fillna(pd.to_datetime(k["year"].astype(str) + "-07-01"))
    k = k[k["gross"].notna() & (k["gross"] > 0)].copy()
    k["gross_real"] = k["gross"] * k["year"].map(lambda y: CPI_U[BASE_CPI_YEAR] / CPI_U[y])
    k["is_hit"] = k["gross_real"] >= k["gross_real"].quantile(0.9)
    return k[["kaggle_key", "tmdb_id", "name", "year", "date", "director", "star", "gross_real", "is_hit"]]


# Tính thành tích quá khứ (số phim trước đó, đã từng có hit chưa, trung vị doanh thu trước đó) cho từng đạo diễn hoặc diễn viên.
def prior_record(hist, person_col):
    """Với mỗi phim: số phim trước đó và có hit trước đó hay không (chỉ dùng phim phát hành sớm hơn)."""
    rows = []
    for person, g in hist.dropna(subset=[person_col]).groupby(person_col):
        g = g.sort_values("date")
        dates, hits = g["date"].to_numpy(), g["is_hit"].to_numpy()
        for i, (key, d) in enumerate(zip(g["kaggle_key"], dates)):
            earlier = dates < d
            rows.append((key, int(earlier.sum()), bool(hits[earlier].any()),
                         float(np.median(g["gross_real"].to_numpy()[earlier])) if earlier.any() else np.nan))
    return pd.DataFrame(rows, columns=["kaggle_key", f"{person_col}_prev_n", f"{person_col}_prev_hit",
                                       f"{person_col}_prev_median_gross"])


# Ghép lịch sử đạo diễn/ngôi sao vào tập 1986-2001, kiểm định tác động lên doanh thu/rủi ro/OLS CV, vẽ biểu đồ và lưu JSON.
def main():
    apply_style()
    hist = history_table()
    rec = prior_record(hist, "director").merge(prior_record(hist, "star"), on="kaggle_key", how="outer")
    rec = rec.merge(hist[["kaggle_key", "tmdb_id"]], on="kaggle_key")
    rec = rec.dropna(subset=["tmdb_id"]).sort_values("director_prev_n", ascending=False).drop_duplicates("tmdb_id")
    rec["movie_key"] = rec["tmdb_id"].astype("int64")

    fin = load_main().merge(rec.drop(columns=["kaggle_key", "tmdb_id"]), on="movie_key", how="left")
    fin = fin[fin["year"] >= START_YEAR].copy()
    for col in ("director_prev_hit", "star_prev_hit"):
        fin[col] = fin[col].fillna(False).astype(bool)
    fin["group"] = np.select(
        [fin["director_prev_hit"] & fin["star_prev_hit"], fin["director_prev_hit"], fin["star_prev_hit"]],
        ["Cả hai từng có hit", "Chỉ đạo diễn từng có hit", "Chỉ diễn viên từng có hit"], "Chưa ai có hit")
    order = ["Chưa ai có hit", "Chỉ diễn viên từng có hit", "Chỉ đạo diễn từng có hit", "Cả hai từng có hit"]
    print(f"Phim {START_YEAR}–2001: {len(fin):,} | hit threshold (USD 2001) = "
          f"${hist['gross_real'].quantile(0.9) / 1e6:.0f}M")

    summary = fin.groupby("group").agg(
        n=("roi", "size"), med_rev=("revenue_real", "median"), med_budget=("budget_real", "median"),
        med_roi=("roi", "median"), p_loss=("is_loss", "mean"), p_hit5=("is_hit_5x", "mean"),
        sd_lm=("log_multiple", "std")).reindex(order)
    print(summary.round(3).to_string())

    any_hit = fin["director_prev_hit"] | fin["star_prev_hit"]
    t_rev = compare_two(fin.loc[any_hit, "log_revenue"], fin.loc[~any_hit, "log_revenue"])
    t_mult = compare_two(fin.loc[any_hit, "log_multiple"], fin.loc[~any_hit, "log_multiple"])
    lev = stats.levene(fin.loc[any_hit, "log_multiple"], fin.loc[~any_hit, "log_multiple"], center="median")
    loss_tab = pd.crosstab(any_hit, fin["is_loss"])
    fisher = stats.fisher_exact(loss_tab)

    # Mô hình: thêm thành tích quá khứ vào mô hình tiền phát hành
    fin["genre_grp"] = np.where(fin.groupby("genre")["genre"].transform("size") >= 30, fin["genre"], "Other")
    m = fin.dropna(subset=["season", "mpaa", "runtime_min"]).copy()
    m["dir_hit"], m["star_hit"] = m["director_prev_hit"].astype(float), m["star_prev_hit"].astype(float)
    m["dir_experienced"] = (m["director_prev_n"].fillna(0) >= 2).astype(float)
    base_cols = (["log_budget", "year", "runtime_min"], ["genre_grp", "season", "mpaa"])
    X0 = design_matrix(m, *base_cols, BASELINES)
    X1 = design_matrix(m, base_cols[0] + ["dir_hit", "star_hit", "dir_experienced"], base_cols[1], BASELINES)
    r0, r1 = ols(m["log_revenue"], X0), ols(m["log_revenue"], X1)
    cv0, cv1 = cv_r2(m["log_revenue"], X0), cv_r2(m["log_revenue"], X1)
    coefs = r1["table"].loc[["dir_hit", "star_hit", "dir_experienced"]]
    print(f"\nWelch log revenue (có hit vs không): x{np.exp(t_rev['diff']):.2f} p={t_rev['welch_p']:.1e}")
    print(f"Welch log multiple: x{np.exp(t_mult['diff']):.2f} p={t_mult['welch_p']:.1e} | Levene p={lev.pvalue:.3f}")
    print(f"R² CV: {cv0:.3f} → {cv1:.3f} (+{cv1 - cv0:.3f})")
    print(coefs.assign(pct=(np.exp(coefs["coef"]) - 1) * 100).round(4).to_string())

    # Biểu đồ
    fig, axes = plt.subplots(1, 3, figsize=(21, 6.8), gridspec_kw={"width_ratios": [1.2, 1, 1]})
    data = [fin.loc[fin["group"] == g, "log_multiple"] / np.log(10) for g in order]
    vp = axes[0].violinplot(data, showextrema=False, widths=0.8)
    for body in vp["bodies"]:
        body.set_facecolor(COLORS["navy"])
        body.set_alpha(0.3)
    axes[0].boxplot(data, widths=0.22, patch_artist=True, showfliers=False,
                    boxprops=dict(facecolor=COLORS["navy"], alpha=0.7),
                    medianprops=dict(color=COLORS["gold"], linewidth=3))
    axes[0].axhline(0, color=COLORS["red"], lw=1.2, ls=":")
    axes[0].set_xticks(range(1, 5))
    axes[0].set_xticklabels([f"{g.replace(' từng có hit', chr(10) + 'từng có hit')}\n(n={summary.loc[g, 'n']})"
                             for g in order], fontsize=10)
    yt = np.array([-2, -1, 0, 1, 2])
    axes[0].set_yticks(yt)
    axes[0].set_yticklabels([f"{10.0 ** v:g}x" for v in yt])
    axes[0].set_ylim(-2.6, 2.3)
    axes[0].set_ylabel("Revenue / Budget (thang log)")
    axes[0].set_title("Hệ số thu hồi vốn theo thành tích quá khứ", fontsize=13)

    x = np.arange(4)
    axes[1].bar(x - 0.2, summary["p_loss"] * 100, width=0.38, color=COLORS["red"], label="% phim lỗ")
    axes[1].bar(x + 0.2, summary["p_hit5"] * 100, width=0.38, color=COLORS["blue"], label="% phim ROI ≥ 5")
    for i, (pl, ph) in enumerate(zip(summary["p_loss"], summary["p_hit5"])):
        axes[1].text(i - 0.2, pl * 100 + 1, f"{pl:.0%}", ha="center", fontsize=10)
        axes[1].text(i + 0.2, ph * 100 + 1, f"{ph:.0%}", ha="center", fontsize=10)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([g.replace(" từng có hit", "\ntừng có hit") for g in order], fontsize=10)
    axes[1].set_ylabel("% phim")
    axes[1].set_ylim(0, 60)
    axes[1].legend(fontsize=10, loc="upper right")
    axes[1].set_title(f"Có người từng có hit: % lỗ giảm (Fisher p = {fisher.pvalue:.1e})", fontsize=13)

    axes[2].bar(x, summary["sd_lm"], color=COLORS["gold"], width=0.6)
    for i, v in enumerate(summary["sd_lm"]):
        axes[2].text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=10)
    axes[2].set_xticks(x)
    axes[2].set_xticklabels([g.replace(" từng có hit", "\ntừng có hit") for g in order], fontsize=10)
    axes[2].set_ylabel("Độ lệch chuẩn log(revenue/budget)")
    axes[2].set_title(f"Rủi ro (độ phân tán) giảm: Levene p = {lev.pvalue:.1e}", fontsize=13)
    fig.suptitle(f"Star & director power — phim {START_YEAR}–2001; 'hit' = top 10% doanh thu thực; "
                 f"chỉ dùng phim TRƯỚC đó (không rò rỉ)", fontsize=15, y=1.03)
    save(fig, "e2_star_director_power.png")

    top_dirs = (fin[fin["director_prev_n"].fillna(0) >= 0].groupby("director")
                .agg(n=("roi", "size"), med_roi=("roi", "median"), p_loss=("is_loss", "mean"),
                     total_rev=("revenue_real", "sum")).query("n >= 5").sort_values("med_roi", ascending=False))
    record("e2_star_director", {
        "start_year": START_YEAR, "n": len(fin), "hit_threshold_real_musd": hist["gross_real"].quantile(0.9) / 1e6,
        "groups": summary.round(4).to_dict("index"),
        "any_hit_vs_none": {"revenue_ratio": np.exp(t_rev["diff"]), "revenue_p": t_rev["welch_p"],
                            "multiple_ratio": np.exp(t_mult["diff"]), "multiple_p": t_mult["welch_p"],
                            "levene_dispersion_p": lev.pvalue, "loss_odds_ratio": fisher.statistic,
                            "loss_fisher_p": fisher.pvalue},
        "cv_r2_base": cv0, "cv_r2_with_track_record": cv1, "r2_base": r0["r2"], "r2_with": r1["r2"],
        "coefficients_pct": {k: {"pct": (np.exp(v["coef"]) - 1) * 100, "p": v["p"],
                                 "ci95_pct": [(np.exp(v["ci_low"]) - 1) * 100, (np.exp(v["ci_high"]) - 1) * 100]}
                             for k, v in coefs.iterrows()},
        "directors_5plus_films_top_median_roi": top_dirs.head(8).round(3).reset_index().to_dict("records"),
        "directors_5plus_films_bottom_median_roi": top_dirs.tail(5).round(3).reset_index().to_dict("records"),
    })
    print("\nĐạo diễn ≥5 phim, ROI trung vị cao nhất:\n", top_dirs.head(8).round(2).to_string())


if __name__ == "__main__":
    main()
