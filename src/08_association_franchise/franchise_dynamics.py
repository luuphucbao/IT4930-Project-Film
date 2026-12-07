# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/franchise_dynamics.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Tính chỉ số suy giảm doanh thu phần tiếp theo (Sequel Decay) theo USD thực CPI-U, điểm MovieLens và mật độ luật nội bộ cho 20 franchise.
# ==============================================================================
import duckdb
import numpy as np
import pandas as pd

from .config import (CPI_BASE_YEAR, CPI_U, DIM_MOVIE_PATH, ER_SUSPECTS_PATH, FACT_MOVIE_RATINGS_PATH,
                    MAX_RELEASE_YEAR, SEED, SILVER_FRANCHISE_MOVIE_PATH, SILVER_FRANCHISE_PATH,
                    TRUSTED_MAPPING_PATH)


# Quy đổi doanh thu danh nghĩa của một năm về USD thực năm CPI_BASE_YEAR dựa trên bảng chỉ số CPI-U.
def to_real_usd(gross, year):
    """Quy doanh thu danh nghĩa của năm `year` về USD thực năm CPI_BASE_YEAR theo CPI-U.

    Nhận số hoặc pandas Series. Năm không có trong CPI_U (ví dụ sau 2024) cho ra NaN.
    Ví dụ: 100 USD năm 2001 -> 100 * 314.4 / 177.1 ≈ 177.5 USD năm 2024.
    """
    if isinstance(year, pd.Series):
        return gross * CPI_U[CPI_BASE_YEAR] / year.map(CPI_U)
    return gross * CPI_U[CPI_BASE_YEAR] / CPI_U.get(int(year), np.nan)


# Đọc ánh xạ phim-franchise tin cậy của P02 và loại bỏ các phim nghi ghép nhầm theo danh sách er_suspects.csv.
def load_trusted():
    """Mapping tin cậy của P02 (126 cặp phim-franchise), đã loại các phim nghi ghép nhầm trong er_suspects.csv.

    Trả về (bảng movie_key + franchise_name, số phim bị loại).
    """
    trusted = pd.read_parquet(TRUSTED_MAPPING_PATH)[["movie_key", "franchise_name"]]
    suspects = pd.read_csv(ER_SUSPECTS_PATH)["movie_key"]
    n_before = len(trusted)
    trusted = trusted[~trusted["movie_key"].isin(suspects)].reset_index(drop=True)
    return trusted, n_before - len(trusted)


# Dựng bảng 217 phim franchise gắn khóa tin cậy, thứ tự phần phim, cờ đã chiếu xong và doanh thu quy đổi USD thực.
def build_movie_table(trusted):
    """217 phim nguồn, mỗi phim một dòng.

    Cột: franchise_name, title_source, release_year, worldwide_gross_usd (danh nghĩa),
    worldwide_gross_real_usd (USD thực năm CPI_BASE_YEAR, NULL nếu năm ngoài chuỗi CPI), movie_key (NULL
    nếu phim không nằm trong mapping tin cậy), release_date, installment_order (thứ tự phần phim trong
    franchise), is_final (True nếu release_year <= MAX_RELEASE_YEAR).
    """
    con = duckdb.connect()
    con.register("trusted", trusted)
    # Phải join thêm release_year: cùng một tmdb_id bị gán cho nhiều phim khác năm (ví dụ James Bond)
    movies = con.execute("""
        WITH trusted_dated AS (
            SELECT t.movie_key, t.franchise_name, m.release_year, m.release_date
            FROM trusted t JOIN read_parquet(?) m USING (movie_key))
        SELECT f.franchise_name, f.title_source, f.release_year, f.worldwide_gross_usd,
               td.movie_key, td.release_date
        FROM read_parquet(?) f
        LEFT JOIN trusted_dated td
               ON td.franchise_name = f.franchise_name AND td.movie_key = f.tmdb_id
              AND td.release_year = f.release_year
    """, [str(DIM_MOVIE_PATH), str(SILVER_FRANCHISE_MOVIE_PATH)]).df()

    # Xếp theo năm; trùng năm thì theo ngày phát hành (nếu có), cuối cùng theo tên
    movies = movies.sort_values(["franchise_name", "release_year", "release_date", "title_source"],
                                na_position="last")
    movies["installment_order"] = movies.groupby("franchise_name").cumcount() + 1
    movies["is_final"] = movies["release_year"] <= MAX_RELEASE_YEAR
    movies["worldwide_gross_real_usd"] = to_real_usd(movies["worldwide_gross_usd"],
                                                     movies["release_year"].astype("Int64"))
    return movies.reset_index(drop=True)


# Chuyển chuỗi tiền tệ dạng '$920,204,650' trong silver_franchise sang số thực float.
def parse_money(text):
    """'$920,204,650' -> 920204650.0 (dùng cho cột average_film_gross của silver_franchise)."""
    return float(text.replace("$", "").replace(",", ""))


# Tính tỷ lệ thay đổi doanh thu trung bình giữa hai phần phim liên tiếp trong cùng franchise.
def sequel_decay_pct(gross):
    """Mức giảm doanh thu trung bình giữa hai phần liên tiếp.

    `gross` là list doanh thu đã xếp theo thứ tự phần phim, ví dụ [100, 80, 60].
    Công thức: trung bình của (gross[n] / gross[n-1] - 1) với n = 1, 2, ...
    Ví dụ: [100, 80, 60] -> trung bình của -0.2 và -0.25 = -0.225 (tức -22.5%).
    Trả về np.nan nếu có ít hơn 2 phần tử.
    """
    n = len(gross)
    if n < 2:
        return np.nan
    sum_decay = 0
    for i in range(n-1):
        sum_decay += gross[i+1]/gross[i] - 1
    return sum_decay/(n-1)


# Hồi quy tuyến tính log(doanh thu) theo thứ tự phần phim và trả về hệ số góc đo tốc độ suy giảm ổn định hơn %.
def sequel_decay_slope_log(gross):
    """Hệ số góc của đường thẳng khớp log(doanh thu) theo thứ tự phần phim.

    Ổn định hơn sequel_decay_pct khi doanh thu chênh lệch quá lớn giữa các phần.
    Ví dụ: [100, 50, 25] -> log(0.5) ≈ -0.693. Trả về np.nan nếu có ít hơn 2 phần tử.
    """
    n = len(gross)
    if n < 2:
        return np.nan
    order = np.arange(1, len(gross) + 1)
    line = np.polyfit(order, np.log(gross), 1)
    return line[0]


# Tính bảng chỉ số Sequel Decay (danh nghĩa và thực) cho từng franchise trên các phim đã chiếu xong và đủ doanh thu.
def movie_decay_table(movies):
    """Tính Sequel Decay cho từng franchise, chỉ dùng phim đã chiếu xong (is_final) và có doanh thu.

    Tính trên cả doanh thu danh nghĩa và doanh thu thực (đã điều chỉnh lạm phát CPI-U). Kết quả chính là
    bản thực (`*_real`); bản danh nghĩa giữ để đối chiếu.
    Trả về DataFrame, mỗi franchise một dòng, cột: franchise_name, n_films_used,
    sequel_decay_pct, sequel_decay_slope_log, sequel_decay_pct_real, sequel_decay_slope_log_real.
    """
    if "worldwide_gross_real_usd" not in movies:
        movies = movies.assign(worldwide_gross_real_usd=to_real_usd(movies["worldwide_gross_usd"],
                                                                    movies["release_year"]))
    rows = []
    usable = movies[movies["is_final"] & movies["worldwide_gross_usd"].notna()
                    & movies["worldwide_gross_real_usd"].notna()]
    for name, group in usable.groupby("franchise_name"):
        group = group.sort_values("installment_order")
        gross = group["worldwide_gross_usd"].tolist()
        real = group["worldwide_gross_real_usd"].tolist()
        rows.append({
            "franchise_name": name,
            "n_films_used": len(gross),
            "sequel_decay_pct": sequel_decay_pct(gross),
            "sequel_decay_slope_log": sequel_decay_slope_log(gross),
            "sequel_decay_pct_real": sequel_decay_pct(real),
            "sequel_decay_slope_log_real": sequel_decay_slope_log(real),
        })
    return pd.DataFrame(rows)


# Tính tổng lượt đánh giá, điểm trung bình và tỷ lệ điểm >= 4.0 trên MovieLens cho từng franchise từ các phim tin cậy.
def ratings_metrics(trusted):
    """Chỉ số ratings MovieLens cho mỗi franchise (chỉ tính trên các phim trong mapping tin cậy).

    Cột: franchise_name, ml_n_ratings (tổng số lượt rating), ml_avg_rating (rating trung bình),
    ml_high_rating_share (tỉ lệ lượt rating >= 4.0).
    """
    con = duckdb.connect()
    con.register("trusted", trusted)
    # Đọc thẳng Parquet trong DuckDB (không nạp 32 triệu dòng vào pandas).
    # Bắt đầu từ silver_franchise để đủ 20 franchise; LEFT JOIN nên franchise không có phim tin cậy
    # (Middle-earth, Pirates of the Caribbean) ra NULL thay vì bị mất hoặc bằng 0.
    return con.execute("""
        WITH stats AS (
            SELECT t.franchise_name,
                   count(*)                                           AS ml_n_ratings,
                   avg(f.rating)                                      AS ml_avg_rating,
                   avg(CASE WHEN f.rating >= 4.0 THEN 1.0 ELSE 0.0 END) AS ml_high_rating_share
            FROM trusted t
            JOIN read_parquet(?) f ON f.movie_key = t.movie_key
            GROUP BY t.franchise_name)
        SELECT s.franchise_name, st.ml_n_ratings, st.ml_avg_rating, st.ml_high_rating_share
        FROM read_parquet(?) s
        LEFT JOIN stats st USING (franchise_name)
        ORDER BY s.franchise_name
    """, [str(FACT_MOVIE_RATINGS_PATH), str(SILVER_FRANCHISE_PATH)]).df()


# [P08-SEQUEL-DECAY] Quy đổi doanh thu thực CPI-U, hồi quy độ dốc log-gross theo thứ tự phần & bootstrap 95% CI cho 20 vũ trụ điện ảnh
def decay_insight(decay_table, column="sequel_decay_slope_log_real", n_boot=2000):
    """Insight 2: trung bình `column` của các franchise có hơn 5 phim, kèm khoảng tin cậy bootstrap 95%.

    `decay_table` là kết quả của movie_decay_table(). Mặc định dùng slope_log trên doanh thu thực:
    sequel_decay_pct bị Batman (+230,000%) làm lệch, còn doanh thu danh nghĩa bị lạm phát đẩy lên.
    Trả về dict gồm: column, n_franchise, mean, ci_low, ci_high.
    """
    rng = np.random.default_rng(SEED)   # SEED cố định để chạy lại ra cùng kết quả
    values = decay_table.loc[decay_table["n_films_used"] > 5, column].dropna().to_numpy()
    means = []

    for _ in range(n_boot):
        sample = rng.choice(values, size=len(values), replace=True)
        means.append(sample.mean())
    ci_low, ci_high = np.percentile(means, [2.5, 97.5])
    return {
        "column": column,
        "n_franchise": len(values),
        "mean": values.mean(),
        "ci_low": ci_low,
        "ci_high": ci_high
    }


# Tạo từ điển ánh xạ mỗi movie_key sang tập frozenset các tên franchise mà phim đó thuộc về.
def franchise_sets(trusted):
    """movie_key -> frozenset tên franchise (một phim có thể thuộc nhiều franchise)."""
    return (trusted.groupby(trusted["movie_key"].astype(int))["franchise_name"]
                   .agg(frozenset).to_dict())


# Tìm giao các franchise chung mà tất cả phim trong danh sách keys cùng thuộc về.
def common_franchises(keys, franchises_of):
    """Các franchise mà MỌI phim trong `keys` cùng thuộc; rỗng nếu có phim ngoài mapping."""
    sets = [franchises_of.get(int(k), frozenset()) for k in keys]
    return frozenset.intersection(*sets) if sets else frozenset()


# Đếm số luật kết hợp nội bộ và tìm giá trị Lift nội bộ lớn nhất cho từng franchise dựa trên mapping tin cậy.
def rule_metrics(rules, trusted):
    """Chỉ số luật kết hợp nội bộ từng franchise (chỉ nhìn các phim trong mapping tin cậy).

    Một luật "thuộc franchise F ở vế trái" nếu mọi phim trong X đều thuộc F. Luật "nội bộ F" nếu
    thêm nữa mọi phim trong Y cũng thuộc F.
      intra_rules_count : số luật nội bộ F
      intra_max_lift    : Lift lớn nhất trong các luật nội bộ F (NULL nếu không có luật nào)
    Chỉ có phim nằm trong tập item của FP-Growth (>= 1,000 lượt chấm cao) mới xuất hiện trong luật.
    Một phim có thể thuộc nhiều franchise (ví dụ The Avengers thuộc cả MCU và Avengers), nên một luật
    có thể được tính cho nhiều franchise.
    """
    franchises_of = franchise_sets(trusted)
    rows = []
    for x_keys, y_keys, lift in zip(rules["antecedent_keys"], rules["consequent_keys"], rules["lift"]):
        y_common = common_franchises(y_keys, franchises_of)
        for name in common_franchises(x_keys, franchises_of):
            rows.append({"x_franchise": name, "intra": name in y_common, "lift": lift})
    table = pd.DataFrame(rows, columns=["x_franchise", "intra", "lift"])

    out = table.groupby("x_franchise").agg(intra_rules_count=("intra", "sum"))
    out["intra_max_lift"] = table[table["intra"]].groupby("x_franchise")["lift"].max()
    out.index.name = "franchise_name"
    return out.reset_index()


# Ghép số liệu gốc silver_franchise với bảng Sequel Decay, điểm MovieLens và chỉ số luật nội bộ cho đủ 20 franchise.
def build_franchise_metrics(movies, trusted, rules=None):
    """Ghép mọi chỉ số thành bảng franchise_metrics: mỗi franchise một dòng (đủ 20).

    `rules` là bảng luật từ mining.build_rules(); bỏ trống thì các cột luật là NULL.
    """
    base = pd.read_parquet(SILVER_FRANCHISE_PATH)
    base["avg_film_gross_usd"] = base["average_film_gross"].apply(parse_money)
    base = base.drop(columns=["average_film_gross"])

    trusted_count = trusted.groupby("franchise_name").size().rename("n_trusted_movies").reset_index()
    result = (base.merge(movie_decay_table(movies), on="franchise_name", how="left")
                  .merge(trusted_count, on="franchise_name", how="left")
                  .merge(ratings_metrics(trusted), on="franchise_name", how="left"))
    result["n_trusted_movies"] = result["n_trusted_movies"].fillna(0).astype(int)

    if rules is not None:
        result = result.merge(rule_metrics(rules, trusted), on="franchise_name", how="left")
        # Franchise có phim tin cậy nhưng không có luật nào -> 0; không có phim tin cậy -> giữ NULL
        has_films = result["n_trusted_movies"] > 0
        result.loc[has_films, "intra_rules_count"] = result.loc[has_films, "intra_rules_count"].fillna(0)
    return result.sort_values("franchise_rank").reset_index(drop=True)


if __name__ == "__main__":
    trusted, n_excluded = load_trusted()
    print(f"Mapping tin cậy: {len(trusted)} phim, đã loại {n_excluded} phim nghi ghép nhầm")

    movies = build_movie_table(trusted)
    print(f"Bảng phim: {len(movies)} dòng, {movies['movie_key'].notna().sum()} phim khớp mapping tin cậy, "
          f"{(~movies['is_final']).sum()} phim chưa chiếu xong")

    decay = movie_decay_table(movies)
    print("\nSequel Decay theo franchise:")
    print(decay.to_string(index=False))

    print("\nInsight 2 (franchise có > 5 phim):")
    for col in ("sequel_decay_slope_log_real", "sequel_decay_slope_log", "sequel_decay_pct"):
        print(" ", decay_insight(decay, col))

    print("\nRatings MovieLens theo franchise:")
    print(ratings_metrics(trusted).to_string(index=False))

    # Luật cần chạy FP-Growth (chậm), nên chỉ chạy khi có --rules. --quick dùng support 0.10.
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules", action="store_true", help="chạy FP-Growth để tính chỉ số luật")
    parser.add_argument("--quick", action="store_true", help="dùng min_support nhanh (0.10)")
    args = parser.parse_args()

    rules = None
    if args.rules:
        from .config import MIN_SUPPORT, QUICK_MIN_SUPPORT
        from .miner import build_rules, mine_itemsets
        from .data_loader import build_basket
        basket, _ = build_basket(FACT_MOVIE_RATINGS_PATH)
        itemsets, _ = mine_itemsets(basket, QUICK_MIN_SUPPORT if args.quick else MIN_SUPPORT)
        rules = build_rules(basket, itemsets)

    print("\nfranchise_metrics:")
    metrics = build_franchise_metrics(movies, trusted, rules)
    print(metrics.to_string(index=False))
