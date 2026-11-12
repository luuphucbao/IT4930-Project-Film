"""Subsystem 3: Box Office Predictor & Studio Simulator (Live Demo 3).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure project root in sys.path and set __package__ if executed standalone
_proj_root = str(Path(__file__).resolve().parent.parent.parent)
if _proj_root not in sys.path:
    sys.path.insert(0, _proj_root)
if not __package__:
    __package__ = "src.10_web_dashboard"

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .data_gateway import PlatformDataGateway
from .theme_config import (
    COLOR_EMERALD,
    COLOR_OSCAR_GOLD,
    COLOR_RUBY_RED,
    COLOR_SLATE,
    COLOR_SOICT_NAVY,
    get_soict_plotly_layout,
)


# ---------------------------------------------------------------------------
# Visualizers
# ---------------------------------------------------------------------------
def build_blockbuster_gauge(prob: float) -> go.Figure:
    """Build an interactive Plotly Gauge indicating Blockbuster Probability."""
    pct = prob * 100.0
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=pct,
            number=dict(suffix="%", font=dict(family="sans-serif", size=32, color=COLOR_SOICT_NAVY)),
            gauge=dict(
                axis=dict(range=[0, 100], tickwidth=1, tickcolor=COLOR_SLATE),
                bar=dict(color=COLOR_OSCAR_GOLD if pct >= 65.0 else (COLOR_EMERALD if pct >= 40.0 else COLOR_RUBY_RED), thickness=0.8),
                bgcolor="white",
                borderwidth=2,
                bordercolor="#E2E8F0",
                steps=[
                    dict(range=[0, 35], color="rgba(180, 40, 40, 0.15)"),
                    dict(range=[35, 65], color="rgba(93, 109, 126, 0.15)"),
                    dict(range=[65, 100], color="rgba(212, 175, 55, 0.25)"),
                ],
                threshold=dict(line=dict(color=COLOR_SOICT_NAVY, width=3), thickness=0.85, value=75),
            ),
        )
    )

    layout = get_soict_plotly_layout(title="Xác Suất Trở Thành Bom Tấn Toàn Cầu (%)", height=240)
    fig.update_layout(layout)
    fig.update_layout(margin=dict(l=25, r=25, t=45, b=20))
    return fig


def build_box_office_waterfall(shap_breakdown: List[Dict[str, Any]], base_log: float, pred_log: float) -> go.Figure:
    """TreeSHAP waterfall showing budget, star, director, seasonal, and franchise impacts."""
    sorted_feats = sorted(shap_breakdown, key=lambda x: abs(x["shap_value"]), reverse=True)[:6]
    sorted_feats.reverse()

    measures = ["relative"] * len(sorted_feats) + ["total"]
    x_vals = [f["shap_value"] for f in sorted_feats] + [pred_log]
    y_labels = [f["label_vi"] for f in sorted_feats] + ["Doanh thu dự báo"]

    text_vals = [f"{v:+.2f}" for v in x_vals[:-1]] + [f"{pred_log:.2f}"]

    fig = go.Figure(
        go.Waterfall(
            name="TreeSHAP",
            orientation="h",
            measure=measures,
            x=x_vals,
            y=y_labels,
            text=text_vals,
            textposition="outside",
            decreasing=dict(marker=dict(color=COLOR_RUBY_RED)),
            increasing=dict(marker=dict(color=COLOR_EMERALD)),
            totals=dict(marker=dict(color=COLOR_SOICT_NAVY)),
            base=base_log,
        )
    )

    layout = get_soict_plotly_layout(
        title="Bóc Tách Nhân Tố Quyết Định Doanh Thu Phòng Vé Bằng TreeSHAP (log10 Revenue)",
        height=320,
    )
    fig.update_layout(layout)
    fig.update_layout(showlegend=False)
    return fig


def build_budget_roi_curve(budget_usd: float, genre: str) -> go.Figure:
    """2D simulation curve illustrating Insight 1 (diminishing ROI as budget scales)."""
    budgets = np.linspace(5_000_000, 300_000_000, 50)
    log_b = np.log10(budgets)

    # Horror/Animation peaks early; Action scales with budget
    if genre == "Horror":
        multiplier = 4.5 * np.exp(-budgets / 45_000_000) + 1.2
    elif genre in ["Action", "Science Fiction"]:
        multiplier = 2.4 + 0.6 * np.tanh((budgets - 100_000_000) / 80_000_000)
    else:
        multiplier = 2.2 * np.exp(-budgets / 120_000_000) + 1.4

    revenues = budgets * multiplier
    rois = ((revenues - budgets) / budgets) * 100.0

    fig = go.Figure()

    # ROI curve
    fig.add_trace(
        go.Scatter(
            x=budgets / 1e6,
            y=rois,
            mode="lines",
            name="Tỷ suất ROI (%)",
            line=dict(color=COLOR_EMERALD, width=2.5),
        )
    )

    # Current budget point
    curr_b_m = budget_usd / 1e6
    curr_mult = np.interp(curr_b_m, budgets / 1e6, multiplier)
    curr_roi = ((curr_mult * budget_usd - budget_usd) / budget_usd) * 100.0

    fig.add_trace(
        go.Scatter(
            x=[curr_b_m],
            y=[curr_roi],
            mode="markers+text",
            name="Dự án hiện tại",
            marker=dict(color=COLOR_OSCAR_GOLD, size=12, symbol="star"),
            text=[f"Dự án (${curr_b_m:.0f}M | ROI {curr_roi:.0f}%)"],
            textposition="top center",
        )
    )

    layout = get_soict_plotly_layout(
        title=f"Đường Cong Quy Luật Kinh Phí - Tỷ Suất Sinh Lời ROI (Insight 1: Nghịch Lý Phim Kinh Phí Lớn)",
        height=320,
    )
    fig.update_layout(layout)
    fig.update_layout(
        xaxis=dict(title="Kinh phí sản xuất (Triệu USD)", range=[0, 310]),
        yaxis=dict(title="Tỷ suất sinh lời ROI (%)"),
    )
    return fig


# ---------------------------------------------------------------------------
# Streamlit View Renderer
# ---------------------------------------------------------------------------
def render_subsystem3_view(gw: PlatformDataGateway, initial_scenario: Optional[str] = None) -> None:
    """Render Subsystem 3: Box Office Predictor & Studio Simulator."""
    st.markdown("""
    <div class="subsystem-card">
        <h3>💰 Phân Hệ 3: Box Office Predictor & Studio Decision Simulator</h3>
        <p>Mô phỏng quyết định đầu tư cho nhà sản xuất: Kéo thanh trượt ngân sách, đạo diễn, ngôi sao, mùa phát hành để dự báo <b>Doanh thu toàn cầu</b>, <b>ROI</b> và <b>Xác suất Bom tấn</b> trong thời gian thực.</p>
    </div>
    """, unsafe_allow_html=True)

    # 1. Preset Scenarios (Live Demo 3 & Insights)
    st.markdown("<b>⚡ Kịch bản Mô phỏng Mẫu (1-Click Presets):</b>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)

    preset_name = "scifi_tentpole" if initial_scenario == "scenario3" else None
    if c1.button("🚀 Kịch bản 1: Siêu Bom Tấn Hè (Sci-Fi Tentpole $150M)", use_container_width=True):
        preset_name = "scifi_tentpole"
    if c2.button("👻 Kịch bản 2: Phim Kinh Dị Độc Lập Siêu Lợi Nhuận ($15M)", use_container_width=True):
        preset_name = "horror_indie"
    if c3.button("🎨 Kịch bản 3: Hoạt Hình Gia Đình Mùa Lễ Hội ($120M)", use_container_width=True):
        preset_name = "animated_holiday"

    # Default parameters based on preset
    def_budget = 150_000_000.0
    def_genre = "Science Fiction"
    def_dir = 0.90
    def_star = 0.85
    def_month = 7
    def_franchise = True

    if preset_name == "horror_indie":
        def_budget = 15_000_000.0
        def_genre = "Horror"
        def_dir = 0.55
        def_star = 0.35
        def_month = 10
        def_franchise = False
    elif preset_name == "animated_holiday":
        def_budget = 120_000_000.0
        def_genre = "Animation"
        def_dir = 0.80
        def_star = 0.70
        def_month = 11
        def_franchise = True

    # 2. Controls Panel
    st.markdown("---")
    ctrl_col1, ctrl_col2 = st.columns([1, 1])

    with ctrl_col1:
        budget_usd = st.slider(
            "💵 Kinh phí sản xuất dự kiến (Production Budget USD):",
            min_value=1_000_000,
            max_value=350_000_000,
            value=int(def_budget),
            step=5_000_000,
            format="$%d",
        )
        primary_genre = st.selectbox(
            "🎭 Thể loại điện ảnh chính:",
            options=["Science Fiction", "Action", "Adventure", "Animation", "Comedy", "Crime", "Drama", "Fantasy", "Horror", "Mystery", "Thriller"],
            index=["Science Fiction", "Action", "Adventure", "Animation", "Comedy", "Crime", "Drama", "Fantasy", "Horror", "Mystery", "Thriller"].index(def_genre),
        )
        is_franchise = st.checkbox("🔗 Thuộc chuỗi thương hiệu / Phần tiếp theo (Franchise / Sequel)", value=def_franchise)

    with ctrl_col2:
        dir_power = st.slider(
            "🎬 Chỉ số Quyền lực & Uy tín Đạo diễn (Director Power):",
            min_value=0.1,
            max_value=1.0,
            value=def_dir,
            step=0.05,
            help="Điểm số phản ánh doanh thu trung bình các phim trước của đạo diễn (P02 Feature Store).",
        )
        star_power = st.slider(
            "⭐ Sức hút Dàn diễn viên Ngôi sao (Star Power):",
            min_value=0.1,
            max_value=1.0,
            value=def_star,
            step=0.05,
            help="Sức hút phòng vé tổng hợp của 3 diễn viên chính (P02 Feature Store).",
        )
        release_month = st.select_slider(
            "📅 Tháng phát hành dự kiến (Mùa vụ - Seasonal Clustering):",
            options=list(range(1, 13)),
            value=def_month,
            format_func=lambda m: f"Tháng {m} {'(Hè)' if m in [5,6,7] else ('(Lễ Hội)' if m in [11,12] else '')}",
        )

    # 3. Execution
    sim_res = gw.simulate_box_office(
        budget_usd=float(budget_usd),
        primary_genre=primary_genre,
        director_power=dir_power,
        star_power=star_power,
        release_month=release_month,
        is_franchise=is_franchise,
    )

    # 4. KPI Output Banner
    st.markdown("---")
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric(
            "Doanh Thu Toàn Cầu Dự Báo",
            f"${sim_res['predicted_revenue_usd'] / 1e6:.1f}M",
            f"Kinh phí: ${budget_usd / 1e6:.1f}M",
        )
    with m2:
        roi_val = sim_res["roi_pct"]
        st.metric(
            "Tỷ Suất Sinh Lời ROI",
            f"{roi_val:.1f}%",
            f"Lợi nhuận: ${(sim_res['predicted_revenue_usd'] - budget_usd) / 1e6:.1f}M",
            delta_color="normal" if roi_val >= 0 else "inverse",
        )
    with m3:
        st.metric(
            "Xác Suất Hòa Vốn",
            f"{sim_res['breakeven_prob'] * 100:.1f}%",
            "Ngưỡng 2.0x Budget",
        )
    with m4:
        st.metric(
            "Xác Suất Bom Tấn",
            f"{sim_res['blockbuster_prob'] * 100:.1f}%",
            "Doanh thu > $400M",
        )

    # 5. Visualizations Layout
    v_col1, v_col2 = st.columns([1, 1])

    with v_col1:
        fig_gauge = build_blockbuster_gauge(sim_res["blockbuster_prob"])
        st.plotly_chart(fig_gauge, use_container_width=True)

        fig_waterfall = build_box_office_waterfall(
            shap_breakdown=sim_res["shap_breakdown"],
            base_log=sim_res["base_value_log"],
            pred_log=sim_res["pred_log_rev"],
        )
        st.plotly_chart(fig_waterfall, use_container_width=True)

    with v_col2:
        fig_curve = build_budget_roi_curve(budget_usd=float(budget_usd), genre=primary_genre)
        st.plotly_chart(fig_curve, use_container_width=True)

        # Strategic Recommendation Box
        st.markdown("#### 📋 Khuyến Nghị Chiến Lược Đầu Tư (Studio Decision)")
        if sim_res["blockbuster_prob"] >= 0.70:
            st.success(f"🟢 **BẬT ĐÈN XANH (GREENLIGHT):** Dự án có tiềm năng bom tấn rất cao ({sim_res['blockbuster_prob']*100:.1f}%). Đóng góp lớn nhất đến từ sự kết hợp giữa kinh phí đầu tư vững chắc và sức hút của thương hiệu/đạo diễn.")
        elif sim_res["roi_pct"] >= 150.0:
            st.info(f"🟡 **ĐẦU TƯ TỐI ƯU ROI:** Dự án kinh phí tầm trung với tỷ suất sinh lời vượt trội ({sim_res['roi_pct']:.1f}%). Rủi ro phòng vé được kiểm soát chặt chẽ.")
        else:
            st.warning(f"🔴 **CẢNH BÁO RỦI RO:** Tỷ suất sinh lời và xác suất hòa vốn thấp ({sim_res['breakeven_prob']*100:.1f}%). Khuyến nghị điều chỉnh thời điểm phát hành sang mùa cao điểm hoặc tối ưu lại chi phí sản xuất.")


# Backward compatibility aliases
build_budget_roi_sensitivity_chart = build_budget_roi_curve
render_subsystem3_simulator = render_subsystem3_view

