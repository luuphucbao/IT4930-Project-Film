# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/theme_config.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Định nghĩa bảng màu chuẩn SOICT Cinema, mã CSS tùy biến cho Streamlit và bố cục Plotly tuân thủ nguyên tắc Wilke & Knaflic.
# ==============================================================================

"""SOICT Cinema Design System & Plotly Visualization Themes (Wilke & Knaflic compliant).
"""

from __future__ import annotations

from typing import Any, Dict
import plotly.graph_objects as go
import plotly.io as pio

# ---------------------------------------------------------------------------
# Cinema Color Palette (per SOICT IT4930 specification)
# ---------------------------------------------------------------------------
COLOR_SOICT_NAVY = "#102C57"       # Primary academic & header tone
COLOR_OSCAR_GOLD = "#D4AF37"       # Oscar prestige, box office success, positive SHAP
COLOR_RUBY_RED = "#B42828"         # Box office loss warning, negative SHAP, critic divergence
COLOR_EMERALD = "#1E8449"          # Strong positive performance, high ROI
COLOR_SLATE = "#5D6D7E"            # Neutral axis, subtle labels
COLOR_MUTED_GRAY = "#CBD5E1"       # Subtle border & divider
COLOR_DARK_SURFACE = "#1B263B"     # Card surface in dark mode
COLOR_LIGHT_BG = "#F8F9FA"         # Canvas background

GENRE_COLOR_MAP: Dict[str, str] = {
    "Science Fiction": "#0077B6",
    "Action": "#E63946",
    "Adventure": "#F4A261",
    "Animation": "#2A9D8F",
    "Drama": "#457B9D",
    "Crime": "#6D597A",
    "Comedy": "#E9C46A",
    "Horror": "#800F2F",
    "Thriller": "#355070",
    "Romance": "#E56B6F",
    "Fantasy": "#7209B7",
    "Mystery": "#3A0CA3",
}


# Trả về chuỗi CSS tùy biến cho giao diện Streamlit gồm banner, thẻ phim, tab và quy tắc đảm bảo tương phản sáng/tối.
def apply_soict_cinema_theme() -> str:
    """Return custom CSS for Streamlit web platform."""
    return f"""
    <style>
    /* Global styles */
    .stApp {{
        background-color: #FAFAFA;
        color: #1A1A1A;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }}

    /* Top banner */
    .cinema-header {{
        background: linear-gradient(135deg, {COLOR_SOICT_NAVY} 0%, #1A365D 60%, {COLOR_OSCAR_GOLD} 160%);
        padding: 24px 32px;
        border-radius: 12px;
        color: #FFFFFF;
        margin-bottom: 24px;
        box-shadow: 0 4px 16px rgba(16, 44, 87, 0.15);
    }}
    .cinema-header h1 {{
        color: #FFFFFF !important;
        font-size: 2.2rem;
        font-weight: 800;
        margin: 0;
        padding-bottom: 8px;
    }}
    .cinema-header p {{
        color: #E2E8F0;
        font-size: 1.05rem;
        margin: 0;
    }}

    /* Subsystem cards */
    .subsystem-card {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 4px solid {COLOR_SOICT_NAVY};
        border-radius: 10px;
        padding: 20px;
        margin-bottom: 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        transition: transform 0.2s, box-shadow 0.2s;
    }}
    .subsystem-card:hover {{
        box-shadow: 0 6px 16px rgba(16, 44, 87, 0.1);
        transform: translateY(-2px);
    }}

    /* Metric pill */
    .metric-pill {{
        display: inline-block;
        background: {COLOR_SOICT_NAVY};
        color: #FFFFFF;
        padding: 4px 10px;
        border-radius: 16px;
        font-size: 0.85rem;
        font-weight: 600;
        margin-right: 6px;
    }}
    .metric-pill.gold {{
        background: {COLOR_OSCAR_GOLD};
        color: #1A1A1A;
    }}
    .metric-pill.ruby {{
        background: {COLOR_RUBY_RED};
        color: #FFFFFF;
    }}
    .metric-pill.emerald {{
        background: {COLOR_EMERALD};
        color: #FFFFFF;
    }}

    /* Movie poster card */
    .movie-card {{
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 12px;
        text-align: center;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        box-shadow: 0 2px 6px rgba(0,0,0,0.04);
    }}
    .movie-card img {{
        border-radius: 8px;
        max-width: 100%;
        height: auto;
        box-shadow: 0 2px 6px rgba(0,0,0,0.15);
    }}
    .movie-card h4 {{
        margin: 10px 0 4px 0;
        font-size: 1.0rem;
        color: {COLOR_SOICT_NAVY};
    }}

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
    }}
    .stTabs [data-baseweb="tab"] {{
        height: 48px;
        border-radius: 8px 8px 0px 0px;
        padding: 8px 18px;
        font-weight: 600;
        color: {COLOR_SLATE};
    }}
    .stTabs [aria-selected="true"] {{
        background-color: #FFFFFF !important;
        color: {COLOR_SOICT_NAVY} !important;
        border-bottom: 3px solid {COLOR_OSCAR_GOLD} !important;
    }}

    /* Streamlit Metric overrides */
    [data-testid="stMetricValue"] {{
        font-size: 1.8rem !important;
        font-weight: 800 !important;
        color: {COLOR_SOICT_NAVY} !important;
    }}

    /* ---- Recommendation gallery: equal-height cards ----------------------
       Titles wrap to one, two or three lines, so without a fixed height for the
       title and meta blocks every card below the poster starts at a different
       y and the score pills and buttons stagger across the row. */
    .rec-card-body {{
        display: flex;
        flex-direction: column;
        margin-top: 6px;
    }}
    .rec-card-title {{
        font-weight: 700;
        font-size: 0.95rem;
        line-height: 1.25rem;
        height: 3.75rem;            /* exactly three lines */
        overflow: hidden;
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        color: #1A1A1A;
    }}
    .rec-card-meta {{
        font-size: 0.8rem;
        line-height: 1.1rem;
        height: 2.2rem;             /* exactly two lines */
        overflow: hidden;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        color: {COLOR_SLATE};
        margin-bottom: 8px;
    }}
    .rec-card-body .metric-pill {{
        margin-bottom: 10px;
    }}

    /* ---- Contrast guards -------------------------------------------------
       .streamlit/config.toml pins base = "light", but a viewer whose browser
       forces dark mode (or a run that ignores that config) would otherwise get
       Streamlit's dark widgets under this light-canvas CSS: dark navy text on a
       dark background.  These rules state both sides of every pair explicitly. */
    section[data-testid="stSidebar"] {{
        background-color: #FFFFFF !important;
        border-right: 1px solid #E2E8F0;
    }}
    section[data-testid="stSidebar"] * {{
        color: {COLOR_SOICT_NAVY};
    }}
    section[data-testid="stSidebar"] .stRadio label,
    section[data-testid="stSidebar"] .stSelectbox label,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span {{
        color: #1A1A1A;
    }}

    /* Buttons: dark text was being drawn on Streamlit's dark button surface */
    .stButton > button {{
        background-color: #FFFFFF !important;
        color: {COLOR_SOICT_NAVY} !important;
        border: 1px solid {COLOR_SOICT_NAVY} !important;
        font-weight: 600;
    }}
    .stButton > button:hover {{
        background-color: {COLOR_SOICT_NAVY} !important;
        color: #FFFFFF !important;
        border-color: {COLOR_SOICT_NAVY} !important;
    }}

    /* Inputs, selects and expanders */
    .stTextInput input, .stNumberInput input, .stTextArea textarea {{
        background-color: #FFFFFF !important;
        color: #1A1A1A !important;
    }}
    [data-baseweb="select"] > div {{
        background-color: #FFFFFF !important;
        color: #1A1A1A !important;
    }}
    .streamlit-expanderHeader, [data-testid="stExpander"] summary {{
        color: {COLOR_SOICT_NAVY} !important;
    }}

    /* Top toolbar (the "Deploy" strip) */
    header[data-testid="stHeader"] {{
        background-color: #FAFAFA !important;
    }}
    header[data-testid="stHeader"] * {{
        color: {COLOR_SLATE} !important;
    }}
    </style>
    """


# Tạo từ điển cấu hình bố cục (layout) chuẩn hóa cho biểu đồ Plotly với lưới tối giản, phông chữ và chú giải đồng nhất.
def get_soict_plotly_layout(
    title: str = "",
    height: int = 420,
    xaxis_title: str = "",
    yaxis_title: str = "",
    **kwargs: Any,
) -> Dict[str, Any]:
    """Return Wilke & Knaflic compliant clean Plotly layout configuration."""
    x_cfg = dict(
        showgrid=True,
        gridcolor="#EDF2F7",
        gridwidth=1,
        linecolor="#CBD5E0",
        linewidth=1,
        zeroline=False,
    )
    if xaxis_title:
        x_cfg["title"] = xaxis_title

    y_cfg = dict(
        showgrid=True,
        gridcolor="#EDF2F7",
        gridwidth=1,
        linecolor="#CBD5E0",
        linewidth=1,
        zeroline=False,
    )
    if yaxis_title:
        y_cfg["title"] = yaxis_title

    layout = dict(
        title=dict(
            text=f"<b>{title}</b>",
            font=dict(family="sans-serif", size=15, color=COLOR_SOICT_NAVY),
            x=0.02,
            xanchor="left",
        ),
        font=dict(family="sans-serif", size=11, color="#2D3748"),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        height=height,
        margin=dict(l=40, r=30, t=55, b=40),
        xaxis=x_cfg,
        yaxis=y_cfg,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(255,255,255,0.9)",
            bordercolor="#E2E8F0",
            borderwidth=1,
        ),
    )
    layout.update(kwargs)
    return layout

