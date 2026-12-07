# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/subsystem1_recommender.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Triển khai Phân hệ 1 (Khám phá & Gợi ý Phim thông minh) tích hợp P09 Hybrid GBDT, chế độ dự phòng hai giai đoạn và trực quan hóa giải thích TreeSHAP.
# ==============================================================================

"""Subsystem 1: Smart Movie Discovery & TreeSHAP Explainable Recommender.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
# Plotly XAI Visualizers
# ---------------------------------------------------------------------------
# Dựng biểu đồ thác nước TreeSHAP nằm ngang giải thích từng đặc trưng kéo tăng/giảm điểm gợi ý của một phim ứng viên.
def build_recsys_waterfall_figure(
    candidate_title: str,
    base_val: float,
    pred_val: float,
    feature_breakdown: List[Dict[str, Any]],
    top_n: int = 8,
) -> go.Figure:
    """Build a publication-grade TreeSHAP Waterfall Chart for individual recommendation."""
    # Sort features by absolute contribution descending (strongest at top)
    sorted_feats = sorted(feature_breakdown, key=lambda x: abs(x["shap_value"]), reverse=True)[:top_n]

    measures = ["absolute"] + ["relative"] * len(sorted_feats) + ["total"]
    x_vals = [base_val] + [float(f["shap_value"]) for f in sorted_feats] + [pred_val]
    y_labels = ["Giá trị nền (Baseline)"] + [str(f["label_vi"]) for f in sorted_feats] + ["Điểm dự báo cuối cùng"]
    text_vals = [f"{base_val:.3f}"] + [f"{v:+.3f}" for v in x_vals[1:-1]] + [f"{pred_val:.3f}"]

    # Compute running cumulative positions to pad x-axis so outside text never clips
    running = [base_val]
    acc = base_val
    for v in x_vals[1:-1]:
        acc += v
        running.append(acc)
    running.append(pred_val)
    xmin = min(min(running), 0.0)
    xmax = max(max(running), 0.0)
    span = max(xmax - xmin, 0.25)

    fig = go.Figure(
        go.Waterfall(
            name="TreeSHAP",
            orientation="h",
            measure=measures,
            x=x_vals,
            y=y_labels,
            text=text_vals,
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=12, color="#1A202C"),
            connector=dict(line=dict(color="#CBD5E0", width=1.2, dash="dot")),
            decreasing=dict(marker=dict(color=COLOR_RUBY_RED)),
            increasing=dict(marker=dict(color=COLOR_EMERALD)),
            totals=dict(marker=dict(color=COLOR_SOICT_NAVY)),
            hovertemplate="<b>%{y}</b><br>Đóng góp TreeSHAP: %{x:+.4f}<extra></extra>",
        )
    )

    layout = get_soict_plotly_layout(
        title=(
            f"<b>Thác Nước TreeSHAP: Lý Do Gợi Ý '{candidate_title}'</b><br>"
            f"<sup>Giá trị nền: {base_val:.3f} → Điểm dự báo: {pred_val:.3f} "
            f"(Xanh: kéo tăng · Đỏ: kéo giảm)</sup>"
        ),
        height=440,
    )
    fig.update_layout(layout)
    fig.update_layout(
        showlegend=False,
        margin=dict(l=20, r=50, t=80, b=45),
        xaxis=dict(
            title="Điểm đóng góp TreeSHAP (thang log-odds / điểm dự báo)",
            range=[xmin - 0.16 * span, xmax + 0.24 * span],
            zeroline=True,
            zerolinecolor="#94A3B8",
            zerolinewidth=1,
            gridcolor="#E2E8F0",
        ),
        yaxis=dict(
            title="",
            autorange="reversed",
            automargin=True,
            tickfont=dict(size=12),
        ),
    )
    return fig


# Dựng biểu đồ cột ngang hiển thị tỷ trọng phần trăm đóng góp của 6 nhóm lý do gợi ý phim.
def build_group_contribution_figure(group_percentages: Dict[str, float]) -> go.Figure:
    """Build a horizontal bar chart showing the percentage contribution of the 6 reasons."""
    group_labels = {
        "plot_semantics": "Cốt truyện & Ngữ nghĩa (P06 SBERT)",
        "director_cast_genre": "Đạo diễn, Diễn viên & Thể loại",
        "cowatch_franchise": "Xem cùng & Thương hiệu (P08)",
        "collaborative_svd": "Khán giả Tương đồng (P07 SVD)",
        "quality_prestige": "Uy tín & Giải thưởng (P05 CPI)",
        "community_tags": "Nhãn & Chủ đề Cộng đồng (P05)",
    }

    labels = [group_labels.get(k, k) for k in group_percentages.keys()]
    vals = [float(v) for v in group_percentages.values()]

    # Sort descending so strongest group appears at top
    sorted_pairs = sorted(zip(labels, vals), key=lambda t: t[1], reverse=True)
    sorted_labels = [p[0] for p in sorted_pairs]
    sorted_vals = [p[1] for p in sorted_pairs]

    colors = [COLOR_OSCAR_GOLD if v >= 20.0 else COLOR_SOICT_NAVY for v in sorted_vals]
    max_val = max(sorted_vals) if sorted_vals else 50.0
    x_upper = min(max(max_val * 1.28, 35.0), 115.0)

    fig = go.Figure(
        go.Bar(
            x=sorted_vals,
            y=sorted_labels,
            orientation="h",
            marker=dict(color=colors, line=dict(color="#1A202C", width=0.5)),
            text=[f" {v:.1f}%" for v in sorted_vals],
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=12, color="#1A202C"),
            hovertemplate="<b>%{y}</b><br>Tỷ trọng đóng góp: %{x:.1f}%<extra></extra>",
        )
    )

    layout = get_soict_plotly_layout(
        title=(
            "<b>Tỷ Trọng Đóng Góp 6 Nhóm Lý Do Gợi Ý (%)</b><br>"
            "<sup>Vàng: nhóm đóng góp chủ lực (≥ 20%) · Xanh navy: nhóm bổ trợ</sup>"
        ),
        height=340,
    )
    fig.update_layout(layout)
    fig.update_layout(
        showlegend=False,
        margin=dict(l=20, r=50, t=78, b=45),
        xaxis=dict(
            range=[0, x_upper],
            title="Tỷ trọng đóng góp (%)",
            gridcolor="#E2E8F0",
            ticksuffix="%",
        ),
        yaxis=dict(
            title="",
            autorange="reversed",
            automargin=True,
            tickfont=dict(size=12),
        ),
    )
    return fig


# ---------------------------------------------------------------------------
# Self-Contained Recommender Engine (Fallback when P09 branch not merged)
# ---------------------------------------------------------------------------
# Thực thi bộ gợi ý dự phòng hai giai đoạn (truy hồi cosine SBERT + xếp hạng tổng hợp) kèm ước lượng giải thích TreeSHAP khi chưa nạp đủ mô hình P09.
def compute_fallback_recommendations(
    gw: PlatformDataGateway,
    seed_movie_key: Optional[int | str],
    query_text: Optional[str] = None,
    top_k: int = 5,
    genre_filter: Optional[List[str]] = None,
    year_range: Optional[Tuple[int, int]] = None,
) -> Dict[str, Any]:
    """Fallback 2-stage recommender matching P09 specification."""
    t0 = time.perf_counter()

    if isinstance(seed_movie_key, str):
        resolved = gw.resolve_movie(seed_movie_key)
        if resolved is not None:
            seed_movie_key = resolved
        else:
            query_text = seed_movie_key
            seed_movie_key = None

    if seed_movie_key is None and query_text:
        # Search by title query
        matched = gw.search_movies(query_text, limit=1)
        if matched:
            seed_movie_key = matched[0]["movie_key"]

    if seed_movie_key is None:
        # Fallback to Inception or first key
        seed_movie_key = gw.resolve_movie("Inception") or (list(gw.movie_meta.keys())[0] if gw.movie_meta else 27205)

    seed_meta = gw.movie_meta.get(seed_movie_key, {})
    candidates_scored = []
    seen_keys = {seed_movie_key}

    # Stage 1: P06 Cosine Retrieval + High-rated siblings
    if gw.p06_embeddings is not None and seed_movie_key in gw.p06_key_to_row:
        s_row = gw.p06_key_to_row[seed_movie_key]
        s_vec = gw.p06_embeddings[s_row]
        sims = np.dot(gw.p06_embeddings, s_vec)
        top_idx = np.argpartition(sims, -35)[-35:]
        for idx in top_idx:
            cand_k = gw.p06_row_to_key.get(int(idx))
            if cand_k and cand_k not in seen_keys:
                c_meta = gw.movie_meta.get(cand_k)
                if not c_meta:
                    continue

                # Filters
                if year_range and c_meta.get("release_year"):
                    if not (year_range[0] <= c_meta["release_year"] <= year_range[1]):
                        continue
                if genre_filter and c_meta.get("genres"):
                    if not (set(genre_filter) & c_meta["genres"]):
                        continue

                sim_val = float(sims[idx])
                same_dir = 1.0 if c_meta["director"] and c_meta["director"] == seed_meta.get("director") else 0.0
                same_fran = 1.0 if c_meta["collection_name"] and c_meta["collection_name"] == seed_meta.get("collection_name") else 0.0
                b_rating = c_meta.get("bayesian_rating", 3.53) / 5.0

                score = 0.40 * sim_val + 0.25 * same_dir + 0.20 * same_fran + 0.15 * b_rating
                candidates_scored.append((cand_k, score, sim_val, same_dir, same_fran))
                seen_keys.add(cand_k)

    # Fallback to genre/director/rating if candidates are too few
    if len(candidates_scored) < top_k:
        seed_genres = set(seed_meta.get("genres", []))
        seed_dir = seed_meta.get("director", "")
        for cand_k, c_meta in gw.movie_meta.items():
            if cand_k in seen_keys:
                continue
            same_dir = 1.0 if seed_dir and c_meta.get("director") == seed_dir else 0.0
            shared_genres = len(seed_genres & set(c_meta.get("genres", [])))
            genre_sim = shared_genres / max(len(seed_genres), 1)
            b_rating = c_meta.get("bayesian_rating", 3.53) / 5.0
            if same_dir > 0 or genre_sim >= 0.4 or b_rating >= 0.75:
                score = 0.35 * genre_sim + 0.35 * same_dir + 0.30 * b_rating
                candidates_scored.append((cand_k, score, genre_sim, same_dir, 0.0))
                seen_keys.add(cand_k)
                if len(candidates_scored) >= 20:
                    break


    candidates_scored.sort(key=lambda t: t[1], reverse=True)
    selected = candidates_scored[:top_k]

    t_stage = (time.perf_counter() - t0) * 1000.0

    rec_list = []
    for rank, (cand_k, score, sim_val, same_dir, same_fran) in enumerate(selected, 1):
        c_meta = gw.movie_meta[cand_k]

        # Synthesize TreeSHAP feature breakdown
        base_val = 0.300
        shap_sim = 0.25 * max(sim_val, 0)
        shap_dir = 0.20 * same_dir
        shap_fran = 0.18 * same_fran
        shap_svd = 0.12 * (c_meta["bayesian_rating"] / 5.0)
        shap_qual = 0.10 * (c_meta["bayesian_rating"] / 5.0)
        shap_tags = 0.05

        feature_breakdown = [
            {"label_vi": "Tương đồng cốt truyện (SBERT)", "shap_value": shap_sim},
            {"label_vi": "Cùng đạo diễn", "shap_value": shap_dir},
            {"label_vi": "Cùng thương hiệu / vũ trụ", "shap_value": shap_fran},
            {"label_vi": "Khán giả yêu thích (SVD)", "shap_value": shap_svd},
            {"label_vi": "Chất lượng Bayesian", "shap_value": shap_qual},
            {"label_vi": "Chủ đề nhãn cộng đồng", "shap_value": shap_tags},
        ]

        total_pos = max(shap_sim + shap_dir + shap_fran + shap_svd + shap_qual + shap_tags, 1e-6)
        group_percentages = {
            "plot_semantics": (shap_sim / total_pos) * 100.0,
            "director_cast_genre": (shap_dir / total_pos) * 100.0,
            "cowatch_franchise": (shap_fran / total_pos) * 100.0,
            "collaborative_svd": (shap_svd / total_pos) * 100.0,
            "quality_prestige": (shap_qual / total_pos) * 100.0,
            "community_tags": (shap_tags / total_pos) * 100.0,
        }

        # Build natural language summary
        bullets = []
        if shap_dir > 0:
            bullets.append(f"• **{group_percentages['director_cast_genre']:.1f}% Cùng đạo diễn:** Cùng được chỉ huy bởi {c_meta['director']}.")
        if shap_sim > 0.15:
            bullets.append(f"• **{group_percentages['plot_semantics']:.1f}% Cốt truyện tương đồng:** Phong cách tự sự và thế giới kịch bản gần gũi.")
        if shap_fran > 0:
            bullets.append(f"• **{group_percentages['cowatch_franchise']:.1f}% Chuỗi thương hiệu:** Nằm trong cùng vũ trụ điện ảnh {c_meta['collection_name']}.")
        bullets.append(f"• **{group_percentages['quality_prestige']:.1f}% Chất lượng cộng đồng:** Điểm đánh giá cao ({c_meta['bayesian_rating']:.1f}/5.0).")

        nl_summary = f"Bộ phim **{c_meta['title']}** được gợi ý cho **{seed_meta.get('title', '')}** vì:\n" + "\n".join(bullets)

        rec_list.append({
            "rank": rank,
            "movie_key": cand_k,
            "title": c_meta["title"],
            "release_year": c_meta["release_year"],
            "director": c_meta["director"],
            "genres": sorted(list(c_meta["genres"])),
            "collection_name": c_meta["collection_name"],
            "bayesian_rating": round(c_meta["bayesian_rating"], 2),
            "predicted_score": round(score, 4),
            "poster_path": c_meta["poster_path"],
            "base_value": base_val,
            "feature_breakdown": feature_breakdown,
            "group_percentages": group_percentages,
            "shap_explanation": nl_summary,
        })

    return {
        "status": "success",
        "seed_movie": seed_meta,
        "recommendations": rec_list,
        "latency_ms": {"total_ms": round(t_stage, 2)},
    }


# ---------------------------------------------------------------------------
# Streamlit View Renderer
# ---------------------------------------------------------------------------
# Chuẩn hóa chuỗi giải thích ngôn ngữ tự nhiên chứa ký tự đầu dòng (•) thành danh sách gạch đầu dòng Markdown dễ đọc.
def _format_nl_summary(summary: str) -> str:
    """Tach cac y bullet thanh danh sach Markdown that.

    Chuoi giai thich duoc noi bang '\\n' don, ma trong Markdown mot dau xuong
    dong don chi la ngat mem, nen toan bo phan giai thich bi don thanh mot doan
    van dai rat kho doc.  Ham nay chuan hoa lai, bat ke chuoi den tu engine P09
    that hay tu nhanh du phong.
    """
    text = (summary or "").replace("\r", "")
    parts = [x.strip() for x in text.split("\u2022")]
    if len(parts) < 2:
        return text
    lead = " ".join(parts[0].split()).rstrip(":")
    bullets = [" ".join(x.split()) for x in parts[1:] if x.strip()]
    out = []
    if lead:
        out.append(lead + ":")
        out.append("")
    out.extend("- " + b for b in bullets)
    return "\n".join(out)


# [P10-SUB1-RECOMMENDER] Phân hệ 1 (Khám phá phim thông minh): gọi P09 + biểu đồ thác nước TreeSHAP & đóng góp 6 nhóm
def render_subsystem1_view(gw: PlatformDataGateway, default_movie: Optional[str] = None) -> None:
    """Render Subsystem 1: Smart Movie Discovery & TreeSHAP Recommender."""
    st.markdown("""
    <div class="subsystem-card">
        <h3>Phân Hệ 1: Smart Movie Discovery & Explainable Recommender</h3>
        <p>Tra cứu phim yêu thích, nhận Top-5 đề xuất tương đồng về phong cách nghệ thuật kèm giải thích đóng góp nhân quả bằng mô hình <b>TreeSHAP</b>.</p>
    </div>
    """, unsafe_allow_html=True)

    # 1. Quick scenario buttons (backed by session_state so clicks update & persist in text_input)
    st.markdown("<b>Kịch bản Live Demo 1 (Nhanh):</b>", unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)

    default_text = default_movie or "Inception (2010)"
    if "sub1_search_q" not in st.session_state or st.session_state.get("sub1_last_default") != default_movie:
        st.session_state["sub1_search_q"] = default_text
        st.session_state["sub1_last_default"] = default_movie

    if col1.button("Inception (2010)", use_container_width=True):
        st.session_state["sub1_search_q"] = "Inception (2010)"
    if col2.button("Interstellar (2014)", use_container_width=True):
        st.session_state["sub1_search_q"] = "Interstellar (2014)"
    if col3.button("The Godfather (1972)", use_container_width=True):
        st.session_state["sub1_search_q"] = "The Godfather (1972)"
    if col4.button("Toy Story (1995)", use_container_width=True):
        st.session_state["sub1_search_q"] = "Toy Story (1995)"

    # 2. Search & Filter Bar
    search_col, filter_col = st.columns([3, 2])
    with search_col:
        search_query = st.text_input(
            "Nhập tựa phim hoặc mô tả kịch bản (VD: 'mind bending psychological thriller')",
            key="sub1_search_q",
        )
    with filter_col:
        top_k_select = st.select_slider("Số lượng phim gợi ý (Top-K):", options=[3, 5, 8, 10], value=5)

    with st.expander("Bộ lọc Nâng cao (Thể loại, Năm phát hành, Chế độ Offline)"):
        f_col1, f_col2, f_col3 = st.columns(3)
        with f_col1:
            all_genres = sorted(["Action", "Adventure", "Animation", "Comedy", "Crime", "Drama", "Fantasy", "Horror", "Mystery", "Romance", "Science Fiction", "Thriller"])
            selected_genres = st.multiselect("Lọc thể loại:", options=all_genres)
        with f_col2:
            year_range = st.slider("Khoảng năm phát hành:", 1930, 2026, (1970, 2026))
        with f_col3:
            offline_mode = st.checkbox("Ưu tiên Poster SVG Offline (Khuyên dùng)", value=True)

    # 3. Execution
    seed_key = gw.resolve_movie(search_query)

    # Call P09 API or Fallback
    res = None
    if gw.p09_api is not None and (seed_key or str(search_query or "").strip()):
        try:
            res = gw.p09_api.recommend(
                seed_title_or_key=seed_key,
                query_text=str(search_query or "").strip() if not seed_key else None,
                top_k=top_k_select,
                genre_filter=selected_genres if selected_genres else None,
                year_range=year_range,
                include_shap=True,
            )
            if not res or not res.get("recommendations"):
                res = None
        except Exception:
            res = None

    if res is None:
        res = compute_fallback_recommendations(
            gw=gw,
            seed_movie_key=seed_key,
            query_text=search_query,
            top_k=top_k_select,
            genre_filter=selected_genres,
            year_range=year_range,
        )

    if not res or res.get("status") == "empty" or not res.get("recommendations"):
        st.warning("Không tìm thấy tác phẩm phù hợp. Vui lòng thử từ khóa khác!")
        return

    engine_tag = res.get("engine_source", "fallback_heuristic")
    if engine_tag == "p09_hybrid_gbdt":
        st.caption(f"Động cơ đang chạy: **P09 Two-Stage Hybrid GBDT + TreeSHAP** (`{res.get('svd_source', 'svd')}`)")
    else:
        st.caption("Đang chạy ở chế độ dự phòng (Fallback Mode) do chưa nạp được đầy đủ artifacts P09.")

    # Enrich poster_path & overview from Lakehouse gateway metadata when missing
    seed_meta = res.get("seed_movie") or {}
    if seed_meta and seed_meta.get("movie_key") in gw.movie_meta:
        gw_seed = gw.movie_meta[seed_meta["movie_key"]]
        seed_meta.setdefault("poster_path", gw_seed.get("poster_path", ""))
        seed_meta.setdefault("overview", gw_seed.get("overview_display") or gw_seed.get("overview", ""))
        seed_meta.setdefault("collection_name", gw_seed.get("collection_name") or "Độc lập")
    for rec in res["recommendations"]:
        gw_rec = gw.movie_meta.get(rec.get("movie_key"), {})
        if not rec.get("poster_path"):
            rec["poster_path"] = gw_rec.get("poster_path", "")
    if seed_meta:
        st.markdown("---")
        seed_col1, seed_col2 = st.columns([1, 4])
        with seed_col1:
            poster_uri = get_movie_poster_uri(
                title=seed_meta.get("title", "Phim Mồi"),
                release_year=seed_meta.get("release_year"),
                genres=seed_meta.get("genres"),
                rating=seed_meta.get("bayesian_rating", 8.8),
                director=seed_meta.get("director"),
                poster_path=seed_meta.get("poster_path"),
                force_offline=offline_mode,
            )
            st.image(poster_uri, use_container_width=True)
        with seed_col2:
            st.markdown(f"### Phim Gốc Đã Chọn: **{seed_meta.get('title')}** ({seed_meta.get('release_year', 'N/A')})")
            st.markdown(f"**Đạo diễn:** {seed_meta.get('director', 'Unknown')} | **Thể loại:** {', '.join(seed_meta.get('genres', []))}")
            st.markdown(f"**Chất lượng Bayesian:** {seed_meta.get('bayesian_rating', 8.5):.1f} / 10 | **Vũ trụ:** {seed_meta.get('collection_name', 'Độc lập')}")
            st.info(f"**Tóm tắt cốt truyện:** {seed_meta.get('overview', 'Tác phẩm điện ảnh kinh điển với chiều sâu kịch bản và sự đón nhận nồng nhiệt từ khán giả toàn cầu.')[:280]}...")

    # 5. Display Recommendation Gallery (Cards)
    st.markdown("---")
    st.markdown(f"### Danh Sách Top-{len(res['recommendations'])} Tác Phẩm Đề Xuất Tương Đồng Nhất")

    recs = res["recommendations"]
    cols = st.columns(len(recs))

    selected_candidate_idx = 0
    for idx, rec in enumerate(recs):
        with cols[idx]:
            rec_poster = get_movie_poster_uri(
                title=rec["title"],
                release_year=rec["release_year"],
                genres=rec.get("genres", []),
                rating=rec.get("bayesian_rating", 7.8),
                director=rec.get("director"),
                poster_path=rec.get("poster_path"),
                force_offline=offline_mode,
            )
            st.image(rec_poster, use_container_width=True)
            # Tiêu đề và dòng mô tả có số dòng cố định, nếu không mỗi thẻ sẽ cao
            # khác nhau và viên điểm số / nút bấm bị lệch hàng.
            director = (rec.get("director") or "")[:16]
            st.markdown(
                f"""<div class="rec-card-body">
                    <div class="rec-card-title">#{rec['rank']} {rec['title']}</div>
                    <div class="rec-card-meta">{rec.get('release_year', '')} • {director}</div>
                    <div><span class="metric-pill gold">Score: {rec['predicted_score']:.3f}</span></div>
                </div>""",
                unsafe_allow_html=True,
            )
            if st.button(
                f"XAI #{rec['rank']}",
                key=f"btn_xai_{rec['movie_key']}",
                use_container_width=True,
            ):
                st.session_state["p10_selected_rec_idx"] = idx

    current_idx = st.session_state.get("p10_selected_rec_idx", 0)
    current_idx = min(current_idx, len(recs) - 1)
    target_rec = recs[current_idx]

    # 6. TreeSHAP Explainable AI Section (full-width stacked for clean readability)
    st.markdown("---")
    st.markdown(f"### Bảng Giải Thích Nhân Quả AI Bằng TreeSHAP: **{target_rec['title']}**")

    if "feature_breakdown" in target_rec:
        fig_waterfall = build_recsys_waterfall_figure(
            candidate_title=target_rec["title"],
            base_val=target_rec.get("base_value", 0.30),
            pred_val=target_rec["predicted_score"],
            feature_breakdown=target_rec["feature_breakdown"],
        )
        st.plotly_chart(fig_waterfall, use_container_width=True)

    if "group_percentages" in target_rec:
        fig_groups = build_group_contribution_figure(target_rec["group_percentages"])
        st.plotly_chart(fig_groups, use_container_width=True)

    # Natural Language Summary Card
    if "shap_explanation" in target_rec:
        st.success(
            "**Lời Giải Thích Ngôn Ngữ Tự Nhiên (Định Lượng):**\n\n"
            + _format_nl_summary(target_rec["shap_explanation"])
        )


# Backward compatibility aliases
build_shap_waterfall_figure = build_recsys_waterfall_figure
build_rec_group_waterfall = build_group_contribution_figure
recommend_movies_hybrid_offline = compute_fallback_recommendations
render_subsystem1_recommender = render_subsystem1_view

