# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/subsystem2_tag_prestige.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Triển khai Phân hệ 2 phân tích ngữ nghĩa nhãn cộng đồng MovieLens, vẽ Radar cảm xúc 5 khía cạnh và đối chiếu Nghịch lý Danh giá (IMDb, Metascore, Oscar/CPI).
# ==============================================================================

"""Subsystem 2: Tag Semantics, 5-Axis Aspect Sentiment Radar & Prestige Paradox Explorer.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
from .poster_renderer import get_movie_poster_uri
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
# Vẽ biểu đồ Radar cực 5 trục so sánh điểm cảm xúc khán giả của phim với mức chuẩn toàn ngành.
def build_aspect_sentiment_radar(
    movie_title: str,
    aspect_scores: Dict[str, float],
    baseline_scores: Optional[Dict[str, float]] = None,
) -> go.Figure:
    """Build a 5-axis Polar Radar plot showing aspect sentiment."""
    categories = [
        "Kịch bản & Chiều sâu",
        "Kỹ xảo & Hình ảnh",
        "Diễn xuất & Đạo diễn",
        "Âm nhạc & Không khí",
        "Tính Giải trí",
    ]
    display_labels = [
        "Kịch bản &<br>Chiều sâu",
        "Kỹ xảo &<br>Hình ảnh",
        "Diễn xuất &<br>Đạo diễn",
        "Âm nhạc &<br>Không khí",
        "Tính<br>Giải trí",
    ]

    # Close the radar loop
    r_movie = [aspect_scores.get(c, 75.0) for c in categories]
    r_movie.append(r_movie[0])

    if baseline_scores is None:
        baseline_scores = {
            "Kịch bản & Chiều sâu": 65.0,
            "Kỹ xảo & Hình ảnh": 70.0,
            "Diễn xuất & Đạo diễn": 68.0,
            "Âm nhạc & Không khí": 72.0,
            "Tính Giải trí": 74.0,
        }

    r_base = [baseline_scores.get(c, 65.0) for c in categories]
    r_base.append(r_base[0])

    theta = display_labels + [display_labels[0]]

    fig = go.Figure()

    # Baseline trace
    fig.add_trace(
        go.Scatterpolar(
            r=r_base,
            theta=theta,
            fill="toself",
            fillcolor="rgba(93, 109, 126, 0.14)",
            line=dict(color=COLOR_SLATE, dash="dash", width=1.6),
            name="Mức Chuẩn Toàn Ngành",
            hovertemplate="<b>Mức chuẩn</b><br>%{theta}: %{r:.1f}/100<extra></extra>",
        )
    )

    # Movie trace
    fig.add_trace(
        go.Scatterpolar(
            r=r_movie,
            theta=theta,
            fill="toself",
            fillcolor="rgba(16, 44, 87, 0.24)",
            line=dict(color=COLOR_SOICT_NAVY, width=2.8),
            name=f"{movie_title}",
            marker=dict(size=8, color=COLOR_OSCAR_GOLD, line=dict(color=COLOR_SOICT_NAVY, width=1.2)),
            hovertemplate=f"<b>{movie_title}</b><br>%{{theta}}: <b>%{{r:.1f}}/100</b><extra></extra>",
        )
    )

    layout = get_soict_plotly_layout(
        title=f"Radar 5 Trục Cảm Xúc Khán Giả: {movie_title}",
        height=450,
    )
    fig.update_layout(layout)
    fig.update_layout(
        margin=dict(l=78, r=78, t=78, b=72),
        polar=dict(
            domain=dict(x=[0.06, 0.94], y=[0.06, 0.94]),
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                dtick=25,
                showline=False,
                gridcolor="#E2E8F0",
                tickfont=dict(size=9.5, color="#718096"),
            ),
            angularaxis=dict(
                tickfont=dict(size=11, family="sans-serif", color=COLOR_SOICT_NAVY),
                rotation=90,
                direction="clockwise",
                layer="above traces",
            ),
        ),
        legend=dict(
            orientation="h",
            x=0.5,
            y=-0.12,
            xanchor="center",
            yanchor="top",
            bgcolor="rgba(255,255,255,0.92)",
            bordercolor="#E2E8F0",
            borderwidth=1,
            font=dict(size=11),
        ),
    )
    return fig


# Vẽ biểu đồ cột đối chiếu 3 thước đo danh tiếng: Đại chúng (IMDb), Hàn lâm (Metascore) và Giải thưởng (CPI P05).
def build_prestige_paradox_comparison(
    movie_title: str,
    imdb_scaled: float,
    metascore: float,
    cpi_score: Optional[float],
    oscar_wins: int,
    has_evidence: bool = True,
) -> go.Figure:
    """Build a grouped comparison bar comparing Audience (IMDb) vs Critic (Metascore) vs Prestige (CPI)."""
    labels = ["Đại chúng<br>(IMDb / ML)", "Hàn lâm<br>(Metascore)", "Giải thưởng<br>(CPI P05)"]
    cpi_val = cpi_score if (has_evidence and cpi_score is not None) else 50.0
    values = [imdb_scaled, metascore, cpi_val]

    colors = [COLOR_SOICT_NAVY, COLOR_OSCAR_GOLD, COLOR_EMERALD if has_evidence else COLOR_SLATE]

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            width=0.52,
            marker=dict(color=colors, line=dict(color="#1A202C", width=0.8)),
            text=[f"<b>{v:.1f}/100</b>" for v in values],
            textposition="outside",
        )
    )

    title_html = (
        f"Đối Soát Nghịch Lý Phê Bình: {movie_title}"
        "<br><span style='font-size:12px;color:#4A5568;font-weight:normal;'>Đại chúng (IMDb) vs. Hàn lâm (Metascore) vs. Giải thưởng (Oscar/CPI)</span>"
    )
    layout = get_soict_plotly_layout(
        title=title_html,
        height=450,
    )
    fig.update_layout(layout)
    fig.update_layout(
        margin=dict(l=60, r=25, t=82, b=55),
        yaxis=dict(range=[0, 118], title="Điểm số (Thang 100)"),
        showlegend=False,
    )
    return fig


# ---------------------------------------------------------------------------
# Data Synthesis Helper for Live Demo
# ---------------------------------------------------------------------------
_ASPECT_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "Kịch bản & Chiều sâu": (
        "plot", "story", "twist", "thought", "mind", "complex", "script", "writing",
        "philosophical", "psychological", "drama", "deep", "predictable", "cliche", "ending",
    ),
    "Kỹ xảo & Hình ảnh": (
        "visual", "cgi", "3d", "effect", "cinematography", "effects", "vfx", "animation",
        "scenery", "imax", "beautiful", "stunning", "space", "world", "photography",
    ),
    "Diễn xuất & Đạo diễn": (
        "acting", "actor", "actress", "cast", "performance", "director", "nolan", "cameron",
        "coppola", "brando", "dicaprio", "oscars", "oscar", "masterpiece", "brilliant",
    ),
    "Âm nhạc & Không khí": (
        "music", "soundtrack", "score", "zimmer", "atmosphere", "atmospheric", "sound",
        "dark", "tense", "suspense", "emotional", "epic", "haunting",
    ),
    "Tính Giải trí": (
        "action", "fun", "entertaining", "adventure", "thriller", "exciting", "paced",
        "classic", "rewatchable", "boring", "slow", "overrated", "blockbuster",
    ),
}

_POSITIVE_HINTS = (
    "masterpiece", "brilliant", "stunning", "great", "good", "amazing", "best",
    "classic", "oscar", "mind-bending", "visually", "beautiful", "emotional",
    "epic", "smart", "funny", "entertaining", "3d", "cgi", "zimmer", "nolan",
)
_NEGATIVE_HINTS = (
    "boring", "slow", "overrated", "predictable", "weak", "bad", "cliche",
    "convoluted", "disappointing", "shallow", "poor", "terrible", "mediocre",
)


# Phân loại cực tính cảm xúc (Positive/Negative/Neutral) của một nhãn cộng đồng theo từ điển P05 và tập từ khóa dự phòng.
def _classify_tag_sentiment(tag: str, p05_sentiment_map: Dict[str, str]) -> str:
    """Classify tag polarity using P05 reviewed/predicted dictionary with lexical fallback."""
    t_low = tag.strip().lower()
    if t_low in p05_sentiment_map:
        return p05_sentiment_map[t_low]
    if any(tok in t_low for tok in _NEGATIVE_HINTS):
        return "Negative"
    if any(tok in t_low for tok in _POSITIVE_HINTS):
        return "Positive"
    return "Neutral"


# Tổng hợp hồ sơ cảm xúc 5 khía cạnh, danh sách nhãn nổi bật, chỉ số uy tín CPI và nhận định nghịch lý phê bình của một phim từ P05 và Lakehouse.
def get_movie_aspect_sentiment_profile(gw: PlatformDataGateway, movie_key: int) -> Dict[str, Any]:
    """Retrieve real 5-axis aspect sentiment, community tags, and prestige metrics from P05 & Lakehouse."""
    meta = gw.movie_meta.get(movie_key, {})
    p05_rec = gw.p05_prestige_by_key.get(movie_key, {})

    # 1. Real Prestige & Ratings (P05 movie_prestige -> Gold/Silver movie_meta)
    imdb_raw = p05_rec.get("imdb_rating") if p05_rec.get("imdb_rating") is not None else meta.get("imdb_rating")
    b_rating_5 = float(meta.get("bayesian_rating") or 3.53)
    imdb_scaled = round(float(imdb_raw) * 10.0, 1) if imdb_raw is not None and not pd.isna(imdb_raw) else round(b_rating_5 * 20.0, 1)

    metascore_raw = p05_rec.get("metascore") if p05_rec.get("metascore") is not None else meta.get("metascore")
    metascore_val = float(metascore_raw) if metascore_raw is not None and not pd.isna(metascore_raw) else None

    oscar_wins = int(
        p05_rec.get("oscar_wins_used")
        if p05_rec.get("oscar_wins_used") is not None and not pd.isna(p05_rec.get("oscar_wins_used"))
        else (meta.get("awards_count") or 0)
    )
    oscar_noms = int(
        p05_rec.get("oscar_nonwinning_nominations_used")
        if p05_rec.get("oscar_nonwinning_nominations_used") is not None and not pd.isna(p05_rec.get("oscar_nonwinning_nominations_used"))
        else (meta.get("nominations_count") or 0)
    )
    has_evidence = bool(
        p05_rec.get("has_award_evidence")
        or meta.get("is_oscar_winner")
        or oscar_wins > 0
        or oscar_noms > 0
    )

    raw_pi = p05_rec.get("prestige_index")
    is_oscar = bool(meta.get("is_oscar_winner") or (p05_rec.get("oscar_wins_used") or 0) > 0)
    if raw_pi is not None and not pd.isna(raw_pi):
        # Scale P05 log-prestige index (~10..16) cleanly onto [0, 100]
        cpi_score = round(min(max((float(raw_pi) / 16.0) * 100.0, 0.0), 100.0), 1)
    elif has_evidence and is_oscar:
        # Verified Oscar winner: log-scaled prestige on [70, 99]
        cpi_score = round(
            min(70.0 + 4.5 * float(np.log1p(max(oscar_wins, 0))) + 2.5 * float(np.log1p(max(oscar_noms, 0))), 99.0),
            1,
        )
    elif has_evidence:
        # Non-Oscar general OMDb awards (e.g., Teen Choice / Razzie): cap strictly below Oscar prestige
        raw_non_oscar = min(
            15.0 + 7.0 * float(np.log1p(max(oscar_wins, 0))) + 3.5 * float(np.log1p(max(oscar_noms, 0))),
            58.0,
        )
        if metascore_val is not None:
            quality_factor = 0.45 + 0.55 * (min(max(metascore_val, 0.0), 100.0) / 100.0)
            cpi_score = round(raw_non_oscar * quality_factor, 1)
        else:
            cpi_score = round(raw_non_oscar * 0.75, 1)
    else:
        cpi_score = 0.0

    # 2. Real Community Tags & Polarity from P05 / silver_tags
    raw_tags = gw.get_movie_tags_p05(movie_key, limit=15) if hasattr(gw, "get_movie_tags_p05") else []
    max_cnt = max((cnt for _, cnt in raw_tags), default=1)
    top_tags: List[Tuple[str, str, int]] = []
    aspect_buckets: Dict[str, List[float]] = {k: [] for k in _ASPECT_KEYWORDS}

    for tag_str, cnt in raw_tags:
        sentiment = _classify_tag_sentiment(tag_str, getattr(gw, "p05_tag_sentiment", {}))
        weight_pct = int(round(max(30.0, min(99.0, 45.0 + (cnt / max_cnt) * 54.0))))
        if len(top_tags) < 8:
            top_tags.append((tag_str, sentiment, weight_pct))

        polarity_score = 92.0 if sentiment == "Positive" else (38.0 if sentiment == "Negative" else 74.0)
        t_low = tag_str.lower()
        for aspect_name, keywords in _ASPECT_KEYWORDS.items():
            if any(kw in t_low for kw in keywords):
                aspect_buckets[aspect_name].append(polarity_score)

    # 3. 5-Axis Aspect Scores grounded in real tag sentiment + real rating baseline
    base_quality = float(np.clip(imdb_scaled * 0.96, 40.0, 96.0))
    aspects_dict: Dict[str, float] = {}
    for aspect_name, scores in aspect_buckets.items():
        if scores:
            tag_mean = float(np.mean(scores))
            aspects_dict[aspect_name] = round(0.65 * tag_mean + 0.35 * base_quality, 1)
        else:
            aspects_dict[aspect_name] = round(base_quality, 1)

    topic_label = getattr(gw, "p05_topic_by_key", {}).get(movie_key)
    topic_note = f" Chủ đề BERTopic: `{topic_label}`." if topic_label else ""
    if metascore_val is not None and abs(imdb_scaled - metascore_val) >= 12.0:
        paradox_insight = (
            f"Nghịch lý phê bình thực tế: Đại chúng IMDb ({imdb_scaled:.1f}/100) "
            f"chênh lệch {abs(imdb_scaled - metascore_val):.1f} điểm so với giới phê bình Metascore ({metascore_val:.0f}/100).{topic_note}"
        )
    elif has_evidence:
        paradox_insight = (
            f"Phim có bằng chứng giải thưởng ({oscar_wins} giải, {oscar_noms} đề cử; "
            f"CPI = {cpi_score:.1f}/100) với {len(raw_tags)} cụm nhãn cộng đồng P05.{topic_note}"
        )
    elif raw_tags:
        paradox_insight = (
            f"Hồ sơ cộng đồng ghi nhận {len(raw_tags)} nhãn nổi bật từ MovieLens; "
            f"chưa có bằng chứng giải thưởng Oscar chính thức.{topic_note}"
        )
    else:
        paradox_insight = "Phim chưa có đủ nhãn cộng đồng MovieLens hoặc bằng chứng giải thưởng trong tập P05."

    return {
        "title": meta.get("title", "Selected Movie"),
        "aspects": aspects_dict,
        "sentiment_scores": aspects_dict,
        "vfx_pos_pct": aspects_dict["Kỹ xảo & Hình ảnh"],
        "story_pos_pct": aspects_dict["Kịch bản & Chiều sâu"],
        "imdb_scaled": imdb_scaled,
        "metascore": metascore_val if metascore_val is not None else 0.0,
        "metascore_available": metascore_val is not None,
        "cpi_score": cpi_score,
        "oscar_wins": oscar_wins,
        "oscar_noms": oscar_noms,
        "has_evidence": has_evidence,
        "top_tags": top_tags,
        "paradox_insight": paradox_insight,
    }


# ---------------------------------------------------------------------------
# Streamlit View Renderer
# ---------------------------------------------------------------------------
_TAG_STYLES = {
    # sentiment -> (nen, chu, vien, nhan chu thich)
    "Positive": ("#ECFDF5", "#065F46", "#6EE7B7", "T\u00edch c\u1ef1c"),
    "Negative": ("#FEF2F2", "#991B1B", "#FCA5A5", "Ph\u00ea b\u00ecnh / Ti\u00eau c\u1ef1c"),
    "Neutral": ("#EFF6FF", COLOR_SOICT_NAVY, "#BFDBFE", "M\u00f4 t\u1ea3 trung t\u00ednh"),
}


# Tạo đoạn HTML chú giải cỡ chữ và bảng màu cảm xúc khớp trực tiếp với kiểu hiển thị của đám mây nhãn.
def _tag_legend_html() -> str:
    """Chu thich dung chinh mau cua the, nen khong bao gio lech voi the that."""
    items = ""
    for key in ("Positive", "Negative", "Neutral"):
        bg, fg, border, label = _TAG_STYLES[key]
        items += (
            f"<span style='display:inline-flex; align-items:center; gap:6px;'>"
            f"<span style='width:13px; height:13px; border-radius:50%; background:{bg}; "
            f"border:1.5px solid {border}; display:inline-block;'></span>"
            f"<span style='color:{fg}; font-weight:600;'>{label}</span></span>"
        )
    return (
        "<div style='margin:2px 0 10px 0; font-size:0.84rem; color:#5D6D7E;'>"
        # dong 1: y nghia co chu
        "<div style='display:flex; align-items:center; gap:6px; margin-bottom:6px;'>"
        "<span style='font-size:0.72rem; font-weight:700;'>A</span>"
        "<span style='font-size:1.05rem; font-weight:700;'>A</span>"
        "<span>c\u1ee1 ch\u1eef = m\u1ee9c \u0111\u1ed9 ph\u1ed5 bi\u1ebfn</span>"
        "</div>"
        # dong 2: bang mau
        "<div style='display:flex; flex-wrap:wrap; align-items:center; gap:6px 16px;'>"
        + items
        + "</div></div>"
    )


# [P10-SUB2-TAG-PRESTIGE] Phân hệ 2 (Nhãn cộng đồng & Uy tín): radar cảm xúc 5 khía cạnh + đối chiếu IMDb/Metascore/Oscar CPI
def render_subsystem2_view(gw: PlatformDataGateway, default_movie: Optional[str] = None) -> None:
    """Render Subsystem 2: Tag Semantics & Cinematic Prestige Radar."""
    st.markdown("""
    <div class="subsystem-card">
        <h3>Phân Hệ 2: Tag Semantics & Cinematic Prestige Radar</h3>
        <p>Khai phá 2 triệu nhãn MovieLens, phân rã cảm xúc trên <b>Radar 5 trục</b> và đối soát tam giác danh tiếng: <b>IMDb vs. Metascore vs. Oscar & CPI</b>.</p>
    </div>
    """, unsafe_allow_html=True)

    # Quick selection buttons (backed by session_state so button clicks update the search box cleanly)
    st.markdown("<b>Kịch bản Live Demo 2 (Đối soát Nghịch lý Phê bình):</b>", unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)

    default_text = default_movie or "Avatar (2009)"
    if "sub2_search_q" not in st.session_state or st.session_state.get("sub2_last_default") != default_movie:
        st.session_state["sub2_search_q"] = default_text
        st.session_state["sub2_last_default"] = default_movie

    quick_clicked_key: Optional[int] = None
    if col1.button("Avatar (2009) [Kỹ xảo vs Kịch bản]", use_container_width=True):
        st.session_state["sub2_search_q"] = "Avatar (2009)"
        quick_clicked_key = 19995
    if col2.button("Inception (2010)", use_container_width=True):
        st.session_state["sub2_search_q"] = "Inception (2010)"
        quick_clicked_key = 27205
    if col3.button("The Godfather (1972)", use_container_width=True):
        st.session_state["sub2_search_q"] = "The Godfather (1972)"
        quick_clicked_key = 238
    if col4.button("Interstellar (2014)", use_container_width=True):
        st.session_state["sub2_search_q"] = "Interstellar (2014)"
        quick_clicked_key = 157336

    # Search box synced with quick buttons
    search_q = st.text_input("Hoặc chọn phim bất kỳ để soi chiếu nhãn cảm xúc:", key="sub2_search_q")
    if quick_clicked_key is not None:
        selected_movie_key = quick_clicked_key
    else:
        resolved_key = gw.resolve_movie(search_q)
        selected_movie_key = resolved_key if resolved_key is not None else 19995

    movie_meta = gw.movie_meta.get(selected_movie_key, {})
    profile = get_movie_aspect_sentiment_profile(gw, selected_movie_key)

    st.markdown("---")
    header_col1, header_col2, header_col3, header_col4 = st.columns(4)
    with header_col1:
        st.metric("Tác Phẩm", movie_meta.get("title", "N/A"), f"{movie_meta.get('release_year', 'N/A')}")
    with header_col2:
        st.metric("Điểm IMDb", f"{profile['imdb_scaled']/10:.1f} / 10", f"Thang 100: {profile['imdb_scaled']:.0f}")
    with header_col3:
        meta_txt = f"{profile['metascore']:.0f} / 100" if profile.get("metascore_available", True) else "N/A"
        st.metric("Điểm Metascore", meta_txt, "Hàn lâm")
    with header_col4:
        st.metric("Giải Thưởng", f"{profile['oscar_wins']} giải", f"{profile.get('oscar_noms', 0)} đề cử")

    # Visualizations layout
    viz_col1, viz_col2 = st.columns([1, 1])

    with viz_col1:
        fig_radar = build_aspect_sentiment_radar(
            movie_title=movie_meta.get("title", ""),
            aspect_scores=profile["aspects"],
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    with viz_col2:
        fig_paradox = build_prestige_paradox_comparison(
            movie_title=movie_meta.get("title", ""),
            imdb_scaled=profile["imdb_scaled"],
            metascore=profile["metascore"],
            cpi_score=profile["cpi_score"],
            oscar_wins=profile["oscar_wins"],
            has_evidence=profile["has_evidence"],
        )
        st.plotly_chart(fig_paradox, use_container_width=True)

    # Tag Cloud & Insight Card
    st.markdown("---")
    tag_col1, tag_col2 = st.columns([3, 2])

    with tag_col1:
        st.markdown("#### Đám Mây Nhãn Ngữ Nghĩa Cộng Đồng (P05 MovieLens Tags)")
        if profile["top_tags"]:
            st.markdown(_tag_legend_html(), unsafe_allow_html=True)
            tag_html = (
                "<div style='display:flex; flex-wrap:wrap; align-items:center; gap:10px; "
                "background:#FFFFFF; border:1px solid #E2E8F0; border-radius:10px; padding:16px 18px;'>"
            )
            for tag, sentiment, score in profile["top_tags"]:
                bg, fg, border, _ = _TAG_STYLES.get(
                    sentiment, _TAG_STYLES["Neutral"]
                )
                font_rem = round(0.82 + max(0.0, min(1.0, (score - 45.0) / 55.0)) * 0.42, 2)
                tag_html += (
                    f"<span style='display:inline-block; background:{bg}; color:{fg}; "
                    f"border:1.2px solid {border}; border-radius:20px; padding:5px 13px; "
                    f"font-size:{font_rem}rem; font-weight:600; line-height:1.2;'>"
                    f"{tag} <span style='opacity:0.75; font-size:0.8em;'>({score}%)</span></span>"
                )
            tag_html += "</div>"
            st.markdown(tag_html, unsafe_allow_html=True)
        else:
            st.info("Phim này chưa có nhãn cộng đồng MovieLens trong tập dữ liệu P05.")

    with tag_col2:
        st.markdown("#### Phát Hiện Nghịch Lý Phê Bình (Insight 3)")
        st.info(profile["paradox_insight"])
        if profile["has_evidence"]:
            st.success(f"**Bằng chứng giải thưởng:** Chỉ số Uy tín CPI = **{profile['cpi_score']:.1f}/100** (Dữ liệu xác thực từ OMDb & Wikipedia Oscars).")
        else:
            st.warning("Phim chưa có bằng chứng giải thưởng chính thức (CPI được xử lý an toàn theo hợp đồng dữ liệu P05).")


# Backward compatibility aliases
build_5axis_polar_radar = build_aspect_sentiment_radar
compute_aspect_sentiments = get_movie_aspect_sentiment_profile
render_subsystem2_tag_prestige = render_subsystem2_view

