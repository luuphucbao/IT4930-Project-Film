"""Đường dẫn và tiện ích cho các phân tích mở rộng (folder extra/)."""
import sys
from pathlib import Path

EXTRA_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EXTRA_DIR.parent))

from config import COLORS, GOLD_DIR, SILVER_DIR, BRONZE_DIR, CPI_U, BASE_CPI_YEAR  # noqa: E402,F401
from config import apply_style, money_tick, record_findings, save_fig  # noqa: E402,F401

EXTRA_OUT = EXTRA_DIR / "outputs"
EXTRA_FIG = EXTRA_OUT / "figures"
EXTRA_FINDINGS = EXTRA_OUT / "extra_findings.json"
EXTRA_FIG.mkdir(parents=True, exist_ok=True)


def save(fig, filename):
    save_fig(fig, filename, EXTRA_FIG)


def record(section, values):
    record_findings(section, values, EXTRA_FINDINGS)
