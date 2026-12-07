# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/check_inputs.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Kiểm tra toàn vẹn chỉ-đọc đối với các tệp Parquet đầu vào, gói bàn giao franchise P02, danh sách nghi vấn P03 và DuckDB lakehouse.
# ==============================================================================
"""Kiem tra dau vao P08 (chi doc, khong ghi gi vao data/).

Chay tu thu muc goc repository:
    python -m src.08_association_franchise.check_inputs
    python -m src.08_association_franchise.check_inputs --json-out p08_input_check.json

Doc thang Parquet trong data/ (khong phu thuoc views cua movie_lakehouse.duckdb),
doc mapping franchise P02 tu thu muc da giai nen, hoac truc tiep tu ZIP ban giao.
Moi ket qua in ra la PASS / WARN / FAIL; exit code 1 neu co FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
BRONZE_DIR = DATA_DIR / "01_bronze"
SILVER_DIR = DATA_DIR / "02_silver"
GOLD_DIR = DATA_DIR / "03_gold"
DUCKDB_PATH = DATA_DIR / "movie_lakehouse.duckdb"

P02_RELEASE_DIR = REPO_ROOT / "deliveries" / "p02" / "p02-release-02"
P02_ZIP = P02_RELEASE_DIR / "p02-release-02-team.zip"
P02_CHECKSUM = P02_RELEASE_DIR / "p02-release-02-team.zip.sha256.json"
P02_RUN_ID = "delivery-656d7637f5714ca081ff"   # run nằm trong ZIP release-02 (dữ liệu trước bản sửa P01)
# Run P02 chạy lại 2026-11-11 trên silver/gold sau bản sửa trùng tmdb_id (cùng đường dẫn với config.py)
P02_EXTRACTED_RUN = REPO_ROOT / "src" / "02_data_quality" / "artifacts" / "20261111T015356Z-bd0422d302"
TRUSTED_MEMBER = "features/trusted_franchise_membership.parquet"

P03_SUSPECTS = REPO_ROOT / "src" / "03_eda_analytics" / "extra" / "outputs" / "er_suspects.csv"

# So lieu da nghiem thu (P02 handoff contract muc 7)
EXPECTED = {
    "ratings_total": 32_000_204,
    "ratings_with_movie_key": 31_995_478,
    "ratings_unmapped": 4_726,
    "dim_movie": 96_187,
    "franchise": 20,
    "franchise_movie": 217,
    "trusted_pairs": 126,   # 125 phim; The Avengers thuộc cả MCU và Avengers
    "animated": 50,
}

# file -> cot bat buoc P08 se dung
INPUTS = {
    "fact_movie_ratings": (GOLD_DIR / "fact_movie_ratings.parquet",
                           ["user_key", "movie_key", "movielens_movie_id", "rating", "rating_timestamp", "date_key"]),
    "dim_movie": (GOLD_DIR / "dim_movie.parquet",
                  ["movie_key", "title", "release_date", "release_year", "collection_id", "collection_name"]),
    "dim_user": (GOLD_DIR / "dim_user.parquet", ["user_key", "total_ratings"]),
    "silver_franchise": (SILVER_DIR / "silver_franchise.parquet",
                         ["franchise_name", "franchise_rank", "total_worldwide_gross_usd", "num_films",
                          "average_film_gross", "highest_grossing_film"]),
    "silver_franchise_movie": (SILVER_DIR / "silver_franchise_movie.parquet",
                               ["franchise_name", "tmdb_id", "title_source", "release_year",
                                "worldwide_gross_usd", "movie_rank_in_franchise"]),
    "bronze_animated": (BRONZE_DIR / "bronze_raw_wikipedia_animated.parquet",
                        ["rank", "peak", "title", "worldwide_gross_usd", "release_year"]),
    "silver_wikipedia_benchmarks": (SILVER_DIR / "silver_wikipedia_benchmarks.parquet",
                                    ["benchmark_type", "tmdb_id", "title_source", "release_year", "rank",
                                     "benchmark_metric_usd"]),
}


class Report:
    # Khởi tạo danh sách rỗng lưu các mục kết quả kiểm tra PASS/WARN/FAIL.
    def __init__(self) -> None:
        self.items: list[dict] = []

    # Ghi nhận một mục kiểm tra mới vào báo cáo và in trạng thái tương ứng ra màn hình.
    def add(self, status: str, check: str, detail: str) -> None:
        self.items.append({"status": status, "check": check, "detail": detail})
        print(f"[{status:<4}] {check}: {detail}")

    # So sánh giá trị thực tế với kỳ vọng để ghi nhận PASS nếu khớp hoặc WARN/FAIL nếu lệch.
    def expect(self, check: str, actual: int, expected: int, fail: bool = False) -> None:
        if actual == expected:
            self.add("PASS", check, f"{actual:,}")
        else:
            self.add("FAIL" if fail else "WARN", check, f"{actual:,} (ky vong {expected:,})")

    # Trả về tổng số mục kiểm tra có trạng thái FAIL trong báo cáo.
    @property
    def n_fail(self) -> int:
        return sum(item["status"] == "FAIL" for item in self.items)


# Chuyển đường dẫn Path sang chuỗi SQL được bọc nháy đơn và thoát ký tự nháy an toàn cho DuckDB.
def q(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"


# Thực thi câu lệnh SQL trên kết nối DuckDB và lấy ra đúng một bản ghi kết quả đầu tiên.
def one(con: duckdb.DuckDBPyConnection, sql: str) -> tuple:
    return con.execute(sql).fetchone()


# Kiểm tra sự tồn tại và đủ cột bắt buộc theo lược đồ Parquet của tất cả tệp đầu vào P08.
def check_files(report: Report) -> dict[str, Path]:
    found = {}
    for name, (path, columns) in INPUTS.items():
        if not path.exists():
            report.add("FAIL", f"file {name}", f"khong thay {path.relative_to(REPO_ROOT)}")
            continue
        schema_cols = set(pq.read_schema(path).names)
        missing = [c for c in columns if c not in schema_cols]
        if missing:
            report.add("FAIL", f"schema {name}", f"thieu cot {missing}")
            continue
        report.add("PASS", f"file {name}", str(path.relative_to(REPO_ROOT)))
        found[name] = path
    return found


# Tìm đường dẫn mapping franchise tin cậy của P02 từ thư mục đã giải nén hoặc giải nén tạm từ ZIP sau khi xác thực SHA-256.
def load_trusted_mapping(report: Report) -> Path | None:
    """Uu tien thu muc da giai nen; neu chua co thi doc tu ZIP (kiem SHA-256 truoc)."""
    extracted = P02_EXTRACTED_RUN / TRUSTED_MEMBER
    if extracted.exists():
        report.add("PASS", "P02 trusted mapping", f"doc tu {extracted.relative_to(REPO_ROOT)}")
        return extracted
    if not P02_ZIP.exists():
        report.add("FAIL", "P02 trusted mapping", "khong thay thu muc giai nen lan file ZIP ban giao")
        return None
    expected_sha = json.loads(P02_CHECKSUM.read_text(encoding="utf-8"))["sha256"]
    actual_sha = hashlib.sha256(P02_ZIP.read_bytes()).hexdigest()
    if actual_sha != expected_sha:
        report.add("FAIL", "P02 ZIP checksum", f"{actual_sha} != {expected_sha}")
        return None
    report.add("PASS", "P02 ZIP checksum", expected_sha[:16] + "...")
    with zipfile.ZipFile(P02_ZIP) as archive:
        payload = archive.read(f"{P02_RUN_ID}/{TRUSTED_MEMBER}")
    # Ghi ra thu muc tam cua he dieu hanh de DuckDB doc duoc; khong ghi vao repo.
    tmp_path = Path(tempfile.mkdtemp(prefix="p08_check_")) / "trusted_franchise_membership.parquet"
    pq.write_table(pq.read_table(io.BytesIO(payload)), tmp_path)
    report.add("WARN", "P02 trusted mapping",
               "doc tu ZIP vi chua giai nen; nen giai nen theo deliveries/p02/p02-release-02/README.md")
    return tmp_path


# Kiểm tra số lượng bản ghi, miền điểm, cấu trúc giao dịch và khóa ngoại của fact_movie_ratings so với dim_movie.
def check_ratings(con, report: Report, files: dict[str, Path]) -> None:
    if "fact_movie_ratings" not in files:
        return
    r = q(files["fact_movie_ratings"])
    total, with_key, high, high_with_key, users, high_users, min_r, max_r = one(con, f"""
        SELECT count(*), count(movie_key),
               count(*) FILTER (WHERE rating >= 4.0),
               count(movie_key) FILTER (WHERE rating >= 4.0),
               count(DISTINCT user_key),
               count(DISTINCT user_key) FILTER (WHERE rating >= 4.0),
               min(rating), max(rating)
        FROM {r}""")
    report.expect("ratings tong", total, EXPECTED["ratings_total"])
    report.expect("ratings co movie_key", with_key, EXPECTED["ratings_with_movie_key"])
    report.expect("ratings chua anh xa", total - with_key, EXPECTED["ratings_unmapped"])
    report.add("PASS" if 0.5 <= min_r and max_r <= 5.0 else "FAIL", "mien gia tri rating", f"{min_r} .. {max_r}")
    report.add("PASS", "ratings >= 4.0 (co movie_key)",
               f"{high_with_key:,} dong = {high_with_key / max(with_key, 1):.1%} so ratings co khoa")
    report.add("PASS", "so user (tong / co it nhat 1 rating >= 4.0)", f"{users:,} / {high_users:,}")

    n_items, short_tx, med_len = one(con, f"""
        WITH tx AS (
            SELECT user_key, count(DISTINCT movie_key) AS n
            FROM {r} WHERE rating >= 4.0 AND movie_key IS NOT NULL GROUP BY user_key)
        SELECT (SELECT count(DISTINCT movie_key) FROM {r} WHERE rating >= 4.0 AND movie_key IS NOT NULL),
               count(*) FILTER (WHERE n < 5), median(n)
        FROM tx""")
    report.add("PASS", "giao dich (1 user = 1 giao dich)",
               f"{n_items:,} phim xuat hien; do dai trung vi {med_len}; {short_tx:,} user co < 5 phim cao")
    n_popular = one(con, f"""
        SELECT count(*) FROM (
            SELECT movie_key FROM {r} WHERE rating >= 4.0 AND movie_key IS NOT NULL
            GROUP BY movie_key HAVING count(*) >= 1000)""")[0]
    report.add("PASS", "phim co >= 1,000 luot rating >= 4.0", f"{n_popular:,} (tap item de xuat cho FP-Growth)")

    if "dim_movie" in files:
        orphans = one(con, f"""
            SELECT count(*) FROM {r} f LEFT JOIN {q(files['dim_movie'])} m USING (movie_key)
            WHERE f.movie_key IS NOT NULL AND m.movie_key IS NULL""")[0]
        report.add("PASS" if orphans == 0 else "FAIL", "ratings.movie_key khong co trong dim_movie", f"{orphans:,}")


# Kiểm tra số dòng, khóa ngoại và độ phủ rating MovieLens của bảng silver_franchise, silver_franchise_movie và mapping tin cậy P02.
def check_franchise(con, report: Report, files: dict[str, Path], trusted: Path | None) -> None:
    if "silver_franchise" in files:
        report.expect("silver_franchise", one(con, f"SELECT count(*) FROM {q(files['silver_franchise'])}")[0],
                      EXPECTED["franchise"])
    if "silver_franchise_movie" in files:
        fm = q(files["silver_franchise_movie"])
        rows, with_id = one(con, f"SELECT count(*), count(tmdb_id) FROM {fm}")
        report.expect("silver_franchise_movie", rows, EXPECTED["franchise_movie"])
        report.add("PASS", "silver_franchise_movie co tmdb_id", f"{with_id:,} / {rows:,} (chua loc, KHONG dung lam mapping)")
    if trusted is None:
        return
    t = q(trusted)
    rows, n_movie, n_franchise = one(con, f"SELECT count(*), count(DISTINCT movie_key), count(DISTINCT franchise_name) FROM {t}")
    report.expect("P02 trusted pairs", rows, EXPECTED["trusted_pairs"], fail=True)
    report.add("PASS", "P02 trusted: phim / franchise", f"{n_movie:,} phim, {n_franchise} / 20 franchise")
    if "silver_franchise" in files:
        unknown = one(con, f"""
            SELECT count(*) FROM {t} t LEFT JOIN {q(files['silver_franchise'])} s USING (franchise_name)
            WHERE s.franchise_name IS NULL""")[0]
        report.add("PASS" if unknown == 0 else "FAIL", "trusted.franchise_name khong co trong silver_franchise", f"{unknown}")
        missing = [row[0] for row in con.execute(f"""
            SELECT s.franchise_name FROM {q(files['silver_franchise'])} s
            WHERE s.franchise_name NOT IN (SELECT franchise_name FROM {t}) ORDER BY 1""").fetchall()]
        if missing:
            report.add("WARN", "franchise khong co phim tin cay nao", ", ".join(missing))
    if "fact_movie_ratings" in files:
        rated, n_ratings = one(con, f"""
            SELECT count(DISTINCT t.movie_key), count(f.movie_key)
            FROM {t} t LEFT JOIN {q(files['fact_movie_ratings'])} f USING (movie_key)""")
        report.add("PASS", "phim franchise tin cay co ratings MovieLens", f"{rated} / {n_movie} phim, {n_ratings:,} ratings")


# Kiểm tra đủ 50 phim hoạt hình benchmark, độ phủ tmdb_id, ngày phát hành thật (không phải 01/01 giả) và lượt rating MovieLens.
def check_animated(con, report: Report, files: dict[str, Path]) -> None:
    if "bronze_animated" in files:
        report.expect("bronze animated", one(con, f"SELECT count(*) FROM {q(files['bronze_animated'])}")[0],
                      EXPECTED["animated"])
    if "silver_wikipedia_benchmarks" not in files:
        return
    b = q(files["silver_wikipedia_benchmarks"])
    rows, with_id = one(con, f"SELECT count(*), count(tmdb_id) FROM {b} WHERE benchmark_type = 'animated'")
    report.expect("silver animated", rows, EXPECTED["animated"])
    report.add("PASS" if with_id == rows else "WARN", "phim hoat hinh co tmdb_id", f"{with_id} / {rows}")
    if "dim_movie" in files:
        with_date, real_date = one(con, f"""
            SELECT count(m.release_date),
                   count(m.release_date) FILTER (WHERE NOT (month(m.release_date) = 1 AND day(m.release_date) = 1))
            FROM {b} a LEFT JOIN {q(files['dim_movie'])} m ON m.movie_key = a.tmdb_id
            WHERE a.benchmark_type = 'animated'""")
        report.add("PASS" if real_date == rows else "WARN", "phim hoat hinh co thang phat hanh (khong phai 01/01 gia)",
                   f"{real_date} / {rows} (co ngay: {with_date})")
    if "fact_movie_ratings" in files:
        rated = one(con, f"""
            SELECT count(DISTINCT a.tmdb_id) FROM {b} a JOIN {q(files['fact_movie_ratings'])} f ON f.movie_key = a.tmdb_id
            WHERE a.benchmark_type = 'animated'""")[0]
        report.add("PASS", "phim hoat hinh co ratings MovieLens", f"{rated} / {rows}")


# Kiểm tra tệp er_suspects.csv của P03 và đếm số phim nghi ghép nhầm còn trùng trong mapping tin cậy P02.
def check_p03(con, report: Report, trusted: Path | None) -> None:
    if not P03_SUSPECTS.exists():
        report.add("WARN", "P03 er_suspects.csv",
                   "khong thay; can chay script er_audit.py cua P03 hoac xin file tu P03")
        return
    rows = one(con, f"SELECT count(*) FROM read_csv_auto({q(P03_SUSPECTS)})")[0]
    # 20 dòng: P03 chạy lại 2026-11-11 trên gold dựng lại (bản cũ 23 dòng sinh từ gold khác của P03)
    report.add("PASS" if rows == 20 else "WARN", "P03 er_suspects.csv", f"{rows} dong (ky vong 20)")
    columns = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_csv_auto({q(P03_SUSPECTS)})").fetchall()]
    key = next((c for c in ("movie_key", "tmdb_id") if c in columns), None)
    if key is None:
        report.add("WARN", "P03 er_suspects.csv", f"khong co cot movie_key/tmdb_id, cot hien co: {columns}")
    elif trusted is not None:
        overlap = one(con, f"""
            SELECT count(*) FROM {q(trusted)} t JOIN read_csv_auto({q(P03_SUSPECTS)}) s ON t.movie_key = s.{key}""")[0]
        report.add("PASS" if overlap == 0 else "WARN", "phim nghi ghep nham nam trong mapping tin cay", f"{overlap}")


# Kiểm tra khả năng mở chỉ-đọc và truy vấn bảng dim_movie trong movie_lakehouse.duckdb.
def check_lakehouse_db(report: Report) -> None:
    """Chi thong tin: views trong DB nguon co the tro toi o D cua P01."""
    if not DUCKDB_PATH.exists():
        report.add("WARN", "movie_lakehouse.duckdb", "khong thay (khong bat buoc, script nay doc Parquet)")
        return
    try:
        with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
            con.execute("SELECT count(*) FROM dim_movie").fetchone()
        report.add("PASS", "movie_lakehouse.duckdb", "mo duoc va query dim_movie duoc")
    except duckdb.Error as exc:
        report.add("WARN", "movie_lakehouse.duckdb",
                   f"query loi ({type(exc).__name__}); doc Parquet truc tiep hoac chay "
                   "src/02_data_quality/setup/build_local_catalog.py")


# Điểm vào dòng lệnh chạy toàn bộ bộ kiểm tra đầu vào P08, tùy chọn xuất JSON và trả về mã thoát 1 nếu có FAIL.
def main() -> int:
    parser = argparse.ArgumentParser(description="Kiem tra dau vao P08")
    parser.add_argument("--json-out", type=Path, help="ghi ket qua ra file JSON")
    parser.add_argument("--memory-limit", default="2GB")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()

    report = Report()
    print(f"Repository: {REPO_ROOT}\n")
    files = check_files(report)
    trusted = load_trusted_mapping(report)
    with duckdb.connect() as con:
        con.execute(f"SET memory_limit = '{args.memory_limit}'")
        con.execute(f"SET threads = {args.threads}")
        check_ratings(con, report, files)
        if "dim_movie" in files:
            report.expect("dim_movie", one(con, f"SELECT count(*) FROM {q(files['dim_movie'])}")[0], EXPECTED["dim_movie"])
        check_franchise(con, report, files, trusted)
        check_animated(con, report, files)
        check_p03(con, report, trusted)
    check_lakehouse_db(report)

    n_warn = sum(item["status"] == "WARN" for item in report.items)
    print(f"\nTong ket: {report.n_fail} FAIL, {n_warn} WARN, {len(report.items)} muc kiem tra")
    if args.json_out:
        args.json_out.write_text(json.dumps(report.items, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Da ghi {args.json_out}")
    return 1 if report.n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
