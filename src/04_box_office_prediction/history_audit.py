"""Kiểm tra độ phủ dữ liệu nhân sự cho đặc trưng lịch sử P04."""

from pathlib import Path

import pandas as pd
import numpy as np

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