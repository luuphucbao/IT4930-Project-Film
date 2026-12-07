# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/data.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Đọc luồng dữ liệu đánh giá MovieLens trực tiếp qua DuckDB ở chế độ chỉ đọc, chuẩn hóa lược đồ đa tầng (DuckDB/Gold/Silver/Bronze) và hỗ trợ chia tập train/test theo thời gian hoặc hàm băm.
# ==============================================================================

"""Read the MovieLens ratings source without loading 32M rows into Pandas."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, Optional, Sequence, Tuple

import duckdb

from .paths import project_relative_path


# [P07-TEMPORAL-SPLIT] Đọc luồng 32M đánh giá qua DuckDB read-only & cắt thời gian 90/10 bằng approx_quantile chống rò rỉ tương lai
@dataclass
class RatingSource:
    """A read-only DuckDB connection and a normalized SQL query.

    ``base_query`` exposes exactly four columns: user_id, movie_id, rating,
    rating_timestamp. The user ID is the MovieLens user ID; movie_id is the
    project's canonical warehouse ``movie_key`` whenever Gold is the source.
    """

    connection: duckdb.DuckDBPyConnection
    base_query: str
    source_description: str
    owns_connection: bool = True

    # Tạo biểu thức SQL băm xác định theo bộ ba (user_id, movie_id, rating_timestamp) để chia phần trăm train/test ổn định.
    @property
    def split_expression(self) -> str:
        # Deterministic split from the interaction triple, not row order.
        return "(hash(struct_pack(user_id := user_id, movie_id := movie_id, rating_timestamp := rating_timestamp)) % 100)"

    # Tính mốc thời gian phân vị (approx_quantile) trên rating_timestamp làm ranh giới chia tập holdout theo trình tự thời gian.
    def temporal_cutoff(self, test_percent: int) -> int:
        """Approximate timestamp quantile used as a chronological holdout."""
        quantile = 1.0 - int(test_percent) / 100.0
        value = self.connection.execute(
            f"SELECT approx_quantile(rating_timestamp, {quantile}) "
            f"FROM ({self.base_query}) AS ratings"
        ).fetchone()[0]
        if value is None:
            raise ValueError("Không tính được temporal cutoff từ rating_timestamp.")
        return int(value)

    # Trả về điều kiện WHERE SQL lọc các dòng thuộc tập huấn luyện theo chiến lược temporal_timestamp hoặc hash.
    def train_filter(
        self,
        test_percent: int,
        strategy: str = "hash",
        temporal_cutoff: Optional[int] = None,
    ) -> str:
        if strategy == "hash":
            return f"{self.split_expression} >= {int(test_percent)}"
        if strategy == "temporal_timestamp":
            if temporal_cutoff is None:
                raise ValueError("temporal_cutoff is required for temporal_timestamp split")
            return f"rating_timestamp <= {int(temporal_cutoff)}"
        raise ValueError(f"Unknown split strategy: {strategy}")

    # Trả về điều kiện WHERE SQL lọc các dòng thuộc tập kiểm thử theo chiến lược temporal_timestamp hoặc hash.
    def test_filter(
        self,
        test_percent: int,
        strategy: str = "hash",
        temporal_cutoff: Optional[int] = None,
    ) -> str:
        if strategy == "hash":
            return f"{self.split_expression} < {int(test_percent)}"
        if strategy == "temporal_timestamp":
            if temporal_cutoff is None:
                raise ValueError("temporal_cutoff is required for temporal_timestamp split")
            return f"rating_timestamp > {int(temporal_cutoff)}"
        raise ValueError(f"Unknown split strategy: {strategy}")

    # Đếm tổng số dòng đánh giá trong nguồn dữ liệu, có thể áp dụng thêm điều kiện lọc WHERE.
    def count(self, where: Optional[str] = None) -> int:
        suffix = f" WHERE {where}" if where else ""
        return int(self.connection.execute(
            f"SELECT COUNT(*) FROM ({self.base_query}) AS ratings{suffix}"
        ).fetchone()[0])

    # Truy vấn và trả về hai danh sách user_id và movie_id duy nhất đã sắp xếp tăng dần.
    def distinct_ids(self, where: Optional[str] = None) -> Tuple[List[int], List[int]]:
        suffix = f" WHERE {where}" if where else ""
        users = self.connection.execute(
            f"SELECT DISTINCT user_id FROM ({self.base_query}) AS ratings{suffix} ORDER BY user_id"
        ).fetchnumpy()["user_id"].tolist()
        movies = self.connection.execute(
            f"SELECT DISTINCT movie_id FROM ({self.base_query}) AS ratings{suffix} ORDER BY movie_id"
        ).fetchnumpy()["movie_id"].tolist()
        return users, movies

    # Tính điểm đánh giá trung bình toàn cục trên tập con thỏa mãn điều kiện lọc WHERE.
    def mean_rating(self, where: str) -> float:
        value = self.connection.execute(
            f"SELECT AVG(rating) FROM ({self.base_query}) AS ratings WHERE {where}"
        ).fetchone()[0]
        if value is None:
            raise ValueError("Không có rating hợp lệ trong tập huấn luyện.")
        return float(value)

    # Thực thi truy vấn SQL và sinh từng lô (batch) bản ghi theo kích thước batch_size nhằm tiết kiệm RAM.
    def iter_batches(self, query: str, batch_size: int) -> Iterator[List[tuple]]:
        cursor = self.connection.execute(query)
        while True:
            rows = cursor.fetchmany(batch_size)
            if not rows:
                break
            yield rows

    # Đóng kết nối DuckDB nếu đối tượng RatingSource trực tiếp sở hữu kết nối đó.
    def close(self) -> None:
        if self.owns_connection:
            self.connection.close()

    # Trả về chính đối tượng RatingSource khi vào khối lệnh ngữ cảnh with.
    def __enter__(self) -> "RatingSource":
        return self

    # Tự động đóng kết nối DuckDB khi thoát khỏi khối lệnh ngữ cảnh with.
    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


# Chuẩn hóa chuỗi hoặc đường dẫn thành hằng chuỗi SQL an toàn bằng cách nhân đôi dấu nháy đơn.
def _quote_literal(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


# Mở kết nối DuckDB chỉ đọc tới tệp cơ sở dữ liệu và áp dụng giới hạn bộ nhớ, số luồng phiên làm việc.
def _connect_database(path: Path, memory_limit: str, threads: int) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(str(path), read_only=True)
    # Session settings only; the source database is kept read-only.
    connection.execute(f"SET memory_limit = '{memory_limit}'")
    connection.execute(f"SET threads = {int(threads)}")
    connection.execute("SET preserve_insertion_order = false")
    return connection


# Khởi tạo kết nối DuckDB trong bộ nhớ (:memory:) kèm cấu hình giới hạn RAM và số luồng xử lý.
def _connect_memory(memory_limit: str, threads: int) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(":memory:")
    connection.execute(f"SET memory_limit = '{memory_limit}'")
    connection.execute(f"SET threads = {int(threads)}")
    connection.execute("SET preserve_insertion_order = false")
    return connection


# Lấy tập tên các cột (viết thường) của một bảng hoặc biểu thức quan hệ SQL thông qua lệnh DESCRIBE.
def _columns(connection: duckdb.DuckDBPyConnection, relation_sql: str) -> set[str]:
    return {
        str(row[0]).lower()
        for row in connection.execute(f"DESCRIBE SELECT * FROM {relation_sql}").fetchall()
    }


# Ánh xạ tên cột của bảng Gold/Silver/Bronze sang truy vấn chuẩn gồm 4 cột (user_id, movie_id, rating, rating_timestamp) kèm lọc giá trị hợp lệ.
def _normalized_query(relation_sql: str, columns: set[str], relation_kind: str) -> str:
    """Map Gold, Silver, or Bronze columns to one stable interface."""
    if {"user_key", "movie_key", "rating", "rating_timestamp"}.issubset(columns):
        user_col, movie_col = "user_key", "movie_key"
    elif {"movielens_user_id", "tmdb_id", "rating", "rating_timestamp"}.issubset(columns):
        user_col, movie_col = "movielens_user_id", "tmdb_id"
    elif {"movielens_user_id", "movielens_movie_id", "rating", "rating_timestamp"}.issubset(columns):
        # Raw Bronze has external MovieLens movie IDs. It must be mapped to the
        # canonical warehouse movie_key via dim_movie before P09 can consume it.
        if relation_kind != "bronze":
            raise ValueError("Bảng có MovieLens movie ID nhưng không có movie_key chuẩn để tích hợp P09.")
        raise ValueError(
            "Bronze ratings phải được ánh xạ sang movie_key bằng dim_movie.parquet; "
            "hãy dùng open_rating_source() với file bronze_raw_movielens_ratings.parquet."
        )
    else:
        raise ValueError(
            "Không nhận diện được schema ratings. Cần (user_key, movie_key, rating, "
            "rating_timestamp) hoặc (movielens_user_id, tmdb_id, rating, rating_timestamp). "
            f"Các cột phát hiện: {sorted(columns)}"
        )

    return f"""
        SELECT
            CAST({user_col} AS BIGINT) AS user_id,
            CAST({movie_col} AS BIGINT) AS movie_id,
            CAST(rating AS FLOAT) AS rating,
            CAST(rating_timestamp AS BIGINT) AS rating_timestamp
        FROM {relation_sql}
        WHERE {user_col} IS NOT NULL
          AND {movie_col} IS NOT NULL
          AND rating IS NOT NULL
          AND rating >= 0.5 AND rating <= 5.0
          AND rating_timestamp IS NOT NULL
    """


# Tự động phát hiện và mở nguồn dữ liệu đánh giá (DuckDB, Gold, Silver hoặc Bronze ánh xạ qua cầu nối Gold) trả về đối tượng RatingSource.
def open_rating_source(
    source_path: Optional[str | Path] = None,
    project_root: Optional[str | Path] = None,
    memory_limit: str = "2GB",
    threads: int = 2,
) -> RatingSource:
    """Open a project-compatible ratings source.

    Discovery order when ``source_path`` is omitted:
      1. data/movie_lakehouse.duckdb (fact_movie_ratings)
      2. data/03_gold/fact_movie_ratings.parquet
      3. data/02_silver/silver_ratings.parquet
      4. Bronze ratings mapped to the canonical movie_key using Gold dim_movie.parquet

    The DuckDB source is always opened read-only. Parquet is read through an
    in-memory DuckDB connection.
    """
    root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[2]
    data_dir = root / "data"

    candidates: Sequence[Path]
    if source_path is not None:
        candidates = [Path(source_path).expanduser().resolve()]
    else:
        candidates = [
            data_dir / "movie_lakehouse.duckdb",
            data_dir / "03_gold" / "fact_movie_ratings.parquet",
            data_dir / "02_silver" / "silver_ratings.parquet",
            data_dir / "01_bronze" / "bronze_raw_movielens_ratings.parquet",
        ]

    source = next((p for p in candidates if p.exists()), None)
    if source is None:
        checked = "\n".join(f"  - {p}" for p in candidates)
        raise FileNotFoundError(
            "Không tìm thấy dữ liệu ratings. Hãy tải dữ liệu nhóm vào data/ hoặc truyền --source. "
            "Các vị trí đã kiểm tra:\n" + checked
        )

    if source.suffix.lower() in {".duckdb", ".db"}:
        conn = _connect_database(source, memory_limit, threads)
        tables = {
            str(row[0]).lower()
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema NOT IN ('information_schema', 'pg_catalog')"
            ).fetchall()
        }
        table = "fact_movie_ratings" if "fact_movie_ratings" in tables else None
        if table is None:
            conn.close()
            raise ValueError(
                f"Không tìm thấy bảng fact_movie_ratings trong {source}. "
                f"Bảng hiện có (một phần): {sorted(tables)[:20]}"
            )
        relation = '"fact_movie_ratings"'
        cols = _columns(conn, relation)
        base_query = _normalized_query(relation, cols, "gold")
        return RatingSource(conn, base_query, f"DuckDB:{project_relative_path(source, root)} / {table}")

    conn = _connect_memory(memory_limit, threads)
    if source.name == "bronze_raw_movielens_ratings.parquet":
        # Use the already-resolved MovieLens-ID -> canonical movie_key bridge
        # recorded in Gold fact ratings. dim_movie stores a preferred/primary
        # MovieLens ID per canonical movie and therefore does not represent every
        # alias ID that P01 has already resolved into the same movie_key.
        gold_ratings = data_dir / "03_gold" / "fact_movie_ratings.parquet"
        if not gold_ratings.exists():
            conn.close()
            raise FileNotFoundError(
                "Đọc Bronze ratings cần data/03_gold/fact_movie_ratings.parquet "
                "để dùng mapping MovieLens ID -> movie_key đã được P01 xác nhận."
            )

        rating_relation = f"read_parquet({_quote_literal(source)})"
        gold_raw_relation = f"read_parquet({_quote_literal(gold_ratings)})"
        # There must be exactly one canonical key per external MovieLens movie ID.
        ambiguous = conn.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT movielens_movie_id
                FROM {gold_raw_relation}
                WHERE movielens_movie_id IS NOT NULL AND movie_key IS NOT NULL
                GROUP BY movielens_movie_id
                HAVING COUNT(DISTINCT movie_key) > 1
            )
        """).fetchone()[0]
        if ambiguous:
            conn.close()
            raise ValueError(
                f"fact_movie_ratings có {ambiguous} MovieLens ID ánh xạ tới nhiều movie_key; "
                "cần xử lý mapping mơ hồ trước khi huấn luyện."
            )

        mapping_relation = f"""(
            SELECT movielens_movie_id, MIN(movie_key) AS movie_key
            FROM {gold_raw_relation}
            WHERE movielens_movie_id IS NOT NULL AND movie_key IS NOT NULL
            GROUP BY movielens_movie_id
        )"""
        base_query = f"""
            SELECT
                CAST(r.movielens_user_id AS BIGINT) AS user_id,
                CAST(m.movie_key AS BIGINT) AS movie_id,
                CAST(r.rating AS FLOAT) AS rating,
                CAST(r.rating_timestamp AS BIGINT) AS rating_timestamp
            FROM {rating_relation} AS r
            INNER JOIN {mapping_relation} AS m
                ON r.movielens_movie_id = m.movielens_movie_id
            WHERE r.movielens_user_id IS NOT NULL
              AND m.movie_key IS NOT NULL
              AND r.rating IS NOT NULL
              AND r.rating >= 0.5 AND r.rating <= 5.0
              AND r.rating_timestamp IS NOT NULL
        """
        return RatingSource(
            conn,
            base_query,
            "Bronze ratings mapped to canonical movie_key via Gold fact_movie_ratings:"
            f"{project_relative_path(source, root)} "
            f"(bridge: {project_relative_path(gold_ratings, root)})",
        )

    relation = f"read_parquet({_quote_literal(source)})"
    cols = _columns(conn, relation)
    kind = "silver" if source.name == "silver_ratings.parquet" else "gold"
    base_query = _normalized_query(relation, cols, kind)
    return RatingSource(conn, base_query, f"Parquet:{project_relative_path(source, root)}")
