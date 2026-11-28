"""Subsystem 4: Cinematic Benchmarks, 20 Franchises Network & Sequel Decay Explorer.
"""

from __future__ import annotations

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
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from .data_gateway import PlatformDataGateway
from .storytelling_mode import build_pareto_lorenz_curve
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
def build_top_grossing_bar(df_benchmarks: pd.DataFrame, limit: int = 10) -> go.Figure:
    """Build a horizontal bar chart of the highest-grossing films from silver_wikipedia_benchmarks."""
    if not df_benchmarks.empty and "benchmark_type" in df_benchmarks.columns and "benchmark_metric_usd" in df_benchmarks.columns:
        top_df = df_benchmarks[df_benchmarks["benchmark_type"] == "highest_grossing"].dropna(
            subset=["benchmark_metric_usd"]
        ).copy()
        top_df = top_df.sort_values(by="benchmark_metric_usd", ascending=False).head(limit)
        top_df = top_df.sort_values(by="benchmark_metric_usd", ascending=True)
        title_col = "title_source" if "title_source" in top_df.columns else "title"

        fig = go.Figure(
            go.Bar(
                x=top_df["benchmark_metric_usd"] / 1e9,
                y=top_df[title_col] if title_col in top_df.columns else top_df.index,
                orientation="h",
                marker=dict(color=COLOR_OSCAR_GOLD, line=dict(color=COLOR_SOICT_NAVY, width=0.8)),
                text=[f"${v/1e9:.2f}B" for v in top_df["benchmark_metric_usd"]],
                textposition="inside",
            )
        )
    elif not df_benchmarks.empty and "worldwide_gross_usd" in df_benchmarks.columns:
        top_df = df_benchmarks.sort_values(by="worldwide_gross_usd", ascending=False).head(limit)
        top_df = top_df.sort_values(by="worldwide_gross_usd", ascending=True)
        fig = go.Figure(
            go.Bar(
                x=top_df["worldwide_gross_usd"] / 1e9,
                y=top_df["title"] if "title" in top_df.columns else top_df.index,
                orientation="h",
                marker=dict(color=COLOR_OSCAR_GOLD, line=dict(color=COLOR_SOICT_NAVY, width=0.8)),
                text=[f"${v/1e9:.2f}B" for v in top_df["worldwide_gross_usd"]],
                textposition="inside",
            )
        )
    else:
        fig = go.Figure()
        fig.add_annotation(
            text="Thiếu dữ liệu silver_wikipedia_benchmarks.parquet",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        )

    layout = get_soict_plotly_layout(
        title="Top Tác Phẩm Có Doanh Thu Phòng Vé Toàn Cầu Cao Nhất Lịch Sử Điện Ảnh (Tỷ USD)",
        height=360,
    )
    fig.update_layout(layout)
    fig.update_layout(xaxis=dict(title="Doanh thu toàn cầu (Tỷ USD)"))
    return fig


def build_franchise_bubbles_figure(df_franchises: pd.DataFrame) -> go.Figure:
    """Bubble chart of major movie franchises sized by real box office gross from P08 outputs."""
    if not df_franchises.empty and "total_real_gross_usd" in df_franchises.columns:
        summary = df_franchises.rename(
            columns={
                "num_films": "film_count",
                "total_real_gross_usd": "total_gross",
                "mean_real_gross_per_film": "avg_gross",
            }
        ).copy()
    elif not df_franchises.empty and "franchise_name" in df_franchises.columns and "worldwide_gross_usd" in df_franchises.columns:
        summary = df_franchises.groupby("franchise_name").agg(
            total_gross=("worldwide_gross_usd", "sum"),
            film_count=("worldwide_gross_usd", "count"),
            avg_gross=("worldwide_gross_usd", "mean"),
        ).reset_index()
    else:
        summary = pd.DataFrame(columns=["franchise_name", "total_gross", "film_count", "avg_gross"])

    if summary.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="Thiếu dữ liệu p08_franchise_metrics.parquet",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        )
        fig.update_layout(get_soict_plotly_layout(title="Bản Đồ 20 Vũ Trụ Điện Ảnh Lớn Nhất", height=420))
        return fig

    summary_plot = summary.copy()
    if summary_plot["avg_gross"].max() > 1e6:
        summary_plot["avg_gross_m"] = summary_plot["avg_gross"] / 1e6
        summary_plot["total_gross_b"] = summary_plot["total_gross"] / 1e9
    else:
        summary_plot["avg_gross_m"] = summary_plot["avg_gross"]
        summary_plot["total_gross_b"] = summary_plot["total_gross"]

    color_col = "dynamics_regime" if "dynamics_regime" in summary_plot.columns else "franchise_name"
    fig = px.scatter(
        summary_plot,
        x="film_count",
        y="avg_gross_m",
        size="total_gross_b",
        color=color_col,
        hover_name="franchise_name",
        text="franchise_name",
        size_max=45,
    )

    fig.update_traces(textposition="top center", textfont=dict(size=9))

    layout = get_soict_plotly_layout(
        title="Bản Đồ 20 Vũ Trụ Điện Ảnh Lớn Nhất (Kích thước bóng = Tổng doanh thu quy đổi thực)",
        height=440,
    )
    fig.update_layout(layout)
    fig.update_layout(
        showlegend="dynamics_regime" in summary_plot.columns,
        xaxis=dict(title="Số lượng phim đã phát hành"),
        yaxis=dict(title="Doanh thu thực trung bình mỗi phim (Triệu USD)"),
    )
    return fig


def build_sequel_decay_figure(df_sequels: Optional[pd.DataFrame] = None) -> go.Figure:
    """Plotly chart showing empirical Franchise Fatigue & Sequel Decay from P08 trajectories."""
    if df_sequels is None:
        p08_seq_path = Path(_proj_root) / "src" / "08_association_franchise" / "outputs" / "p08_sequel_trajectories.parquet"
        df_sequels = pd.read_parquet(p08_seq_path) if p08_seq_path.exists() else pd.DataFrame()

    if not df_sequels.empty and {"installment_number", "baseline_retention_ratio"}.issubset(df_sequels.columns):
        seq = df_sequels.dropna(subset=["installment_number", "baseline_retention_ratio"]).copy()
        seq["part_bucket"] = seq["installment_number"].apply(lambda k: int(k) if int(k) <= 4 else 5)
        agg = (
            seq.groupby("part_bucket")
            .agg(
                retention_pct=("baseline_retention_ratio", lambda s: float(s.mean()) * 100.0),
                mean_gross_m=("worldwide_gross_real_usd", lambda s: float(s.mean()) / 1e6),
                n_films=("installment_number", "count"),
            )
            .reindex([1, 2, 3, 4, 5])
            .dropna()
        )
        label_map = {1: "Phần 1", 2: "Phần 2", 3: "Phần 3", 4: "Phần 4", 5: "Phần 5+"}
        parts = [label_map[int(i)] for i in agg.index]
        decay_pct = agg["retention_pct"].tolist()
        mean_gross_m = agg["mean_gross_m"].tolist()
    else:
        parts = []
        decay_pct = []
        mean_gross_m = []

    fig = go.Figure()
    if parts:
        fig.add_trace(
            go.Bar(
                x=parts,
                y=decay_pct,
                name="Tỷ lệ giữ chân doanh thu trung bình (% so với Phần 1)",
                marker=dict(color=COLOR_SOICT_NAVY),
                text=[f"{v:.1f}%" for v in decay_pct],
                textposition="outside",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=parts,
                y=mean_gross_m,
                name="Doanh thu thực trung bình (Triệu USD)",
                mode="lines+markers+text",
                line=dict(color=COLOR_RUBY_RED, width=3),
                marker=dict(size=8, color=COLOR_RUBY_RED),
                text=[f"${v:.0f}M" for v in mean_gross_m],
                textposition="top center",
                yaxis="y2",
            )
        )
    else:
        fig.add_annotation(
            text="Thiếu dữ liệu p08_sequel_trajectories.parquet",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        )

    layout = get_soict_plotly_layout(
        title="Động Học Mệt Mỏi Thương Hiệu (P08: Franchise Fatigue & Sequel Retention)",
        height=360,
    )
    fig.update_layout(layout)
    fig.update_layout(
        yaxis=dict(title="Tỷ lệ giữ chân so với Phần 1 (%)", range=[0, max(decay_pct, default=100) * 1.25]),
        yaxis2=dict(
            title="Doanh thu thực trung bình (Triệu USD)",
            overlaying="y",
            side="right",
            showgrid=False,
        ),
        legend=dict(x=0.5, y=1.15, orientation="h", xanchor="center"),
    )
    return fig


# ---------------------------------------------------------------------------
# Streamlit View Renderer
# ---------------------------------------------------------------------------
def render_subsystem4_view(gw: PlatformDataGateway) -> None:
    """Render Subsystem 4: Cinematic Benchmarks & Franchise Explorer."""
    st.markdown("""
    <div class="subsystem-card">
        <h3>Phân Hệ 4: Cinematic Benchmarks & Franchise Explorer</h3>
        <p>Khám phá 4 bảng danh mục lịch sử điện ảnh (Wikipedia Curated Benchmarks), bản đồ 20 vũ trụ điện ảnh lớn và nghiên cứu chuyên sâu về hiện tượng <b>Mệt mỏi thương hiệu (Franchise Fatigue)</b>.</p>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs([
        "Top Doanh Thu & Hoạt Hình",
        "Kiệt Tác AFI 100 & Tượng Vàng Oscar",
        "20 Vũ Trụ Điện Ảnh & Mệt Mỏi Thương Hiệu",
    ])

    # Tab 1: Top Box Office & Animation
    with tab1:
        st.markdown("#### Bảng Vàng Doanh Thu Phòng Vé Toàn Cầu Mọi Thời Đại")
        fig_gross = build_top_grossing_bar(gw.df_benchmarks)
        st.plotly_chart(fig_gross, use_container_width=True)

        if not gw.df_benchmarks.empty and "benchmark_type" in gw.df_benchmarks.columns:
            bench_names = sorted(gw.df_benchmarks["benchmark_type"].dropna().unique().tolist())
            sel_b = st.selectbox("Chọn bảng danh mục Wikipedia:", options=bench_names, index=0 if bench_names else None)
            if sel_b:
                sub_df = gw.df_benchmarks[gw.df_benchmarks["benchmark_type"] == sel_b]
                st.dataframe(sub_df.head(25), use_container_width=True)

        st.markdown("---")
        st.markdown("#### Quy Luật Lũy Thừa Pareto & Bất Đẳng Doanh Thu Phòng Vé (P03 EDA)")
        st.plotly_chart(build_pareto_lorenz_curve(), use_container_width=True)

    # Tab 2: AFI 100 & Oscars
    with tab2:
        st.markdown("#### 100 Tác Phẩm Vĩ Đại Nhất Của Viện Phim Mỹ (AFI Top 100)")
        afi_df = (
            gw.df_benchmarks[gw.df_benchmarks["benchmark_type"] == "afi_100"]
            if not gw.df_benchmarks.empty and "benchmark_type" in gw.df_benchmarks.columns
            else pd.DataFrame()
        )
        if not afi_df.empty:
            cols_show = [c for c in ["rank", "title_source", "release_year", "notes"] if c in afi_df.columns]
            st.dataframe(afi_df[cols_show].sort_values(by="rank") if "rank" in cols_show else afi_df[cols_show], use_container_width=True)
        else:
            st.info("Chưa có dữ liệu AFI 100 trong `silver_wikipedia_benchmarks.parquet`.")

        st.markdown("---")
        st.markdown("#### Dữ Liệu Tác Phẩm Đoạt / Đề Cử Giải Oscar")
        if not gw.df_prestige.empty:
            oscar_sub = gw.df_prestige[gw.df_prestige["oscar_wins_used"] > 0].sort_values(by="oscar_wins_used", ascending=False)
            cols_oscar = [
                c for c in ["omdb_title", "year", "oscar_wins_used", "oscar_nonwinning_nominations_used", "prestige_index"]
                if c in oscar_sub.columns
            ]
            st.dataframe(oscar_sub[cols_oscar].head(25), use_container_width=True)

    # Tab 3: Franchises & Sequel Decay
    with tab3:
        st.markdown("#### Mạng Lưới 20 Vũ Trụ Điện Ảnh Lớn Nhất (P08 Real Gross & Regime)")
        fran_source = gw.df_p08_franchises if not gw.df_p08_franchises.empty else gw.df_franchises
        fig_bubbles = build_franchise_bubbles_figure(fran_source)
        st.plotly_chart(fig_bubbles, use_container_width=True)

        st.markdown("---")
        st.markdown("#### Động Học Mệt Mỏi Thương Hiệu (P08 Sequel Trajectories)")
        fig_decay = build_sequel_decay_figure(gw.df_p08_sequels if not gw.df_p08_sequels.empty else None)
        st.plotly_chart(fig_decay, use_container_width=True)

        if not gw.df_p08_rules.empty:
            st.markdown("---")
            st.markdown("#### Top Luật Kết Hợp Xem Kèm Phim (FP-Growth P08)")
            top_rules = gw.df_p08_rules.sort_values(by="lift", ascending=False).head(15)
            rule_cols = [c for c in ["antecedent_title", "consequent_title", "support", "confidence", "lift", "is_same_franchise"] if c in top_rules.columns]
            st.dataframe(top_rules[rule_cols], use_container_width=True)

        if gw.p08_network_html_path is not None and gw.p08_network_html_path.exists():
            if st.checkbox("Hiển thị đồ thị mạng lưới xem kèm tương tác (`franchise_cowatch_network.html`)", value=False):
                import streamlit.components.v1 as components
                components.html(gw.p08_network_html_path.read_text(encoding="utf-8"), height=600, scrolling=True)


# Backward compatibility aliases
build_top_grossing_bar_chart = build_top_grossing_bar
build_franchise_bubble_scatter = build_franchise_bubbles_figure
build_sequel_decay_curve = build_sequel_decay_figure
render_subsystem4_benchmarks = render_subsystem4_view

