# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/__init__.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Khởi tạo gói P10 và công bố giao diện công khai cho cổng dữ liệu, trình dựng poster và cấu hình giao diện.
# ==============================================================================

"""Module 10: Streamlit Movie Platform & Storytelling.
"""

from __future__ import annotations

from .data_gateway import PlatformDataGateway
from .poster_renderer import get_movie_poster_uri
from .theme_config import (
    COLOR_EMERALD,
    COLOR_OSCAR_GOLD,
    COLOR_RUBY_RED,
    COLOR_SOICT_NAVY,
    apply_soict_cinema_theme,
    get_soict_plotly_layout,
)

__all__ = [
    "PlatformDataGateway",
    "get_movie_poster_uri",
    "apply_soict_cinema_theme",
    "get_soict_plotly_layout",
    "COLOR_SOICT_NAVY",
    "COLOR_OSCAR_GOLD",
    "COLOR_RUBY_RED",
    "COLOR_EMERALD",
]
