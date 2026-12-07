# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/config.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Tập trung các đường dẫn dữ liệu, ngưỡng khai phá luật FP-Growth, chỉ số lạm phát CPI-U và cấu hình thử nghiệm thị trường hoạt hình.
# ==============================================================================
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

FACT_MOVIE_RATINGS_PATH = REPO_ROOT / "data" / "03_gold" / "fact_movie_ratings.parquet"

# Mapping franchise tin cậy của P02. Run chạy lại ngày 2026-11-11 trên silver/gold dựng lại sau bản sửa
# trùng tmdb_id của P01 (commit 24641dc): 126 cặp. Bản cũ team-release-02 (74 cặp) dựng trên dữ liệu lỗi.
P02_RUN_ID = "20261111T015356Z-bd0422d302"
TRUSTED_MAPPING_PATH = (REPO_ROOT / "src" / "02_data_quality" / "artifacts" / P02_RUN_ID
                        / "features" / "trusted_franchise_membership.parquet")

GOLD_DIR = REPO_ROOT / "data" / "03_gold"
SILVER_DIR = REPO_ROOT / "data" / "02_silver"
DIM_MOVIE_PATH = GOLD_DIR / "dim_movie.parquet"
SILVER_FRANCHISE_PATH = SILVER_DIR / "silver_franchise.parquet"
SILVER_FRANCHISE_MOVIE_PATH = SILVER_DIR / "silver_franchise_movie.parquet"
ER_SUSPECTS_PATH = REPO_ROOT / "src" / "03_eda_analytics" / "extra" / "outputs" / "er_suspects.csv"

SEED = 42

# Phim ra sau năm này coi như chưa chiếu xong (doanh thu còn tăng) -> không đưa vào Sequel Decay
MAX_RELEASE_YEAR = 2025

# Quy đổi doanh thu về USD thực của năm CPI_BASE_YEAR trước khi tính Sequel Decay. Hai phần liên tiếp
# cách nhau trung bình ~3,5 năm nên lạm phát tự làm doanh thu danh nghĩa tăng ~9-10% mỗi phần.
CPI_BASE_YEAR = 2024
# BLS CPI-U, U.S. city average, trung bình năm (1982-84 = 100). Chép từ src/03_eda_analytics/config.py để
# P08 dùng cùng chuỗi với P03 mà không phụ thuộc module P03. Chỉ cần các năm có phim franchise (từ 1960).
CPI_U = {
    1960: 29.6, 1961: 29.9, 1962: 30.2, 1963: 30.6, 1964: 31.0, 1965: 31.5, 1966: 32.4, 1967: 33.4,
    1968: 34.8, 1969: 36.7, 1970: 38.8, 1971: 40.5, 1972: 41.8, 1973: 44.4, 1974: 49.3, 1975: 53.8,
    1976: 56.9, 1977: 60.6, 1978: 65.2, 1979: 72.6, 1980: 82.4, 1981: 90.9, 1982: 96.5, 1983: 99.6,
    1984: 103.9, 1985: 107.6, 1986: 109.6, 1987: 113.6, 1988: 118.3, 1989: 124.0, 1990: 130.7,
    1991: 136.2, 1992: 140.3, 1993: 144.5, 1994: 148.2, 1995: 152.4, 1996: 156.9, 1997: 160.5,
    1998: 163.0, 1999: 166.6, 2000: 172.2, 2001: 177.1, 2002: 179.9, 2003: 184.0, 2004: 188.9,
    2005: 195.3, 2006: 201.6, 2007: 207.3, 2008: 215.3, 2009: 214.537, 2010: 218.056, 2011: 224.939,
    2012: 229.594, 2013: 232.957, 2014: 236.736, 2015: 237.017, 2016: 240.007, 2017: 245.120,
    2018: 251.107, 2019: 255.657, 2020: 258.811, 2021: 270.970, 2022: 292.655, 2023: 304.700,
    2024: 314.4, 2025: 322.0,   # 2025: giá trị P03 dùng (làm tròn), để phim năm 2025 có doanh thu thực
}

# Khai phá luật: chạy chính ở 0.05, kiểm tra nhanh/benchmark ở 0.10
MIN_SUPPORT = 0.05
QUICK_MIN_SUPPORT = 0.10
MAX_LEN = 3
MIN_CONFIDENCE = 0.4
MIN_LIFT = 1.5
BENCHMARK_REPEATS = 3
ARTIFACTS_DIR = REPO_ROOT / "src" / "08_association_franchise" / "artifacts"   # không commit (xem .gitignore)
BENCHMARK_OUT_DIR = ARTIFACTS_DIR / "benchmark"

# Bản công bố theo cấu trúc chung của nhóm (có commit): bảng p08_*, p08_key_findings.json, đồ thị HTML, 6 hình.
# Sinh từ một run trong artifacts/ bằng export.publish_outputs().
OUTPUT_DIR = REPO_ROOT / "src" / "08_association_franchise" / "outputs"
OUTPUT_FIGURES_DIR = OUTPUT_DIR / "figures"
DOCS_FIGURES_DIR = REPO_ROOT / "docs" / "08_p08" / "figures"

# --- Thử nghiệm: thị trường phim hoạt hình 1995-2025 (TMDB API + điểm IMDb) ---
# Không thuộc bảng bàn giao cho P09/P10 (các bảng đó vẫn dùng điểm MovieLens). Kết quả nằm trong
# artifacts/ (không commit); cần TMDB_API_TOKEN trong tệp .env ở gốc repo để lấy lại dữ liệu.
TMDB_MARKET_DIR = ARTIFACTS_DIR / "tmdb_market"
ANIMATION_MARKET_DIR = ARTIFACTS_DIR / "animation_market"
IMDB_RATINGS_PATH = SILVER_DIR / "silver_imdb_title_ratings.parquet"
MIN_IMDB_VOTES = 1000
MIN_YEAR_MARKET = 1995
MAX_YEAR_MARKET = MAX_RELEASE_YEAR
N_PER_YEAR = 40        # mỗi năm, mỗi nhóm: 40 phim nhiều vote nhất trên TMDB (2 trang /discover)
# Mẫu thứ hai (cùng tiêu chí cho hai nhóm): phim chiếu rạp (release type 2|3) có doanh thu >= 1 triệu USD.
# Hoạt hình lấy hết; người đóng chọn ngẫu nhiên N_LIVE_ACTION_THEATRICAL phim mỗi năm (seed SEED + năm).
TMDB_THEATRICAL_DIR = ARTIFACTS_DIR / "tmdb_market_theatrical"
ANIMATION_MARKET_THEATRICAL_DIR = ARTIFACTS_DIR / "animation_market_theatrical"
MIN_REVENUE_THEATRICAL = 1_000_000
N_LIVE_ACTION_THEATRICAL = 80
MIN_MONEY_USD = 10_000          # kinh phí/doanh thu nhỏ hơn coi như thiếu (TMDB có giá trị nhập theo triệu)
