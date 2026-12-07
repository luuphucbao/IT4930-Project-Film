# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/data.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Nạp, ghép nối, kiểm chứng và làm giàu dữ liệu đầu vào từ P01 Gold/Silver, P02 và
#            P03 cho bài toán huấn luyện hồi quy, phân loại ROI và suy luận danh mục phim.
# ==============================================================================

"""Các hàm chuẩn bị dữ liệu cho thực nghiệm P04."""

import numpy as np
import pandas as pd


# Đối chiếu và ghép metadata sản xuất từ Gold/Silver theo mã phim, năm phát hành và IMDb/tên chuẩn
# hóa mà không đọc nhãn tài chính.
def verified_production_metadata(raw, metadata, root):
    """Nối metadata sản xuất theo mã, năm và IMDb/tên; không đọc nhãn tài chính."""
    from pathlib import Path
    from . import config
    from .preprocessing import normalize_entity

    silver = Path(root) / "data/02_silver"
    gold = pd.read_parquet(config.gold_table_paths(root)["dim_movie"], columns=["movie_key", "imdb_id"])
    titles = pd.read_parquet(silver / "silver_movie.parquet",
                             columns=["tmdb_id", "release_year", "imdb_id", "movie_title"])
    titles = titles.rename(columns={"tmdb_id": "movie_key", "imdb_id": "silver_imdb"})
    matched = metadata[["movie_key", "year", "title"]].merge(gold, on="movie_key", how="left", validate="1:1")
    matched = matched.merge(titles, on="movie_key", how="left", validate="1:1")
    gold_id = matched.imdb_id.astype("string").str.strip()
    silver_id = matched.silver_imdb.astype("string").str.strip()
    both = gold_id.fillna("").ne("") & silver_id.fillna("").ne("")
    title = matched.title.fillna("").map(normalize_entity)
    same_title = title.ne("") & title.eq(matched.movie_title.fillna("").map(normalize_entity))
    same_film = matched.year.eq(matched.release_year) & np.where(
        both, gold_id.eq(silver_id).fillna(False) & gold_id.str.fullmatch(r"tt[0-9]+", na=False), same_title)
    keys = matched.loc[same_film, "movie_key"]
    result = pd.DataFrame(index=raw.index)
    for name, column in (("company", "company_id"), ("country", "country_code"), ("language", "language_code")):
        rows = pd.read_parquet(silver / f"silver_movie_{name}.parquet", columns=["tmdb_id", column])
        rows = rows.loc[rows.tmdb_id.isin(keys)].dropna().drop_duplicates()
        groups = rows.groupby("tmdb_id")[column].agg(lambda s: tuple(sorted(set(s.astype(str)))))
        result[name] = raw.movie_key.map(groups).map(lambda value: value if isinstance(value, tuple) else ())
    result["supported"] = result.company.map(bool) & result.country.map(bool)
    return result


# Nạp trực tiếp bảng phân tích P03 và bảng đặc trưng ứng viên P02 từ đường dẫn đã tự động định vị.
def load_raw_data(*, p03_path=None, p02_run=None):
    """Nạp trực tiếp bảng P03 và bảng đặc trưng P02 với tự động định vị zero-config."""
    from . import config
    resolved_p03 = config.ensure_p03_path(p03_path)
    resolved_p02 = config.ensure_p02_run(p02_run)
    df3 = pd.read_parquet(resolved_p03)
    df2 = pd.read_parquet(resolved_p02 / "features" / "p04_candidate_features.parquet")
    return df3, df2


# Mở kết nối DuckDB trong bộ nhớ và gắn các bảng Gold Parquet thành view chỉ đọc.
def open_gold_catalog(*, input_root=None, tables=None):
    """Mở DuckDB trong bộ nhớ, đọc trực tiếp Gold Parquet, không sửa dữ liệu P01.

    Dùng ``with open_gold_catalog() as connection`` để tự đóng kết nối.
    Chỉ tạo views; không cần CSDL DuckDB chứa đường dẫn từ máy khác.
    """
    import duckdb
    from . import config

    paths = config.gold_table_paths(input_root, tables=tables)
    connection = duckdb.connect(":memory:")
    try:
        for name, path in paths.items():
            connection.read_parquet(str(path)).create_view(name)
    except Exception:
        connection.close()
        raise
    return connection


# Xây dựng danh mục phim phục vụ suy luận chỉ từ các cột metadata tiền phát hành, tuyệt đối không
# đọc nhãn doanh thu.
def load_inference_catalog(*, p03_path=None, p02_run=None, input_root=None):
    """Build catalog inputs from metadata only; never read financial targets.

    Keep labels outside this path, including when a dashboard later displays
    actual revenue for a selected movie. Snapshot counts and titles are not fixed.
    """
    import pyarrow.parquet as pq
    from . import config, data_checks

    source = config.ensure_p03_path(p03_path)
    run = config.ensure_p02_run(p02_run)
    root = config.INPUT_ROOT if input_root is None else input_root
    allowed = ["movie_key", "title", "year", "cohort", "release_month", "budget", "runtime_min",
               "genre", "primary_genre_tmdb", "mpaa", "country", "company",
               "director", "star", "franchise_key"]
    columns = [name for name in allowed if name in pq.read_schema(source).names]
    frame = pd.read_parquet(source, columns=columns)
    candidates = pd.read_parquet(run / "features/p04_candidate_features.parquet")
    if frame.movie_key.duplicated().any() or candidates.movie_key.duplicated().any():
        raise ValueError("Catalog P04 có movie_key trùng; không tự chọn bản ghi.")
    from pathlib import Path
    root = Path(root)
    suspects = pd.read_csv(config.ensure_p03_suspects(root), usecols=["movie_key"])
    kaggle = pd.read_parquet(root / "data/02_silver/silver_kaggle_movie.parquet", columns=["tmdb_id"])
    quarantined = (frame.movie_key.isin(suspects.movie_key)
                   & frame.movie_key.isin(kaggle.tmdb_id.dropna()) & frame.cohort.eq("archive"))
    quarantine_count = int(quarantined.sum())
    frame = frame.loc[~quarantined].copy()
    merged = frame.merge(candidates, on="movie_key", how="left", validate="one_to_one",
                         suffixes=("", "_p02"))
    data_checks.validate_candidate_budgets(merged)
    raw, _, provenance = attach_source_metadata(merged, input_root=root, p02_run=run)
    provenance["identity_quarantine_rows"] = quarantine_count
    raw = raw.rename(columns={"budget": "budget_usd"})
    # No membership found in a snapshot is not proof of a standalone film.
    raw["franchise_known"] = raw.franchise_entities.map(bool).astype(int)
    metadata = frame[["movie_key", "title", "year"]].copy()
    return metadata, raw, provenance


# Chia X, y và metadata thành ba tập train/validation/test theo các mốc năm tăng dần mà vẫn giữ
# nguyên giá trị khuyết trong X.
def split_regression_data(
    X,
    y,
    metadata,
    *,
    train_end_year,
    validation_end_year,
    test_end_year,
):
    """Chia dữ liệu theo năm, giữ nguyên giá trị thiếu trong X."""

    # Kiểm tra điều kiện tiền đề và ném ValueError với thông báo cụ thể nếu không thỏa mãn.
    def require(condition, message):
        if not condition:
            raise ValueError(message)

    require(
        train_end_year < validation_end_year < test_end_year,
        "Cac moc nam phai tang dan.",
    )
    require(
        X.index.equals(y.index) and X.index.equals(metadata.index),
        "Chi muc X, y va metadata khong khop.",
    )
    require(X.index.is_unique, "Chi muc dong bi trung.")
    require(
        metadata["movie_key"].notna().all()
        and metadata["movie_key"].is_unique,
        "Ma phim bi thieu hoac trung.",
    )

    years = metadata["year"]
    require(
        np.isfinite(years.to_numpy(dtype=float)).all()
        and years.le(test_end_year).all(),
        "Nam bi thieu, vo cuc hoac vuot pham vi thuc nghiem.",
    )

    masks = {
        "train": years.le(train_end_year),
        "validation": years.between(
            train_end_year + 1, validation_end_year
        ),
        "test": years.between(
            validation_end_year + 1, test_end_year
        ),
    }

    splits = {}
    for name, mask in masks.items():
        X_part = X.loc[mask].copy()
        y_part = y.loc[mask].copy()
        meta_part = metadata.loc[mask].copy()
        meta_part["split"] = name

        require(not X_part.empty, f"Tap {name} rong.")
        require(
            not np.isinf(X_part.to_numpy(dtype=float)).any(),
            f"Tap {name} co dac trung vo cuc.",
        )
        require(
            np.isfinite(y_part.to_numpy(dtype=float)).all(),
            f"Tap {name} co muc tieu thieu/vo cuc.",
        )

        splits[name] = {
            "X": X_part,
            "y": y_part,
            "metadata": meta_part,
        }

    keys = pd.concat([
        part["metadata"]["movie_key"] for part in splits.values()
    ])
    require(
        len(keys) == len(metadata) and keys.is_unique,
        "Chia tap lam mat phim hoac trung phim.",
    )
    require(
        splits["train"]["metadata"]["year"].max()
        < splits["validation"]["metadata"]["year"].min()
        and splits["validation"]["metadata"]["year"].max()
        < splits["test"]["metadata"]["year"].min(),
        "Thu tu thoi gian khong hop le.",
    )
    require(
        not splits["train"]["X"].isna().all().any(),
        "Train co dac trung thieu hoan toan.",
    )

    return splits

# Lọc các phim lịch sử có năm phát hành không vượt end_year và loại bỏ các movie_key đang nằm trong
# danh sách cách ly định danh.
def select_historical_candidates(merged, hold_keys, *, end_year):
    """Giữ phim lịch sử ngoài danh sách đang rà soát định danh."""
    return merged.loc[
        merged["year"].le(end_year) & ~merged["movie_key"].isin(hold_keys)
    ].copy()


# Bổ sung các cột đặc trưng tĩnh vào DataFrame ứng viên mà không điền giả các giá trị tháng hoặc
# thời lượng bị thiếu.
def enrich_candidate_dataframe(df):
    """Tính đặc trưng Commit 2 mà không điền giả tháng/thời lượng bị thiếu."""
    from .preprocessing import enrich_static_features

    result = df.copy()
    features = enrich_static_features(df)
    for name in features:
        result[name] = features[name]
    return result


# Đọc tĩnh bảng chỉ số CPI_U từ mã nguồn config P03 bằng AST để tránh side effect khi import.
def load_cpi_reference(input_root, *, base_year=2024):
    """Đọc bảng CPI đã bàn giao trong mã P03, không import module có side effect."""
    import ast
    from pathlib import Path

    path = Path(input_root) / "src/03_eda_analytics/config.py"
    assignments = {}
    for node in ast.parse(path.read_text(encoding="utf-8-sig")).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in {"CPI_U", "BASE_CPI_YEAR"}:
                    assignments[target.id] = ast.literal_eval(node.value)
    values = assignments.get("CPI_U", {})
    if base_year not in values or any(not np.isfinite(v) or v <= 0 for v in values.values()):
        raise ValueError("Bang CPI P03 khong hop le hoac thieu nam goc P04.")
    return values, assignments.get("BASE_CPI_YEAR"), path


# Điền bổ sung tháng phát hành bị thiếu từ tệp bằng chứng đã xác minh khớp IMDb, tên phim, đạo diễn
# và năm, kèm ghi nhận bản ghi kiểm toán.
def apply_release_date_evidence(frame, movies, evidence_path):
    """Fill missing months only after IMDb/title/director/year checks.

    A different release market is an explicit model proxy, not a correction
    to P03's original date. Evidence never changes year, labels or splits.
    Rows with different years are retained in the audit and not applied.
    """
    from pathlib import Path
    from .preprocessing import normalize_entity

    result = frame.copy()
    result["release_month_market_proxy"] = 0.0
    audit = {"applied": [], "rejected": []}
    path = Path(evidence_path)
    if not path.is_file():
        return result, audit
    evidence = pd.read_csv(path, dtype=str)
    required = {"imdb_id", "title", "director", "release_date", "market", "source_url", "checked_on"}
    if not required.issubset(evidence) or evidence.imdb_id.isna().any() or evidence.imdb_id.duplicated().any():
        raise ValueError("Release-date evidence must have unique IMDb IDs and full provenance.")
    if evidence[list(required)].isna().any().any():
        raise ValueError("Release-date evidence has missing provenance.")
    imdb_map = movies.set_index("movie_key").imdb_id
    for item in evidence.itertuples():
        date = pd.to_datetime(item.release_date, format="%Y-%m-%d", errors="raise")
        matches = result.index[result.movie_key.map(imdb_map).eq(item.imdb_id) & result.release_month.isna()]
        if len(matches) != 1:
            continue
        index = matches[0]
        row = result.loc[index]
        title_ok = normalize_entity(row.title) == normalize_entity(item.title)
        director_ok = normalize_entity(row.get("director", "")) == normalize_entity(item.director)
        if not title_ok or not director_ok or row.year != date.year:
            audit["rejected"].append({"imdb_id": item.imdb_id, "reason": "title_director_or_year_mismatch",
                                      "dataset_year": int(row.year), "source_year": int(date.year),
                                      "source_url": item.source_url})
            continue
        original_market = row.get("release_country")
        market_proxy = pd.isna(original_market) or normalize_entity(original_market) != normalize_entity(item.market)
        result.loc[index, "release_month"] = float(date.month)
        result.loc[index, "release_month_market_proxy"] = float(market_proxy)
        audit["applied"].append({"imdb_id": item.imdb_id, "movie_key": int(row.movie_key),
                                 "title": item.title, "release_date": item.release_date,
                                 "source_market": item.market, "original_market": original_market if pd.notna(original_market) else None,
                                 "market_proxy": bool(market_proxy), "source_url": item.source_url})
    return result, audit


_OMDB_MPAA_MAP = {
    "G": "G",
    "PG": "PG",
    "M": "PG",
    "M/PG": "PG",
    "PG-13": "PG-13",
    "R": "R",
    "NC-17": "Other",
    "APPROVED": "Other",
    "PASSED": "Other",
    "TV-MA": "Other",
    "TV-PG": "Other",
    "TV-14": "Other",
    "TV-G": "Other",
    "GP": "Other",
    "X": "Other",
}
_OMDB_MPAA_MISSING = {"", "N/A", "NOT RATED", "UNRATED", "NONE", "NAN"}


# Chuẩn hóa nhãn phân loại độ tuổi Rated từ OMDb về 5 nhóm chuẩn (G, PG, PG-13, R, Other).
def normalize_omdb_mpaa(value):
    """Chuẩn hóa nhãn Rated từ OMDb về 5 nhóm chuẩn P03/P04 (G, PG, PG-13, R, Other)."""
    if value is None or pd.isna(value):
        return None
    token = str(value).strip().upper()
    if token in _OMDB_MPAA_MISSING:
        return None
    return _OMDB_MPAA_MAP.get(token, "Other")


# Bổ sung nhãn MPAA còn thiếu từ bảng enrichment OMDb theo khớp chính xác imdb_id mà không ghi đè
# giá trị sẵn có.
def enrich_mpaa_from_omdb(frame, movies, enrichment_path):
    """Bổ sung mpaa bị khuyết từ silver_movie_enrichment theo khớp chính xác imdb_id.

    Chỉ đọc hai cột ``imdb_id`` và ``rated`` (không đọc điểm đánh giá hay doanh thu).
    Không bao giờ ghi đè giá trị mpaa sẵn có trong bảng gốc.
    """
    from pathlib import Path

    current = frame.get("mpaa", pd.Series(None, index=frame.index, dtype=object)).copy()
    missing_mask = current.isna() | current.astype(str).str.strip().eq("")
    path = Path(enrichment_path)
    audit = {
        "source": str(path.name),
        "missing_before": int(missing_mask.sum()),
        "filled_rows": 0,
        "missing_after": int(missing_mask.sum()),
    }
    if not path.is_file() or not missing_mask.any() or "imdb_id" not in movies.columns:
        return current, audit
    enr = pd.read_parquet(path, columns=["imdb_id", "rated"])
    enr["imdb_id"] = enr["imdb_id"].astype("string").str.strip()
    enr["mpaa_norm"] = enr["rated"].map(normalize_omdb_mpaa)
    valid = enr.loc[
        enr["imdb_id"].str.fullmatch(r"tt[0-9]+", na=False) & enr["mpaa_norm"].notna(),
        ["imdb_id", "mpaa_norm"],
    ].drop_duplicates("imdb_id")
    by_imdb = valid.set_index("imdb_id")["mpaa_norm"]
    movie_imdb = movies.set_index("movie_key")["imdb_id"].astype("string").str.strip()
    mapped = frame["movie_key"].map(movie_imdb).map(by_imdb)
    filled = current.where(~missing_mask, mapped)
    after_missing = filled.isna() | filled.astype(str).str.strip().eq("")
    audit["filled_rows"] = int(missing_mask.sum() - after_missing.sum())
    audit["missing_after"] = int(after_missing.sum())
    return filled, audit


# Ghép thuộc tính Gold/Silver/P03 (thể loại, nhân sự, hãng phim, franchise, CPI) thành bảng raw
# records đầu vào cho PreReleaseFeatureBuilder.
def attach_source_metadata(frame, *, input_root, p02_run):
    """Ghép thuộc tính Gold/P03, không dùng tổng doanh thu franchise hay rating.

    Trả raw records và tham số snapshot cho PreReleaseFeatureBuilder. Chỉ
    ánh xạ tên người sang person_key nếu duy nhất. Franchise silver phải
    khớp cả tên phim và năm; tmdb_id sai không được dùng trực tiếp.
    """
    from pathlib import Path
    from . import config
    from .preprocessing import normalize_entity, text_tokens

    root = Path(input_root)
    gold = config.gold_table_paths(root)
    movies = pd.read_parquet(gold["dim_movie"])
    genres = pd.read_parquet(gold["bridge_movie_genre"]).merge(
        pd.read_parquet(gold["dim_genre"]), on="genre_key", validate="many_to_one")
    people = pd.read_parquet(gold["dim_person"], columns=["person_key", "person_name"])
    people["normalized"] = people.person_name.map(normalize_entity)
    unique = people.groupby("normalized").person_key.nunique()
    aliases = people[people.normalized.isin(unique[unique.eq(1)].index)].drop_duplicates("normalized")
    aliases = {row.normalized: f"person:{row.person_key}" for row in aliases.itertuples()}
    ambiguous = set(unique[unique.gt(1)].index)
    # Lọc bridge theo phim cần dùng trước khi join nhân sự.
    credits = pd.read_parquet(gold["bridge_movie_person"])
    credits = credits.loc[credits.movie_key.isin(frame.movie_key)]
    directors = credits.loc[credits.credit_type.str.casefold().eq("crew") & credits.job.fillna("").str.casefold().eq("director")]
    stars = credits.loc[credits.credit_type.str.casefold().eq("cast") & credits.credit_order.between(0, 2)]
    maps = {}
    for role, subset in (("director", directors), ("star", stars)):
        maps[role] = subset.groupby("movie_key").person_key.agg(lambda s: tuple(sorted({f"person:{key}" for key in s}))).to_dict()
    result = frame.copy()
    genre_map = genres.groupby("movie_key").genre_name.agg(lambda s: tuple(sorted(set(s.dropna()))))
    result["genres_gold"] = result.movie_key.map(genre_map)
    movie_map = movies.set_index("movie_key")
    result["original_language"] = result.movie_key.map(movie_map.original_language)
    result["mpaa"], omdb_mpaa_audit = enrich_mpaa_from_omdb(
        result, movies, root / "data/02_silver/silver_movie_enrichment.parquet"
    )
    if "runtime_minutes" not in result:
        result["runtime_minutes"] = np.nan
    result["runtime_minutes"] = result.runtime_minutes.combine_first(result.get("runtime_min", pd.Series(np.nan, index=result.index))).combine_first(result.movie_key.map(movie_map.runtime).where(lambda s: s > 0))
    # Ngày 01/01 của MovieLens thường là placeholder; không dùng làm tháng thật.
    exact_month = pd.to_datetime(movie_map.release_date).dt.month.where(~movie_map.catalog_source.eq("movielens_archive"))
    result["release_month"] = result.get("release_month", pd.Series(np.nan, index=result.index)).combine_first(result.movie_key.map(exact_month))
    result, release_evidence = apply_release_date_evidence(
        result, movies, root / "docs/04_p04/release_date_evidence.csv",
    )
    cast_counts = credits.loc[credits.credit_type.str.casefold().eq("cast")].groupby("movie_key").person_key.nunique()
    director_counts = directors.groupby("movie_key").person_key.nunique()
    for name, counts in (("cast_count", cast_counts), ("director_count", director_counts), ("lead_cast_count", stars.groupby("movie_key").person_key.nunique())):
        current = result.get(name, pd.Series(np.nan, index=result.index))
        result[name] = current.where(current.notna(), result.movie_key.map(counts).astype(float))
    for role in ("director", "star"):
        # Gom tập khóa thực thể nhân sự cho một dòng phim bằng cách kết hợp bridge Gold và tên chuẩn
        # hóa không nhập nhằng.
        def entities(row):
            raw = text_tokens(row.get(role))
            fallback = {aliases.get(normalize_entity(name), "name:" + normalize_entity(name)) for name in raw if normalize_entity(name) not in ambiguous}
            return tuple(sorted(set(maps[role].get(row.movie_key, ())) | fallback))
        result[role + "_entities"] = result.apply(entities, axis=1)
    result["studio_entities"] = result.get("company", pd.Series(None, index=result.index, dtype=object)).map(lambda value: tuple(sorted({"studio:" + normalize_entity(name) for name in text_tokens(value)})))
    franchises = pd.read_parquet(gold["dim_franchise"], columns=["franchise_key", "franchise_name"])
    franchise_aliases = {int(row.franchise_key): "franchise:" + normalize_entity(row.franchise_name) for row in franchises.itertuples()}
    membership = {}
    # Thêm khóa franchise đã chuẩn hóa vào tập thành viên franchise của một movie_key.
    def add(key, name):
        membership.setdefault(key, set()).add("franchise:" + normalize_entity(name))
    trusted = Path(p02_run) / "features/trusted_franchise_membership.parquet"
    if trusted.is_file():
        for row in pd.read_parquet(trusted, columns=["movie_key", "franchise_name"]).itertuples():
            add(row.movie_key, row.franchise_name)
    silver = root / "data/02_silver/silver_franchise_movie.parquet"
    rejected = 0
    if silver.is_file():
        # Dùng đúng tên/năm, không coi tmdb_id của nguồn Silver là đã xác minh.
        catalog = movies[["movie_key", "title", "release_year"]].rename(columns={"release_year": "year"})
        catalog = pd.concat([catalog[~catalog.movie_key.isin(frame.movie_key)], frame[["movie_key", "title", "year"]]])
        catalog["normalized"] = catalog.title.map(normalize_entity)
        keys = catalog.groupby(["normalized", "year"]).movie_key.agg(lambda s: tuple(set(s)))
        for row in pd.read_parquet(silver, columns=["title_source", "release_year", "franchise_name"]).itertuples():
            matches = keys.get((normalize_entity(row.title_source), row.release_year), ())
            if len(matches) == 1:
                add(matches[0], row.franchise_name)
            else:
                rejected += 1
    unverified_franchise_keys = 0
    for row in result.itertuples():
        key = getattr(row, "franchise_key", np.nan)
        if pd.notna(key) and int(key) in franchise_aliases:
            # Gold fact keys are not a verified membership bridge. Accept only
            # a name already corroborated by P02 or exact Silver title/year.
            proposed = franchise_aliases[int(key)]
            if proposed not in membership.get(row.movie_key, set()):
                unverified_franchise_keys += 1
        collection = movie_map.collection_id.get(row.movie_key)
        if pd.notna(collection):
            membership.setdefault(row.movie_key, set()).add(f"collection:{int(collection)}")
    result["franchise_entities"] = result.movie_key.map(lambda key: tuple(sorted(membership.get(key, ()))))
    # Lịch phát hành từ metadata, không đọc nhãn doanh thu của validation/test.
    calendar = movies.loc[~movies.catalog_source.eq("movielens_archive"), ["movie_key", "release_year", "release_date"]].copy()
    calendar["year"] = calendar.release_year
    calendar["release_month"] = pd.to_datetime(calendar.release_date).dt.month
    calendar = pd.concat([calendar.loc[~calendar.movie_key.isin(result.movie_key), ["movie_key", "year", "release_month"]], result[["movie_key", "year", "release_month"]]])
    calendar = calendar.dropna().drop_duplicates("movie_key")
    maximum_year = result.year.max()
    calendar = calendar.loc[calendar.year.le(maximum_year)]
    counts = calendar.groupby(["year", "release_month"]).movie_key.nunique().to_dict()
    result["competition_density"] = [max(counts[(y, m)] - 1, 0) if pd.notna(m) and (y, m) in counts else np.nan for y, m in zip(result.year, result.release_month)]
    annual_cpi, p03_base, cpi_path = load_cpi_reference(root)
    factors = result.year.map({year: annual_cpi[2024] / value for year, value in annual_cpi.items()})
    if factors.isna().any():
        raise ValueError("Snapshot co nam chua co CPI; can cap nhat bang CPI ro rang.")
    if "budget_real" in result and p03_base is not None:
        expected = result.budget * result.year.map({year: annual_cpi[p03_base] / value for year, value in annual_cpi.items()})
        if not np.allclose(result.budget_real, expected, rtol=1e-6, equal_nan=True):
            raise ValueError("budget_real P03 khong khop CPI/nam goc da khai bao.")
    result["cpi_multiplier"] = factors
    # Chỉ các trường này được phép đi vào transformer; loại mọi nhãn/rating.
    columns = ["movie_key", "year", "release_month", "release_month_market_proxy", "budget", "runtime_minutes", "genre", "primary_genre_tmdb", "genres_gold", "mpaa", "country", "company", "original_language", "cast_count", "director_count", "lead_cast_count", "competition_density", "cpi_multiplier", "director", "star", "director_entities", "star_entities", "studio_entities", "franchise_entities"]
    raw = result.reindex(columns=columns)
    production_paths = [root / f"data/02_silver/silver_movie{suffix}.parquet"
                        for suffix in ("", "_company", "_country", "_language")]
    if all(path.is_file() for path in production_paths):
        production = verified_production_metadata(raw, result, root)
        raw["studio_context_entities"] = production.company.map(
            lambda keys: tuple("studioid:" + key for key in keys))
    parameters = {"annual_cpi": annual_cpi, "entity_aliases": aliases, "ambiguous_names": ambiguous, "release_calendar": calendar[["movie_key", "year", "release_month"]].to_dict("records")}
    provenance = {"p03_cpi_base_year": p03_base, "p04_cpi_base_year": 2024, "cpi_source": str(cpi_path.relative_to(root)), "ambiguous_person_names": len(ambiguous), "silver_franchise_rows_unmatched_or_ambiguous": rejected, "unverified_franchise_keys_ignored": unverified_franchise_keys, "competition_calendar_rows": len(calendar), "release_date_evidence": release_evidence, "omdb_mpaa_enrichment": omdb_mpaa_audit, "franchise_sources": ["P02.trusted_franchise_membership", "Silver exact title/year", "Gold.collection_id"], "availability": "retrospective_snapshot_unverified"}
    return raw, parameters, provenance


# Tách ma trận đặc trưng X, mục tiêu log1p(revenue) và bảng metadata nguồn từ DataFrame đã ghép.
def make_regression_inputs(frame, candidate_names, *, enrich=False):
    """Tách đặc trưng hồi cứu, mục tiêu và metadata nguồn."""
    metadata = frame[[
        "movie_key", "title", "cohort", "year",
        "source_snapshot_id", "feature_version",
    ]].copy()
    working_frame = enrich_candidate_dataframe(frame) if enrich else frame
    X = working_frame[candidate_names].copy()
    if "is_summer_release" in X.columns:
        X["is_summer_release"] = pd.to_numeric(X["is_summer_release"], errors="coerce").astype(float)
    y = np.log1p(frame["revenue"]).rename("target_log_revenue")
    return X, y, metadata
