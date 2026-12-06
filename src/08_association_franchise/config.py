"""
Configuration for Module 08: Co-Watching Mining, Animated Trends & Franchise Dynamics
Part of IT4930 - Movie Intelligence & Analytics Platform
"""
import sys
import zipfile
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "01_bronze"
SILVER_DIR = DATA_DIR / "02_silver"
GOLD_DIR = DATA_DIR / "03_gold"

PACKAGE_DIR = PROJECT_ROOT / "src" / "08_association_franchise"
OUTPUT_DIR = PACKAGE_DIR / "outputs"
OUTPUT_FIGURES_DIR = OUTPUT_DIR / "figures"
DOCS_DIR = PROJECT_ROOT / "docs" / "08_p08"
FIGURES_DIR = DOCS_DIR / "figures"
DELIVERY_DIR = PROJECT_ROOT / "deliveries" / "p08"

for d in [OUTPUT_DIR, OUTPUT_FIGURES_DIR, DOCS_DIR, FIGURES_DIR, DELIVERY_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Standard Lakehouse parquet files
FACT_RATINGS_PATH = GOLD_DIR / "fact_movie_ratings.parquet"
DIM_MOVIE_PATH = GOLD_DIR / "dim_movie.parquet"
DIM_FRANCHISE_PATH = GOLD_DIR / "dim_franchise.parquet"
FACT_FINANCIALS_PATH = GOLD_DIR / "fact_box_office_financials.parquet"
BRIDGE_GENRE_PATH = GOLD_DIR / "bridge_movie_genre.parquet"
DIM_GENRE_PATH = GOLD_DIR / "dim_genre.parquet"

SILVER_FRANCHISE_PATH = SILVER_DIR / "silver_franchise.parquet"
SILVER_FRANCHISE_MOVIE_PATH = SILVER_DIR / "silver_franchise_movie.parquet"
SILVER_BENCHMARKS_PATH = SILVER_DIR / "silver_wikipedia_benchmarks.parquet"

BRONZE_FRANCHISE_MOVIES_PATH = BRONZE_DIR / "bronze_raw_wikipedia_franchise_movies.parquet"
BRONZE_ANIMATED_PATH = BRONZE_DIR / "bronze_raw_wikipedia_animated.parquet"

# Output deliverable files
OUTPUT_RULES_PARQUET = OUTPUT_DIR / "p08_association_rules.parquet"
OUTPUT_RULES_CSV = OUTPUT_DIR / "p08_association_rules.csv"
OUTPUT_ITEMSETS_PARQUET = OUTPUT_DIR / "p08_frequent_itemsets.parquet"
OUTPUT_FRANCHISE_METRICS = OUTPUT_DIR / "p08_franchise_metrics.parquet"
OUTPUT_SEQUEL_TRAJECTORIES = OUTPUT_DIR / "p08_sequel_trajectories.parquet"
OUTPUT_ANIMATED_BENCHMARKS = OUTPUT_DIR / "p08_animated_benchmarks.parquet"
OUTPUT_KEY_FINDINGS_JSON = OUTPUT_DIR / "p08_key_findings.json"
OUTPUT_NETWORK_HTML = OUTPUT_DIR / "franchise_cowatch_network.html"


def ensure_p02_feature_store():
    """
    Zero-config locator for P02 trusted franchise and feature store artifacts.
    Falls back to unzipping deliveries/p02/p02-release-02/p02-release-02-team.zip.
    """
    candidates = [
        PROJECT_ROOT / "src/02_data_quality/artifacts/p02-release-02/features",
        PROJECT_ROOT / "src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff/features",
        PROJECT_ROOT / "src/10_web_dashboard/artifacts/p02_cache/delivery-656d7637f5714ca081ff/features",
    ]
    for c in candidates:
        trusted_p = c / "trusted_franchise_membership.parquet"
        snapshot_p = c / "movie_features_snapshot.parquet"
        if trusted_p.exists() and snapshot_p.exists():
            return {
                "trusted_franchise_path": trusted_p,
                "movie_features_snapshot_path": snapshot_p,
            }

    # Fallback to delivery zip (files inside zip live under delivery-*/features/)
    zip_path = PROJECT_ROOT / "deliveries/p02/p02-release-02/p02-release-02-team.zip"
    cache_dir = PACKAGE_DIR / "artifacts" / "cache" / "p02-release-02"
    if zip_path.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
        matches = list(cache_dir.rglob("trusted_franchise_membership.parquet"))
        if not matches:
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(cache_dir)
            matches = list(cache_dir.rglob("trusted_franchise_membership.parquet"))
        if matches:
            trusted_target = matches[0]
            return {
                "trusted_franchise_path": trusted_target,
                "movie_features_snapshot_path": trusted_target.parent / "movie_features_snapshot.parquet",
            }

    # If neither found, return None paths
    return {
        "trusted_franchise_path": None,
        "movie_features_snapshot_path": None,
    }


# BLS CPI-U annual average (1982-84 = 100), 1920-2026 (synchronized with P03)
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

BASE_CPI_YEAR = 2026


def adjust_inflation(nominal_usd, release_year, target_year=BASE_CPI_YEAR):
    """
    Adjust nominal box office USD to real USD using CPI-U index.
    """
    if nominal_usd is None or nominal_usd <= 0:
        return None
    try:
        y = int(release_year)
    except (TypeError, ValueError):
        return nominal_usd
    cpi_nominal = CPI_U.get(y)
    cpi_target = CPI_U.get(target_year, 328.0)
    if not cpi_nominal or cpi_nominal <= 0:
        return float(nominal_usd)
    return float(nominal_usd) * (cpi_target / cpi_nominal)


COLORS = {
    "primary": "#102C57",    # Navy deep
    "secondary": "#D4AF37",  # Gold
    "accent_red": "#B42828", # Crimson
    "accent_blue": "#2F6DB5",
    "teal": "#0D9488",
    "purple": "#7C3AED",
    "orange": "#EA580C",
    "gray": "#6B7280",
    "dark": "#1F2937",
    "light": "#F8FAFC",
}


def apply_plot_style():
    """
    Apply high-standard publication styling (300 DPI) for academic reports.
    """
    plt.rcParams.update({
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "font.family": "sans-serif",
        "font.size": 11,
        "axes.titlesize": 14,
        "axes.titleweight": "bold",
        "axes.labelsize": 12,
        "axes.labelweight": "medium",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#D1D5DB",
        "grid.color": "#E5E7EB",
        "grid.linestyle": "--",
        "grid.alpha": 0.6,
        "legend.frameon": True,
        "legend.framealpha": 0.9,
        "legend.edgecolor": "#E5E7EB",
        "figure.autolayout": False,
    })
