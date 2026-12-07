# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/14_plotly_interactive.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Tạo và xuất 3 biểu đồ tương tác đa chiều dạng HTML bằng Plotly
#            (scatter kinh phí - doanh thu, sunburst thể loại - mùa, boxplot hệ số thu hồi).
# ==============================================================================
"""
P03 - Script 14: Biểu đồ tương tác đa chiều bằng Plotly
Xuất 3 file HTML tương tác vào outputs/figures/
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from config import FIGURES_DIR, ANALYSIS_TABLE_PATH, record_findings

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ARCHIVE_ONLY = True


# Nạp bảng phân tích Parquet và lọc riêng cohort archive nếu bật cờ ARCHIVE_ONLY.
def load_data():
    df = pd.read_parquet(ANALYSIS_TABLE_PATH)
    if ARCHIVE_ONLY:
        df = df[df["cohort"] == "archive"].copy()
    return df


# Xuất biểu đồ Plotly ra tệp HTML dùng Plotly.js qua CDN trong thư mục figures.
def save_html(fig, filename):
    path = FIGURES_DIR / filename
    fig.write_html(str(path), include_plotlyjs="cdn")
    print(f"[saved] {filename}")
    return path


# Vẽ biểu đồ phân tán tương tác log-log giữa kinh phí và doanh thu theo top 8 thể loại kèm đường hòa vốn và Blockbuster.
def plot_budget_revenue_scatter(df):
    top_genres = df["genre"].value_counts().nlargest(8).index
    dff = df[df["genre"].isin(top_genres)].copy()
    dff["budget_M"] = dff["budget"] / 1e6
    dff["revenue_M"] = dff["revenue"] / 1e6
    dff["roi_fmt"] = dff["roi"].round(2)

    fig = px.scatter(
        dff,
        x="budget_M",
        y="revenue_M",
        color="genre",
        hover_name="title",
        hover_data={
            "year": True,
            "roi_fmt": ":.2f",
            "budget_M": ":.1f",
            "revenue_M": ":.1f",
            "genre": True,
        },
        log_x=True,
        log_y=True,
        opacity=0.65,
        title="Budget vs Revenue theo Thể loại (log-log, hover để xem chi tiết)",
        labels={
            "budget_M": "Budget (triệu USD)",
            "revenue_M": "Doanh thu (triệu USD)",
            "genre": "Thể loại",
            "roi_fmt": "ROI",
        },
    )

    budget_range = np.logspace(
        np.log10(dff["budget_M"].min()),
        np.log10(dff["budget_M"].max()),
        50,
    )
    fig.add_trace(
        go.Scatter(
            x=budget_range,
            y=budget_range,
            mode="lines",
            line=dict(dash="dot", color="gray", width=1.5),
            name="Hòa vốn (Revenue = Budget)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=budget_range,
            y=budget_range * 2.5,
            mode="lines",
            line=dict(dash="dash", color="rgba(180,40,40,0.5)", width=1.5),
            name="Blockbuster (2.5× Budget)",
            hoverinfo="skip",
        )
    )

    fig.update_layout(
        template="plotly_white",
        height=600,
        legend=dict(orientation="h", y=-0.15),
    )
    return save_html(fig, "14_plotly_budget_revenue.html")


# Vẽ biểu đồ sunburst tương tác tổng doanh thu thực theo cấu trúc phân cấp thể loại -> mùa phát hành, tô màu theo ROI trung vị.
def plot_genre_season_sunburst(df):
    top_genres = df["genre"].value_counts().nlargest(8).index
    dff = df[df["genre"].isin(top_genres)].copy()

    agg = (
        dff.groupby(["genre", "season"])
        .agg(
            total_revenue=("revenue_real", "sum"),
            count=("title", "size"),
            median_roi=("roi", "median"),
        )
        .reset_index()
    )
    agg["total_revenue_B"] = (agg["total_revenue"] / 1e9).round(2)
    agg["median_roi_fmt"] = agg["median_roi"].round(2)

    fig = px.sunburst(
        agg,
        path=["genre", "season"],
        values="total_revenue_B",
        color="median_roi_fmt",
        color_continuous_scale="RdYlGn",
        hover_data={"count": True, "median_roi_fmt": ":.2f", "total_revenue_B": ":.2f"},
        title="Doanh thu theo Thể loại & Mùa phát hành (tỷ USD 2001, màu = ROI trung vị)",
        labels={
            "total_revenue_B": "Doanh thu (tỷ USD)",
            "median_roi_fmt": "ROI trung vị",
            "count": "Số phim",
        },
    )
    fig.update_layout(height=600)
    return save_html(fig, "14_plotly_genre_season_sunburst.html")


# Vẽ biểu đồ hộp tương tác log10 hệ số thu hồi vốn theo top 8 thể loại kèm các đường ngưỡng hòa vốn và Blockbuster.
def plot_genre_roi_box(df):
    top_genres = df["genre"].value_counts().nlargest(8).index
    dff = df[df["genre"].isin(top_genres)].copy()
    # Hệ số thu hồi vốn chuẩn toán học: Multiple = Revenue / Budget = 1 + ROI
    dff["multiple"] = (dff["revenue"] / dff["budget"]).clip(lower=0.01)
    dff["log_multiple"] = np.log10(dff["multiple"])

    genre_order = (
        dff.groupby("genre")["log_multiple"]
        .median()
        .sort_values(ascending=False)
        .index.tolist()
    )

    fig = px.box(
        dff,
        x="genre",
        y="log_multiple",
        color="genre",
        hover_name="title",
        hover_data={"year": True, "roi": ":.2f", "multiple": ":.2f", "budget": ":,.0f", "revenue": ":,.0f"},
        category_orders={"genre": genre_order},
        title="Phân phối Hệ số Thu hồi Vốn theo Thể loại (log₁₀ Multiple = log₁₀(Revenue/Budget), hover xem phim)",
        labels={
            "genre": "Thể loại",
            "log_multiple": "log₁₀(Revenue / Budget)",
            "multiple": "Hệ số thu hồi (x)",
            "roi": "ROI",
            "budget": "Budget (USD)",
            "revenue": "Revenue (USD)",
        },
    )
    # Ngưỡng Blockbuster: ROI >= 2.5 <=> Multiple >= 3.5
    fig.add_hline(
        y=np.log10(3.5),
        line_dash="dash",
        line_color="red",
        annotation_text="Blockbuster (ROI ≥ 2.5 ⇔ Multiple ≥ 3.5×)",
        annotation_position="top right",
    )
    # Ngưỡng hòa vốn thực tế (quy tắc 2.5x tính chi phí phát hành/rạp)
    fig.add_hline(
        y=np.log10(2.5),
        line_dash="dashdot",
        line_color="orange",
        annotation_text="Hòa vốn thực tế (2.5× Budget)",
        annotation_position="bottom right",
    )
    # Ngưỡng hòa vốn trên giấy: Revenue = Budget <=> Multiple = 1.0 <=> log10 = 0
    fig.add_hline(
        y=0,
        line_dash="dot",
        line_color="gray",
        annotation_text="Hòa vốn trên giấy (Revenue = Budget, ROI = 0)",
        annotation_position="bottom left",
    )
    fig.update_layout(
        template="plotly_white",
        height=550,
        showlegend=False,
    )
    return save_html(fig, "14_plotly_genre_roi_box.html")


# Nạp dữ liệu archive, xuất toàn bộ 3 biểu đồ HTML Plotly và ghi danh sách tệp vào p03_key_findings.json.
def main():
    df = load_data()
    print(f"Loaded {len(df)} archive movies for Plotly interactive charts")

    p1 = plot_budget_revenue_scatter(df)
    p2 = plot_genre_season_sunburst(df)
    p3 = plot_genre_roi_box(df)

    record_findings("14_plotly_interactive", {
        "n_charts": 3,
        "charts": [
            "14_plotly_budget_revenue.html",
            "14_plotly_genre_season_sunburst.html",
            "14_plotly_genre_roi_box.html",
        ],
    })

    print(f"\n3 biểu đồ Plotly tương tác đã xuất vào {FIGURES_DIR}/")


if __name__ == "__main__":
    main()
