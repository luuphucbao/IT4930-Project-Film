# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/subsystem4_benchmarks_franchise.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Triển khai Phân hệ 4 hiển thị các bảng chuẩn ngành Wikipedia, quy luật Pareto P03, bản đồ bong bóng 20 vũ trụ điện ảnh và động học suy giảm hậu bản P08.
# ==============================================================================

"""Subsystem 4: Cinematic Benchmarks, 20 Franchises Network & Sequel Decay Explorer.
"""

from __future__ import annotations

import json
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
# Vẽ biểu đồ chấm Cleveland hiển thị danh sách các bộ phim có doanh thu phòng vé toàn cầu cao nhất từ bảng chuẩn Wikipedia.
def build_top_grossing_bar(df_benchmarks: pd.DataFrame, limit: int = 10) -> go.Figure:
    """Build a Cleveland dot plot (endpoint markers) of the highest-grossing films from silver_wikipedia_benchmarks."""
    vals_b: List[float] = []
    titles: List[Any] = []

    if not df_benchmarks.empty and "benchmark_type" in df_benchmarks.columns and "benchmark_metric_usd" in df_benchmarks.columns:
        top_df = df_benchmarks[df_benchmarks["benchmark_type"] == "highest_grossing"].dropna(
            subset=["benchmark_metric_usd"]
        ).copy()
        top_df = top_df.sort_values(by="benchmark_metric_usd", ascending=False).head(limit)
        top_df = top_df.sort_values(by="benchmark_metric_usd", ascending=True)
        title_col = "title_source" if "title_source" in top_df.columns else "title"
        vals_b = (top_df["benchmark_metric_usd"] / 1e9).tolist()
        titles = (top_df[title_col] if title_col in top_df.columns else top_df.index).tolist()
    elif not df_benchmarks.empty and "worldwide_gross_usd" in df_benchmarks.columns:
        top_df = df_benchmarks.sort_values(by="worldwide_gross_usd", ascending=False).head(limit)
        top_df = top_df.sort_values(by="worldwide_gross_usd", ascending=True)
        vals_b = (top_df["worldwide_gross_usd"] / 1e9).tolist()
        titles = (top_df["title"] if "title" in top_df.columns else top_df.index).tolist()

    if vals_b:
        fig = go.Figure(
            go.Scatter(
                x=vals_b,
                y=titles,
                mode="markers+text",
                marker=dict(
                    color=COLOR_OSCAR_GOLD,
                    size=12,
                    line=dict(color=COLOR_SOICT_NAVY, width=1.6),
                ),
                text=[f"  ${v:.2f}B" for v in vals_b],
                textposition="middle right",
                textfont=dict(size=11, color=COLOR_SOICT_NAVY),
                hovertemplate="<b>%{y}</b><br>Doanh thu toàn cầu: <b>$%{x:.2f}B</b><extra></extra>",
                cliponaxis=False,
                showlegend=False,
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
    x_max = max(vals_b) * 1.16 if vals_b else 3.5
    fig.update_layout(
        xaxis=dict(title="Doanh thu toàn cầu (Tỷ USD)", range=[0, x_max]),
        yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.25)", gridwidth=1),
    )
    return fig


# Vẽ biểu đồ bong bóng 20 vũ trụ điện ảnh theo số phim, doanh thu trung bình và tổng doanh thu thực, phân nhóm theo chế độ động học P08.
def build_franchise_bubbles_figure(
    df_franchises: pd.DataFrame,
    show_all_labels: bool = False,
) -> go.Figure:
    """Bubble chart of major movie franchises sized by box office gross from P08 outputs."""
    if not df_franchises.empty and "total_real_gross_usd" in df_franchises.columns:
        summary = df_franchises.rename(
            columns={
                "num_films": "film_count",
                "total_real_gross_usd": "total_gross",
                "mean_real_gross_per_film": "avg_gross",
            }
        ).copy()
        gross_label = "Doanh thu thực"
    elif not df_franchises.empty and "total_worldwide_gross_usd" in df_franchises.columns:
        summary = df_franchises.rename(
            columns={
                "num_films": "film_count",
                "total_worldwide_gross_usd": "total_gross",
                "avg_film_gross_usd": "avg_gross",
            }
        ).copy()
        gross_label = "Doanh thu toàn cầu"
    elif not df_franchises.empty and "franchise_name" in df_franchises.columns and "worldwide_gross_usd" in df_franchises.columns:
        summary = df_franchises.groupby("franchise_name").agg(
            total_gross=("worldwide_gross_usd", "sum"),
            film_count=("worldwide_gross_usd", "count"),
            avg_gross=("worldwide_gross_usd", "mean"),
        ).reset_index()
        gross_label = "Doanh thu toàn cầu"
    else:
        summary = pd.DataFrame(columns=["franchise_name", "total_gross", "film_count", "avg_gross"])
        gross_label = "Doanh thu"

    if summary.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="Thiếu dữ liệu p08_franchise_metrics.parquet",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        )
        fig.update_layout(get_soict_plotly_layout(title="Bản Đồ 20 Vũ Trụ Điện Ảnh Lớn Nhất", height=440))
        return fig

    summary_plot = summary.copy()
    if summary_plot["avg_gross"].max() > 1e6:
        summary_plot["avg_gross_m"] = summary_plot["avg_gross"] / 1e6
        summary_plot["total_gross_b"] = summary_plot["total_gross"] / 1e9
    else:
        summary_plot["avg_gross_m"] = summary_plot["avg_gross"]
        summary_plot["total_gross_b"] = summary_plot["total_gross"]

    has_regime = "dynamics_regime" in summary_plot.columns
    has_slope = "sequel_decay_slope_log_real" in summary_plot.columns
    color_col = "franchise_name"
    show_legend = False

    if has_regime:
        regime_palette = {
            "Post-Peak Sequel Decay": COLOR_RUBY_RED,
            "Cyclic Reboot Resilience": COLOR_SOICT_NAVY,
            "Compact Trilogy / Quadrilogy": COLOR_OSCAR_GOLD,
            "Compounding / Event Universe": COLOR_EMERALD,
        }
        regime_labels = {
            "Post-Peak Sequel Decay": "Suy giảm sau đỉnh (11)",
            "Cyclic Reboot Resilience": "Tái khởi động bền bỉ (4)",
            "Compact Trilogy / Quadrilogy": "Tinh gọn hiệu suất đỉnh (2)",
            "Compounding / Event Universe": "Tăng trưởng theo chuỗi (3)",
        }
        summary_plot["regime_display"] = summary_plot["dynamics_regime"].map(
            lambda r: regime_labels.get(str(r), str(r))
        )
        color_map = {regime_labels.get(k, k): v for k, v in regime_palette.items()}
        color_col = "regime_display"
        show_legend = True
    elif has_slope:
        n_used_col = "n_films_used" if "n_films_used" in summary_plot.columns else "film_count"
        # Phân loại xu hướng suy giảm thực của từng vũ trụ dựa trên số phần phim và độ dốc hồi quy log doanh thu.
        def _classify_decay(row: pd.Series) -> str:
            n_u = row.get(n_used_col, 0)
            slope = row.get("sequel_decay_slope_log_real")
            if pd.isna(n_u) or int(n_u) <= 5 or pd.isna(slope):
                return "short"
            return "decay" if float(slope) < 0 else "stable"

        summary_plot["_decay_cat"] = summary_plot.apply(_classify_decay, axis=1)
        counts = summary_plot["_decay_cat"].value_counts().to_dict()
        lbl_decay = f"Suy giảm thực theo phần ({counts.get('decay', 0)}/15 >5 phim)"
        lbl_stable = f"Ổn định / Tăng trưởng thực ({counts.get('stable', 0)}/15 >5 phim)"
        lbl_short = f"Chuỗi ngắn (≤5 phim dùng đo) ({counts.get('short', 0)})"
        cat_to_label = {"decay": lbl_decay, "stable": lbl_stable, "short": lbl_short}
        summary_plot["regime_display"] = summary_plot["_decay_cat"].map(cat_to_label)
        color_map = {
            lbl_decay: COLOR_RUBY_RED,
            lbl_stable: COLOR_SOICT_NAVY,
            lbl_short: COLOR_OSCAR_GOLD,
        }
        color_col = "regime_display"
        show_legend = True
    else:
        color_map = None

    fig = px.scatter(
        summary_plot,
        x="film_count",
        y="avg_gross_m",
        size="total_gross_b",
        color=color_col,
        color_discrete_map=color_map,
        hover_name="franchise_name",
        text="franchise_name" if show_all_labels else None,
        size_max=48,
        custom_data=["total_gross_b", "film_count", "avg_gross_m"],
    )

    fig.update_traces(
        marker=dict(opacity=0.84, line=dict(color="#FFFFFF", width=1.4)),
        hovertemplate=(
            "<b>%{hovertext}</b><br>"
            "Số phim: <b>%{customdata[1]:.0f}</b><br>"
            "Doanh thu TB/phim: <b>$%{customdata[2]:,.0f}M</b><br>"
            "Tổng doanh thu thực: <b>$%{customdata[0]:.2f}B</b><extra></extra>"
        ),
    )
    if show_all_labels:
        fig.update_traces(textposition="top center", textfont=dict(size=9.5, color="#1A202C"))

    # Median reference lines to separate high-efficiency compact vs long-running franchises
    med_x = float(summary_plot["film_count"].median())
    med_y = float(summary_plot["avg_gross_m"].median())
    fig.add_vline(x=med_x, line_dash="dot", line_color="#CBD5E0", line_width=1.2)
    fig.add_hline(y=med_y, line_dash="dot", line_color="#CBD5E0", line_width=1.2)

    annotations: List[Dict[str, Any]] = []
    if not show_all_labels:
        # Selective callouts for the 8 key narrative anchors (dynamic values, zero overlap)
        callout_specs = {
            "Avatar": ("avg", 64, -8, COLOR_OSCAR_GOLD),
            "Avengers": ("avg", 68, 16, COLOR_OSCAR_GOLD),
            "Star Wars": ("total", 68, -24, COLOR_RUBY_RED),
            "Wizarding World": ("total", 86, -12, COLOR_RUBY_RED),
            "Spider-Man": ("total", 62, -26, COLOR_RUBY_RED),
            "DC Extended Universe": ("name", 70, 28, COLOR_RUBY_RED),
            "James Bond": ("count", 0, -44, COLOR_SOICT_NAVY),
            "Marvel Cinematic Universe": ("mcu", -62, -46, COLOR_RUBY_RED),
        }
        by_name = summary_plot.set_index("franchise_name")
        for fname, (mode, ax, ay, txt_color) in callout_specs.items():
            if fname in by_name.index:
                row = by_name.loc[fname]
                if isinstance(row, pd.DataFrame):
                    row = row.iloc[0]
                fc = int(row["film_count"])
                avg_b = float(row["avg_gross_m"]) / 1000.0
                tot_b = float(row["total_gross_b"])
                if mode == "avg":
                    label = f"{fname} (${avg_b:.2f}B/phim)"
                elif mode == "total":
                    label = f"{fname} (${tot_b:.1f}B)"
                elif mode == "count":
                    label = f"{fname} ({fc} phim)"
                elif mode == "mcu":
                    label = f"MCU ({fc} phim • ${tot_b:.1f}B)"
                else:
                    label = fname
                annotations.append(
                    dict(
                        x=float(row["film_count"]),
                        y=float(row["avg_gross_m"]),
                        text=f"<b>{label}</b>",
                        showarrow=True,
                        arrowhead=2,
                        arrowsize=0.9,
                        arrowwidth=1.2,
                        arrowcolor="#718096",
                        ax=ax,
                        ay=ay,
                        bgcolor="rgba(255,255,255,0.92)",
                        bordercolor="#E2E8F0",
                        borderwidth=1,
                        borderpad=3,
                        font=dict(size=10.5, color=txt_color, family="sans-serif"),
                    )
                )

    title_html = (
        "Bản Đồ 20 Vũ Trụ Điện Ảnh Lớn Nhất"
        "<br><span style='font-size:11.5px;color:#718096;font-weight:normal;'>"
        f"Kích thước bóng = Tổng {gross_label.lower()} • Rê chuột lên từng bóng để xem đủ 20 thương hiệu"
        "</span>"
    )
    layout = get_soict_plotly_layout(
        title=title_html,
        height=510,
    )
    fig.update_layout(layout)
    # Ghim tieu de len dinh khung hinh, nho do chu giai ben duoi khong bi de len.
    fig.update_layout(title=dict(y=0.975, yanchor="top"))
    fig.update_layout(
        showlegend=show_legend,
        legend_title_text="",
        margin=dict(l=65, r=30, t=132, b=55),   # cho tieu de 2 dong + chu giai
        legend=dict(
            orientation="h",
            x=0.0,
            y=1.015,
            xanchor="left",
            yanchor="bottom",
            bgcolor="rgba(255,255,255,0.92)",
            bordercolor="#E2E8F0",
            borderwidth=1,
            font=dict(size=11),
        ),
        xaxis=dict(title="Số lượng phim đã phát hành", range=[0, max(float(summary_plot["film_count"].max()) + 4, 42)]),
        yaxis=dict(title=f"{gross_label} trung bình mỗi phim (Triệu USD)", range=[150, max(float(summary_plot["avg_gross_m"].max()) + 350, 2600)]),
        annotations=annotations,
    )
    return fig


# Vẽ biểu đồ đường so sánh doanh thu thực trung bình (Mean) và trung vị (Median) theo thứ tự phần phim để minh họa hiện tượng mệt mỏi thương hiệu.
def build_sequel_decay_figure(df_sequels: Optional[pd.DataFrame] = None) -> go.Figure:
    """Plotly chart showing empirical Franchise Fatigue & Sequel Decay from P08 trajectories."""
    if df_sequels is None:
        p08_seq_path = Path(_proj_root) / "src" / "08_association_franchise" / "outputs" / "p08_sequel_trajectories.parquet"
        df_sequels = pd.read_parquet(p08_seq_path) if p08_seq_path.exists() else pd.DataFrame()

    order_col = (
        "installment_order"
        if not df_sequels.empty and "installment_order" in df_sequels.columns
        else "installment_number"
    )
    if not df_sequels.empty and {order_col, "worldwide_gross_real_usd"}.issubset(df_sequels.columns):
        seq = df_sequels.dropna(subset=[order_col, "worldwide_gross_real_usd"]).copy()
        seq["part_bucket"] = seq[order_col].apply(lambda k: int(k) if int(k) <= 4 else 5)
        agg = (
            seq.groupby("part_bucket")
            .agg(
                mean_gross_m=("worldwide_gross_real_usd", lambda s: float(s.mean()) / 1e6),
                median_gross_m=("worldwide_gross_real_usd", lambda s: float(s.median()) / 1e6),
                n_films=(order_col, "count"),
            )
            .reindex([1, 2, 3, 4, 5])
            .dropna()
        )
        label_map = {1: "Phần 1", 2: "Phần 2", 3: "Phần 3", 4: "Phần 4", 5: "Phần 5+"}
        parts = [f"{label_map[int(i)]}<br>(n={int(agg.loc[i, 'n_films'])})" for i in agg.index]
        mean_gross_m = agg["mean_gross_m"].tolist()
        median_gross_m = agg["median_gross_m"].tolist()
        n_total = int(agg["n_films"].sum())
    else:
        parts = []
        mean_gross_m = []
        median_gross_m = []
        n_total = 0

    fig = go.Figure()
    annotations: List[Dict[str, Any]] = []
    if parts:
        fmt_mean = [f"${v/1000:.2f}B" if v >= 1000 else f"${v:.1f}M" for v in mean_gross_m]
        # Place Part 5+ label below marker so top space is 100% free for the drop callout
        text_positions = ["top center", "top center", "bottom center", "top center", "bottom center"][:len(parts)]

        # Trace 0: Mean real gross (primary Ruby Red line)
        fig.add_trace(
            go.Scatter(
                x=parts,
                y=mean_gross_m,
                name="Doanh thu thực trung bình (Mean)",
                mode="lines+markers+text",
                line=dict(color=COLOR_RUBY_RED, width=3.5),
                marker=dict(
                    size=11,
                    color=COLOR_RUBY_RED,
                    line=dict(color="#FFFFFF", width=2),
                ),
                text=[f"<b>{lbl}</b>" for lbl in fmt_mean],
                textposition=text_positions,
                textfont=dict(size=12, color=COLOR_RUBY_RED, family="sans-serif"),
                hovertemplate="<b>%{x}</b><br>Trung bình (Mean): <b>$%{y:,.1f}M</b><extra></extra>",
            )
        )

        # Trace 1: Median real gross (secondary Navy dashed line — removes outlier skew)
        fig.add_trace(
            go.Scatter(
                x=parts,
                y=median_gross_m,
                name="Doanh thu thực trung vị (Median)",
                mode="lines+markers",
                line=dict(color=COLOR_SOICT_NAVY, width=2.2, dash="dash"),
                marker=dict(
                    size=8,
                    color=COLOR_SOICT_NAVY,
                    symbol="square",
                    line=dict(color="#FFFFFF", width=1.5),
                ),
                hovertemplate="<b>%{x}</b><br>Trung vị (Median): <b>$%{y:,.1f}M</b><extra></extra>",
            )
        )

        # Baseline reference at Part 1 Mean and unobstructed drop callout directly above Part 5+
        p1_val = mean_gross_m[0]
        fig.add_hline(
            y=p1_val,
            line_dash="dot",
            line_color="#94A3B8",
            line_width=1.3,
            annotation_text=f"Mốc Mean Phần 1: ${p1_val/1000:.2f}B",
            annotation_position="top right",
            annotation_font=dict(size=10.5, color=COLOR_SLATE),
        )
        if len(mean_gross_m) >= 5 and p1_val > 0:
            p5_val = mean_gross_m[-1]
            drop_pct = (p5_val - p1_val) / p1_val * 100.0
            annotations.append(
                dict(
                    x=parts[-1],
                    y=p5_val,
                    text=f"<b>Tụt {drop_pct:.1f}% so với Phần 1</b>",
                    showarrow=True,
                    arrowhead=2,
                    arrowsize=1,
                    arrowwidth=1.6,
                    arrowcolor=COLOR_RUBY_RED,
                    ax=0,
                    ay=-56,
                    bgcolor="rgba(255,255,255,0.96)",
                    bordercolor=COLOR_RUBY_RED,
                    borderwidth=1.4,
                    borderpad=6,
                    font=dict(size=11.5, color=COLOR_RUBY_RED, family="sans-serif"),
                )
            )
    else:
        fig.add_annotation(
            text="Thiếu dữ liệu p08_sequel_trajectories.parquet",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
        )

    title_html = (
        "Động Học Mệt Mỏi Thương Hiệu Theo Số Phần Phim (P08)"
        f"<br><span style='font-size:11.5px;color:#718096;font-weight:normal;'>"
        f"So sánh Doanh thu thực Trung bình (Mean) & Trung vị (Median) trên n = {n_total} phim thuộc 20 vũ trụ"
        "</span>"
    )
    layout = get_soict_plotly_layout(
        title=title_html,
        height=450,
    )
    fig.update_layout(layout)
    fig.update_layout(title=dict(y=0.975, yanchor="top"))
    y_max = max(max(mean_gross_m, default=1500), max(median_gross_m, default=1500)) * 1.25
    fig.update_layout(
        margin=dict(l=65, r=30, t=132, b=60),   # cho tieu de 2 dong + chu giai
        yaxis=dict(
            title="Doanh thu thực mỗi phim (Triệu USD)",
            range=[500, y_max],
            tickprefix="$",
            ticksuffix="M",
        ),
        xaxis=dict(title="Thứ tự phần phim trong Vũ trụ"),
        legend=dict(
            orientation="h",
            x=0.0,
            y=1.015,
            xanchor="left",
            yanchor="bottom",
            bgcolor="rgba(255,255,255,0.92)",
            bordercolor="#E2E8F0",
            borderwidth=1,
            font=dict(size=11),
        ),
        annotations=annotations,
    )
    return fig


# ---------------------------------------------------------------------------
# Streamlit View Renderer
# ---------------------------------------------------------------------------
# [P10-SUB4-BENCHMARKS] Phân hệ 4 (Chuẩn ngành & Vũ trụ điện ảnh): Pareto/ROI P03, bong bóng 20 franchise & suy giảm hậu bản P08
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
        st.markdown("#### Quy Luật Lũy Thừa Pareto & Thực Trạng Lời–Lỗ Phòng Vé (P03 EDA)")
        p03_findings_path = Path(_proj_root) / "src" / "03_eda_analytics" / "outputs" / "p03_key_findings.json"
        if p03_findings_path.exists():
            try:
                p03_findings = json.loads(p03_findings_path.read_text(encoding="utf-8"))
                roi_info = p03_findings.get("02_roi", {})
                pareto_info = p03_findings.get("08_pareto", {})
                trend_info = p03_findings.get("03_time_trend", {})
                n_fin = int(roi_info.get("n", 0))
                loss_pct = float(roi_info.get("share_loss", 0.0)) * 100.0
                below_be_pct = float(roi_info.get("share_below_real_breakeven", 0.0)) * 100.0
                top10_rev_pct = float(pareto_info.get("top10_revenue_share", 0.0)) * 100.0
                top10_prof_pct = float(pareto_info.get("top10_profit_share", 0.0)) * 100.0
                gini_rev = float(pareto_info.get("gini_revenue_real", 0.0))
                bud_growth = float(trend_info.get("budget_real_growth", {}).get("pct_per_year", 0.0))
                rev_growth = float(trend_info.get("revenue_real_growth", {}).get("pct_per_year", 0.0))

                k1, k2, k3, k4 = st.columns(4)
                k1.metric(
                    label="Lỗ ngay trên giấy (Thu < Vốn SX)",
                    value=f"{loss_pct:.1f}%",
                    help=f"Tính trên n = {n_fin:,} phim có đủ dữ liệu tài chính quy đổi lạm phát (P03).",
                )
                k2.metric(
                    label="Dưới hòa vốn thực (sau rạp & P&A)",
                    value=f"{below_be_pct:.1f}%",
                    help="Ngưỡng hòa vốn thực tế ngành điện ảnh (doanh thu >= 2.5x ngân sách sản xuất).",
                )
                k3.metric(
                    label="Top 10% phim dẫn đầu",
                    value=f"{top10_rev_pct:.1f}% thu",
                    delta=f"{top10_prof_pct:.1f}% lãi • Gini {gini_rev:.3f}",
                    delta_color="off",
                )
                k4.metric(
                    label="Tăng trưởng thực/năm (P03)",
                    value=f"Vốn +{bud_growth:.2f}%",
                    delta=f"Thu chỉ +{rev_growth:.2f}%/năm",
                    delta_color="off",
                    help="Tốc độ tăng thực bình quân mỗi năm sau điều chỉnh CPI (tập chuẩn archive 1980–2001).",
                )
            except Exception:
                pass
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
        show_all_fran_labels = st.checkbox("Hiển thị tên toàn bộ 20 vũ trụ trên biểu đồ", value=False)
        fran_source = gw.df_p08_franchises if not gw.df_p08_franchises.empty else gw.df_franchises
        fig_bubbles = build_franchise_bubbles_figure(fran_source, show_all_labels=show_all_fran_labels)
        st.plotly_chart(fig_bubbles, use_container_width=True)

        st.markdown("---")
        st.markdown("#### Động Học Mệt Mỏi Thương Hiệu (P08 Sequel Trajectories)")
        fig_decay = build_sequel_decay_figure(gw.df_p08_sequels if not gw.df_p08_sequels.empty else None)
        st.plotly_chart(fig_decay, use_container_width=True)

        if not gw.df_p08_rules.empty:
            st.markdown("---")
            st.markdown("#### Top Luật Kết Hợp Xem Kèm Phim (FP-Growth P08)")
            top_rules = gw.df_p08_rules.sort_values(by="lift", ascending=False).head(15)
            candidate_cols = [
                "antecedent_titles",
                "antecedent_title",
                "consequent_titles",
                "consequent_title",
                "support",
                "confidence",
                "lift",
                "zhang_metric",
                "zhangs_metric",
                "same_franchise",
                "is_same_franchise",
            ]
            rule_cols = [c for c in candidate_cols if c in top_rules.columns]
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

