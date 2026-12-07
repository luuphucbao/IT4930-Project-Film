# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/app.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Ứng dụng Streamlit chính của hệ thống SOICT Cinema DSS, quản lý thanh điều hướng, kịch bản vấn đáp nhanh và điều phối 4 phân hệ.
# ==============================================================================

"""Main Streamlit Web Platform Application (SOICT Cinema DSS).

Central hub integrating all 4 operational subsystems and the 3-Act defense storytelling mode.
Designed with Wilke & Knaflic data-ink principles, SOICT palette, and 100% offline-first reliability.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root in sys.path and set __package__ if executed standalone (e.g. streamlit run)
_proj_root = str(Path(__file__).resolve().parent.parent.parent)
if _proj_root not in sys.path:
    sys.path.insert(0, _proj_root)
if not __package__:
    __package__ = "src.10_web_dashboard"

from typing import Optional

import streamlit as st

from .data_gateway import PlatformDataGateway, get_gateway
from .poster_renderer import render_poster_card_html
from .subsystem1_recommender import render_subsystem1_recommender
from .subsystem2_tag_prestige import render_subsystem2_tag_prestige
from .subsystem3_box_office_simulator import render_subsystem3_simulator
from .subsystem4_benchmarks_franchise import render_subsystem4_benchmarks
from .theme_config import (
    COLOR_EMERALD,
    COLOR_OSCAR_GOLD,
    COLOR_RUBY_RED,
    COLOR_SLATE,
    COLOR_SOICT_NAVY,
    apply_soict_cinema_theme,
)


# Khởi tạo và lưu bộ nhớ đệm (singleton) cho đối tượng PlatformDataGateway trong phiên Streamlit.
@st.cache_resource(show_spinner="Đang khởi tạo DuckDB Lakehouse và nạp mô hình...")
def load_gateway() -> PlatformDataGateway:
    """Cache and return the singleton data gateway."""
    return get_gateway()


# [P10-STREAMLIT-APP] Điểm vào Streamlit DSS: nạp singleton gateway, hiển thị kiểm toán P01/P02 & điều hướng 4 phân hệ + 3 kịch bản demo
def main() -> None:
    """Main application lifecycle."""
    st.set_page_config(
        page_title="Hệ Thống Trực Quan Hóa & Ra Quyết Định Điện Ảnh - SOICT",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Ingest custom SOICT cinema CSS theme
    st.markdown(apply_soict_cinema_theme(), unsafe_allow_html=True)

    gateway = load_gateway()

    # -----------------------------------------------------------------------
    # Sidebar Navigation & Platform Status
    # -----------------------------------------------------------------------
    with st.sidebar:
        st.markdown(
            f"""
            <div style="text-align: center; padding: 12px 0 16px 0; border-bottom: 2px solid #E2E8F0;">
                <h3 style="color: {COLOR_SOICT_NAVY}; margin: 6px 0 2px 0; font-family: serif; font-size: 20px;">
                    SOICT CINEMA PLATFORM
                </h3>
                <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 1.2px; color: {COLOR_OSCAR_GOLD}; font-weight: 700;">
                    Decision Support System (DSS)
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Offline status badge
        st.markdown(
            f"""
            <div style="background: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 6px; padding: 8px 12px; margin: 12px 0; display: flex; align-items: center; justify-content: space-between;">
                <span style="font-size: 12px; font-weight: 700; color: {COLOR_EMERALD};">100% OFFLINE READY</span>
                <span style="font-size: 11px; color: #4B5563;">In-Memory</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Quick Live Scenario Selector for Defense Examiner
        st.markdown(
            f"<h5 style='color:{COLOR_SOICT_NAVY}; margin-top: 14px; margin-bottom: 6px;'>Phím Tắt Kịch Bản Bảo Vệ</h5>",
            unsafe_allow_html=True,
        )

        scenario_choice = st.selectbox(
            "Chọn kịch bản vấn đáp nhanh:",
            [
                "Chọn tự do theo danh mục",
                "Kịch bản 1: Inception (Top-5 & TreeSHAP XAI)",
                "Kịch bản 2: Avatar (Radar 5 Trục & Nghịch Lý)",
                "Kịch bản 3: Studio Greenlight (Sci-Fi $150M)",
            ],
            index=0,
        )

        st.markdown("<hr style='margin: 12px 0;'>", unsafe_allow_html=True)

        # Main Navigation
        default_nav_idx = 0
        if "Kịch bản 1" in scenario_choice:
            default_nav_idx = 0
        elif "Kịch bản 2" in scenario_choice:
            default_nav_idx = 1
        elif "Kịch bản 3" in scenario_choice:
            default_nav_idx = 2

        nav_options = [
            "Phân Hệ 1: Khám Phá & Gợi Ý Phim (TreeSHAP XAI)",
            "Phân Hệ 2: Ngữ Nghĩa Thẻ & Nghịch Lý Danh Giá",
            "Phân Hệ 3: Dự Báo Phòng Vé & Studio Simulator",
            "Phân Hệ 4: Bảng Vàng Điện Ảnh & Động Học Franchise",
        ]

        # Use session state to handle scenario quick links
        if "active_nav" not in st.session_state:
            st.session_state.active_nav = nav_options[default_nav_idx]
        elif default_nav_idx != 0 or scenario_choice != "Chọn tự do theo danh mục":
            st.session_state.active_nav = nav_options[default_nav_idx]

        selected_page = st.radio(
            "Phân Hệ Điều Hành:",
            nav_options,
            index=nav_options.index(st.session_state.active_nav) if st.session_state.active_nav in nav_options else 0,
        )
        st.session_state.active_nav = selected_page

        # Lakehouse & Infrastructure Statistics
        telemetry = gateway.get_lakehouse_telemetry()
        p02_gov = telemetry["p02_governance"]
        st.markdown("<hr style='margin: 14px 0;'>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div style="font-size: 11.5px; color: #4A5568; line-height: 1.65;">
                <strong>Thông Số Hồ Dữ Liệu (P01 & P02):</strong><br>
                • Phim chỉ mục: <strong>{telemetry['total_movies']:,}</strong> ({telemetry['tmdb_movies']:,} TMDB + {telemetry['archive_movies']:,} Archive)<br>
                • Độ phủ làm giàu: <strong>{telemetry['genres_coverage_pct']:.1f}%</strong> Thể loại • <strong>{telemetry['imdb_rating_coverage_pct']:.1f}%</strong> IMDb<br>
                • Feature Store P02: <strong>{p02_gov['meaningful_feature_count']} đặc trưng</strong> (v{p02_gov['feature_version']})<br>
                • Pandera Contracts: <strong>{p02_gov['total_checks']} checks</strong> ({p02_gov['passed_checks']} PASS • {p02_gov['warning_checks']} WARN • {p02_gov['fatal_failures']} FAIL)<br>
                • Động cơ xử lý: <strong>DuckDB In-Memory ({telemetry['registered_views_count']} views)</strong><br>
                • Độ trễ truy vấn: <strong>&lt; 50 ms</strong> (SLA &lt; 1s)
            </div>
            """,
            unsafe_allow_html=True,
        )

    # -----------------------------------------------------------------------
    # Main Content Router
    # -----------------------------------------------------------------------
    if selected_page.startswith("Phân Hệ 1"):
        default_movie = "Inception" if "Kịch bản 1" in scenario_choice else "The Matrix"
        render_subsystem1_recommender(gateway, default_movie=default_movie)

    elif selected_page.startswith("Phân Hệ 2"):
        default_movie = "Avatar" if "Kịch bản 2" in scenario_choice else "Titanic"
        render_subsystem2_tag_prestige(gateway, default_movie=default_movie)

    elif selected_page.startswith("Phân Hệ 3"):
        preset = "scenario3" if "Kịch bản 3" in scenario_choice else "default"
        render_subsystem3_simulator(gateway, initial_scenario=preset)

    elif selected_page.startswith("Phân Hệ 4"):
        render_subsystem4_benchmarks(gateway)


if __name__ == "__main__":
    main()
