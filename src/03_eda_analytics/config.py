# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/config.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Cấu hình đường dẫn dữ liệu, bảng màu thân thiện mù màu, chỉ số CPI-U
#            và các hàm tiện ích định dạng biểu đồ, lưu kết quả cho phân hệ P03.
# ==============================================================================
"""
P03 - EDA Analytics Configuration
"""
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
BRONZE_DIR = DATA_DIR / "01_bronze"
SILVER_DIR = DATA_DIR / "02_silver"
GOLD_DIR = DATA_DIR / "03_gold"

OUTPUT_DIR = ROOT / "src" / "03_eda_analytics" / "outputs"
FIGURES_DIR = OUTPUT_DIR / "figures"
FINDINGS_PATH = OUTPUT_DIR / "p03_key_findings.json"
ANALYSIS_TABLE_PATH = OUTPUT_DIR / "p03_analysis_table.parquet"

for d in [OUTPUT_DIR, FIGURES_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Two-group pairs (gold/gray) and polarity pairs (red/blue) pass a CVD check
# (OKLab dE >= 22 under protan/deutan/tritan). Avoid red-vs-green and light_blue-vs-gray.
COLORS = {
    "navy": "#102C57",
    "gold": "#D4AF37",
    "red": "#B42828",
    "blue": "#2F6DB5",
    "light_blue": "#4A90D9",
    "gray": "#6B7280",
    "slate": "#9AA3B2",
    "green": "#2D8B46",
    "ink": "#1F2937",
}

MIN_BUDGET = 100_000
SUMMER_MONTHS = (5, 6, 7)      # same as dim_date.is_summer_season (P01)
HOLIDAY_MONTHS = (11, 12)      # same as dim_date.is_holiday_season (P01)
BASE_CPI_YEAR = 2001

# BLS CPI-U, U.S. city average, annual average (1982-84 = 100), 1920-2026
CPI_U = {
    1920: 20.0, 1921: 17.9, 1922: 16.8, 1923: 17.1, 1924: 17.1, 1925: 17.5,
    1926: 17.7, 1927: 17.4, 1928: 17.1, 1929: 17.1, 1930: 16.7, 1931: 15.2,
    1932: 13.7, 1933: 13.0, 1934: 13.4, 1935: 13.7, 1936: 13.9, 1937: 14.4,
    1938: 14.1, 1939: 13.9, 1940: 14.0, 1941: 14.7, 1942: 16.3, 1943: 17.3,
    1944: 17.6, 1945: 18.0, 1946: 19.5, 1947: 22.3, 1948: 24.1, 1949: 23.8,
    1950: 24.1, 1951: 26.0, 1952: 26.5, 1953: 26.7, 1954: 26.9, 1955: 26.8,
    1956: 27.2, 1957: 28.1, 1958: 28.9, 1959: 29.1, 1960: 29.6, 1961: 29.9,
    1962: 30.2, 1963: 30.6, 1964: 31.0, 1965: 31.5, 1966: 32.4, 1967: 33.4,
    1968: 34.8, 1969: 36.7, 1970: 38.8, 1971: 40.5, 1972: 41.8, 1973: 44.4,
    1974: 49.3, 1975: 53.8, 1976: 56.9, 1977: 60.6, 1978: 65.2, 1979: 72.6,
    1980: 82.4, 1981: 90.9, 1982: 96.5, 1983: 99.6, 1984: 103.9, 1985: 107.6,
    1986: 109.6, 1987: 113.6, 1988: 118.3, 1989: 124.0, 1990: 130.7, 1991: 136.2,
    1992: 140.3, 1993: 144.5, 1994: 148.2, 1995: 152.4, 1996: 156.9, 1997: 160.5,
    1998: 163.0, 1999: 166.6, 2000: 172.2, 2001: 177.1, 2002: 179.9, 2003: 184.0,
    2004: 188.9, 2005: 195.3, 2006: 201.6, 2007: 207.3, 2008: 215.3, 2009: 214.537,
    2010: 218.056, 2011: 224.939, 2012: 229.594, 2013: 232.957, 2014: 236.736,
    2015: 237.017, 2016: 240.007, 2017: 245.120, 2018: 251.107, 2019: 255.657,
    2020: 258.811, 2021: 270.970, 2022: 292.655, 2023: 304.700, 2024: 314.4,
    2025: 322.0, 2026: 328.0,
}


# Áp dụng cấu hình kiểu hiển thị chuẩn (DPI, cỡ chữ, bỏ viền trên/phải) cho Matplotlib.
def apply_style():
    plt.rcParams.update({
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "font.size": 12,
        "axes.titlesize": 15,
        "axes.labelsize": 13,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#9CA3AF",
        "axes.titleweight": "regular",
        "legend.frameon": False,
    })


# Định dạng nhãn trục tiền tệ ngắn gọn theo độ lớn giá trị (số nguyên, thập phân hoặc khoa học).
def money_tick(v):
    if v >= 1:
        return f"{v:,.0f}"
    return f"{v:.2g}" if v >= 0.01 else f"{v:.0e}"


# Lưu biểu đồ ra tệp ảnh độ phân giải 300 DPI, đóng figure để giải phóng bộ nhớ và in thông báo.
def save_fig(fig, filename, folder=FIGURES_DIR):
    fig.savefig(folder / filename, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {filename}")


# Ghi hoặc cập nhật kết quả thống kê của từng kịch bản vào tệp JSON tổng hợp.
def record_findings(section, values, path=FINDINGS_PATH):
    """Store the numbers each script reports, so the write-up cites code output."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[section] = values
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
