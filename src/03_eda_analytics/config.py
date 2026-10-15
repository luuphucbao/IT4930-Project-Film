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

# BLS CPI-U, U.S. city average, annual average (1982-84 = 100)
CPI_U = {
    1980: 82.4, 1981: 90.9, 1982: 96.5, 1983: 99.6, 1984: 103.9, 1985: 107.6,
    1986: 109.6, 1987: 113.6, 1988: 118.3, 1989: 124.0, 1990: 130.7, 1991: 136.2,
    1992: 140.3, 1993: 144.5, 1994: 148.2, 1995: 152.4, 1996: 156.9, 1997: 160.5,
    1998: 163.0, 1999: 166.6, 2000: 172.2, 2001: 177.1,
}


def apply_style():
    plt.rcParams.update({
        "figure.dpi": 150,
        "font.size": 12,
        "axes.titlesize": 15,
        "axes.labelsize": 13,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#9CA3AF",
        "axes.titleweight": "regular",
        "legend.frameon": False,
    })


def money_tick(v):
    if v >= 1:
        return f"{v:,.0f}"
    return f"{v:.2g}" if v >= 0.01 else f"{v:.0e}"


def save_fig(fig, filename, folder=FIGURES_DIR):
    fig.savefig(folder / filename, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {filename}")


def record_findings(section, values, path=FINDINGS_PATH):
    """Store the numbers each script reports, so the write-up cites code output."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[section] = values
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
