# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/governance.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Thực thi quản trị chất lượng dữ liệu chỉ đọc trên 20 bảng Silver và
#            các bảng Gold bằng kiểm tra toàn bảng DuckDB SQL kết hợp kiểm định
#            mẫu giới hạn Pandera, xuất báo cáo tổng hợp, quarantine và HTML.
# ==============================================================================

"""Read-only Silver quality governance: full SQL checks plus bounded Pandera.

WARN means observed source/coverage limitations remain visible to consumers.
FAIL blocks unsafe joins or unreadable structure. No input rows are corrected.
"""

from datetime import date, datetime, timezone
import html
import json
from pathlib import Path

import duckdb
import pandera.pandas as pa

from .contracts import CONTRACTS, canonical_sample


# Physical structures consumed by quality/feature joins. Silver contracts above
# check every column; Gold key types are checked before any FK joins below.
GOLD_KEYS = {
    "dim_movie": "movie_key",
    "dim_person": "person_key",
    "dim_genre": "genre_key",
    "dim_franchise": "franchise_key",
    "dim_user": "user_key",
    "dim_date": "date_key",
    "fact_box_office_financials": "movie_key",
}

REQUIRED = {
    "silver_movie": ("tmdb_id", "movie_title"),
    "silver_movie_ids": ("tmdb_id",),
    "silver_person": ("person_id", "person_name"),
    "silver_movie_person": ("tmdb_id", "person_id", "credit_type"),
    "silver_genre": ("genre_id", "genre_name"),
    "silver_movie_genre": ("tmdb_id", "genre_id"),
    "silver_movie_company": ("tmdb_id", "company_id"),
    "silver_movie_country": ("tmdb_id", "country_code"),
    "silver_movie_language": ("tmdb_id", "language_code"),
    "silver_movie_enrichment": ("imdb_id",),
    "silver_ratings": ("movielens_user_id", "movielens_movie_id", "rating", "rating_timestamp", "rating_date"),
    "silver_tags": ("movielens_user_id", "movielens_movie_id", "tag", "tag_timestamp"),
    "silver_franchise": ("franchise_name",),
    "silver_franchise_movie": ("franchise_name", "title_source", "movie_rank_in_franchise"),
    "silver_wikipedia_benchmarks": ("benchmark_type",),
    "silver_kaggle_movie": ("kaggle_key", "name"),
    "silver_entity_match": ("source_name", "source_record_id", "tmdb_id"),
    "silver_entity_unresolved": ("source_name", "source_record_id", "unresolved_reason"),
    "silver_imdb_title_basics": ("imdb_id", "primary_title"),
    "silver_imdb_title_ratings": ("imdb_id", "average_rating", "num_votes"),
}

DOMAINS = {
    "silver_movie": [
        ("date_parse", "release_date IS NOT NULL AND try_cast(release_date AS DATE) IS NULL", "FAIL"),
        ("date_year", "try_cast(release_date AS DATE) IS NOT NULL AND release_year IS NOT NULL AND year(try_cast(release_date AS DATE)) <> release_year", "FAIL"),
        ("financial_positive", "(budget IS NOT NULL AND (NOT isfinite(budget) OR budget<=0)) OR (revenue IS NOT NULL AND (NOT isfinite(revenue) OR revenue<=0))", "WARN"),
        ("runtime_positive", "runtime IS NOT NULL AND runtime<=0", "WARN"),
        ("scores", "(vote_average IS NOT NULL AND (NOT isfinite(vote_average) OR vote_average<0 OR vote_average>10)) OR vote_count<0 OR popularity<0 OR (popularity IS NOT NULL AND NOT isfinite(popularity))", "WARN"),
        ("audit_missing", "_ingested_at IS NULL OR _source_file IS NULL OR try_cast(_ingested_at AS TIMESTAMPTZ) IS NULL", "WARN"),
    ],
    "silver_movie_person": [("credit_domain", "credit_type NOT IN ('cast','crew') OR credit_order<0 OR (credit_type='crew' AND job IS NULL)", "WARN")],
    "silver_ratings": [
        ("rating_domain", "rating IS NULL OR NOT isfinite(rating) OR rating<0.5 OR rating>5 OR abs(rating*2-round(rating*2))>1e-9", "FAIL"),
        ("rating_timestamp", "rating_timestamp<0 OR try(timezone('UTC',to_timestamp(rating_timestamp))::DATE) IS NULL", "FAIL"),
        ("rating_date_utc_difference", "rating_date IS DISTINCT FROM try(timezone('UTC',to_timestamp(rating_timestamp))::DATE)", "WARN"),
    ],
    "silver_tags": [("tag_domain", "trim(tag)='' OR tag_timestamp<0", "WARN")],
    "silver_franchise": [("financial_domain", "num_films<0 OR franchise_rank<1 OR total_worldwide_gross_usd<0 OR (total_worldwide_gross_usd IS NOT NULL AND NOT isfinite(total_worldwide_gross_usd))", "WARN")],
    "silver_franchise_movie": [("member_domain", "movie_rank_in_franchise<1 OR release_year<1800 OR release_year>2100 OR worldwide_gross_usd<0 OR (worldwide_gross_usd IS NOT NULL AND NOT isfinite(worldwide_gross_usd))", "WARN")],
    "silver_movie_enrichment": [("enrichment_domain", "imdb_rating<0 OR imdb_rating>10 OR metascore<0 OR metascore>100 OR imdb_votes<0 OR awards_count<0 OR nominations_count<0 OR box_office<0 OR (imdb_rating IS NOT NULL AND NOT isfinite(imdb_rating)) OR (metascore IS NOT NULL AND NOT isfinite(metascore)) OR (box_office IS NOT NULL AND NOT isfinite(box_office))", "WARN")],
    "silver_kaggle_movie": [("kaggle_domain", "score<0 OR score>10 OR votes<0 OR budget<0 OR gross<0 OR runtime<0 OR year<1800 OR year>2100 OR (score IS NOT NULL AND NOT isfinite(score)) OR (budget IS NOT NULL AND NOT isfinite(budget)) OR (gross IS NOT NULL AND NOT isfinite(gross))", "WARN")],
    "silver_wikipedia_benchmarks": [("benchmark_domain", "benchmark_type NOT IN ('highest_grossing','most_expensive','afi_100','animated','oscars') OR awards_count<0 OR nominations_count<0 OR benchmark_metric_usd<0 OR (benchmark_metric_usd IS NOT NULL AND NOT isfinite(benchmark_metric_usd))", "WARN")],
    "silver_entity_match": [("match_domain", "similarity_score<0 OR similarity_score>1 OR (similarity_score IS NOT NULL AND NOT isfinite(similarity_score)) OR year_diff<0", "WARN")],
    "silver_entity_unresolved": [("unresolved_domain", "similarity_score<0 OR similarity_score>1 OR (similarity_score IS NOT NULL AND NOT isfinite(similarity_score))", "WARN")],
    "silver_imdb_title_basics": [
        ("year_domain", "start_year IS NOT NULL AND (start_year < 1870 OR start_year > 2100)", "WARN"),
        ("runtime_domain", "runtime_minutes IS NOT NULL AND runtime_minutes <= 0", "WARN"),
        ("adult_domain", "is_adult NOT IN (0, 1)", "FAIL"),
        ("imdb_id_format", "NOT regexp_full_match(imdb_id, 'tt[0-9]{7,8}')", "FAIL"),
    ],
    "silver_imdb_title_ratings": [
        ("rating_range", "average_rating < 1.0 OR average_rating > 10.0 OR (average_rating IS NOT NULL AND NOT isfinite(average_rating))", "FAIL"),
        ("votes_nonnegative", "num_votes < 0", "FAIL"),
        ("imdb_id_format", "NOT regexp_full_match(imdb_id, 'tt[0-9]{7,8}')", "FAIL"),
    ],
}

# FK severities distinguish mandatory dimensions from partial movie populations.
# Unresolved best-candidate IDs are suggestions, not accepted mappings.
FKS = [
    ("silver_movie", "tmdb_id", "dim_movie", "movie_key", "FAIL"),
    ("silver_person", "person_id", "dim_person", "person_key", "FAIL"),
    ("silver_genre", "genre_id", "dim_genre", "genre_key", "FAIL"),
    ("silver_movie_ids", "tmdb_id", "dim_movie", "movie_key", "WARN"),
    ("silver_movie_person", "person_id", "silver_person", "person_id", "FAIL"),
    ("silver_movie_genre", "genre_id", "silver_genre", "genre_id", "FAIL"),
    ("silver_franchise_movie", "franchise_name", "silver_franchise", "franchise_name", "FAIL"),
    ("silver_ratings", "movielens_user_id", "dim_user", "user_key", "FAIL"),
    ("silver_tags", "movielens_user_id", "dim_user", "user_key", "WARN"),
]
for _table in ("silver_movie_person", "silver_movie_genre", "silver_movie_company", "silver_movie_country", "silver_movie_language", "silver_movie_enrichment", "silver_ratings", "silver_tags", "silver_franchise_movie", "silver_wikipedia_benchmarks", "silver_kaggle_movie", "silver_entity_match"):
    FKS.append((_table, "tmdb_id", "dim_movie", "movie_key", "WARN"))


# Chuyển đổi giá trị chẩn đoán sang dạng tuần tự hóa JSON an toàn, thay thế
# số thực không hữu hạn bằng None và cắt gọn chuỗi quá 500 ký tự.
def json_safe(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    # Arrow/Pandas diagnostics may include non-finite floats or NA sentinels.
    if isinstance(value, float) and (value != value or abs(value) == float("inf")):
        return None
    if isinstance(value, str) and len(value) > 500:
        return value[:500] + "… [diagnostic truncated]"
    return value


# [P02-SQL-GOVERNANCE] Kiểm định toàn bảng DuckDB SQL (PK/FK/miền giá trị) kết hợp mẫu Pandera trên Silver & Gold
class MovieDataQualityGovernance:
    # Khởi tạo bộ quản trị chất lượng dữ liệu với kết nối DuckDB, thư mục xuất
    # báo cáo và giới hạn số dòng mẫu Pandera hợp lệ trong [1, 10000].
    def __init__(self, connection, output_dir: Path, sample_rows: int = 2000):
        if not isinstance(sample_rows, int) or isinstance(sample_rows, bool) or not 1 <= sample_rows <= 10000:
            raise ValueError("sample_rows must be an integer in [1, 10000]")
        self.connection = connection
        self.output_dir = Path(output_dir)
        self.sample_rows = sample_rows
        self.examples_limit = min(sample_rows, 10)
        self.checks = []
        self.counts = {}

    # Ghi nhận kết quả một mục kiểm định (PASS/WARN/FAIL) kèm số dòng vi phạm,
    # mẫu minh họa giới hạn và chiều chất lượng vào danh sách kiểm tra.
    def _add(self, table, check_id, severity, violations, rows, scope="full_table_sql", examples=None, detail=None, dimension="consistency"):
        check = {"table": table, "check_id": check_id, "severity": severity,
                 "status": severity if violations else "PASS", "rows_checked": rows,
                 "violation_count": violations, "scope": scope,
                 "bounded_examples": examples or [], "dimension": dimension}
        if detail is not None:
            check["detail"] = detail
        self.checks.append(check)
        return check

    # Thực thi truy vấn SQL và chuyển các bản ghi kết quả thành danh sách từ điển
    # đã làm sạch để xuất JSON an toàn.
    def _records(self, sql):
        cursor = self.connection.execute(sql)
        names = [column[0] for column in cursor.description]
        return [{name: json_safe(value) for name, value in zip(names, row)} for row in cursor.fetchall()]

    # Chạy một truy vấn kiểm tra vi phạm toàn bảng trên DuckDB, đếm số lỗi, lấy
    # tối đa examples_limit dòng minh họa và lưu kết quả kiểm định.
    def _sql_check(self, table, check_id, query, severity="FAIL", dimension="consistency", detail=None):
        try:
            violations = self.connection.execute(f"SELECT count(*) FROM ({query}) AS violations").fetchone()[0]
            examples = self._records(f"SELECT * FROM ({query}) AS violations LIMIT {self.examples_limit}") if violations else []
            return self._add(table, check_id, severity, violations, self.counts.get(table, 0), examples=examples, detail=detail, dimension=dimension)
        except duckdb.Error as error:
            return self._add(table, check_id, "FAIL", 1, 0, scope="query_error", detail=str(error), dimension=dimension)

    # Đối chiếu lược đồ vật lý thực tế của bảng trong DuckDB với hợp đồng cột và
    # kiểu dữ liệu kỳ vọng, đồng thời lưu tổng số dòng của bảng.
    def _structure(self, table, expected):
        try:
            actual = {row[0]: row[1] for row in self.connection.execute(f'DESCRIBE SELECT * FROM "{table}"').fetchall()}
            errors = [{"column": name, "expected": kind, "actual": actual.get(name)} for name, kind in expected.items() if actual.get(name) != kind]
            errors += [{"column": name, "expected": "absent", "actual": kind} for name, kind in actual.items() if name not in expected]
            self.counts[table] = self.connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
            self._add(table, "physical_schema", "FAIL", len(errors), self.counts[table], "full_relation_schema", errors[:self.examples_limit], dimension="consistency")
            return not errors
        except duckdb.Error as error:
            self._add(table, "physical_schema", "FAIL", 1, 0, "full_relation_schema", detail=str(error))
            return False

    # Lấy mẫu có thứ tự giới hạn từ bảng và kiểm định bằng mô hình Pandera tương
    # ứng sau khi ép kiểu chuẩn hóa hỗ trợ NULL.
    def _sample(self, table, contract):
        order = ", ".join(f'"{column}" NULLS LAST' for column in contract.physical_types)
        frame = self.connection.execute(f'SELECT * FROM "{table}" ORDER BY {order} LIMIT {self.sample_rows}').df()
        try:
            contract.model.validate(canonical_sample(frame, table), lazy=True)
            self._add(table, "pandera_sample", "FAIL", 0, len(frame), "bounded_ordered_sample")
        except pa.errors.SchemaErrors as error:
            diagnostics = error.failure_cases.head(self.examples_limit).astype(str).to_dict("records")
            self._add(table, "pandera_sample", "FAIL", len(error.failure_cases), len(frame), "bounded_ordered_sample", diagnostics, "Failure count is sampled assertions, not full-table bad rows.")
        except (ValueError, TypeError, pa.errors.SchemaError) as error:
            self._add(table, "pandera_sample", "FAIL", 1, len(frame), "bounded_ordered_sample", detail=str(error))

    # Chạy toàn bộ quy trình kiểm định chất lượng trên Silver và Gold (lược đồ,
    # khóa, miền giá trị, khóa ngoại, độ phủ) rồi xuất summary.json, quarantine.json và report.html.
    def run(self) -> dict:
        self.checks = []
        self.counts = {}
        valid = {name for name, contract in CONTRACTS.items() if self._structure(name, contract.physical_types)}
        gold_valid = set()
        for table, key in GOLD_KEYS.items():
            try:
                actual = {row[0]: row[1] for row in self.connection.execute(f'DESCRIBE SELECT * FROM "{table}"').fetchall()}
                expected_type = "INTEGER" if table in {"dim_date", "dim_user"} else "BIGINT"
                okay = actual.get(key) == expected_type
                self.counts[table] = self.connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                self._add(table, "gold_join_key_structure", "FAIL", int(not okay), self.counts[table], "full_relation_schema", detail={"key": key, "expected": expected_type, "actual": actual.get(key)})
                if okay:
                    gold_valid.add(table)
                    self._sql_check(table, "gold_key_null", f'SELECT "{key}" FROM "{table}" WHERE "{key}" IS NULL', dimension="completeness")
                    self._sql_check(table, "gold_key_unique", f'SELECT "{key}", count(*) AS occurrences FROM "{table}" GROUP BY "{key}" HAVING count(*)>1')
            except duckdb.Error as error:
                self._add(table, "gold_join_key_structure", "FAIL", 1, 0, "full_relation_schema", detail=str(error))
        for table in sorted(valid):
            contract = CONTRACTS[table]
            self._sample(table, contract)
            required = " OR ".join(f'"{name}" IS NULL' for name in REQUIRED[table])
            self._sql_check(table, "required_null", f'SELECT * FROM "{table}" WHERE {required}', dimension="completeness")
            for column in REQUIRED[table]:
                if contract.physical_types[column] == "VARCHAR":
                    self._sql_check(table, f"required_text_{column}", f'SELECT * FROM "{table}" WHERE "{column}" IS NOT NULL AND trim("{column}")=\'\'', dimension="completeness")
            ids = [column for column in contract.physical_types if column.endswith("_id") and contract.physical_types[column] in {"INTEGER", "BIGINT"}]
            if ids:
                predicate = " OR ".join(f'"{column}"<=0' for column in ids)
                self._sql_check(table, "id_positive", f'SELECT * FROM "{table}" WHERE {predicate}')
            key = ", ".join(f'"{name}"' for name in contract.key)
            severity = "WARN" if table in {"silver_movie_person", "silver_wikipedia_benchmarks", "silver_tags"} else "FAIL"
            self._sql_check(table, "global_key_unique", f'SELECT {key}, count(*) AS occurrences FROM "{table}" GROUP BY {key} HAVING count(*)>1', severity, detail="Violation count is duplicate key groups; examples include occurrence counts.")
            for name, predicate, severity in DOMAINS.get(table, []):
                self._sql_check(table, name, f'SELECT * FROM "{table}" WHERE {predicate}', severity, dimension="currentness" if "date" in name else "accuracy")
            # Quantify every optional column's missingness separately. Missing
            # scores/text are explicitly WARN coverage, not fabricated zeros.
            optional = [name for name in contract.physical_types if name not in REQUIRED[table]]
            if optional:
                cursor = self.connection.execute('SELECT ' + ', '.join(f'count(*) FILTER (WHERE "{name}" IS NULL) AS "{name}"' for name in optional) + f' FROM "{table}"')
                nulls = {name: count for name, count in zip(optional, cursor.fetchone())}
                self._add(table, "optional_completeness", "WARN", sum(count > 0 for count in nulls.values()), self.counts[table], detail={"null_counts": nulls, "count_semantics": "number of optional columns with NULL, not rows"}, dimension="completeness")
            if table in {"silver_entity_match", "silver_entity_unresolved", "silver_franchise_movie", "silver_wikipedia_benchmarks", "silver_kaggle_movie", "silver_movie_enrichment", "silver_movie_ids", "silver_ratings", "silver_tags"}:
                self._sql_check(table, "mapping_missing", f'SELECT * FROM "{table}" WHERE tmdb_id IS NULL' if table != "silver_entity_unresolved" else f'SELECT * FROM "{table}"', "WARN", dimension="completeness", detail="Unresolved records remain explicit; best candidate is not an accepted movie mapping." if table == "silver_entity_unresolved" else "NULL mapping coverage, not a zero-valued movie ID.")
        if "silver_movie_ids" in valid:
            for key in ("imdb_id", "movielens_movie_id"):
                present = f'"{key}" IS NOT NULL' + (f' AND trim("{key}")<>\'\'' if key == "imdb_id" else "")
                self._sql_check("silver_movie_ids", f"mapping_unique_{key}", f'SELECT "{key}", count(DISTINCT tmdb_id) AS movie_ids FROM silver_movie_ids WHERE {present} GROUP BY "{key}" HAVING count(DISTINCT tmdb_id)>1')
            self._sql_check("silver_movie_ids", "imdb_empty_or_invalid", "SELECT * FROM silver_movie_ids WHERE imdb_id IS NOT NULL AND NOT regexp_full_match(imdb_id,'tt[0-9]{7,}')", "WARN", detail="Blank/malformed external IDs are unavailable mappings, not accepted join keys. Consumer must use canonical movie_key; nonblank ambiguous external mappings are fatal.")
        if "silver_franchise_movie" in valid:
            self._sql_check("silver_franchise_movie", "source_rank_collision", "SELECT franchise_name,movie_rank_in_franchise,count(*) AS occurrences FROM silver_franchise_movie GROUP BY franchise_name,movie_rank_in_franchise HAVING count(*)>1", "WARN", detail="Source ranks reset across lists; rank alone is not identity. Consumers must preserve title/year and resolve mapping collisions explicitly.")
            self._sql_check("silver_franchise_movie", "member_mapping_ambiguity", "SELECT franchise_name,title_source,release_year,count(DISTINCT tmdb_id) AS accepted_ids FROM silver_franchise_movie GROUP BY franchise_name,title_source,release_year HAVING count(DISTINCT tmdb_id)>1", "FAIL", detail="A title/year member must not resolve to multiple accepted movie IDs.")
        if "silver_wikipedia_benchmarks" in valid:
            self._sql_check("silver_wikipedia_benchmarks", "required_text_title_source", "SELECT * FROM silver_wikipedia_benchmarks WHERE title_source IS NULL OR trim(title_source)=''", "WARN", dimension="completeness", detail="Missing optional benchmark title cannot identify a movie or contribute to prestige; matched-identity consumers must exclude with counts, source diagnostics retained.")
        if "silver_entity_unresolved" in valid:
            self._sql_check("silver_entity_unresolved", "source_record_collision", "SELECT source_name,source_record_id,count(*) AS occurrences FROM silver_entity_unresolved GROUP BY source_name,source_record_id HAVING count(*)>1", "WARN", detail="Repeated source IDs represent different unresolved titles; unresolved status retained, no accepted mapping inferred.")
        for table, key, parent, parent_key, severity in FKS:
            if table in valid and (parent in valid or parent in gold_valid):
                self._sql_check(table, f"fk_{key}_{parent}", f'SELECT c.* FROM "{table}" c WHERE c."{key}" IS NOT NULL AND NOT EXISTS (SELECT 1 FROM "{parent}" p WHERE p."{parent_key}"=c."{key}")', severity, detail="Optional external movie coverage is quarantined in diagnostics and must not be silently excluded from consumer history." if severity == "WARN" else None)
        # These Gold values are consumed directly by feature aggregation. Their
        # physical schemas and full domains must pass even if Silver is valid.
        gold_consumers = {
            "dim_movie": {"movie_key": "BIGINT", "release_year": "INTEGER", "title": "VARCHAR"},
            "fact_box_office_financials": {"movie_key": "BIGINT", "budget": "DOUBLE", "revenue": "DOUBLE"},
            "fact_movie_ratings": {"rating_key": "BIGINT", "user_key": "INTEGER", "movie_key": "BIGINT", "rating": "DOUBLE", "rating_timestamp": "BIGINT"},
            "bridge_movie_person": {"movie_key": "BIGINT", "person_key": "BIGINT"},
        }
        consumers_valid = set()
        for table, expected in gold_consumers.items():
            try:
                actual = {row[0]: row[1] for row in self.connection.execute(f'DESCRIBE SELECT * FROM "{table}"').fetchall()}
                errors = [{"column": name, "expected": kind, "actual": actual.get(name)} for name, kind in expected.items() if actual.get(name) != kind]
                self.counts[table] = self.connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                self._add(table, "gold_consumer_schema", "FAIL", len(errors), self.counts[table], "full_relation_schema", errors[:self.examples_limit])
                if not errors:
                    consumers_valid.add(table)
            except duckdb.Error as error:
                self._add(table, "gold_consumer_schema", "FAIL", 1, 0, "full_relation_schema", detail=str(error))
        if "fact_box_office_financials" in consumers_valid:
            table = "fact_box_office_financials"
            self._sql_check(table, "financial_finite", "SELECT * FROM fact_box_office_financials WHERE (budget IS NOT NULL AND NOT isfinite(budget)) OR (revenue IS NOT NULL AND NOT isfinite(revenue))", "FAIL", dimension="accuracy")
            self._sql_check(table, "financial_positive", "SELECT * FROM fact_box_office_financials WHERE budget<=0 OR revenue<=0", "WARN", dimension="accuracy", detail="Nonpositive finance is excluded from positive-budget/revenue feature calculations with counts; NULL remains missing and source values are retained.")
        if "fact_movie_ratings" in consumers_valid:
            table = "fact_movie_ratings"
            self._sql_check(table, "gold_rating_domain", "SELECT * FROM fact_movie_ratings WHERE rating IS NULL OR NOT isfinite(rating) OR rating<0.5 OR rating>5 OR abs(rating*2-round(rating*2))>1e-9", dimension="accuracy")
            self._sql_check(table, "gold_rating_keys", "SELECT * FROM fact_movie_ratings WHERE rating_key IS NULL OR rating_key<=0 OR user_key IS NULL OR user_key<=0 OR rating_timestamp IS NULL OR rating_timestamp<0 OR (movie_key IS NOT NULL AND movie_key<=0)")
            self._sql_check(table, "gold_rating_pk_unique", "SELECT rating_key,count(*) AS occurrences FROM fact_movie_ratings GROUP BY rating_key HAVING count(*)>1")
            self._sql_check(table, "gold_rating_mapping_missing", "SELECT * FROM fact_movie_ratings WHERE movie_key IS NULL", "WARN", dimension="completeness", detail="NULL external mapping is observed source coverage, not accepted movie identity; consumers must retain exclusion/support counts.")
            for key, parent, parent_key in (("movie_key", "dim_movie", "movie_key"), ("user_key", "dim_user", "user_key")):
                if parent in gold_valid:
                    self._sql_check(table, f"gold_fk_{key}", f'SELECT r.* FROM fact_movie_ratings r WHERE r.{key} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM {parent} p WHERE p.{parent_key}=r.{key})')
        if "bridge_movie_person" in consumers_valid:
            table = "bridge_movie_person"
            self._sql_check(table, "bridge_required_keys", "SELECT * FROM bridge_movie_person WHERE movie_key IS NULL OR movie_key<=0 OR person_key IS NULL OR person_key<=0")
            for key, parent, parent_key, severity in (("movie_key", "dim_movie", "movie_key", "WARN"), ("person_key", "dim_person", "person_key", "FAIL")):
                if parent in gold_valid:
                    self._sql_check(table, f"bridge_fk_{key}", f'SELECT r.* FROM bridge_movie_person r WHERE r.{key} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM {parent} p WHERE p.{parent_key}=r.{key})', severity, detail="Known optional credit-movie coverage; no silent row drops." if severity == "WARN" else None)
        if "silver_kaggle_movie" in valid and "dim_movie" in consumers_valid:
            base = "SELECT k.kaggle_key,k.tmdb_id,k.name,k.year,m.title AS catalog_title,m.release_year AS catalog_year FROM silver_kaggle_movie k JOIN dim_movie m ON k.tmdb_id=m.movie_key"
            self._sql_check("silver_kaggle_movie", "mapped_release_year_agreement", base + " WHERE k.year IS NOT NULL AND m.release_year IS NOT NULL AND k.year<>m.release_year", "WARN", dimension="accuracy", detail="Matching numeric movie keys does not prove semantic identity. Year mismatch is untrusted financial linkage; retain source and exclude from trusted-history/finance unless identity independently verified.")
            self._sql_check("silver_kaggle_movie", "mapped_title_agreement", base + r" WHERE k.name IS NOT NULL AND m.title IS NOT NULL AND regexp_replace(lower(trim(k.name)),'[^\p{L}\p{N}]','','g')<>regexp_replace(lower(trim(m.title)),'[^\p{L}\p{N}]','','g')", "WARN", dimension="accuracy", detail="Conservative lowercase Unicode-letter/digit normalization only; punctuation ignored, article/transliteration differences remain unverified warnings, not proof titles are different movies. Trust finance only with source-title/year evidence.")
        if {"silver_movie_person", "silver_movie"} <= valid:
            self._sql_check("silver_movie_person", "credits_outside_silver", 'SELECT c.* FROM silver_movie_person c WHERE c.tmdb_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM silver_movie m WHERE m.tmdb_id=c.tmdb_id)', "WARN", dimension="completeness")
            if "dim_movie" in gold_valid:
                detail = self._records('SELECT count(*) AS rows, count(DISTINCT c.tmdb_id) AS distinct_movie_ids FROM silver_movie_person c WHERE c.tmdb_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM dim_movie m WHERE m.movie_key=c.tmdb_id)')[0]
                self._add("silver_movie_person", "credit_movie_coverage_investigation", "WARN", detail["rows"], self.counts["silver_movie_person"], detail={**detail, "policy": "Affected movie keys are not resolved in Gold. Preserve source rows; exclude only explicitly from matched-history consumers with exclusion/support counts."}, dimension="traceability")
        if "silver_ratings" in valid:
            offsets = self._records("SELECT date_diff('day',try(timezone('UTC',to_timestamp(rating_timestamp))::DATE),rating_date) AS source_minus_utc_days,count(*) AS rows FROM silver_ratings GROUP BY 1 ORDER BY 1")
            self._add("silver_ratings", "date_timezone_provenance", "WARN", sum(row["rows"] for row in offsets if row["source_minus_utc_days"] != 0), self.counts["silver_ratings"], detail={"offset_days": offsets, "policy": "Observed date difference does not prove source timezone. Preserve rating_date; use epoch timestamp plus explicit UTC cutoff for P02 temporal calculations. Historical source timezone remains unverified."}, dimension="currentness")
        fatal = sum(check["status"] == "FAIL" for check in self.checks)
        warnings = sum(check["status"] == "WARN" for check in self.checks)
        report = {"status": "FAIL" if fatal else "WARN" if warnings else "PASS", "fatal_failures": fatal,
                  "warning_checks": warnings, "checks": self.checks, "contract_version": "silver_snapshot_v1",
                  "checked_at_utc": datetime.now(timezone.utc).isoformat(), "sample_rows": self.sample_rows,
                  "policy": "ISO/IEC 25012-inspired dimensions, not certification; accuracy domain proxies are not ground truth. No source corrections or drops. Missing historical observation times remain unverified.",
                  "outputs": {"summary": "summary.json", "quarantine": "quarantine.json", "html": "report.html"}}
        self.output_dir.mkdir(parents=True, exist_ok=True)
        quarantine = [{"table": check["table"], "check_id": check["check_id"], "severity": check["severity"], "violation_count": check["violation_count"], "examples": check["bounded_examples"], "scope": "bounded diagnostics only; source rows retained"} for check in self.checks if check["status"] != "PASS"]
        (self.output_dir / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        (self.output_dir / "quarantine.json").write_text(json.dumps(quarantine, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        body = html.escape(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        (self.output_dir / "report.html").write_text('<!doctype html><html lang="vi"><meta charset="utf-8"><title>P02 Quality</title><body><h1>P02 Data Quality</h1><p>Full SQL and bounded samples; source data unchanged.</p><pre>' + body + '</pre></body></html>', encoding="utf-8")
        return report
