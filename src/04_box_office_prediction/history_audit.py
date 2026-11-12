"""Kiểm tra độ phủ dữ liệu nhân sự cho đặc trưng lịch sử P04."""

from pathlib import Path

import pandas as pd
import numpy as np

def compute_cross_cohort_star_power(df, project_root):
    """Tính toán Star Power hồi cứu xuyên cohort kết hợp Gold bridge và P03."""
    project_root = Path(project_root)
    gold = project_root / "data" / "03_gold"

    dir_map = {}
    star_map = {}
    bp_path = gold / "bridge_movie_person.parquet"
    dp_path = gold / "dim_person.parquet"
    if bp_path.exists() and dp_path.exists():
        try:
            bp = pd.read_parquet(bp_path, columns=["movie_key", "person_key", "credit_type", "job", "credit_order"])
            dp = pd.read_parquet(dp_path, columns=["person_key", "person_name"])

            directors_gold = bp[bp["credit_type"].str.lower().eq("crew") & bp["job"].str.lower().eq("director")].merge(dp, on="person_key")
            dir_map = directors_gold.groupby("movie_key")["person_name"].first().to_dict()

            star_gold = bp[bp["credit_type"].str.lower().eq("cast") & bp["credit_order"].eq(0)].merge(dp, on="person_key")
            star_map = star_gold.groupby("movie_key")["person_name"].first().to_dict()
        except Exception:
            pass

    working = df.copy()
    if "director" in working.columns:
        working["combined_director"] = working["movie_key"].map(dir_map).fillna(working["director"])
    elif dir_map:
        working["combined_director"] = working["movie_key"].map(dir_map)
    else:
        working["combined_director"] = np.nan

    if "star" in working.columns:
        working["combined_star"] = working["movie_key"].map(star_map).fillna(working["star"])
    elif star_map:
        working["combined_star"] = working["movie_key"].map(star_map)
    else:
        working["combined_star"] = np.nan

    sorted_df = working.sort_values("year").reset_index(drop=True)
    dir_revs = {}
    star_revs = {}
    dir_priors = []
    star_priors = []

    for _, row in sorted_df.iterrows():
        d = str(row["combined_director"]).strip() if pd.notna(row["combined_director"]) else None
        s = str(row["combined_star"]).strip() if pd.notna(row["combined_star"]) else None
        dp_val = np.mean(dir_revs[d]) if d and d in dir_revs else np.nan
        sp_val = np.mean(star_revs[s]) if s and s in star_revs else np.nan
        dir_priors.append(dp_val)
        star_priors.append(sp_val)

        if "revenue" in row and pd.notna(row["revenue"]) and row["revenue"] > 0:
            rev = np.log1p(row["revenue"])
            if d:
                dir_revs.setdefault(d, []).append(rev)
            if s:
                star_revs.setdefault(s, []).append(rev)

    sorted_df["director_prior_rev"] = dir_priors
    sorted_df["star_prior_rev"] = star_priors
    return sorted_df.set_index("movie_key")[["director_prior_rev", "star_prior_rev"]]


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
