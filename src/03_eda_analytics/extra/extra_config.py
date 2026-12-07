# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/extra_config.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Cấu hình đường dẫn đầu ra riêng và hàm tiện ích lưu biểu đồ, ghi nhận
#            kết quả cho nhóm kịch bản phân tích mở rộng trong thư mục extra/.
# ==============================================================================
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


# Lưu biểu đồ của phân tích mở rộng vào thư mục extra/outputs/figures.
def save(fig, filename):
    save_fig(fig, filename, EXTRA_FIG)


# Ghi kết quả thống kê của một kịch bản mở rộng vào tệp extra_findings.json.
def record(section, values):
    record_findings(section, values, EXTRA_FINDINGS)
