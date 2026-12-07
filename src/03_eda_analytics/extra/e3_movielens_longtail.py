# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e3_movielens_longtail.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích phân phối đuôi dài trên 32 triệu lượt đánh giá MovieLens, đối chiếu
#            điểm IMDb với MovieLens và nhận diện nhóm phim "cult" cùng "hit bị lãng quên".
# ==============================================================================
"""
EXTRA 3 — Đuôi dài trong 32 triệu lượt đánh giá MovieLens + phim "cult"

1. Luật lũy thừa của mức độ chú ý: số lượt đánh giá mỗi phim (84k phim) và mỗi người dùng (201k người).
   Dữ liệu đếm → dùng xấp xỉ liên tục với xmin >= 10 (Clauset 2009, mục 3.1).
   MovieLens chỉ giữ người dùng có >= 20 lượt đánh giá → phân phối người dùng bị cắt dưới.
2. Q7 trên tập chính: điểm IMDb (Kaggle) vs điểm trung bình MovieLens (x2 để về thang 10).
3. Phim "cult" vs "hit bị lãng quên": so mức độ được xem lâu dài trên MovieLens với doanh thu rạp.
   Phần dư dương lớn = khán giả nhắc tới nhiều hơn hẳn mức doanh thu dự đoán.
   Loại 23 phim bị P01 nối nhầm tmdb_id (er_audit.py): ratings của chúng thuộc về phim khác.
"""
import duckdb
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from extra_config import COLORS, GOLD_DIR, apply_style, money_tick, record, save
from data_loader import load_main
from er_audit import title_check
from stats_utils import compare_tail_models, design_matrix, fit_powerlaw, ols, powerlaw_gof_pvalue

N_BOOT = 200
XMIN_FLOOR = 10


# Ước lượng luật lũy thừa (có ngưỡng dưới xmin_floor), tính bootstrap GoF và kiểm định Vuong cho dữ liệu đếm lượt đánh giá.
def fit_counts(x, name):
    f = fit_powerlaw(x, xmin_floor=XMIN_FLOOR)
    f["gof_p"] = powerlaw_gof_pvalue(x, f, n_boot=N_BOOT, xmin_floor=XMIN_FLOOR)
    f.update(compare_tail_models(x, f))
    print(f"  {name}: α = {f['alpha']:.2f} ± {f['alpha_se']:.2f}, xmin = {f['xmin']:.0f}, tail {f['n_tail']:,} "
          f"({f['tail_share']:.1%}), GoF p = {f['gof_p']:.2f}, LR vs lognormal R = {f['pl_vs_lognormal']['R']:.1f} "
          f"(p = {f['pl_vs_lognormal']['p']:.3f})")
    return f


# Vẽ đường CCDF thực nghiệm (lấy mẫu thưa nếu mảng lớn) cùng đường khớp luật lũy thừa trên đồ thị log-log.
def ccdf(ax, x, f, color, label):
    xs = np.sort(x)
    p = 1 - np.arange(len(xs)) / len(xs)
    step = max(1, len(xs) // 4000)
    ax.loglog(xs[::step], p[::step], "o", ms=2.5, alpha=0.35, color=color, label=label)
    grid = np.logspace(np.log10(f["xmin"]), np.log10(xs.max()), 100)
    ax.loglog(grid, f["tail_share"] * (grid / f["xmin"]) ** (1 - f["alpha"]), color=color, lw=2.5, ls="--",
              label=f"Power-law α = {f['alpha']:.2f} (xmin = {f['xmin']:.0f})")


# Tổng hợp 32M lượt đánh giá MovieLens bằng DuckDB, phân tích đuôi dài, đối chiếu điểm IMDb, tìm phim cult/lãng quên và lưu biểu đồ/JSON.
def main():
    apply_style()
    con = duckdb.connect()
    src = (GOLD_DIR / "fact_movie_ratings.parquet").as_posix()
    per_movie = con.execute(f"""SELECT movielens_movie_id, any_value(movie_key) AS movie_key, count(*) AS n,
                                       avg(rating) AS mean_rating
                                FROM '{src}' GROUP BY movielens_movie_id""").df()
    per_user = con.execute(f"SELECT user_key, count(*) AS n FROM '{src}' GROUP BY user_key").df()
    total = int(per_movie["n"].sum())
    print(f"{total:,} ratings | {len(per_movie):,} phim | {len(per_user):,} người dùng")

    f_movie = fit_counts(per_movie["n"].to_numpy(float), "Lượt đánh giá / phim")
    f_user = fit_counts(per_user["n"].to_numpy(float), "Lượt đánh giá / người dùng")
    top1_movies = per_movie["n"].nlargest(int(len(per_movie) * 0.01)).sum() / total
    top1_users = per_user["n"].nlargest(int(len(per_user) * 0.01)).sum() / total
    half_movies = (per_movie["n"].sort_values(ascending=False).cumsum() <= total / 2).sum() + 1

    # Ghép với tập chính
    fin = load_main().merge(per_movie.dropna(subset=["movie_key"]).astype({"movie_key": "int64"})
                            .sort_values("n", ascending=False).drop_duplicates("movie_key"),
                            on="movie_key", how="left")
    suspects = set(title_check(load_main()).query("er_suspect")["movie_key"])
    fin = fin[fin["n"].notna() & fin["imdb_score"].notna() & ~fin["movie_key"].isin(suspects)].copy()
    ml10 = fin["mean_rating"] * 2
    diff = ml10 - fin["imdb_score"]
    rho = stats.spearmanr(fin["imdb_score"], ml10).statistic
    bias, sd = diff.mean(), diff.std(ddof=1)

    fin["log_n"] = np.log(fin["n"])
    fit = ols(fin["log_n"], design_matrix(fin, ["log_revenue", "year"]))
    fin["resid"] = fin["log_n"] - fit["table"]["coef"]["const"] - fit["table"]["coef"]["log_revenue"] * fin["log_revenue"] \
        - fit["table"]["coef"]["year"] * fin["year"]
    eligible = fin[fin["n"] >= 500]
    cult = eligible.nlargest(10, "resid")
    forgotten = fin[fin["revenue_real"] >= 100e6].nsmallest(10, "resid")

    # Biểu đồ
    fig, axes = plt.subplots(1, 3, figsize=(22, 7))
    ccdf(axes[0], per_movie["n"].to_numpy(float), f_movie, COLORS["navy"], f"Mỗi phim ({len(per_movie):,})")
    ccdf(axes[0], per_user["n"].to_numpy(float), f_user, COLORS["gold"], f"Mỗi người dùng ({len(per_user):,})")
    axes[0].set_xlabel("Số lượt đánh giá (thang log)")
    axes[0].set_ylabel("P(X ≥ x)")
    axes[0].set_title(f"Đuôi dài: 1% phim nhận {top1_movies:.0%} lượt đánh giá;\n"
                      f"{half_movies:,} phim ({half_movies / len(per_movie):.1%}) chiếm một nửa", fontsize=13)
    axes[0].legend(fontsize=9.5, loc="lower left")

    axes[1].scatter(fin["imdb_score"], ml10, s=8, alpha=0.3, color=COLORS["navy"], edgecolors="none")
    lims = [1.5, 9.5]
    axes[1].plot(lims, lims, color=COLORS["gray"], ls=":", lw=1.5, label="Hai nguồn bằng nhau")
    axes[1].plot(lims, [l + bias for l in lims], color=COLORS["red"], lw=2, label=f"Độ lệch TB = {bias:+.2f} điểm")
    axes[1].set_xlim(lims)
    axes[1].set_ylim(lims)
    axes[1].set_xlabel("Điểm IMDb (Kaggle)")
    axes[1].set_ylabel("Điểm trung bình MovieLens × 2")
    axes[1].set_title(f"Q7 trên tập chính (n = {len(fin):,}): Spearman ρ = {rho:.2f}\n"
                      f"giới hạn đồng thuận 95%: [{bias - 1.96 * sd:.2f}, {bias + 1.96 * sd:.2f}]", fontsize=13)
    axes[1].legend(fontsize=10, loc="upper left")

    ax = axes[2]
    ax.scatter(np.log10(fin["revenue_real"]), np.log10(fin["n"]), s=8, alpha=0.25, color=COLORS["slate"],
               edgecolors="none")
    ax.scatter(np.log10(cult["revenue_real"]), np.log10(cult["n"]), s=45, color=COLORS["blue"],
               label="Cult: được xem/nhắc nhiều hơn hẳn doanh thu")
    ax.scatter(np.log10(forgotten["revenue_real"]), np.log10(forgotten["n"]), s=45, color=COLORS["red"], marker="s",
               label="Hit bị lãng quên: doanh thu ≥ $100M, ít được xem lại")
    offsets = {"The Shawshank": (8, 2, "left"), "Blade Runner": (8, -4, "left"), "Reservoir Dogs": (-8, 4, "right"),
               "This Is Spinal": (8, 0, "left"), "Heathers": (8, -12, "left"), "The Boondock": (0, 9, "center")}
    for _, r in cult[cult["n"] >= 10_000].iterrows():
        dx, dy, ha = next((v for k, v in offsets.items() if r["title"].startswith(k)), (8, 0, "left"))
        ax.annotate(f"{r['title'][:26]} ({r['year']})", xy=(np.log10(r["revenue_real"]), np.log10(r["n"])),
                    xytext=(dx, dy), textcoords="offset points", ha=ha, fontsize=8.5, color=COLORS["blue"])
    ax.text(0.98, 0.16, "Hit bị lãng quên:\n" + "\n".join(f"{t[:28]} ({y})" for t, y in
                                                    zip(forgotten["title"].head(6), forgotten["year"].head(6))),
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5, color=COLORS["red"])
    for axis in ("x", "y"):
        ticks = getattr(ax, f"get_{axis}ticks")()
        getattr(ax, f"set_{axis}ticks")(ticks)
        labels = [money_tick(10 ** t / 1e6) if axis == "x" else money_tick(10 ** t) for t in ticks]
        getattr(ax, f"set_{axis}ticklabels")(labels)
    ax.set_xlabel("Doanh thu rạp (triệu USD giá 2001, thang log)")
    ax.set_ylabel("Số lượt đánh giá MovieLens (thang log)")
    ax.set_title(f"Doanh thu rạp vs mức độ được xem lâu dài (ρ = "
                 f"{stats.spearmanr(fin['revenue_real'], fin['n']).statistic:.2f})", fontsize=13)
    ax.legend(fontsize=9, loc="lower left")
    fig.suptitle(f"MovieLens 32M: {total:,} lượt đánh giá — đuôi dài của sự chú ý và đời sống sau rạp chiếu",
                 fontsize=15, y=1.03)
    save(fig, "e3_movielens_longtail.png")

    # Chuẩn hóa các giá trị số lồng trong từ điển kết quả power-law sang kiểu float chuẩn để xuất JSON.
    def clean(f):
        return {k: (v if not isinstance(v, dict) else {kk: float(vv) for kk, vv in v.items()}) for k, v in f.items()}

    record("e3_movielens", {
        "total_ratings": total, "n_movies": len(per_movie), "n_users": len(per_user),
        "per_movie_powerlaw": clean(f_movie), "per_user_powerlaw": clean(f_user),
        "top1pct_movies_share": top1_movies, "top1pct_users_share": top1_users,
        "movies_for_half_of_ratings": int(half_movies),
        "main_cohort_matched": len(fin), "excluded_er_suspects": len(suspects), "spearman_imdb_vs_movielens": rho,
        "movielens_x2_minus_imdb_bias": bias, "limits_of_agreement": [bias - 1.96 * sd, bias + 1.96 * sd],
        "spearman_revenue_vs_n_ratings": stats.spearmanr(fin["revenue_real"], fin["n"]).statistic,
        "log_n_on_log_revenue_coef": fit["table"].loc["log_revenue", "coef"], "log_n_r2": fit["r2"],
        "cult": cult[["title", "year", "revenue_real", "n", "mean_rating"]].round(3).to_dict("records"),
        "forgotten_hits": forgotten[["title", "year", "revenue_real", "n", "mean_rating"]].round(3).to_dict("records"),
    })
    print(f"  top 1% phim → {top1_movies:.1%} ratings | top 1% người dùng → {top1_users:.1%} | "
          f"{half_movies:,} phim chiếm 50%")
    print(f"  IMDb vs MovieLens×2: ρ = {rho:.3f}, lệch {bias:+.2f}, LoA [{bias - 1.96 * sd:.2f}, {bias + 1.96 * sd:.2f}]")
    print("  Cult:", cult[["title", "year", "revenue_real", "n"]].assign(revenue_real=lambda d: d.revenue_real / 1e6)
          .round(1).to_string(index=False))
    print("  Forgotten:", forgotten[["title", "year", "revenue_real", "n"]]
          .assign(revenue_real=lambda d: d.revenue_real / 1e6).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
