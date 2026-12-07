# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/history_audit.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Mã hóa đặc trưng lịch sử thực thể (đạo diễn, diễn viên, hãng phim, franchise) theo
#            quy tắc chống rò rỉ tương lai (year < t), kiểm chứng bất biến thời gian và kiểm
#            toán độ phủ lịch sử.
# ==============================================================================

"""Kiểm tra độ phủ dữ liệu nhân sự cho đặc trưng lịch sử P04."""

from pathlib import Path

import pandas as pd
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.utils.validation import check_is_fitted


# [P04-STRICT-HISTORY] Mã hóa tiền nghiệm lịch sử đạo diễn/diễn viên/hãng phim chỉ dùng năm trước (year < t) chống look-ahead
class HistoricalEntityEncoder(TransformerMixin, BaseEstimator):
    """Thống kê các phim train có year < năm truy vấn, kể cả khi transform train.

    y là log1p doanh thu danh nghĩa. Không đọc nhãn từ X và không cập nhật
    lịch sử trong transform. Nhân sự dùng khóa đã phân giải, không ghép tên
    trùng một cách tùy ý. Đây là lịch sử hồi cứu, không chứng nhận thời điểm
    doanh thu/credits thực sự được biết trước công chiếu.
    """

    ROLES = {"director": "director_entities", "star": "star_entities",
             "studio": "studio_entities", "franchise": "franchise_entities"}

    # Khởi tạo bộ mã hóa lịch sử thực thể với hệ số làm mượt Bayesian (smoothing).
    def __init__(self, smoothing=5.0):
        self.smoothing = smoothing

    # Trích xuất và xác thực cột năm phát hành là mảng số nguyên hữu hạn.
    @staticmethod
    def _years(X):
        years = pd.to_numeric(X["year"], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(years).all() or (years % 1 != 0).any():
            raise ValueError("Nam lich su phai la so nguyen huu han.")
        return years.astype(int)

    # Chuẩn hóa cột danh sách khóa thực thể đã phân giải thành tuple chuỗi đã sắp xếp và loại trùng.
    @staticmethod
    def _entities(X, column):
        values = X[column] if column in X else [()] * len(X)
        result = []
        for value in values:
            if value is None or (isinstance(value, float) and np.isnan(value)):
                result.append(())
            elif isinstance(value, (tuple, list, set)):
                result.append(tuple(sorted(set(str(item) for item in value if item))))
            else:
                raise ValueError(f"{column} phai la danh sach khoa da phan giai.")
        return result

    # Tính tổng cộng dồn theo năm (doanh thu, số phim hit, số phim) để tra cứu lịch sử nhanh bằng
    # tìm kiếm nhị phân.
    @staticmethod
    def _prefix(rows):
        grouped = {}
        for year, revenue, hit in rows:
            total = grouped.setdefault(year, [0.0, 0.0, 0.0])
            total[0] += revenue
            total[1] += hit
            total[2] += 1
        years = np.asarray(sorted(grouped), dtype=int)
        values = np.asarray([grouped[year] for year in years], dtype=float).reshape(-1, 3)
        return years, values.cumsum(axis=0)

    # Tra cứu thống kê cộng dồn của các năm nghiêm ngặt nhỏ hơn năm truy vấn (year < t).
    @staticmethod
    def _prior(prefix, year):
        years, sums = prefix
        position = np.searchsorted(years, year, side="left") - 1
        return sums[position] if position >= 0 else np.zeros(3)

    # Học bảng tổng cộng dồn toàn cục và từng thực thể (đạo diễn, diễn viên, hãng phim, franchise)
    # từ dữ liệu huấn luyện.
    def fit(self, X, y):
        if not isinstance(X, pd.DataFrame) or X.empty or not X.index.is_unique:
            raise ValueError("Lich su can DataFrame khong rong, chi muc duy nhat.")
        if not np.isfinite(self.smoothing) or self.smoothing <= 0:
            raise ValueError("smoothing phai duong.")
        if isinstance(y, pd.Series) and not X.index.equals(y.index):
            raise ValueError("Chi muc X va y lich su khong khop.")
        target = np.asarray(y, dtype=float)
        years = self._years(X)
        if target.shape != (len(X),) or np.isinf(target).any() or (target < 0).any():
            raise ValueError("Nhan lich su phai la log1p doanh thu khop X; khong nhan vo cuc/am.")
        if "movie_key" in X and (X.movie_key.isna().any() or X.movie_key.duplicated().any()):
            raise ValueError("Khoa phim train lich su bi thieu/trung.")
        from .preprocessing import numeric_column

        # Nhãn bị xóa/không quan sát được không đóng góp vào bất kỳ thống kê
        # nào. Giữ metadata để transform phim đó bằng lịch sử trước năm t.
        observed = ~np.isnan(target)
        history = X.loc[observed]
        years, target = years[observed], target[observed]
        budget = numeric_column(history, "budget_usd").combine_first(numeric_column(history, "budget"))
        if not np.isfinite(budget).all() or (budget <= 0).any():
            raise ValueError("Lich su can ngan sach duong de tinh hit rate.")
        hits = (target >= np.log1p(2 * budget.to_numpy())).astype(float)
        self.global_prefix_ = self._prefix(list(zip(years, target, hits)))
        self.entity_prefixes_ = {}
        for role, column in self.ROLES.items():
            rows = {}
            for year, revenue, hit, entities in zip(years, target, hits, self._entities(history, column)):
                for entity in entities:
                    rows.setdefault(entity, []).append((year, revenue, hit))
            self.entity_prefixes_[role] = {entity: self._prefix(values) for entity, values in rows.items()}
        self.max_training_year_ = int(years.max()) if len(years) else None
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        return self

    # Tính các đặc trưng tiền nghiệm làm mượt (doanh thu trung bình, số phim, tỷ lệ hit) chỉ dùng dữ
    # liệu năm trước.
    def transform(self, X):
        check_is_fitted(self, "entity_prefixes_")
        years = self._years(X)
        result = pd.DataFrame(index=X.index)
        for role, column in self.ROLES.items():
            means, counts, rates = [], [], []
            for year, entities in zip(years, self._entities(X, column)):
                global_sum, global_hits, global_count = self._prior(self.global_prefix_, year)
                global_mean = global_sum / global_count if global_count else np.nan
                global_rate = global_hits / global_count if global_count else np.nan
                entity_means, entity_counts, entity_rates = [], [], []
                for entity in entities:
                    prefix = self.entity_prefixes_[role].get(entity)
                    total, hits, count = self._prior(prefix, year) if prefix is not None else np.zeros(3)
                    entity_counts.append(count)
                    if count:
                        entity_means.append((total + self.smoothing * global_mean) / (count + self.smoothing))
                        entity_rates.append((hits + self.smoothing * global_rate) / (count + self.smoothing))
                # Không giả định một thực thể không có lịch sử có sức hút bằng 0.
                means.append(float(np.mean(entity_means)) if entity_means else np.nan)
                rates.append(float(np.mean(entity_rates)) if entity_rates else np.nan)
                counts.append(float(np.mean(entity_counts)) if entity_counts else 0.0)
            result[f"{role}_prior_mean_rev_log1p" if role != "franchise" else "franchise_prior_rev_log1p"] = means
            result[f"{role}_prior_films_count"] = counts
            if role == "star":
                result["star_prior_hit_rate"] = rates
        linked = [bool(entities) for entities in self._entities(X, "franchise_entities")]
        result["is_franchise_film"] = np.asarray(linked, dtype=float)
        return result

    # Trả về mảng tên các cột đặc trưng lịch sử đầu ra theo đúng thứ tự của transform.
    def get_feature_names_out(self, input_features=None):
        names = []
        for role in self.ROLES:
            names.extend([f"{role}_prior_mean_rev_log1p" if role != "franchise" else "franchise_prior_rev_log1p", f"{role}_prior_films_count"])
            if role == "star":
                names.append("star_prior_hit_rate")
        return np.asarray(names + ["is_franchise_film"], dtype=object)


class StudioPerformanceEncoder(TransformerMixin, BaseEstimator):
    """Tỷ lệ doanh thu/ngân sách và xác suất hit của hãng, chỉ với year < t."""

    COLUMNS = (
        "studio_roi_prior", "studio_genre_roi_prior", "studio_recent_roi_prior",
        "studio_log1p_support", "studio_genre_log1p_support", "studio_budget_gap",
        "studio_breakeven_prior", "studio_high_roi_prior", "studio_blockbuster_prior",
        "studio_history_available", "studio_genre_history_available",
    )

    # Khởi tạo bộ mã hóa hiệu suất lịch sử hãng phim theo hệ số làm mượt và cửa sổ năm gần nhất.
    def __init__(self, smoothing=15., recent_years=10):
        self.smoothing = smoothing
        self.recent_years = recent_years

    # Tính tổng cộng dồn theo năm các chỉ số hiệu suất hãng phim (tỷ số, ngân sách, hòa vốn, ROI
    # cao, bom tấn, số phim).
    @staticmethod
    def _prefix(rows):
        frame = pd.DataFrame(rows, columns=["year", "ratio", "budget", "breakeven", "high", "blockbuster", "count"])
        sums = frame.groupby("year", sort=True).sum()
        return sums.index.to_numpy(), sums.to_numpy().cumsum(axis=0)

    # Truy xuất tổng cộng dồn hiệu suất của các năm nghiêm ngặt trước năm truy vấn.
    @staticmethod
    def _before(prefix, year):
        years, totals = prefix
        position = np.searchsorted(years, year, side="left") - 1
        return totals[position] if position >= 0 else np.zeros(6)

    # Sinh danh sách khóa hãng phim hoặc cặp (hãng phim, thể loại) từ một dòng dữ liệu.
    @staticmethod
    def _keys(row, group):
        studios, genres = set(row.studio_entities), set(row.genres)
        return sorted(studios) if group == "studio" else sorted((studio, genre) for studio in studios for genre in genres)

    # Học lịch sử hiệu suất cộng dồn theo hãng phim và cặp hãng phim–thể loại từ tập train.
    def fit(self, X, y):
        if isinstance(y, pd.Series) and not X.index.equals(y.index):
            raise ValueError("Chi muc hang phim va nhan khong khop.")
        years = HistoricalEntityEncoder._years(X)
        target = np.asarray(y, dtype=float)
        if (target.shape != (len(X),) or np.isinf(target).any()
                or (target[np.isfinite(target)] < 0).any() or not np.isfinite(target).any()):
            raise ValueError("Nhan doanh thu cua hang phim khong hop le.")
        if not np.isfinite(self.smoothing) or self.smoothing <= 0 or self.recent_years <= 0:
            raise ValueError("Tham so lam tron va cua so lich su phai duong.")
        if not X.index.is_unique or X.movie_key.duplicated().any() or X.movie_key.isna().any():
            raise ValueError("Ma phim lich su bi trung/thieu.")
        if not np.isfinite(X.budget).all() or X.budget.le(0).any() or not np.isfinite(X.budget_real_log1p).all():
            raise ValueError("Ngan sach lich su phai duong va co CPI.")
        self.movie_years_ = dict(zip(X.movie_key, years))
        grouped = {"studio": {}, "studio_genre": {}}
        global_rows = []
        for row, year, outcome in zip(X.itertuples(), years, target):
            if not np.isfinite(outcome):
                continue
            ratio = outcome - np.log1p(row.budget)
            record = (int(year), float(np.clip(ratio, -4., 4.)), row.budget_real_log1p,
                      float(outcome >= np.log1p(row.budget)), float(outcome >= np.log1p(2*row.budget)),
                      float(outcome >= np.log1p(3.5*row.budget)), 1.)
            global_rows.append(record)
            for group in grouped:
                for entity in self._keys(row, group):
                    grouped[group].setdefault(entity, []).append(record)
        self.global_prefix_ = self._prefix(global_rows)
        self.prefixes_ = {group: {key: self._prefix(rows) for key, rows in mapping.items()}
                          for group, mapping in grouped.items()}
        return self

    # Tính các đặc trưng hiệu suất hãng phim trước thời điểm phát hành, bảo vệ chống thay đổi năm
    # của cùng mã phim.
    def transform(self, X):
        check_is_fitted(self, "prefixes_")
        years = HistoricalEntityEncoder._years(X)
        result = pd.DataFrame(np.nan, index=X.index, columns=self.COLUMNS)
        for row, year in zip(X.itertuples(), years):
            prior_year = self.movie_years_.get(row.movie_key)
            if prior_year is not None and prior_year != year:
                raise ValueError("Nam phat hanh cua cung ma phim thay doi.")
            global_stats = self._before(self.global_prefix_, year)
            global_mean = global_stats[:-1] / global_stats[-1] if global_stats[-1] else np.full(5, np.nan)
            summaries = {}
            for group in self.prefixes_:
                values, counts, recent = [], [], []
                for key in self._keys(row, group):
                    prefix = self.prefixes_[group].get(key)
                    if prefix is None:
                        continue
                    past = self._before(prefix, year)
                    if past[-1] == 0:
                        continue
                    values.append((past[:-1]+self.smoothing*global_mean)/(past[-1]+self.smoothing))
                    counts.append(past[-1])
                    window = past - self._before(prefix, year-self.recent_years)
                    recent.append((window[0]+self.smoothing*global_mean[0])/(window[-1]+self.smoothing))
                summaries[group] = (np.mean(values, axis=0), np.mean(counts), np.mean(recent)) if values else (None, 0., np.nan)
            studio, count, recent = summaries["studio"]
            pair, pair_count, _ = summaries["studio_genre"]
            result.loc[row.Index, "studio_history_available"] = float(studio is not None)
            result.loc[row.Index, "studio_genre_history_available"] = float(pair is not None)
            if studio is not None:
                result.loc[row.Index, ["studio_roi_prior", "studio_recent_roi_prior", "studio_log1p_support",
                                      "studio_budget_gap", "studio_breakeven_prior", "studio_high_roi_prior",
                                      "studio_blockbuster_prior"]] = [
                    studio[0], recent, np.log1p(count), row.budget_real_log1p-studio[1], *studio[2:]]
            if pair is not None:
                result.loc[row.Index, ["studio_genre_roi_prior", "studio_genre_log1p_support"]] = [pair[0], np.log1p(pair_count)]
        return result

    # Trả về danh sách tên các cột đặc trưng hiệu suất hãng phim đầu ra.
    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.COLUMNS, dtype=object)


# Kiểm chứng bất biến thời gian của HistoricalEntityEncoder bằng cách sửa hoặc xóa nhãn các năm >= t
# và xác nhận đầu ra tại năm t không đổi.
def verify_temporal_invariance(X, y, *, smoothing=5.0):
    """Đối chiếu mọi phim/mọi năm t sau khi đổi hoặc xóa nhãn year >= t."""
    target = pd.Series(np.asarray(y, dtype=float), index=X.index)
    baseline = HistoricalEntityEncoder(smoothing=smoothing).fit_transform(X, target)
    columns = [name for name in baseline if "_prior_" in name]
    checked_years = sorted(pd.to_numeric(X.year).astype(int).unique().tolist())
    for year in checked_years:
        query = X.year.eq(year)
        future = X.year.ge(year)
        for mode in ("changed", "removed"):
            modified = target.copy()
            modified.loc[future] = modified.loc[future] + np.log(100.0) if mode == "changed" else np.nan
            result = HistoricalEntityEncoder(smoothing=smoothing).fit(X, modified).transform(X.loc[query])
            try:
                pd.testing.assert_frame_equal(baseline.loc[query, columns], result[columns], check_exact=True)
            except AssertionError as exc:
                raise ValueError(f"Temporal leakage at year {year}, labels {mode}.") from exc
    return {"passed": True, "movies_checked": len(X), "years_checked": checked_years,
            "statistics_checked": columns, "checks": ["changed_labels_year_ge_t", "removed_labels_year_ge_t"],
            "max_absolute_difference": 0.0}

# Tính đặc trưng sức mạnh đạo diễn và ngôi sao bằng HistoricalEntityEncoder chống rò rỉ cùng năm và
# tương lai.
def compute_cross_cohort_star_power(df, project_root):
    """API khảo sát cũ, nay dùng encoder chặn cả nhãn cùng năm và tương lai."""
    from . import config, data

    raw, _, _ = data.attach_source_metadata(
        df, input_root=Path(project_root).resolve(), p02_run=config.ensure_p02_run(),
    )
    features = HistoricalEntityEncoder().fit_transform(raw, np.log1p(df.revenue))
    features.index = df.movie_key
    return features[["director_prior_mean_rev_log1p", "star_prior_mean_rev_log1p"]].rename(
        columns={"director_prior_mean_rev_log1p": "director_prior_rev", "star_prior_mean_rev_log1p": "star_prior_rev"})


# Thống kê độ phủ đạo diễn và tối đa ba diễn viên chính từ bảng bridge_movie_person Gold.
def report_person_coverage(movie_keys, project_root):
    """Thống kê đạo diễn và tối đa ba diễn viên theo thứ tự credits."""
    project_root = Path(project_root)

    credits = pd.read_parquet(
        project_root
        / "data"
        / "03_gold"
        / "bridge_movie_person.parquet",
        columns=["movie_key", "person_key", "credit_type", "job", "credit_order"],
    )

    credits = credits.loc[
        credits["movie_key"].isin(movie_keys)
    ].copy()

    role = credits["credit_type"].fillna("").str.casefold()
    job = credits["job"].fillna("").str.casefold()

    directors = credits.loc[
        role.eq("crew") & job.eq("director")
    ]

    top_cast = credits.loc[
        role.eq("cast") & credits["credit_order"].between(0, 2)
    ]

    director_counts = directors.groupby("movie_key")["person_key"].nunique()
    cast_counts = top_cast.groupby("movie_key")["person_key"].nunique()

    summary = {
        "so_phim_train": len(movie_keys),
        "phim_co_dao_dien": director_counts.index.nunique(),
        "phim_co_it_nhat_1_dien_vien_top_3": cast_counts.index.nunique(),
        "phim_co_du_3_dien_vien_top_3": int((cast_counts >= 3).sum()),
    }

    return summary

# Kiểm tra độ phủ lịch sử doanh thu các năm trước của đạo diễn và diễn viên chính cho tập phim đầu
# vào.
def report_prior_revenue_coverage(
    train_metadata,
    project_root,
    exclude_keys=(),
    max_history_year=None,
    return_history=False,
):
    """Kiểm tra sơ bộ lịch sử doanh thu ở các năm trước.

    Lịch sử xét các credits đạo diễn hoặc diễn viên top 3.
    Kết quả không chứng nhận ngày doanh thu được công bố.
    """
    project_root = Path(project_root)
    gold = project_root / "data" / "03_gold"

    credits = pd.read_parquet(
        gold / "bridge_movie_person.parquet",
        columns=[
            "movie_key",
            "person_key",
            "credit_type",
            "job",
            "credit_order",
        ],
    )

    finance = pd.read_parquet(
        gold / "fact_box_office_financials.parquet",
        columns=["movie_key", "revenue"],
    )

    movies = pd.read_parquet(
        gold / "dim_movie.parquet",
        columns=["movie_key", "release_year"],
    )

    role = credits["credit_type"].fillna("").str.casefold()
    job = credits["job"].fillna("").str.casefold()

    is_director = role.eq("crew") & job.eq("director")
    is_top_cast = (
        role.eq("cast") & credits["credit_order"].between(0, 2)
    )

    selected_credits = credits.loc[
        is_director | is_top_cast,
        ["movie_key", "person_key", "credit_type"],
    ].drop_duplicates()

    targets = train_metadata[["movie_key", "year"]].merge(
        selected_credits,
        on="movie_key",
        how="inner",
        validate="one_to_many",
    )

    previous = selected_credits.merge(
        finance.loc[finance["revenue"] > 0],
        on="movie_key",
        how="inner",
        validate="many_to_one",
    ).merge(
        movies,
        on="movie_key",
        how="inner",
        validate="many_to_one",
    )

    previous = previous.rename(columns={
        "movie_key": "previous_movie_key",
        "release_year": "previous_year",
        "credit_type": "previous_role",
    })

    pairs = targets.merge(
        previous,
        on="person_key",
        how="inner",
        validate="many_to_many",
    )

    # Chỉ xét phim khác có năm phát hành sớm hơn năm phim mục tiêu.
    earlier = pairs.loc[
        pairs["previous_movie_key"].ne(pairs["movie_key"])
        & pairs["previous_year"].lt(pairs["year"])
    ]

    # Giữ cùng vai trò giữa phim hiện tại và phim trước.
    current_role = earlier["credit_type"].fillna("").str.casefold()
    previous_role = earlier["previous_role"].fillna("").str.casefold()

    earlier = earlier.loc[
        current_role.eq(previous_role)
        & ~earlier["previous_movie_key"].isin(exclude_keys)
        & np.isfinite(earlier["revenue"])
    ].copy()

    # Đóng băng lịch sử nếu thực nghiệm yêu cầu.
    if max_history_year is not None:
        earlier = earlier.loc[
            earlier["previous_year"].le(max_history_year)
        ].copy()
    earlier["role"] = earlier["credit_type"].str.casefold()
    earlier["prior_log_revenue"] = np.log1p(earlier["revenue"])

    # Tính trung bình phim trước cho từng người trước,
    # sau đó mới lấy trung bình các người trong một phim.
    per_person = earlier.groupby(
        ["movie_key", "role", "person_key"]
    ).agg(
        mean_prior_log_revenue=("prior_log_revenue", "mean"),
        prior_film_count=("previous_movie_key", "nunique"),
    ).reset_index()

    candidates = train_metadata[["movie_key"]].copy()

    for role_name, prefix in [
        ("crew", "director"),
        ("cast", "cast"),
    ]:
        role_history = per_person.loc[
            per_person["role"].eq(role_name)
        ]

        movie_history = role_history.groupby("movie_key").agg(
            power=("mean_prior_log_revenue", "mean"),
            people_with_history=("person_key", "nunique"),
        ).reset_index()

        movie_history = movie_history.rename(columns={
            "power": f"{prefix}_power_candidate",
            "people_with_history": f"{prefix}_people_with_history",
        })

        candidates = candidates.merge(
            movie_history,
            on="movie_key",
            how="left",
            validate="one_to_one",
        )

    summary = {
        "so_phim_train": len(train_metadata),
        "phim_co_director_power": (
            candidates["director_power_candidate"].notna().sum()
        ),
        "phim_co_cast_power": (
            candidates["cast_power_candidate"].notna().sum()
        ),
    }

    if return_history:
        return summary, candidates, earlier

    return summary, candidates

# Thống kê các phim cùng franchise phát hành ở những năm trước dựa trên mapping franchise tin cậy
# của P02.
def report_franchise_history(
    train_metadata,
    run_dir,
    project_root,
    exclude_keys=(),
    max_history_year=None,
):
    """Kiểm tra phim cùng franchise có năm phát hành sớm hơn."""
    membership = pd.read_parquet(
        Path(run_dir) / "features" / "trusted_franchise_membership.parquet",
        columns=["movie_key", "franchise_name"],
    )

    movies = pd.read_parquet(
        Path(project_root) / "data" / "03_gold" / "dim_movie.parquet",
        columns=["movie_key", "title", "release_year"],
    )

    targets = train_metadata[["movie_key", "year"]].merge(
        membership,
        on="movie_key",
        how="inner",
        validate="one_to_many",
    )

    previous = membership.merge(
        movies,
        on="movie_key",
        how="inner",
        validate="many_to_one",
    ).rename(columns={
        "movie_key": "previous_movie_key",
        "title": "previous_title",
        "release_year": "previous_year",
    })

    pairs = targets.merge(
        previous,
        on="franchise_name",
        how="inner",
        validate="many_to_many",
    )

    earlier = pairs.loc[
        pairs["previous_movie_key"].ne(pairs["movie_key"])
        & pairs["previous_year"].lt(pairs["year"])
        & ~pairs["previous_movie_key"].isin(exclude_keys)
    ].copy()

    if max_history_year is not None:
        earlier = earlier.loc[
            earlier["previous_year"].le(max_history_year)
        ].copy()
        
    summary = {
        "so_phim_train": len(train_metadata),
        "phim_co_mapping_franchise": targets["movie_key"].nunique(),
        "phim_co_franchise_truoc_do": earlier["movie_key"].nunique(),
        "so_cap_phim_va_phim_truoc": len(earlier),
    }

    return summary, earlier


# Đánh giá hồi cứu tác động của đặc trưng số phim franchise trước đó trên các fold train nội bộ và
# tập validation.
def compare_franchise_retrospective(
    X_train,
    y_train,
    train_metadata,
    X_valid,
    y_valid,
    valid_metadata,
    project_root,
    run_dir,
    exclude_keys=(),
    *,
    train_end_year,
    periods=None,
):
    """So sánh franchise snapshot hồi cứu trên train nội bộ và validation.

    Mỗi tuple trong periods gồm (năm cuối train, năm đầu và cuối validation).
    Không có mapping là NaN; số 0 chỉ nói không thấy phim trước trong mapping.
    Năm phim trước không chứng nhận mapping có sẵn tại thời điểm dự báo.
    """
    from sklearn.linear_model import HuberRegressor, Ridge
    from sklearn.metrics import mean_squared_error

    from .experiments import make_pipeline

    if periods is None:
        from . import config
        periods = config.FOLD_PERIODS
    if not periods:
        raise ValueError("Can it nhat mot fold trong train.")
    previous_end = None
    for cutoff, start, end in periods:
        if (not cutoff < start <= end <= train_end_year
                or (previous_end is not None and start <= previous_end)):
            raise ValueError("Cac fold phai theo thu tu va khong chong lan trong train.")
        previous_end = end

    for name, X, y, metadata in (
        ("train", X_train, y_train, train_metadata),
        ("validation", X_valid, y_valid, valid_metadata),
    ):
        if not isinstance(X, pd.DataFrame) or X.empty or X.columns.has_duplicates:
            raise ValueError(f"{name}: X phai la DataFrame khong rong, cot khong trung.")
        if not (X.index.equals(y.index) and X.index.equals(metadata.index)):
            raise ValueError(f"{name}: chi muc X, y va metadata khong khop.")
        if not X.index.is_unique or not metadata["movie_key"].is_unique:
            raise ValueError(f"{name}: chi muc hoac ma phim bi trung.")
        if metadata["movie_key"].isna().any():
            raise ValueError(f"{name}: ma phim bi thieu.")
        if not np.isfinite(metadata["year"].to_numpy(dtype=float)).all():
            raise ValueError(f"{name}: nam khong huu han.")
        if not np.isfinite(y.to_numpy(dtype=float)).all():
            raise ValueError(f"{name}: muc tieu khong huu han.")

    if not X_train.columns.equals(X_valid.columns):
        raise ValueError("Danh sach hoac thu tu dac trung train/validation khong khop.")
    if not X_train.index.intersection(X_valid.index).empty:
        raise ValueError("Chi muc train va validation bi trung.")
    if set(train_metadata["movie_key"]) & set(valid_metadata["movie_key"]):
        raise ValueError("Ma phim train va validation bi trung.")
    if set(exclude_keys) & (set(train_metadata["movie_key"]) | set(valid_metadata["movie_key"])):
        raise ValueError("Train hoac validation chua ma phim dang cach ly.")
    if (train_metadata["year"] > train_end_year).any() or (
        valid_metadata["year"] <= train_end_year
    ).any():
        raise ValueError("Nam train/validation khong dung thu tu cutoff.")

    feature_name = "franchise_previous_movie_count_snapshot"
    if feature_name in X_train:
        raise ValueError("Ten cot franchise da ton tai trong X.")
    membership = pd.read_parquet(
        Path(run_dir) / "features" / "trusted_franchise_membership.parquet",
        columns=["movie_key"],
    )
    mapped_keys = set(membership["movie_key"])

    # Tạo cột số lượng phim cùng franchise phát hành trước mốc cutoff cho một tập metadata.
    def history_feature(metadata, cutoff):
        summary, earlier = report_franchise_history(
            metadata,
            run_dir,
            project_root,
            exclude_keys=exclude_keys,
            max_history_year=cutoff,
        )
        counts = earlier.groupby("movie_key")["previous_movie_key"].nunique()
        values = metadata["movie_key"].map(counts).astype(float)
        values = values.where(~metadata["movie_key"].isin(mapped_keys), values.fillna(0.0))
        return values.rename(feature_name), summary

    folds = []
    for cutoff, start, end in periods:
        if not cutoff < start <= end <= train_end_year:
            raise ValueError("Moc train noi bo va validation khong hop le.")
        fit_mask = train_metadata["year"].le(cutoff)
        eval_mask = train_metadata["year"].between(start, end)
        if not fit_mask.any() or not eval_mask.any():
            raise ValueError(f"Tap noi bo {start}-{end} rong.")
        folds.append((
            f"{start}-{end}", cutoff,
            X_train.loc[fit_mask], y_train.loc[fit_mask], train_metadata.loc[fit_mask],
            X_train.loc[eval_mask], y_train.loc[eval_mask], train_metadata.loc[eval_mask],
        ))
    folds.append((
        "validation", train_end_year,
        X_train, y_train, train_metadata,
        X_valid, y_valid, valid_metadata,
    ))

    rows = []
    for label, cutoff, X_fit, y_fit, meta_fit, X_eval, y_eval, meta_eval in folds:
        feature_fit, fit_summary = history_feature(meta_fit, cutoff)
        feature_eval, eval_summary = history_feature(meta_eval, cutoff)
        for model_name, estimator in (
            ("huber", lambda: HuberRegressor(epsilon=1.35, max_iter=30000)),
            ("ridge", lambda: Ridge(alpha=1.0)),
        ):
            base = make_pipeline(estimator(), scale=True)
            base.fit(X_fit, y_fit)
            base_rmse = float(np.sqrt(mean_squared_error(y_eval, base.predict(X_eval))))
            augmented_rmse = np.nan
            if feature_fit.notna().any():
                augmented = make_pipeline(estimator(), scale=True)
                augmented.fit(X_fit.assign(**{feature_name: feature_fit}), y_fit)
                prediction = augmented.predict(X_eval.assign(**{feature_name: feature_eval}))
                augmented_rmse = float(np.sqrt(mean_squared_error(y_eval, prediction)))
            rows.append({
                "period": label,
                "history_cutoff_year": cutoff,
                "model": model_name,
                "train_movies": len(X_fit),
                "train_mapped": fit_summary["phim_co_mapping_franchise"],
                "train_with_previous": fit_summary["phim_co_franchise_truoc_do"],
                "evaluation_movies": len(X_eval),
                "evaluation_mapped": eval_summary["phim_co_mapping_franchise"],
                "evaluation_with_previous": eval_summary["phim_co_franchise_truoc_do"],
                "rmse_log_base": base_rmse,
                "rmse_log_with_franchise": augmented_rmse,
                "coverage_status": "LOW" if feature_fit.notna().sum() < 30 else "REVIEW",
                "temporal_status": "RETROSPECTIVE_UNVERIFIED",
            })
    return pd.DataFrame(rows)


# Khảo sát hồi cứu riêng nhóm đặc trưng Star Power lịch sử trên các fold thời gian trong train và
# tập validation.
def compare_prior_power_on_folds(
    X_train, y_train, metadata_train, X_valid, y_valid, metadata_valid,
    project_root, *, exclude_keys=(), train_end_year,
    periods=None,
):
    """Khảo sát hồi cứu riêng Star Power; không phải đặc trưng P02 được duyệt.

    Lịch sử phim trước được giới hạn theo năm; nguồn snapshot không chứng
    minh thời điểm biết doanh thu hoặc credits trước cutoff.
    """
    from sklearn.linear_model import HuberRegressor, Ridge
    from sklearn.metrics import mean_squared_error
    from .experiments import make_pipeline

    if periods is None:
        from . import config
        periods = config.FOLD_PERIODS
    if not periods:
        raise ValueError("Can it nhat mot fold trong train.")
    previous_end = None
    for cutoff, start, end in periods:
        if (not cutoff < start <= end <= train_end_year
                or (previous_end is not None and start <= previous_end)):
            raise ValueError("Cac fold phai theo thu tu va khong chong lan trong train.")
        previous_end = end

    if not (
        X_train.index.equals(y_train.index)
        and X_train.index.equals(metadata_train.index)
        and X_valid.index.equals(y_valid.index)
        and X_valid.index.equals(metadata_valid.index)
    ):
        raise ValueError("Chi muc X, y va metadata khong khop.")
    if not X_train.index.is_unique or not X_valid.index.is_unique:
        raise ValueError("Chi muc train hoac validation bi trung.")
    if not X_train.index.intersection(X_valid.index).empty:
        raise ValueError("Train va validation chong lan.")
    if not X_train.columns.equals(X_valid.columns):
        raise ValueError("Dac trung train va validation khong khop.")
    for metadata in (metadata_train, metadata_valid):
        if metadata["movie_key"].isna().any() or not metadata["movie_key"].is_unique:
            raise ValueError("Ma phim bi thieu hoac trung.")
    train_keys = set(metadata_train["movie_key"])
    valid_keys = set(metadata_valid["movie_key"])
    if train_keys & valid_keys or set(exclude_keys) & (train_keys | valid_keys):
        raise ValueError("Ma phim chong lan hoac nam trong danh sach cach ly.")
    if not np.isfinite(metadata_train["year"].to_numpy(dtype=float)).all():
        raise ValueError("Nam train phai huu han.")
    if not np.isfinite(metadata_valid["year"].to_numpy(dtype=float)).all():
        raise ValueError("Nam validation phai huu han.")
    if metadata_train["year"].max() > train_end_year or metadata_valid["year"].min() <= train_end_year:
        raise ValueError("Nam train/validation khong dung moc thoi gian.")

    power_columns = ["director_power_candidate", "cast_power_candidate"]
    if set(power_columns).intersection(X_train.columns):
        raise ValueError("Cot ung vien power da co trong ma tran goc.")

    # Ghép các cột đặc trưng Star Power tính đến mốc cutoff vào ma trận đặc trưng X.
    def add_power(X, metadata, cutoff):
        _, candidates = report_prior_revenue_coverage(
            metadata, project_root, exclude_keys=exclude_keys,
            max_history_year=cutoff,
        )
        if candidates["movie_key"].duplicated().any():
            raise ValueError("Ma phim power bi trung.")
        power = candidates.set_index("movie_key")[power_columns].reindex(
            metadata["movie_key"].to_numpy()
        )
        power.index = metadata.index
        return pd.concat([X, power], axis=1), power

    # Huấn luyện pipeline chuẩn hóa trên tập fit và trả về RMSE log trên tập kiểm tra.
    def score(X_fit, y_fit, X_check, y_check, estimator):
        model = make_pipeline(estimator, scale=True)
        model.fit(X_fit, y_fit)
        prediction = model.predict(X_check)
        return float(np.sqrt(mean_squared_error(y_check, prediction)))

    rows = []
    seen = pd.Series(False, index=metadata_train.index)
    for end, start, stop in periods:
        if not end < start <= stop or stop > train_end_year:
            raise ValueError("Moc thoi gian noi bo khong hop le.")
        fit_mask = metadata_train["year"].le(end)
        check_mask = metadata_train["year"].between(start, stop)
        if not fit_mask.any() or not check_mask.any():
            raise ValueError("Mot tap noi bo rong.")
        if (seen & check_mask).any():
            raise ValueError("Cac giai doan validation noi bo chong lan.")
        seen |= check_mask
        X_fit, X_check = X_train.loc[fit_mask], X_train.loc[check_mask]
        y_fit, y_check = y_train.loc[fit_mask], y_train.loc[check_mask]
        with_fit, _ = add_power(X_fit, metadata_train.loc[fit_mask], end)
        with_check, coverage = add_power(X_check, metadata_train.loc[check_mask], end)
        for name, estimator in (
            ("huber", HuberRegressor(epsilon=1.35, max_iter=30000)),
            ("ridge", Ridge(alpha=1.0)),
        ):
            rows.append({
                "giai_doan": f"{start}-{stop}", "model": name,
                "rmse_goc": score(X_fit, y_fit, X_check, y_check, estimator),
                "rmse_them_power": score(with_fit, y_fit, with_check, y_check, estimator),
                "so_phim": len(X_check),
                "co_director_power": int(coverage[power_columns[0]].notna().sum()),
                "co_cast_power": int(coverage[power_columns[1]].notna().sum()),
            })

    with_train, _ = add_power(X_train, metadata_train, train_end_year)
    with_valid, coverage = add_power(X_valid, metadata_valid, train_end_year)
    for name, estimator in (
        ("huber", HuberRegressor(epsilon=1.35, max_iter=30000)),
        ("ridge", Ridge(alpha=1.0)),
    ):
        rows.append({
            "giai_doan": "validation", "model": name,
            "rmse_goc": score(X_train, y_train, X_valid, y_valid, estimator),
            "rmse_them_power": score(with_train, y_train, with_valid, y_valid, estimator),
            "so_phim": len(X_valid),
            "co_director_power": int(coverage[power_columns[0]].notna().sum()),
            "co_cast_power": int(coverage[power_columns[1]].notna().sum()),
        })
    result = pd.DataFrame(rows)
    result["rmse_thay_doi"] = result["rmse_them_power"] - result["rmse_goc"]
    return result
