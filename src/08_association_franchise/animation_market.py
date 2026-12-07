# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/animation_market.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Phân tích thống kê và trực quan hóa thị trường phim hoạt hình 1995–2025 so với phim người đóng (theo thời kỳ, hãng, ROI/IMDb, hậu COVID và giả thuyết H1).
# ==============================================================================
"""THỬ NGHIỆM: thị trường phim hoạt hình 1995-2025 so với phim người đóng (mẫu TMDB + điểm IMDb).

Không thuộc bảng bàn giao cho P09/P10: p08_animated_benchmarks và p08_franchise_metrics vẫn dùng điểm
MovieLens. Cần chạy fetch_tmdb.py trước (cần TMDB_API_TOKEN trong .env).

Chạy từ thư mục gốc repo:
    python -m src.08_association_franchise.fetch_tmdb
    python -m src.08_association_franchise.fetch_tmdb --theatrical
    python -m src.08_association_franchise.fetch_tmdb --release-info
    python -m src.08_association_franchise.animation_market                       # mẫu chiếu rạp (dùng trong chương)
    python -m src.08_association_franchise.animation_market --sample votes        # mẫu theo số vote (thăm dò)

Chuẩn bị dữ liệu: chỉ giữ phim có kinh phí và doanh thu (>= MIN_MONEY_USD, bỏ các giá trị nhập sai kiểu
"budget = 5"), quy về USD thực 2024 theo CPI-U; điểm IMDb lấy qua imdb_id, chỉ phim có >= MIN_IMDB_VOTES vote.
Bốn phân tích:
  A. theo thời kỳ 5 năm: doanh thu, kinh phí, tỉ số doanh thu/kinh phí của hai nhóm; xu hướng theo năm;
  B. nhà sản xuất (chỉ phim hoạt hình): Kruskal-Wallis + epsilon^2, hồi quy doanh thu và điểm IMDb;
  C. ROI và điểm IMDb: Spearman, riêng từng nhóm;
  D. phần tiếp theo: hệ số trong hồi quy ở B;
  H1. (chỉ mẫu chiếu rạp, cần fetch_tmdb --release-info) phim hoạt hình sinh lời không kém phim người đóng nhờ
     khán giả gia đình và phát hành ra nhiều nước: hệ số "hoạt hình" trong hồi quy log doanh thu theo log kinh
     phí có nhỏ đi khi thêm chứng nhận độ tuổi (Mỹ) và số nước chiếu rạp không;
  E. COVID và phục hồi: so sánh 2015-2019 / 2020-2021 / 2022-2025, tỉ lệ phục hồi của từng nhóm, hồi quy có
     tương tác nhóm x giai đoạn (đã tính kinh phí), tỉ lệ phim có kinh phí nhưng không có doanh thu phòng vé.
Tương quan và hệ số hồi quy chỉ mô tả, không phải quan hệ nhân quả. Không dự báo.

Kết quả: artifacts/animation_market/animation_market.json, films.parquet, figures/exp_*.png
(hình được chép sang docs/08_p08/figures/).
"""
import argparse
import json

import numpy as np
import pandas as pd
from scipy import stats

from .config import (ANIMATION_MARKET_DIR, ANIMATION_MARKET_THEATRICAL_DIR, IMDB_RATINGS_PATH,
                     MAX_YEAR_MARKET, MIN_IMDB_VOTES, MIN_MONEY_USD, MIN_YEAR_MARKET, SEED, TMDB_MARKET_DIR,
                     TMDB_THEATRICAL_DIR)
from .franchise_dynamics import to_real_usd

N_BOOT = 2000
MIN_STUDIO_FILMS = 5           # hãng ít phim hơn được gộp vào "Khác" khi kiểm định và hồi quy
BIG_BUDGET_REAL_USD = 20e6     # kiểm tra độ vững: chỉ phim kinh phí thực >= 20 triệu USD 2024
OTHER_STUDIO = "Khác"
COVID_YEARS = (2020, 2021)
PERIODS = [(1995, 1999), (2000, 2004), (2005, 2009), (2010, 2014), (2015, 2019), (2020, 2025)]
# Giai đoạn cho phân tích COVID (mốc so sánh: 2015-2019)
ERAS = [("1995–2014", 1995, 2014), ("2015–2019", 2015, 2019), ("2020–2021", 2020, 2021), ("2022–2025", 2022, 2025)]
ERA_REFERENCE = "2015–2019"
SAMPLES = {
    "votes": {"films": TMDB_MARKET_DIR / "tmdb_films.parquet", "meta": TMDB_MARKET_DIR / "fetch_meta.json",
              "out": ANIMATION_MARKET_DIR, "docs_figures": False,
              "description": "mỗi năm 40 phim nhiều vote nhất mỗi nhóm"},
    "theatrical": {"films": TMDB_THEATRICAL_DIR / "tmdb_films.parquet",
                   "meta": TMDB_THEATRICAL_DIR / "fetch_meta.json",
                   "release_info": TMDB_THEATRICAL_DIR / "release_info.parquet",
                   "out": ANIMATION_MARKET_THEATRICAL_DIR, "docs_figures": True,
                   "description": "phim chiếu rạp có doanh thu >= 1 triệu USD; hoạt hình lấy hết, "
                                  "người đóng chọn ngẫu nhiên 80 phim mỗi năm"},
}

# Gán hãng theo tên trong production_companies của TMDB, xét theo đúng thứ tự (luật đầu tiên khớp thắng).
# Ghibli trước Disney (Disney phát hành một số phim Ghibli), Pixar trước Disney, Aardman trước DreamWorks
# (Chicken Run có cả hai).
STUDIO_RULES = [
    ("Studio Ghibli", ["studio ghibli"]),
    ("Pixar", ["pixar"]),
    ("Aardman", ["aardman"]),
    ("Laika", ["laika"]),
    ("Illumination", ["illumination"]),
    ("Blue Sky", ["blue sky studios"]),
    ("DreamWorks", ["dreamworks", "pacific data images"]),
    ("Sony Animation", ["sony pictures animation"]),
    ("Disney", ["walt disney", "disneytoon"]),
    ("Warner Bros.", ["warner bros", "warner animation"]),
]
JAPAN_OTHER = "Anime Nhật khác"


# Gán tên hãng sản xuất chính cho phim hoạt hình theo bảng luật ưu tiên STUDIO_RULES hoặc phân loại Anime Nhật khác/Khác.
def studio_of(companies, original_language=None):
    """Tên hãng của một phim hoạt hình từ chuỗi 'Hãng A|Hãng B'. Phim tiếng Nhật không khớp luật nào
    thì là 'Anime Nhật khác'; còn lại là 'Khác'."""
    names = (companies or "").lower()
    for studio, keys in STUDIO_RULES:
        if any(k in names for k in keys):
            return studio
    return JAPAN_OTHER if original_language == "ja" else OTHER_STUDIO


# Ánh xạ năm phát hành sang nhãn thời kỳ 5 năm (giai đoạn cuối 2020–2025 dài 6 năm).
def period_of(year):
    """Nhãn thời kỳ 5 năm ('1995–1999', ...); 2020-2025 gộp thành một thời kỳ 6 năm. Ngoài khoảng -> None."""
    for start, end in PERIODS:
        if start <= year <= end:
            return f"{start}–{end}"
    return None


# Ánh xạ năm phát hành sang nhãn giai đoạn phân tích COVID (1995–2014, 2015–2019, 2020–2021, 2022–2025).
def era_of(year):
    """Giai đoạn cho phân tích COVID: '1995–2014', '2015–2019', '2020–2021', '2022–2025'; ngoài khoảng -> None."""
    for label, start, end in ERAS:
        if start <= year <= end:
            return label
    return None


# Chạy kiểm định phi tham số Kruskal-Wallis cho các nhóm và tính kích thước hiệu ứng epsilon bình phương.
def kruskal_epsilon2(groups):
    """Kruskal-Wallis cho các nhóm (list các mảng). Trả về H, p, epsilon^2 = (H - k + 1) / (n - k)."""
    groups = [np.asarray(g, dtype=float) for g in groups if len(g) > 0]
    k, n = len(groups), sum(len(g) for g in groups)
    h, p = stats.kruskal(*groups)
    return {"H": float(h), "p": float(p), "epsilon2": float((h - k + 1) / (n - k)), "k": k, "n": n}


# Ước lượng hồi quy tuyến tính bình phương tối thiểu (OLS) và trả về vector hệ số beta cùng hệ số xác định R^2.
def ols(x, y):
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    resid = y - x @ beta
    r2 = 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
    return beta, r2


# Ước lượng OLS kèm khoảng tin cậy 95% bằng bootstrap lấy mẫu lại các quan sát theo phương pháp phân vị.
def ols_bootstrap(x, y, names, n_boot=N_BOOT, seed=SEED):
    """OLS kèm khoảng tin cậy 95% bootstrap (lấy lại các dòng, percentile). x đã có cột hằng số."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    beta, r2 = ols(x, y)
    rng = np.random.default_rng(seed)
    boots = np.empty((n_boot, x.shape[1]))
    for b in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        boots[b] = np.linalg.lstsq(x[idx], y[idx], rcond=None)[0]
    low, high = np.nanpercentile(boots, [2.5, 97.5], axis=0)
    coefs = {name: {"coef": float(c), "ci95": [float(lo), float(hi)]}
             for name, c, lo, hi in zip(names, beta, low, high)}
    return {"n": int(len(y)), "r2": float(r2), "coefs": coefs}


# Dựng ma trận thiết kế hồi quy gồm cột hằng số, các biến số liên tục và các biến giả hãng theo mốc reference.
def design(df, numeric, studio_col=None, reference=OTHER_STUDIO):
    """Ma trận thiết kế: hằng số + các cột số + biến giả cho hãng (mốc so sánh: `reference`)."""
    parts = [pd.Series(1.0, index=df.index, name="const")] + [df[c].astype(float) for c in numeric]
    if studio_col:
        dummies = pd.get_dummies(df[studio_col], dtype=float)
        parts += [dummies[c] for c in sorted(dummies.columns) if c != reference]
    x = pd.concat(parts, axis=1)
    return x.to_numpy(), list(x.columns)


# Tính chênh lệch trung vị giữa hai mẫu a và b kèm khoảng tin cậy 95% bootstrap lấy mẫu lại độc lập trong từng nhóm.
def bootstrap_median_diff(a, b, n_boot=N_BOOT, seed=SEED):
    """median(a) - median(b) kèm khoảng tin cậy 95% bootstrap (lấy lại trong từng nhóm)."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    rng = np.random.default_rng(seed)
    diffs = [np.median(rng.choice(a, len(a))) - np.median(rng.choice(b, len(b))) for _ in range(n_boot)]
    low, high = np.percentile(diffs, [2.5, 97.5])
    return float(np.median(a) - np.median(b)), [float(low), float(high)]


# Tổng hợp số phim, doanh thu/kinh phí thực trung vị, tỷ số doanh thu/kinh phí và tỷ lệ lỗ theo từng cặp (nhóm, thời kỳ).
def period_summary(films):
    """Mỗi (nhóm, thời kỳ): số phim, trung vị doanh thu/kinh phí thực, trung vị tỉ số, tỉ lệ lỗ.
    `films` cần cột group, period, revenue_real, budget_real, ratio."""
    return (films.groupby(["group", "period"])
            .agg(n_films=("ratio", "size"),
                 median_revenue_real=("revenue_real", "median"),
                 median_budget_real=("budget_real", "median"),
                 median_ratio=("ratio", "median"),
                 share_revenue_below_budget=("ratio", lambda r: float((r < 1).mean())))
            .reset_index())


# ---------------------------------------------------------------------------
# Chuẩn bị dữ liệu
# ---------------------------------------------------------------------------

# Đánh dấu các phim phần tiếp theo là phim thuộc một collection TMDB và có ngày phát hành sau phim sớm nhất cùng collection.
def mark_sequels(films):
    """Phần tiếp theo = thuộc một collection của TMDB và không phải phim ra sớm nhất của collection đó
    trong mẫu (mẫu bắt đầu từ 1995 nên phần tiếp theo của phim trước 1995 bị tính là phim đầu)."""
    first = films.groupby("collection_id")["release_date"].transform("min")
    return films["collection_id"].notna() & (films["release_date"] > first)


# Nạp dữ liệu phim TMDB, ghép thông tin phát hành và điểm IMDb, quy đổi USD thực CPI-U và gắn nhãn hãng/thời kỳ/sequel.
def load_films(path=SAMPLES["votes"]["films"], release_info=None):
    films = pd.read_parquet(path)
    if release_info is not None and release_info.exists():
        films = films.merge(pd.read_parquet(release_info), on="tmdb_id", how="left")
    films = films[films["discover_year"].between(MIN_YEAR_MARKET, MAX_YEAR_MARKET)].copy()
    films["year"] = films["discover_year"].astype(int)
    films["period"] = films["year"].map(period_of)
    films["era"] = films["year"].map(era_of)
    films["release_date"] = pd.to_datetime(films["release_date"], errors="coerce")
    films["is_sequel"] = mark_sequels(films)
    films["has_money"] = (films["budget"] >= MIN_MONEY_USD) & (films["revenue"] >= MIN_MONEY_USD)
    # có kinh phí nhưng không có doanh thu phòng vé: thường là phim không ra rạp (phát hành trực tuyến)
    films["budget_no_box_office"] = (films["budget"] >= MIN_MONEY_USD) & (films["revenue"] < MIN_MONEY_USD)
    films["budget_real"] = to_real_usd(films["budget"].astype(float), films["year"])
    films["revenue_real"] = to_real_usd(films["revenue"].astype(float), films["year"])
    films["ratio"] = films["revenue"] / films["budget"]
    films.loc[~films["has_money"], ["budget_real", "revenue_real", "ratio"]] = np.nan
    films["log_ratio"] = np.log10(films["ratio"])

    ratings = pd.read_parquet(IMDB_RATINGS_PATH, columns=["imdb_id", "average_rating", "num_votes"])
    films = films.merge(ratings, on="imdb_id", how="left")
    films["imdb_votes"] = films["num_votes"]
    films["imdb_rating"] = films["average_rating"].where(films["num_votes"] >= MIN_IMDB_VOTES)
    films = films.drop(columns=["average_rating", "num_votes"])

    films["studio"] = [studio_of(c, lang) if g == "animation" else None
                       for c, lang, g in zip(films["production_companies"], films["original_language"],
                                             films["group"])]
    return films


# ---------------------------------------------------------------------------
# Bốn phân tích
# ---------------------------------------------------------------------------

# Tính hệ số tương quan hạng Spearman và p-value sau khi loại bỏ các cặp quan sát thiếu dữ liệu.
def spearman(x, y):
    mask = pd.notna(x) & pd.notna(y)
    rho, p = stats.spearmanr(np.asarray(x)[mask], np.asarray(y)[mask])
    return {"rho": float(rho), "p": float(p), "n": int(mask.sum())}


# Phân tích A: so sánh tỷ số doanh thu/kinh phí giữa hoạt hình và người đóng theo thời kỳ 5 năm và kiểm định xu hướng theo năm.
def analysis_periods(films):
    money = films[films["has_money"]]
    coverage = (films.groupby(["group", "year"])
                .agg(n=("tmdb_id", "size"), n_budget_revenue=("has_money", "sum"))
                .reset_index())
    coverage["share"] = coverage["n_budget_revenue"] / coverage["n"]
    gaps = []
    for label in [period_of(s) for s, _ in PERIODS]:
        a = money.loc[(money["group"] == "animation") & (money["period"] == label), "log_ratio"]
        b = money.loc[(money["group"] == "live_action") & (money["period"] == label), "log_ratio"]
        diff, ci = bootstrap_median_diff(a, b)
        gaps.append({"period": label, "n_animation": int(len(a)), "n_live_action": int(len(b)),
                     "median_log10_ratio_diff": diff, "ci95": ci,
                     "ratio_of_median_ratios": float(10 ** diff)})
    trend = {g: spearman(money.loc[money["group"] == g, "year"], money.loc[money["group"] == g, "log_ratio"])
             for g in ("animation", "live_action")}
    no_covid = money[~money["year"].isin(COVID_YEARS)]
    trend_no_covid = {g: spearman(no_covid.loc[no_covid["group"] == g, "year"],
                                  no_covid.loc[no_covid["group"] == g, "log_ratio"])
                      for g in ("animation", "live_action")}
    return {
        "coverage_by_year": coverage.to_dict(orient="records"),
        "summary": period_summary(money).to_dict(orient="records"),
        "animation_minus_live_action": gaps,
        "trend_year_vs_log_ratio": trend,
        "trend_year_vs_log_ratio_excl_covid": trend_no_covid,
        "covid_years": list(COVID_YEARS),
    }


# Gộp các hãng hoạt hình có số phim nhỏ hơn MIN_STUDIO_FILMS vào nhóm 'Khác' để ổn định kiểm định và hồi quy.
def studio_groups(anim):
    """Hãng có ít hơn MIN_STUDIO_FILMS phim (trong tập đang xét) gộp vào 'Khác'."""
    counts = anim["studio"].value_counts()
    small = counts[counts < MIN_STUDIO_FILMS].index
    return anim["studio"].where(~anim["studio"].isin(small), OTHER_STUDIO)


# Phân tích B: thống kê từng hãng hoạt hình, kiểm định Kruskal-Wallis và chạy hồi quy bootstrap doanh thu thực, điểm IMDb.
def analysis_studios(films):
    anim = films[(films["group"] == "animation") & films["has_money"]].copy()
    anim["studio_g"] = studio_groups(anim)
    anim["log_revenue_real"] = np.log10(anim["revenue_real"])
    anim["log_budget_real"] = np.log10(anim["budget_real"])
    anim["sequel"] = anim["is_sequel"].astype(float)

    per_studio = (anim.groupby("studio_g")
                  .agg(n_films=("tmdb_id", "size"), n_rated=("imdb_rating", "count"),
                       median_revenue_real=("revenue_real", "median"),
                       median_budget_real=("budget_real", "median"),
                       median_ratio=("ratio", "median"), median_imdb=("imdb_rating", "median"),
                       share_sequel=("is_sequel", "mean"))
                  .reset_index().rename(columns={"studio_g": "studio"})
                  .sort_values("n_films", ascending=False))

    # Thực hiện kiểm định Kruskal-Wallis cho một cột chỉ số theo từng nhóm hãng sản xuất.
    def kw(col, data):
        return kruskal_epsilon2([g[col].dropna() for _, g in data.groupby("studio_g")])

    rated = anim[anim["imdb_rating"].notna()]
    x, names = design(anim, ["log_budget_real", "sequel"], "studio_g")
    reg_revenue = ols_bootstrap(x, anim["log_revenue_real"], names)
    x, names = design(rated, ["sequel"], "studio_g")
    reg_rating = ols_bootstrap(x, rated["imdb_rating"], names)
    return anim, {
        "n_films": int(len(anim)),
        "reference_studio": OTHER_STUDIO,
        "per_studio": per_studio.to_dict(orient="records"),
        "kruskal_wallis": {"log_revenue_real": kw("log_revenue_real", anim),
                           "log_ratio": kw("log_ratio", anim),
                           "imdb_rating": kw("imdb_rating", rated)},
        "regression_log10_revenue_real": reg_revenue,
        "regression_imdb_rating": reg_rating,
    }


# Phân tích C: tính tương quan hạng Spearman giữa log10 tỷ số doanh thu/kinh phí và điểm IMDb riêng cho từng nhóm phim.
def analysis_roi_rating(films):
    money = films[films["has_money"]]
    return {g: spearman(money.loc[money["group"] == g, "log_ratio"], money.loc[money["group"] == g, "imdb_rating"])
            for g in ("animation", "live_action")}


# Phân tích D: rút trích tác động của biến phần tiếp theo (sequel) lên doanh thu (%) và điểm IMDb từ các mô hình hồi quy hãng.
def analysis_sequels(films, studios):
    anim = films[(films["group"] == "animation") & films["has_money"]]
    rev = studios["regression_log10_revenue_real"]["coefs"]["sequel"]
    rat = studios["regression_imdb_rating"]["coefs"]["sequel"]
    return {
        "n_sequels": int(anim["is_sequel"].sum()),
        "n_non_sequels": int((~anim["is_sequel"]).sum()),
        "median_imdb_sequel": float(anim.loc[anim["is_sequel"], "imdb_rating"].median()),
        "median_imdb_non_sequel": float(anim.loc[~anim["is_sequel"], "imdb_rating"].median()),
        "revenue_effect_pct": {"coef": 100 * (10 ** rev["coef"] - 1),
                               "ci95": [100 * (10 ** c - 1) for c in rev["ci95"]]},
        "imdb_rating_effect": rat,
        "note": "Hệ số của biến phần tiếp theo trong hai hồi quy ở mục studios (doanh thu đã tính kinh phí).",
    }


# Tính trung vị và khoảng tin cậy 95% bootstrap cho một mảng giá trị số.
def bootstrap_median_ci(values, n_boot=N_BOOT, seed=SEED):
    v = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    boots = [np.median(rng.choice(v, len(v))) for _ in range(n_boot)]
    return float(np.median(v)), [float(x) for x in np.percentile(boots, [2.5, 97.5])]


# Tính tỷ số phục hồi median(post) / median(pre) kèm KTC 95% bootstrap và trả về phân phối mẫu log10 để so sánh hai nhóm.
def recovery(post, pre, n_boot=N_BOOT, seed=SEED):
    """median(post) / median(pre) của tỉ số doanh thu/kinh phí, kèm khoảng tin cậy bootstrap.
    Trả thêm các mẫu bootstrap của log10 tỉ lệ để so sánh hai nhóm."""
    post, pre = np.asarray(post, dtype=float), np.asarray(pre, dtype=float)
    rng = np.random.default_rng(seed)
    logs = np.array([np.log10(np.median(rng.choice(post, len(post))) / np.median(rng.choice(pre, len(pre))))
                     for _ in range(n_boot)])
    point = float(np.median(post) / np.median(pre))
    low, high = 10 ** np.percentile(logs, [2.5, 97.5])
    return {"recovery": point, "ci95": [float(low), float(high)]}, logs


# Phân tích E: so sánh hiệu quả phòng vé trước/trong/sau COVID, tỷ lệ phục hồi và hồi quy tương tác nhóm × giai đoạn.
def analysis_covid(films):
    """E. COVID và phục hồi. Mốc so sánh là 2015-2019."""
    money = films[films["has_money"]]
    by_era = []
    for g in ("animation", "live_action"):
        for label, _, _ in ERAS:
            d = money[(money["group"] == g) & (money["era"] == label)]
            allf = films[(films["group"] == g) & (films["era"] == label)]
            med, ci = bootstrap_median_ci(d["ratio"])
            by_era.append({"group": g, "era": label, "n_films": int(len(d)), "median_ratio": med, "ci95": ci,
                           "median_budget_real": float(d["budget_real"].median()),
                           "median_revenue_real": float(d["revenue_real"].median()),
                           "share_revenue_below_budget": float((d["ratio"] < 1).mean()),
                           "n_sampled": int(len(allf)),
                           "share_budget_no_box_office": float(allf["budget_no_box_office"].mean())})

    rec, logs, tests, trend = {}, {}, {}, {}
    for g in ("animation", "live_action"):
        d = money[money["group"] == g]
        pre, post = d[d["era"] == ERA_REFERENCE], d[d["era"] == "2022–2025"]
        rec[g], logs[g] = recovery(post["ratio"], pre["ratio"])
        u = stats.mannwhitneyu(post["log_ratio"], pre["log_ratio"])
        tests[g] = {"test": "Mann-Whitney log10 tỉ số, 2022–2025 so với 2015–2019", "p": float(u.pvalue),
                    "n_post": int(len(post)), "n_pre": int(len(pre))}
        late = d[d["year"].between(2021, 2025)]
        trend[g] = spearman(late["year"], late["log_ratio"])
    diff = logs["animation"] - logs["live_action"]
    low, high = 10 ** np.percentile(diff, [2.5, 97.5])

    # Hồi quy: log10 doanh thu thực ~ log10 kinh phí thực + hoạt hình + giai đoạn + hoạt hình x giai đoạn
    d = money.copy()
    d["log_revenue_real"] = np.log10(d["revenue_real"])
    d["log_budget_real"] = np.log10(d["budget_real"])
    d["animation"] = (d["group"] == "animation").astype(float)
    cols = ["log_budget_real", "animation"]
    for label, _, _ in ERAS:
        if label != ERA_REFERENCE:
            d[f"era {label}"] = (d["era"] == label).astype(float)
            d[f"animation x {label}"] = d["animation"] * d[f"era {label}"]
            cols += [f"era {label}", f"animation x {label}"]
    x, names = design(d, cols)
    reg = ols_bootstrap(x, d["log_revenue_real"], names)
    return {
        "reference_era": ERA_REFERENCE,
        "by_era": by_era,
        "recovery_2022_2025_vs_2015_2019": rec,
        "recovery_animation_over_live_action": {"ratio": float(rec["animation"]["recovery"]
                                                               / rec["live_action"]["recovery"]),
                                                "ci95": [float(low), float(high)]},
        "post_vs_pre_test": tests,
        "trend_2021_2025_year_vs_log_ratio": trend,
        "regression_log10_revenue_real_with_interactions": reg,
        "note": "Hệ số 'animation x <giai đoạn>' > 0: so với 2015–2019, doanh thu (đã tính kinh phí) của phim "
                "hoạt hình thay đổi tốt hơn phim người đóng ở giai đoạn đó.",
    }


FAMILY = "G/PG"


# Gộp chứng nhận độ tuổi MPA của Mỹ thành 3 nhóm G/PG (gia đình), PG-13 và R (gồm R và NC-17).
def rating_group(cert):
    """Gộp chứng nhận MPA: G và PG -> 'G/PG' (dành cho gia đình), PG-13, R và NC-17 -> 'R'; khác -> None."""
    if cert in ("G", "PG"):
        return FAMILY
    if cert == "PG-13":
        return "PG-13"
    if cert in ("R", "NC-17"):
        return "R"
    return None


# Tạo các cột biến giả giai đoạn (so với mốc ERA_REFERENCE) trực tiếp trên DataFrame và trả về danh sách tên cột.
def add_era_dummies(d):
    """Thêm biến giả giai đoạn (mốc: ERA_REFERENCE); trả về tên các cột đã thêm."""
    cols = []
    for label, _, _ in ERAS:
        if label != ERA_REFERENCE:
            d[f"era {label}"] = (d["era"] == label).astype(float)
            cols.append(f"era {label}")
    return cols


# Kiểm định giả thuyết H1 bằng chuỗi mô hình hồi quy lồng nhau M0–M3 bổ sung nhãn độ tuổi MPA và số nước chiếu rạp.
def analysis_h1(films):
    """H1: phim hoạt hình sinh lời không kém phim người đóng nhờ khán giả gia đình và phát hành ra nhiều nước.

    Hồi quy log10 doanh thu thực theo log10 kinh phí thực + giai đoạn + hoạt hình (M0), thêm độ tuổi (M1), thêm
    log10 số nước chiếu rạp (M2), thêm cả hai (M3). Cả bốn mô hình dùng cùng một tập phim (có chứng nhận Mỹ và
    ít nhất một nước chiếu rạp). Nếu hệ số 'animation' nhỏ đi khi thêm hai biến thì chênh lệch của phim hoạt hình
    phù hợp với hai cơ chế đó. Số nước chiếu rạp vừa là nguyên nhân vừa là hệ quả của kỳ vọng doanh thu, nên đây
    là quan hệ mô tả, không phải nhân quả.
    """
    if "us_certification" not in films:
        return None
    money = films[films["has_money"]].copy()
    money["rating_group"] = money["us_certification"].map(rating_group)
    coverage = []
    for (g, era), d in money.groupby(["group", "era"]):
        coverage.append({"group": g, "era": era, "n": int(len(d)),
                         "share_rating": float(d["rating_group"].notna().mean()),
                         "share_countries": float((d["n_theatrical_countries"] > 0).mean())})

    d = money[money["rating_group"].notna() & (money["n_theatrical_countries"] > 0)].copy()
    d["log_revenue_real"] = np.log10(d["revenue_real"])
    d["log_budget_real"] = np.log10(d["budget_real"])
    d["animation"] = (d["group"] == "animation").astype(float)
    d["rating G/PG"] = (d["rating_group"] == FAMILY).astype(float)
    d["rating R"] = (d["rating_group"] == "R").astype(float)
    d["log_countries"] = np.log10(d["n_theatrical_countries"])
    eras = add_era_dummies(d)
    base = ["log_budget_real", "animation"] + eras
    specs = {"M0": base, "M1": base + ["rating G/PG", "rating R"], "M2": base + ["log_countries"],
             "M3": base + ["rating G/PG", "rating R", "log_countries"]}
    keep = ("animation", "rating G/PG", "rating R", "log_countries", "log_budget_real")
    models = {}
    for name, cols in specs.items():
        x, names = design(d, cols)
        reg = ols_bootstrap(x, d["log_revenue_real"], names)
        models[name] = {"n": reg["n"], "r2": reg["r2"], "columns": cols,
                        "coefs": {k: v for k, v in reg["coefs"].items() if k in keep}}
        c = models[name]["coefs"]["animation"]
        models[name]["animation_revenue_pct"] = {"coef": 100 * (10 ** c["coef"] - 1),
                                                 "ci95": [100 * (10 ** v - 1) for v in c["ci95"]]}

    fam = d[d["rating_group"] == FAMILY].copy()
    x, names = design(fam, ["log_budget_real", "animation"] + eras)
    reg = ols_bootstrap(x, fam["log_revenue_real"], names)
    c = reg["coefs"]["animation"]
    family_only = {"n": reg["n"], "n_animation": int(fam["animation"].sum()),
                   "n_live_action": int((fam["animation"] == 0).sum()), "r2": reg["r2"],
                   "animation": c, "animation_revenue_pct": {"coef": 100 * (10 ** c["coef"] - 1),
                                                            "ci95": [100 * (10 ** v - 1) for v in c["ci95"]]}}

    describe = []
    for g, x_ in d.groupby("group"):
        describe.append({"group": g, "n": int(len(x_)),
                         "share_G_PG": float((x_["rating_group"] == FAMILY).mean()),
                         "share_PG13": float((x_["rating_group"] == "PG-13").mean()),
                         "share_R": float((x_["rating_group"] == "R").mean()),
                         "median_theatrical_countries": float(x_["n_theatrical_countries"].median()),
                         "median_budget_real": float(x_["budget_real"].median())})
    return {
        "hypothesis": "Phim hoạt hình sinh lời không kém phim người đóng nhờ khán giả gia đình (chứng nhận G/PG) "
                      "và phát hành ra nhiều nước.",
        "outcome": "log10 doanh thu thực (USD 2024); mốc: phim người đóng, PG-13, giai đoạn 2015–2019",
        "n_with_money": int(len(money)),
        "n_complete": int(len(d)),
        "coverage_by_era": coverage,
        "describe_complete_cases": describe,
        "models": models,
        "family_rated_only": family_only,
        "note": "Số nước chiếu rạp vừa là nguyên nhân vừa là hệ quả của doanh thu kỳ vọng; kết quả là mô tả.",
    }


# Kiểm tra độ vững của kết quả trên phân khúc phim kinh phí lớn (>= 20 triệu USD thực) và theo dõi tỷ lệ phim tiếng Anh.
def analysis_robustness(films):
    """Kiểm tra độ vững: (1) lặp lại so sánh hai nhóm và phân tích COVID chỉ trên phim kinh phí lớn,
    (2) tỉ lệ phim tiếng Anh theo giai đoạn (thành phần mẫu thay đổi theo thời gian)."""
    big = films[films["has_money"] & (films["budget_real"] >= BIG_BUDGET_REAL_USD)]
    gaps = []
    for label, _, _ in ERAS:
        a = big.loc[(big["group"] == "animation") & (big["era"] == label), "log_ratio"]
        b = big.loc[(big["group"] == "live_action") & (big["era"] == label), "log_ratio"]
        diff, ci = bootstrap_median_diff(a, b)
        gaps.append({"era": label, "n_animation": int(len(a)), "n_live_action": int(len(b)),
                     "ratio_of_median_ratios": float(10 ** diff), "ci95": [float(10 ** c) for c in ci]})
    english = []
    for (g, era), d in films.groupby(["group", "era"]):
        english.append({"group": g, "era": era, "n": int(len(d)),
                        "share_english_all": float((d["original_language"] == "en").mean()),
                        "share_english_with_money": float((d.loc[d["has_money"], "original_language"] == "en").mean()),
                        "share_with_money": float(d["has_money"].mean())})
    return {"big_budget_min_real_usd": BIG_BUDGET_REAL_USD,
            "big_budget_animation_over_live_action_by_era": gaps,
            "big_budget_covid": analysis_covid(big),
            "english_share_by_era": english}


# ---------------------------------------------------------------------------
# Hình
# ---------------------------------------------------------------------------

FIG_STUDIO = "exp_studio_revenue_rating.png"
FIG_PERIOD = "exp_animation_vs_live_action_by_period.png"
FIG_YEARLY = "exp_yearly_ratio_revenue.png"
FIG_H1 = "exp_h1_animation_advantage.png"                  # hình dùng trong chương (kiểm định H1)
FIG_YEARLY_PROFIT = "exp_yearly_profit_animation_vs_live_action.png"     # hình dùng trong chương (mẫu chiếu rạp)


# Lưu biểu đồ PNG 300 DPI vào thư mục thử nghiệm và tùy chọn sao chép sang docs/08_p08/figures/ nếu docs=True.
def save_figure(fig, out_dir, name, docs):
    """docs=True: lưu và chép sang docs/08_p08/figures/ (hàm save của visualizations); False: chỉ lưu ở out_dir."""
    import matplotlib.pyplot as plt
    from .visualizations import save
    if docs:
        return save(fig, out_dir, name)
    out = out_dir / "figures" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


# Vẽ biểu đồ phân tán doanh thu thực trung vị (thang log) và điểm IMDb trung vị theo từng hãng hoạt hình.
def plot_studios(per_studio, out_dir, docs=True):
    import matplotlib.pyplot as plt
    from .visualizations import BLUE, INK2, NEUTRAL, setup_style, vn
    setup_style()
    data = per_studio.dropna(subset=["median_imdb"])
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    colors = [NEUTRAL if s == OTHER_STUDIO else BLUE for s in data["studio"]]
    x = data["median_revenue_real"] / 1e9
    ax.scatter(x, data["median_imdb"], s=data["n_films"] * 7, c=colors, alpha=0.75,
               edgecolors="white", linewidths=0.8, zorder=3)
    below = {"DreamWorks"}          # nhãn đặt dưới điểm để không đè nhãn Blue Sky
    for xi, (_, r) in zip(x, data.iterrows()):
        dy = -12 if r["studio"] in below else 5
        dx = 24 if r["studio"] == OTHER_STUDIO else 7   # điểm "Khác" rất to
        ax.annotate(f"{r['studio']} ({r['n_films']})", (xi, r["median_imdb"]),
                    xytext=(dx, dy), textcoords="offset points", fontsize=8, color=INK2)
    ax.set_xscale("log")
    ticks = [0.03, 0.05, 0.1, 0.2, 0.5, 1.0]
    ax.set_xticks(ticks, [vn(t, 2) if t < 0.1 else vn(t, 1) for t in ticks])
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlim(0.025, 1.6)
    ax.set_xlabel("Doanh thu thực trung vị (tỉ USD 2024, thang log)")
    ax.set_ylabel("Điểm IMDb trung vị")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: vn(v, 1)))
    ax.grid(True, zorder=0)
    ax.set_title("Phim hoạt hình 1995–2025 theo hãng (cỡ điểm = số phim)")
    return save_figure(fig, out_dir, FIG_STUDIO, docs)


# Vẽ biểu đồ đường so sánh tỷ số doanh thu/kinh phí trung vị giữa hoạt hình và người đóng qua các thời kỳ 5 năm.
def plot_periods(summary, out_dir, docs=True):
    import matplotlib.pyplot as plt
    from .visualizations import BLUE, ORANGE, setup_style, vn
    setup_style()
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    labels = [period_of(s) for s, _ in PERIODS]
    for group, color, name in (("animation", BLUE, "Hoạt hình"), ("live_action", ORANGE, "Người đóng")):
        s = summary[summary["group"] == group].set_index("period").reindex(labels)
        ax.plot(range(len(labels)), s["median_ratio"], marker="o", color=color, label=name, zorder=3)
        dy = -13 if group == "animation" else 7      # n của hoạt hình ghi dưới, người đóng ghi trên
        for i, (v, n) in enumerate(zip(s["median_ratio"], s["n_films"])):
            if pd.notna(v):
                ax.annotate(f"n={int(n)}", (i, v), xytext=(0, dy), textcoords="offset points",
                            ha="center", fontsize=7, color=color)
    ax.axhline(1, color="#9CA3AF", linewidth=0.8, linestyle=":")
    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylabel("Doanh thu / kinh phí (trung vị)")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: vn(v, 1)))
    ax.set_ylim(0, 4.8)
    ax.grid(True, axis="y", zorder=0)
    ax.legend(loc="lower left")
    ax.set_title("Tỉ số doanh thu/kinh phí theo thời kỳ (2020–2025 gồm hai năm COVID)")
    return save_figure(fig, out_dir, FIG_PERIOD, docs)


# Vẽ biểu đồ 2 khung theo từng năm về tỷ số doanh thu/kinh phí và doanh thu thực trung vị kèm dải KTC 95% bootstrap.
def plot_yearly(films, out_dir, docs=False):
    """Hai khung theo từng năm: tỉ số doanh thu/kinh phí trung vị và doanh thu thực trung vị; dải màu là
    khoảng tin cậy 95% bootstrap của trung vị; vùng xám là 2020-2021."""
    import matplotlib.pyplot as plt
    from .visualizations import BLUE, INK2, ORANGE, setup_style, vn
    setup_style()
    money = films[films["has_money"]]
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 6.6), sharex=True)
    for ax, col, scale, label in ((axes[0], "ratio", 1, "Doanh thu / kinh phí (trung vị)"),
                                  (axes[1], "revenue_real", 1e6, "Doanh thu thực trung vị (triệu USD 2024)")):
        ax.axvspan(2019.5, 2021.5, color="#d9d9d9", alpha=0.45, lw=0)
        for g, color, name in (("animation", BLUE, "Hoạt hình"), ("live_action", ORANGE, "Người đóng")):
            rows = []
            for y, d in money[money["group"] == g].groupby("year"):
                med, (lo, hi) = bootstrap_median_ci(d[col] / scale, n_boot=500)
                rows.append((y, med, lo, hi, len(d)))
            yr, med, lo, hi, n = map(np.array, zip(*rows))
            ax.fill_between(yr, lo, hi, color=color, alpha=0.13, lw=0)
            ax.plot(yr, med, marker="o", ms=3.5, color=color, label=f"{name} (n/năm: {n.min()}–{n.max()})")
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
        ax.grid(True, axis="y")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: vn(v, 0 if v >= 10 else 1)))
    axes[0].axhline(1, color="#9CA3AF", lw=0.8, ls=":")
    axes[0].text(2020.5, axes[0].get_ylim()[1] * 0.97, "2020–2021", ha="center", va="top", fontsize=8, color=INK2)
    axes[0].legend(loc="upper left")
    axes[1].set_xticks(range(1995, 2026, 5))
    axes[0].set_title("Theo từng năm (dải màu: khoảng tin cậy 95% của trung vị)")
    fig.tight_layout()
    return save_figure(fig, out_dir, FIG_YEARLY, docs)


# Vẽ biểu đồ rừng (forest plot) ước lượng chênh lệch doanh thu % của phim hoạt hình qua các mô hình M0–M3 của giả thuyết H1.
def plot_h1(h1, out_dir, docs=True):
    """Doanh thu của phim hoạt hình so với phim người đóng (%) khi thêm dần biến vào hồi quy (M0-M3), kèm khoảng
    tin cậy 95%; xám là khoảng tin cậy chứa 0."""
    import matplotlib.pyplot as plt
    from .visualizations import AXIS, BLUE, INK, NEUTRAL, setup_style
    setup_style()
    labels = {"M0": "Cùng kinh phí, giai đoạn", "M1": "+ nhãn độ tuổi", "M2": "+ số nước chiếu rạp",
              "M3": "+ cả hai"}
    fig, ax = plt.subplots(figsize=(6.6, 2.4))
    ax.axvline(0, color=AXIS, lw=1)
    for y, model in enumerate(labels):
        effect = h1["models"][model]["animation_revenue_pct"]
        low, high = effect["ci95"]
        color = BLUE if low > 0 or high < 0 else NEUTRAL
        ax.plot([low, high], [y, y], color=color, lw=2.2, solid_capstyle="round", zorder=2)
        ax.plot(effect["coef"], y, "o", ms=8, color=color, mec="white", mew=1.5, zorder=3)
        ax.annotate(f"{effect['coef']:+.0f}%".replace("-", "−"), (effect["coef"], y), xytext=(0, 8),
                    textcoords="offset points", ha="center", fontsize=9, color=INK)
    ax.set_yticks(range(len(labels)), list(labels.values()))
    ax.set_ylim(len(labels) - 0.5, -0.7)
    ax.set_xlabel("Doanh thu phim hoạt hình so với phim người đóng (%)")
    ax.xaxis.set_major_formatter(plt.FuncFormatter(
        lambda v, _: "0" if round(v) == 0 else f"{v:+.0f}".replace("-", "−")))
    ax.grid(True, axis="x")
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    return save_figure(fig, out_dir, FIG_H1, docs)


# Vẽ biểu đồ đường tỷ số doanh thu/kinh phí trung vị hàng năm (cắt trần y_max) kèm dải KTC 95% và vùng xám COVID 2020–2021.
def plot_yearly_profit(films, out_dir, docs=True, y_max=6.0):
    """Tỉ số doanh thu/kinh phí trung vị theo từng năm của hai nhóm; dải màu là khoảng tin cậy 95% bootstrap
    của trung vị (cắt ở y_max để các năm ít phim không lấn cả hình); vùng xám là 2020-2021."""
    import matplotlib.pyplot as plt
    from .visualizations import BLUE, INK2, ORANGE, setup_style, vn
    setup_style()
    money = films[films["has_money"]]
    fig, ax = plt.subplots(figsize=(7.4, 3.5))
    ax.axvspan(2019.5, 2021.5, color="#d9d9d9", alpha=0.45, lw=0)
    ax.text(2020.5, y_max * 0.97, "2020–2021", ha="center", va="top", fontsize=8, color=INK2)
    for g, color, name in (("animation", BLUE, "Hoạt hình"), ("live_action", ORANGE, "Người đóng")):
        rows = []
        for y, d in money[money["group"] == g].groupby("year"):
            med, (lo, hi) = bootstrap_median_ci(d["ratio"], n_boot=500)
            rows.append((y, med, lo, min(hi, y_max), len(d)))
        yr, med, lo, hi, n = map(np.array, zip(*rows))
        ax.fill_between(yr, lo, hi, color=color, alpha=0.13, lw=0)
        ax.plot(yr, med, marker="o", ms=3.5, color=color, label=f"{name} ({n.min()}–{n.max()} phim/năm)")
    ax.axhline(1, color="#9CA3AF", lw=0.8, ls=":")
    ax.set_ylim(0, y_max)
    ax.set_xlim(1994.5, 2025.5)
    ax.set_xticks(range(1995, 2026, 5))
    ax.set_ylabel("Doanh thu / kinh phí (trung vị)")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: vn(v, 0)))
    ax.grid(True, axis="y")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False)
    fig.tight_layout()
    return save_figure(fig, out_dir, FIG_YEARLY_PROFIT, docs)


# ---------------------------------------------------------------------------

# Chuyển đệ quy các kiểu dữ liệu NumPy và giá trị NaN sang kiểu chuẩn Python để tuần tự hóa JSON an toàn.
def to_jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if np.isnan(obj) else float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


# Thực thi đầy đủ các phân tích A–E, độ vững, kiểm định H1 cho mẫu được chọn, lưu JSON/Parquet và sinh biểu đồ.
def run(sample="votes", figures=True):
    cfg = SAMPLES[sample]
    out_dir = cfg["out"]
    out_dir.mkdir(parents=True, exist_ok=True)
    films = load_films(cfg["films"], cfg.get("release_info"))
    fetch_meta = json.loads(cfg["meta"].read_text(encoding="utf-8"))
    periods = analysis_periods(films)
    _, studios = analysis_studios(films)
    result = {
        "experimental": True,
        "note": "Thử nghiệm trên mẫu TMDB; không thuộc bảng bàn giao cho P09/P10.",
        "sample": sample,
        "sample_description": cfg["description"],
        "tmdb_fetched_at_utc": fetch_meta["fetched_at_utc"],
        "params": {"years": [MIN_YEAR_MARKET, MAX_YEAR_MARKET], "min_money_usd": MIN_MONEY_USD,
                   "min_imdb_votes": MIN_IMDB_VOTES, "min_studio_films": MIN_STUDIO_FILMS,
                   "n_boot": N_BOOT, "seed": SEED, "periods": [period_of(s) for s, _ in PERIODS]},
        "n_films": {g: {"sampled": int((films["group"] == g).sum()),
                        "with_budget_revenue": int(((films["group"] == g) & films["has_money"]).sum()),
                        "with_budget_revenue_and_imdb": int(((films["group"] == g) & films["has_money"]
                                                             & films["imdb_rating"].notna()).sum())}
                    for g in ("animation", "live_action")},
        "periods": periods,
        "studios": studios,
        "roi_vs_imdb": analysis_roi_rating(films),
        "sequels": analysis_sequels(films, studios),
        "covid": analysis_covid(films),
        "robustness": analysis_robustness(films),
        "h1": analysis_h1(films),
    }
    (out_dir / "animation_market.json").write_text(
        json.dumps(to_jsonable(result), ensure_ascii=False, indent=2), encoding="utf-8")
    films.to_parquet(out_dir / "films.parquet", index=False)
    if figures:
        # chỉ hình lợi nhuận theo năm và hình H1 của mẫu chiếu rạp được chép sang docs/ (dùng trong chương)
        plot_studios(pd.DataFrame(studios["per_studio"]), out_dir, docs=False)
        plot_periods(pd.DataFrame(periods["summary"]), out_dir, docs=False)
        plot_yearly(films, out_dir, docs=False)
        plot_yearly_profit(films, out_dir, docs=cfg["docs_figures"])
        if result["h1"]:
            plot_h1(result["h1"], out_dir, docs=cfg["docs_figures"])
    return result


# In tóm tắt toàn bộ kết quả định lượng của các phân tích A–E, kiểm tra độ vững và giả thuyết H1 ra màn hình.
def print_result(r):
    for g, n in r["n_films"].items():
        print(f"{g}: {n['sampled']} phim, {n['with_budget_revenue']} có kinh phí và doanh thu, "
              f"{n['with_budget_revenue_and_imdb']} có thêm điểm IMDb")
    print("\nA. Tỉ số doanh thu/kinh phí trung vị theo thời kỳ:")
    for row in r["periods"]["summary"]:
        print(f"  {row['group']:<12} {row['period']}: n={row['n_films']:>3}, tỉ số {row['median_ratio']:.2f}, "
              f"lỗ {row['share_revenue_below_budget']:.0%}")
    for row in r["periods"]["animation_minus_live_action"]:
        print(f"  {row['period']}: hoạt hình / người đóng = {row['ratio_of_median_ratios']:.2f} "
              f"(log10 CI {row['ci95'][0]:+.2f}..{row['ci95'][1]:+.2f})")
    for g, t in r["periods"]["trend_year_vs_log_ratio"].items():
        print(f"  xu hướng {g}: rho={t['rho']:+.2f}, p={t['p']:.3f}, n={t['n']}")
    s = r["studios"]
    print("\nB. Nhà sản xuất (phim hoạt hình):")
    for k, v in s["kruskal_wallis"].items():
        print(f"  Kruskal-Wallis {k}: H={v['H']:.1f}, p={v['p']:.4f}, eps2={v['epsilon2']:.3f}, k={v['k']}, n={v['n']}")
    for reg in ("regression_log10_revenue_real", "regression_imdb_rating"):
        print(f"  {reg} (n={s[reg]['n']}, R2={s[reg]['r2']:.2f}):")
        for name, c in s[reg]["coefs"].items():
            print(f"    {name:<22} {c['coef']:+.3f} [{c['ci95'][0]:+.3f}, {c['ci95'][1]:+.3f}]")
    print("\nC. ROI và điểm IMDb:")
    for g, t in r["roi_vs_imdb"].items():
        print(f"  {g}: rho={t['rho']:+.2f}, p={t['p']:.3f}, n={t['n']}")
    q = r["sequels"]
    print(f"\nD. Phần tiếp theo: {q['n_sequels']} phim; doanh thu {q['revenue_effect_pct']['coef']:+.0f}% "
          f"[{q['revenue_effect_pct']['ci95'][0]:+.0f}, {q['revenue_effect_pct']['ci95'][1]:+.0f}], "
          f"điểm {q['imdb_rating_effect']['coef']:+.2f} "
          f"[{q['imdb_rating_effect']['ci95'][0]:+.2f}, {q['imdb_rating_effect']['ci95'][1]:+.2f}]")
    print("\nKiểm tra độ vững, chỉ phim kinh phí >= 20 triệu USD 2024 (hoạt hình / người đóng, tỉ số trung vị):")
    for row in r["robustness"]["big_budget_animation_over_live_action_by_era"]:
        print(f"  {row['era']}: {row['ratio_of_median_ratios']:.2f} [{row['ci95'][0]:.2f}-{row['ci95'][1]:.2f}] "
              f"(n={row['n_animation']}/{row['n_live_action']})")
    bc = r["robustness"]["big_budget_covid"]
    for g, v in bc["recovery_2022_2025_vs_2015_2019"].items():
        print(f"  phục hồi {g}: {v['recovery']:.2f} [{v['ci95'][0]:.2f}-{v['ci95'][1]:.2f}]")
    for k in ("animation", "animation x 2022–2025"):
        co = bc["regression_log10_revenue_real_with_interactions"]["coefs"][k]
        print(f"  {k:<24} {co['coef']:+.3f} [{co['ci95'][0]:+.3f}, {co['ci95'][1]:+.3f}]")
    h = r.get("h1")
    if h:
        print(f"\nH1 (n = {h['n_complete']} / {h['n_with_money']} phim có đủ chứng nhận Mỹ và số nước chiếu rạp):")
        for row in h["describe_complete_cases"]:
            print(f"  {row['group']:<12} n={row['n']:>4}  G/PG {row['share_G_PG']:.0%}  PG-13 {row['share_PG13']:.0%}"
                  f"  R {row['share_R']:.0%}  số nước trung vị {row['median_theatrical_countries']:.0f}"
                  f"  kinh phí trung vị {row['median_budget_real'] / 1e6:.0f} triệu")
        for name, m in h["models"].items():
            parts = [f"{k} {v['coef']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]"
                     for k, v in m["coefs"].items() if k != "log_budget_real"]
            print(f"  {name} (R2={m['r2']:.3f}): " + "; ".join(parts))
        fo = h["family_rated_only"]
        a = fo["animation_revenue_pct"]
        print(f"  chỉ phim G/PG (n={fo['n']}: {fo['n_animation']} hoạt hình, {fo['n_live_action']} người đóng): "
              f"hoạt hình {fo['animation']['coef']:+.3f} [{fo['animation']['ci95'][0]:+.3f}, "
              f"{fo['animation']['ci95'][1]:+.3f}] = {a['coef']:+.0f}% [{a['ci95'][0]:+.0f}, {a['ci95'][1]:+.0f}]")
        for row in h["coverage_by_era"]:
            print(f"    phủ {row['group']:<12} {row['era']}: chứng nhận {row['share_rating']:.0%}, "
                  f"số nước {row['share_countries']:.0%} (n={row['n']})")
    c = r["covid"]
    print("\nE. COVID và phục hồi (tỉ số trung vị [KTC 95%]):")
    for row in c["by_era"]:
        print(f"  {row['group']:<12} {row['era']}: {row['median_ratio']:.2f} [{row['ci95'][0]:.2f}-{row['ci95'][1]:.2f}]"
              f" n={row['n_films']:>4}  kinh phí {row['median_budget_real'] / 1e6:5.0f}  doanh thu "
              f"{row['median_revenue_real'] / 1e6:5.0f}  lỗ {row['share_revenue_below_budget']:.0%}  "
              f"có KP không ra rạp {row['share_budget_no_box_office']:.0%}")
    for g, v in c["recovery_2022_2025_vs_2015_2019"].items():
        t = c["post_vs_pre_test"][g]
        tr = c["trend_2021_2025_year_vs_log_ratio"][g]
        print(f"  phục hồi {g}: {v['recovery']:.2f} [{v['ci95'][0]:.2f}-{v['ci95'][1]:.2f}], p={t['p']:.4f}; "
              f"xu hướng 2021-2025 rho={tr['rho']:+.2f} (p={tr['p']:.3f})")
    v = c["recovery_animation_over_live_action"]
    print(f"  phục hồi hoạt hình / người đóng: {v['ratio']:.2f} [{v['ci95'][0]:.2f}-{v['ci95'][1]:.2f}]")
    reg = c["regression_log10_revenue_real_with_interactions"]
    print(f"  hồi quy có tương tác (n={reg['n']}, R2={reg['r2']:.2f}):")
    for name, co in reg["coefs"].items():
        print(f"    {name:<26} {co['coef']:+.3f} [{co['ci95'][0]:+.3f}, {co['ci95'][1]:+.3f}]")


# Điểm vào dòng lệnh chạy phân tích thị trường hoạt hình theo mẫu theatrical hoặc votes và in báo cáo tóm tắt.
def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", choices=list(SAMPLES), default="theatrical",
                        help="votes: 40 phim nhiều vote nhất/năm; theatrical: phim chiếu rạp doanh thu >= 1 triệu USD")
    args = parser.parse_args()
    result = run(args.sample)
    print(f"Mẫu: {args.sample} ({SAMPLES[args.sample]['description']})")
    print_result(result)
    print(f"\n-> {SAMPLES[args.sample]['out'] / 'animation_market.json'}")


if __name__ == "__main__":
    main()
