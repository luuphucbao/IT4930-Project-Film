# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/contracts.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Khai báo hợp đồng kiểm toán tĩnh Pandera, kiểu dữ liệu vật lý
#            DuckDB và khóa chính cho toàn bộ 20 bảng lớp Silver (phiên bản 2).
# ==============================================================================

"""Explicit contracts for the 20 Silver schemas (snapshot version 2 with IMDb master spine).

Physical DuckDB types are checked separately from canonical bounded samples.
Nullable extension integers/strings prevent NULL values becoming zero or text.
"""

from dataclasses import dataclass

import pandas as pd
import pandera.pandas as pa
from pandera.typing import Series


class SilverModel(pa.DataFrameModel):
    class Config:
        strict = True
        coerce = False


class SilverMovie(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    imdb_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    movie_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    original_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    overview: Series[pd.StringDtype] = pa.Field(nullable=True)
    release_date: Series[pd.StringDtype] = pa.Field(nullable=True)
    release_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    original_language: Series[pd.StringDtype] = pa.Field(nullable=True)
    runtime: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    budget: Series[float] = pa.Field(nullable=True)
    revenue: Series[float] = pa.Field(nullable=True)
    popularity: Series[float] = pa.Field(nullable=True)
    vote_average: Series[float] = pa.Field(nullable=True)
    vote_count: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    adult: Series[pd.BooleanDtype] = pa.Field(nullable=True)
    status: Series[pd.StringDtype] = pa.Field(nullable=True)
    tagline: Series[pd.StringDtype] = pa.Field(nullable=True)
    homepage: Series[pd.StringDtype] = pa.Field(nullable=True)
    collection_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    collection_name: Series[pd.StringDtype] = pa.Field(nullable=True)
    poster_path: Series[pd.StringDtype] = pa.Field(nullable=True)
    backdrop_path: Series[pd.StringDtype] = pa.Field(nullable=True)
    ingested_at: Series[pd.StringDtype] = pa.Field(alias="_ingested_at", nullable=True)
    source_file: Series[pd.StringDtype] = pa.Field(alias="_source_file", nullable=True)


class SilverMovieIds(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    imdb_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    wikidata_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    movielens_movie_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    facebook_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    instagram_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    twitter_id: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverPerson(SilverModel):
    person_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    person_name: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverMoviePerson(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    person_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    credit_type: Series[pd.StringDtype] = pa.Field(nullable=True)
    job: Series[pd.StringDtype] = pa.Field(nullable=True)
    character: Series[pd.StringDtype] = pa.Field(nullable=True)
    department: Series[pd.StringDtype] = pa.Field(nullable=True)
    credit_order: Series[pd.Int64Dtype] = pa.Field(nullable=True)


class SilverGenre(SilverModel):
    genre_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    genre_name: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverMovieGenre(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    genre_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)


class SilverMovieCompany(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    company_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    company_name: Series[pd.StringDtype] = pa.Field(nullable=True)
    origin_country: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverMovieCountry(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    country_code: Series[pd.StringDtype] = pa.Field(nullable=True)
    country_name: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverMovieLanguage(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    language_code: Series[pd.StringDtype] = pa.Field(nullable=True)
    language_name: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverMovieEnrichment(SilverModel):
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    imdb_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    omdb_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    rated: Series[pd.StringDtype] = pa.Field(nullable=True)
    imdb_rating: Series[float] = pa.Field(nullable=True)
    imdb_votes: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    metascore: Series[float] = pa.Field(nullable=True)
    box_office: Series[float] = pa.Field(nullable=True)
    director_text: Series[pd.StringDtype] = pa.Field(nullable=True)
    writer_text: Series[pd.StringDtype] = pa.Field(nullable=True)
    actors_text: Series[pd.StringDtype] = pa.Field(nullable=True)
    plot: Series[pd.StringDtype] = pa.Field(nullable=True)
    awards_raw: Series[pd.StringDtype] = pa.Field(nullable=True)
    awards_count: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    nominations_count: Series[pd.Int64Dtype] = pa.Field(nullable=True)


class SilverRatings(SilverModel):
    movielens_user_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    movielens_movie_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    rating: Series[float] = pa.Field(nullable=True, ge=0.5, le=5.0)
    rating_timestamp: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    rating_date: Series[pa.DateTime] = pa.Field(nullable=True)


class SilverTags(SilverModel):
    movielens_user_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    movielens_movie_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    tag: Series[pd.StringDtype] = pa.Field(nullable=True)
    tag_timestamp: Series[pd.Int64Dtype] = pa.Field(nullable=True)


class SilverFranchise(SilverModel):
    franchise_name: Series[pd.StringDtype] = pa.Field(nullable=True)
    franchise_rank: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    total_worldwide_gross_usd: Series[float] = pa.Field(nullable=True)
    num_films: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    average_film_gross: Series[pd.StringDtype] = pa.Field(nullable=True)
    highest_grossing_film: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverFranchiseMovie(SilverModel):
    franchise_name: Series[pd.StringDtype] = pa.Field(nullable=True)
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    title_source: Series[pd.StringDtype] = pa.Field(nullable=True)
    release_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    worldwide_gross_usd: Series[float] = pa.Field(nullable=True)
    movie_rank_in_franchise: Series[pd.Int64Dtype] = pa.Field(nullable=True)


class SilverWikipediaBenchmarks(SilverModel):
    benchmark_type: Series[pd.StringDtype] = pa.Field(nullable=True)
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    title_source: Series[pd.StringDtype] = pa.Field(nullable=True)
    release_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    rank: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    benchmark_metric_usd: Series[float] = pa.Field(nullable=True)
    notes: Series[pd.StringDtype] = pa.Field(nullable=True)
    awards_count: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    nominations_count: Series[pd.Int64Dtype] = pa.Field(nullable=True)


class SilverKaggleMovie(SilverModel):
    kaggle_key: Series[pd.StringDtype] = pa.Field(nullable=True)
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    name: Series[pd.StringDtype] = pa.Field(nullable=True)
    year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    score: Series[float] = pa.Field(nullable=True)
    votes: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    budget: Series[float] = pa.Field(nullable=True)
    gross: Series[float] = pa.Field(nullable=True)
    runtime: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    genre: Series[pd.StringDtype] = pa.Field(nullable=True)
    rating: Series[pd.StringDtype] = pa.Field(nullable=True)
    director: Series[pd.StringDtype] = pa.Field(nullable=True)
    writer: Series[pd.StringDtype] = pa.Field(nullable=True)
    star: Series[pd.StringDtype] = pa.Field(nullable=True)
    country: Series[pd.StringDtype] = pa.Field(nullable=True)
    company: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverEntityMatch(SilverModel):
    source_name: Series[pd.StringDtype] = pa.Field(nullable=True)
    source_record_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    source_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    source_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    matched_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    matched_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    match_method: Series[pd.StringDtype] = pa.Field(nullable=True)
    similarity_score: Series[float] = pa.Field(nullable=True)
    year_diff: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    match_status: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverEntityUnresolved(SilverModel):
    source_name: Series[pd.StringDtype] = pa.Field(nullable=True)
    source_record_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    source_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    source_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    best_candidate_tmdb_id: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    best_candidate_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    similarity_score: Series[float] = pa.Field(nullable=True)
    year_diff: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    unresolved_reason: Series[pd.StringDtype] = pa.Field(nullable=True)


class SilverImdbTitleBasics(SilverModel):
    imdb_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    title_type: Series[pd.StringDtype] = pa.Field(nullable=True)
    primary_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    original_title: Series[pd.StringDtype] = pa.Field(nullable=True)
    is_adult: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    start_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    end_year: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    runtime_minutes: Series[pd.Int64Dtype] = pa.Field(nullable=True)
    genres: Series[pd.StringDtype] = pa.Field(nullable=True)
    ingested_at: Series[pd.StringDtype] = pa.Field(alias="_ingested_at", nullable=True)
    source_file: Series[pd.StringDtype] = pa.Field(alias="_source_file", nullable=True)


class SilverImdbTitleRatings(SilverModel):
    imdb_id: Series[pd.StringDtype] = pa.Field(nullable=True)
    average_rating: Series[float] = pa.Field(nullable=True, ge=1.0, le=10.0)
    num_votes: Series[pd.Int64Dtype] = pa.Field(nullable=True, ge=0)
    ingested_at: Series[pd.StringDtype] = pa.Field(alias="_ingested_at", nullable=True)
    source_file: Series[pd.StringDtype] = pa.Field(alias="_source_file", nullable=True)


# [P02-PANDERA-CONTRACTS] Hợp đồng kiểm toán tĩnh Pandera & schema vật lý cho 20 bảng Silver, cấm điền 0 cho NULL
@dataclass(frozen=True)
class TableContract:
    model: type[SilverModel]
    physical_types: dict[str, str]
    key: tuple[str, ...]


# Phân giải chuỗi đặc tả kiểu dữ liệu viết tắt (V/B/I/D/T/A) và danh sách cột
# khóa thành đối tượng TableContract tường minh cho từng bảng Silver.
def contract(model, specification, key):
    # Short explicit physical schema: V=VARCHAR, B=BIGINT, I=INTEGER,
    # D=DOUBLE, T=BOOLEAN, A=DATE. No inferred contract from the live dataset.
    types = {"V": "VARCHAR", "B": "BIGINT", "I": "INTEGER", "D": "DOUBLE", "T": "BOOLEAN", "A": "DATE"}
    return TableContract(model, {name: types[code] for name, code in (item.split(":") for item in specification.split())}, tuple(key.split()))


CONTRACTS = {
    "silver_movie": contract(SilverMovie, "tmdb_id:B imdb_id:V movie_title:V original_title:V overview:V release_date:V release_year:I original_language:V runtime:B budget:D revenue:D popularity:D vote_average:D vote_count:B adult:T status:V tagline:V homepage:V collection_id:B collection_name:V poster_path:V backdrop_path:V _ingested_at:V _source_file:V", "tmdb_id"),
    "silver_movie_ids": contract(SilverMovieIds, "tmdb_id:B imdb_id:V wikidata_id:V movielens_movie_id:B facebook_id:V instagram_id:V twitter_id:V", "tmdb_id"),
    "silver_person": contract(SilverPerson, "person_id:B person_name:V", "person_id"),
    "silver_movie_person": contract(SilverMoviePerson, "tmdb_id:B person_id:B credit_type:V job:V character:V department:V credit_order:I", "tmdb_id person_id credit_type job character"),
    "silver_genre": contract(SilverGenre, "genre_id:B genre_name:V", "genre_id"),
    "silver_movie_genre": contract(SilverMovieGenre, "tmdb_id:B genre_id:B", "tmdb_id genre_id"),
    "silver_movie_company": contract(SilverMovieCompany, "tmdb_id:B company_id:B company_name:V origin_country:V", "tmdb_id company_id"),
    "silver_movie_country": contract(SilverMovieCountry, "tmdb_id:B country_code:V country_name:V", "tmdb_id country_code"),
    "silver_movie_language": contract(SilverMovieLanguage, "tmdb_id:B language_code:V language_name:V", "tmdb_id language_code"),
    "silver_movie_enrichment": contract(SilverMovieEnrichment, "tmdb_id:B imdb_id:V omdb_title:V rated:V imdb_rating:D imdb_votes:B metascore:D box_office:D director_text:V writer_text:V actors_text:V plot:V awards_raw:V awards_count:I nominations_count:I", "imdb_id"),
    "silver_ratings": contract(SilverRatings, "movielens_user_id:I movielens_movie_id:I tmdb_id:B rating:D rating_timestamp:B rating_date:A", "movielens_user_id movielens_movie_id rating_timestamp"),
    "silver_tags": contract(SilverTags, "movielens_user_id:B movielens_movie_id:B tmdb_id:B tag:V tag_timestamp:B", "movielens_user_id movielens_movie_id tag tag_timestamp"),
    "silver_franchise": contract(SilverFranchise, "franchise_name:V franchise_rank:B total_worldwide_gross_usd:D num_films:B average_film_gross:V highest_grossing_film:V", "franchise_name"),
    "silver_franchise_movie": contract(SilverFranchiseMovie, "franchise_name:V tmdb_id:B title_source:V release_year:B worldwide_gross_usd:D movie_rank_in_franchise:B", "franchise_name title_source release_year"),
    "silver_wikipedia_benchmarks": contract(SilverWikipediaBenchmarks, "benchmark_type:V tmdb_id:B title_source:V release_year:I rank:B benchmark_metric_usd:D notes:V awards_count:I nominations_count:I", "benchmark_type title_source release_year"),
    "silver_kaggle_movie": contract(SilverKaggleMovie, "kaggle_key:V tmdb_id:B name:V year:I score:D votes:B budget:D gross:D runtime:I genre:V rating:V director:V writer:V star:V country:V company:V", "kaggle_key"),
    "silver_entity_match": contract(SilverEntityMatch, "source_name:V source_record_id:V source_title:V source_year:I tmdb_id:B matched_title:V matched_year:I match_method:V similarity_score:D year_diff:I match_status:V", "source_name source_record_id"),
    "silver_entity_unresolved": contract(SilverEntityUnresolved, "source_name:V source_record_id:V source_title:V source_year:I best_candidate_tmdb_id:B best_candidate_title:V similarity_score:D year_diff:I unresolved_reason:V", "source_name source_record_id source_title source_year"),
    "silver_imdb_title_basics": contract(SilverImdbTitleBasics, "imdb_id:V title_type:V primary_title:V original_title:V is_adult:B start_year:I end_year:I runtime_minutes:I genres:V _ingested_at:V _source_file:V", "imdb_id"),
    "silver_imdb_title_ratings": contract(SilverImdbTitleRatings, "imdb_id:V average_rating:D num_votes:B _ingested_at:V _source_file:V", "imdb_id"),
}


# Ép kiểu mẫu dữ liệu giới hạn theo đúng kiểu vật lý đã khai báo trong hợp đồng
# bằng kiểu mở rộng hỗ trợ NULL nhằm tránh biến giá trị thiếu thành 0.
def canonical_sample(frame: pd.DataFrame, table: str) -> pd.DataFrame:
    """Convert bounded samples only; never fill missing numeric values with zero."""
    frame = frame.copy()
    for name, dtype in CONTRACTS[table].physical_types.items():
        if dtype in {"INTEGER", "BIGINT"}:
            frame[name] = frame[name].astype("Int64")
        elif dtype == "VARCHAR":
            frame[name] = frame[name].astype("string")
        elif dtype == "DOUBLE":
            frame[name] = frame[name].astype("float64")
        elif dtype == "BOOLEAN":
            frame[name] = frame[name].astype("boolean")
        elif dtype == "DATE":
            frame[name] = pd.to_datetime(frame[name]).astype("datetime64[ns]")
    return frame
