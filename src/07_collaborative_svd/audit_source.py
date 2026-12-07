# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/audit_source.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Kiểm toán tính nhất quán giữa tập đánh giá Bronze và cầu nối ánh xạ MovieLens ID sang movie_key chuẩn ở tầng Gold.
# ==============================================================================

"""Audit Bronze ratings against Gold's canonical MovieLens-ID -> movie_key bridge."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb

from .paths import project_relative_path


# Thực hiện kiểm toán đối chiếu số dòng hợp lệ, xung đột khóa movie_key giữa Bronze, dim_movie và fact_movie_ratings rồi xuất báo cáo JSON.
def main() -> int:
    root = Path(__file__).resolve().parents[2]
    bronze = root / "data/01_bronze/bronze_raw_movielens_ratings.parquet"
    dim = root / "data/03_gold/dim_movie.parquet"
    gold = root / "data/03_gold/fact_movie_ratings.parquet"
    missing = [str(p) for p in (bronze, dim, gold) if not p.exists()]
    if missing:
        raise FileNotFoundError("Thiếu tệp dữ liệu cần kiểm tra:\n" + "\n".join(missing))

    con = duckdb.connect(":memory:")
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")
    b = "read_parquet('" + str(bronze).replace("'", "''") + "')"
    d = "read_parquet('" + str(dim).replace("'", "''") + "')"
    g = "read_parquet('" + str(gold).replace("'", "''") + "')"

    raw_rows, valid_raw = con.execute(f"""
        SELECT COUNT(*), COUNT(*) FILTER (
            WHERE movielens_user_id IS NOT NULL
              AND movielens_movie_id IS NOT NULL
              AND rating IS NOT NULL AND rating BETWEEN 0.5 AND 5.0
              AND rating_timestamp IS NOT NULL
        )
        FROM {b}
    """).fetchone()

    dim_rows, dim_ids, dim_null_ids = con.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT movielens_movie_id),
               COUNT(*) FILTER (WHERE movielens_movie_id IS NULL)
        FROM {d}
    """).fetchone()

    dim_duplicate_groups, dim_conflict_groups = con.execute(f"""
        SELECT COUNT(*) FILTER (WHERE n_rows > 1),
               COUNT(*) FILTER (WHERE n_keys > 1)
        FROM (
            SELECT movielens_movie_id, COUNT(*) AS n_rows,
                   COUNT(DISTINCT movie_key) AS n_keys
            FROM {d}
            WHERE movielens_movie_id IS NOT NULL
            GROUP BY movielens_movie_id
        ) q
    """).fetchone()

    gold_rows, gold_valid_rows, gold_mapped_rows, gold_null_movie_keys = con.execute(f"""
        SELECT COUNT(*),
               COUNT(*) FILTER (
                 WHERE movielens_movie_id IS NOT NULL
                   AND rating IS NOT NULL AND rating BETWEEN 0.5 AND 5.0
                   AND rating_timestamp IS NOT NULL
               ),
               COUNT(*) FILTER (
                 WHERE movielens_movie_id IS NOT NULL AND movie_key IS NOT NULL
                   AND rating IS NOT NULL AND rating BETWEEN 0.5 AND 5.0
                   AND rating_timestamp IS NOT NULL
               ),
               COUNT(*) FILTER (WHERE movie_key IS NULL)
        FROM {g}
    """).fetchone()

    gold_conflicts = con.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT movielens_movie_id
            FROM {g}
            WHERE movielens_movie_id IS NOT NULL AND movie_key IS NOT NULL
            GROUP BY movielens_movie_id
            HAVING COUNT(DISTINCT movie_key) > 1
        )
    """).fetchone()[0]

    gold_mapping = f"""(
        SELECT movielens_movie_id, MIN(movie_key) AS movie_key
        FROM {g}
        WHERE movielens_movie_id IS NOT NULL AND movie_key IS NOT NULL
        GROUP BY movielens_movie_id
    )"""
    bronze_mapped = con.execute(f"""
        SELECT COUNT(*)
        FROM {b} r INNER JOIN {gold_mapping} m
          ON r.movielens_movie_id = m.movielens_movie_id
        WHERE r.movielens_user_id IS NOT NULL
          AND r.rating IS NOT NULL AND r.rating BETWEEN 0.5 AND 5.0
          AND r.rating_timestamp IS NOT NULL
    """).fetchone()[0]
    bronze_unmapped = con.execute(f"""
        SELECT COUNT(*) FROM {b} r
        WHERE r.movielens_user_id IS NOT NULL
          AND r.movielens_movie_id IS NOT NULL
          AND r.rating IS NOT NULL AND r.rating BETWEEN 0.5 AND 5.0
          AND r.rating_timestamp IS NOT NULL
          AND NOT EXISTS (
            SELECT 1 FROM {gold_mapping} m
            WHERE m.movielens_movie_id = r.movielens_movie_id
          )
    """).fetchone()[0]

    dim_primary_id_missing_from_dim_for_gold_key = con.execute(f"""
        SELECT COUNT(DISTINCT f.movielens_movie_id)
        FROM {g} f
        INNER JOIN {d} m ON f.movie_key = m.movie_key
        WHERE f.movie_key IS NOT NULL
          AND f.movielens_movie_id IS NOT NULL
          AND m.movielens_movie_id IS NOT NULL
          AND f.movielens_movie_id <> m.movielens_movie_id
    """).fetchone()[0]

    gold_cols = [row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {g}").fetchall()]
    result = {
        "bronze_path": project_relative_path(bronze, root),
        "bronze_raw_rows": int(raw_rows),
        "bronze_valid_rating_rows": int(valid_raw),
        "dim_movie_rows": int(dim_rows),
        "dim_movie_distinct_movielens_ids": int(dim_ids),
        "dim_movie_null_movielens_ids": int(dim_null_ids),
        "dim_movie_duplicate_movielens_id_groups": int(dim_duplicate_groups),
        "dim_movie_conflicting_movielens_id_groups": int(dim_conflict_groups),
        "gold_fact_movie_ratings_rows": int(gold_rows),
        "gold_fact_valid_rating_rows": int(gold_valid_rows),
        "gold_fact_valid_rows_with_movie_key": int(gold_mapped_rows),
        "gold_fact_null_movie_key_rows": int(gold_null_movie_keys),
        "gold_fact_distinct_movielens_ids_with_key": int(con.execute(
            f"SELECT COUNT(DISTINCT movielens_movie_id) FROM {g} "
            "WHERE movielens_movie_id IS NOT NULL AND movie_key IS NOT NULL"
        ).fetchone()[0]),
        "gold_fact_movielens_ids_with_conflicting_movie_keys": int(gold_conflicts),
        "bronze_rows_mapped_via_gold_fact_bridge": int(bronze_mapped),
        "valid_bronze_rows_without_gold_bridge_mapping": int(bronze_unmapped),
        "gold_alias_ids_not_stored_as_dim_movie_primary_id": int(dim_primary_id_missing_from_dim_for_gold_key),
        "mapped_count_equals_gold_mapped_count": int(bronze_mapped) == int(gold_mapped_rows),
        "gold_bridge_safe_for_bronze_mapping": int(gold_conflicts) == 0,
        "gold_fact_movie_ratings_columns": gold_cols,
        "note": (
            "Bronze rating events are kept intact; Gold fact_movie_ratings supplies the resolved "
            "external MovieLens ID -> canonical movie_key bridge. IDs with no movie_key remain unmapped."
        ),
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    out = root / "src/07_collaborative_svd/artifacts/source_audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDa luu ket qua: {out.relative_to(root)}")
    con.close()
    if gold_conflicts > 0 or dim_conflict_groups > 0:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
