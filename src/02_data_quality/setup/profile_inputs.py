# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/setup/profile_inputs.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Thực hiện khảo sát chỉ đọc nhanh trên catalog cục bộ đối với khóa,
#            miền giá trị, khóa ngoại chính và mẫu giới hạn, xuất input_profile.json.
# ==============================================================================

"""Small, read-only input reconnaissance; not the future 18-table quality gate."""

from __future__ import annotations

import json

import duckdb

from build_local_catalog import DEFAULT_OUTPUT, catalog_spec, verify_catalog
from prepare_data import ARTIFACT_DIR, DEFAULT_MANIFEST, REPO_ROOT, sha256_file, utc_now, write_json


QUERIES = {
    "silver_movie_keys": "SELECT count(*) AS rows, count(*) FILTER (WHERE tmdb_id IS NULL) AS null_ids, count(*) - count(DISTINCT tmdb_id) AS duplicate_or_null_excess FROM silver_movie",
    "dim_movie_keys": "SELECT count(*) AS rows, count(*) FILTER (WHERE movie_key IS NULL) AS null_keys, count(*) - count(DISTINCT movie_key) AS duplicate_or_null_excess FROM dim_movie",
    "silver_movie_dates": "SELECT count(*) FILTER (WHERE release_date IS NULL) AS null_dates, count(*) FILTER (WHERE release_date IS NOT NULL AND try_cast(release_date AS DATE) IS NULL) AS unparseable_dates FROM silver_movie",
    "silver_ratings_domain": "SELECT count(*) AS rows, count(*) FILTER (WHERE rating IS NULL) AS null_ratings, count(*) FILTER (WHERE rating < 0.5 OR rating > 5.0) AS out_of_range, min(rating) AS min_rating, max(rating) AS max_rating FROM silver_ratings",
    "ratings_movie_fk": "SELECT count(*) AS orphan_rows FROM fact_movie_ratings r LEFT JOIN dim_movie m ON r.movie_key=m.movie_key WHERE r.movie_key IS NOT NULL AND m.movie_key IS NULL",
    "credits_movie_fk": "SELECT count(*) AS orphan_rows FROM silver_movie_person p LEFT JOIN silver_movie m ON p.tmdb_id=m.tmdb_id WHERE p.tmdb_id IS NOT NULL AND m.tmdb_id IS NULL",
    "credits_person_fk": "SELECT count(*) AS orphan_rows FROM silver_movie_person c LEFT JOIN silver_person p ON c.person_id=p.person_id WHERE c.person_id IS NOT NULL AND p.person_id IS NULL",
}


# Xác minh catalog cục bộ, chạy các truy vấn khảo sát khóa/miền/FK cùng mẫu giới
# hạn, đối chiếu hash DB nguồn và ghi báo cáo input_profile.json.
def main() -> int:
    spec, evidence = catalog_spec(DEFAULT_MANIFEST)
    verify_catalog(DEFAULT_OUTPUT, spec)
    results = {}
    samples = {}
    with duckdb.connect(str(DEFAULT_OUTPUT), read_only=True) as connection:
        connection.execute("SET memory_limit = '2GB'")
        connection.execute("SET threads = 2")
        for name, sql in QUERIES.items():
            cursor = connection.execute(sql)
            results[name] = {"sql": sql, "result": dict(zip([item[0] for item in cursor.description], cursor.fetchone()))}
        # Deterministic bounded samples, never the complete ratings DataFrame.
        for name, sql in {
            "movie": "SELECT tmdb_id, movie_title, release_date, release_year FROM silver_movie ORDER BY tmdb_id LIMIT 5",
            "credits": "SELECT tmdb_id, person_id, credit_type, job FROM silver_movie_person ORDER BY tmdb_id, person_id, credit_type, job LIMIT 5",
        }.items():
            cursor = connection.execute(sql)
            columns = [item[0] for item in cursor.description]
            samples[name] = {"sql": sql, "rows": [dict(zip(columns, row)) for row in cursor.fetchall()]}
    unchanged = sha256_file(REPO_ROOT / "data/movie_lakehouse.duckdb") == evidence["source_catalog_sha256"]
    if not unchanged:
        raise ValueError("Source DB changed during reconnaissance.")
    report = {"checked_at_utc": utc_now(), "scope": "Selected full-table key/domain/FK queries and bounded samples only; not completed P02 contracts or semantic/temporal validation.", "catalog": DEFAULT_OUTPUT.relative_to(REPO_ROOT).as_posix(), "source_catalog_unchanged": unchanged, "queries": results, "samples": samples}
    write_json(ARTIFACT_DIR / "input_profile.json", report)
    print(json.dumps({name: item["result"] for name, item in results.items()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
