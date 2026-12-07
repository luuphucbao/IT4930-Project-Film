# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/subsystem3_box_office_simulator.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Triển khai Phân hệ 3 (Dự báo Phòng vé & Studio Simulator) kết nối mô hình P04, đồng hồ xác suất bom tấn, đường cong độ nhạy ngân sách-ROI và thác nước TreeSHAP.
# ==============================================================================

"""Subsystem 3: Box Office Predictor & Studio Simulator (Live Demo 3).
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
# Dựng biểu đồ đồng hồ đo (Gauge) hiển thị xác suất phim trở thành bom tấn toàn cầu theo thang phần trăm.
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
            ),
        )
    )

    layout = get_soict_plotly_layout(title="Xác Suất Trở Thành Bom Tấn Toàn Cầu (%)", height=240)
    fig.update_layout(layout)
    fig.update_layout(margin=dict(l=25, r=25, t=45, b=20))
    return fig


_P04_FEATURE_LABELS_VI: Dict[str, str] = {
    "release_month_cos": "Mùa phát hành (chu kỳ tháng cos)",
    "release_month_sin": "Mùa phát hành (chu kỳ tháng sin)",
    "release_month": "Tháng phát hành",
    "is_summer_release": "Phát hành mùa Hè",
    "is_holiday_release": "Phát hành mùa Lễ",
    "budget_log1p": "Quy mô ngân sách (log)",
    "budget_real_log1p": "Ngân sách quy đổi lạm phát (log)",
    "budget_usd": "Ngân sách sản xuất",
    "budget_per_minute": "Ngân sách / phút phim",
    "year": "Năm phát hành",
    "release_year": "Năm phát hành",
    "runtime_minutes": "Thời lượng phim",
    "runtime_min": "Thời lượng phim",
    "genre_count": "Số thể loại kết hợp",
    "cast_count": "Quy mô dàn diễn viên",
    "director_count": "Số lượng đạo diễn",
    "lead_cast_count": "Số diễn viên chính",
    "franchise_known": "Thuộc chuỗi Franchise",
    "has_collection": "Thuộc chuỗi phim",
    "competition_density_snapshot": "Mật độ cạnh tranh cùng kỳ",
    "star_power_snapshot": "Sức hút ngôi sao",
    "director_power_snapshot": "Uy tín đạo diễn",
    "cpi_multiplier": "Hệ số lạm phát CPI",
    "cpi_deflator_log": "Hệ số giảm phát CPI (log)",
    "missingindicator_genre_count": "Cờ dữ liệu thể loại (sparse)",
    "mpaa_missing": "Cờ khuyết độ tuổi MPAA",
    "is_us_production": "Sản xuất tại Mỹ",
    "is_major_studio": "Hãng phim lớn (Major Studio)",
}


# Chuyển đổi tên đặc trưng kỹ thuật từ mô hình P04 (gồm tiền tố ColumnTransformer và cờ khuyết) sang nhãn tiếng Việt dễ hiểu.
def _format_p04_feature_vi(raw_name: str) -> str:
    """Convert raw P04 model feature names into readable Vietnamese labels."""
    clean = str(raw_name or "").strip()
    if clean in _P04_FEATURE_LABELS_VI:
        return _P04_FEATURE_LABELS_VI[clean]
    # Handle sklearn ColumnTransformer prefixes like num__, cat__, genre_...
    short = clean.split("__", 1)[-1]
    if short in _P04_FEATURE_LABELS_VI:
        return _P04_FEATURE_LABELS_VI[short]
    if short.startswith("missingindicator_"):
        inner = short.split("missingindicator_", 1)[-1]
        inner_vi = _P04_FEATURE_LABELS_VI.get(inner, inner.replace("_", " "))
        return f"Cờ khuyết: {inner_vi}"
    if short.startswith("primary_genre_") or short.startswith("genre_"):
        g_name = short.split("_", 2)[-1] if short.startswith("primary_genre_") else short.split("_", 1)[-1]
        return f"Thể loại: {g_name}"
    if short.startswith("mpaa_"):
        return f"Độ tuổi: {short.split('_', 1)[-1]}"
    if "director" in short:
        return f"Đạo diễn ({short})"
    if "star" in short or "cast" in short:
        return f"Diễn viên ({short})"
    if "company" in short or "studio" in short:
        return f"Hãng sản xuất ({short})"
    if "franchise" in short:
        return f"Franchise ({short})"
    return short.replace("_", " ")


# Vẽ biểu đồ thác nước TreeSHAP hiển thị giá trị nền, 6 đặc trưng tác động mạnh nhất và tổng đóng góp phần còn lại lên doanh thu log.
def build_box_office_waterfall(shap_breakdown: List[Dict[str, Any]], base_log: float, pred_log: float) -> go.Figure:
    """Show the baseline, top six SHAP effects and the sum of ALL remaining effects."""
    ranked = sorted(shap_breakdown, key=lambda item: abs(item["shap_value"]), reverse=True)
    top = ranked[:6]
    remainder = sum(item["shap_value"] for item in ranked[6:])
    raw_names = ["baseline"] + [item.get("feature", item["label_vi"]) for item in top] + ["remainder", "total"]
    labels = (
        ["Giá trị nền (Baseline)"]
        + [_format_p04_feature_vi(item.get("label_vi") or item.get("feature", "")) for item in top]
        + ["Các đặc trưng còn lại", "Đầu ra mô hình cây (Tổng)"]
    )
    values = [base_log] + [item["shap_value"] for item in top] + [remainder, pred_log]

    # Compute x-range padding so outside text labels never clip
    running = [base_log]
    acc = base_log
    for v in values[1:-1]:
        acc += v
        running.append(acc)
    running.append(pred_log)
    xmin, xmax = min(min(running), 0.0), max(max(running), 0.0)
    span = max(xmax - xmin, 0.25)

    fig = go.Figure(go.Waterfall(
        orientation="h",
        measure=["absolute"] + ["relative"] * (len(top) + 1) + ["total"],
        x=values,
        y=labels,
        customdata=raw_names,
        text=[f"<b>{value:+.3f}</b>" for value in values],
        textposition="outside",
        textfont=dict(size=11.5, color="#1A202C"),
        connector=dict(line=dict(color="#CBD5E0", width=1.2, dash="dot")),
        decreasing=dict(marker=dict(color=COLOR_RUBY_RED, line=dict(color="#7F1D1D", width=0.8))),
        increasing=dict(marker=dict(color=COLOR_EMERALD, line=dict(color="#14532D", width=0.8))),
        totals=dict(marker=dict(color=COLOR_SOICT_NAVY, line=dict(color="#0F172A", width=0.8))),
        hovertemplate="<b>%{y}</b><br>Biến gốc: <code>%{customdata}</code><br>Đóng góp TreeSHAP: <b>%{x:+.4f}</b> (log)<extra></extra>",
    ))
    # Chu thich dung dung mau cua cot (emerald / ruby / navy) thay vi goi ten
    # mau bang chu, va tach lam hai dong: hang mau rieng, don vi rieng.
    gap = "&nbsp;&nbsp;&nbsp;&nbsp;"
    title_html = (
        "Gi\u1ea3i Th\u00edch TreeSHAP: Y\u1ebfu T\u1ed1 N\u00e0o K\u00e9o Doanh Thu L\u00ean / Xu\u1ed1ng?"
        "<br>"
        f"<span style='font-size:12.5px;font-weight:600;color:{COLOR_EMERALD};'>"
        "\u25a0 T\u0103ng d\u1ef1 b\u00e1o (+)</span>" + gap +
        f"<span style='font-size:12.5px;font-weight:600;color:{COLOR_RUBY_RED};'>"
        "\u25a0 Gi\u1ea3m d\u1ef1 b\u00e1o (\u2212)</span>" + gap +
        f"<span style='font-size:12.5px;font-weight:600;color:{COLOR_SOICT_NAVY};'>"
        "\u25a0 D\u1ef1 b\u00e1o cu\u1ed1i</span>"
        "<br>"
        "<span style='font-size:11.5px;color:#718096;font-weight:normal;'>"
        "\u0110\u01a1n v\u1ecb: ph\u1ea7n d\u01b0 ln(1 + doanh thu)</span>"
    )
    fig.update_layout(get_soict_plotly_layout(title=title_html, height=430))
    fig.update_layout(
        showlegend=False,
        margin=dict(l=215, r=65, t=104, b=52),   # cao hon cho 2 dong chu thich
        yaxis=dict(autorange="reversed", automargin=True, tickfont=dict(size=11.5, color=COLOR_SOICT_NAVY)),
        xaxis=dict(
            title="Đóng góp trên phần dư ln(1 + doanh thu)",
            range=[xmin - span * 0.18, xmax + span * 0.22],
            zeroline=True,
            zerolinecolor="#94A3B8",
            zerolinewidth=1.2,
        ),
    )
    return fig


# Trả về cấu hình bố cục hai trục tung (Doanh thu & ROI) cho biểu đồ đường cong độ nhạy ngân sách với chú giải nằm dưới trục hoành.
def _budget_curve_layout():
    """Keep the legend below the axes, clear of the title on narrow columns."""
    return get_soict_plotly_layout(
        title="Phản ứng khi thay ngân sách", height=500,
        margin=dict(l=60, r=65, t=65, b=155),
        legend=dict(orientation="h", x=0, xanchor="left", y=-0.22, yanchor="top"),
        xaxis_title="Ngân sách (triệu USD)", yaxis_title="Doanh thu (triệu USD)",
        yaxis2=dict(title="ROI (%)", overlaying="y", side="right", showgrid=False),
    )


# Chạy suy luận theo lô trên mô hình P04 khi thay đổi ngân sách (giữ nguyên metadata) để vẽ đường cong doanh thu P10–P90 và ROI dự báo.
def build_budget_roi_curve(budget_usd: float, genre: str, *, gateway=None, movie=None, input_profile="complete") -> go.Figure:
    """Batch inference with fixed metadata; never synthesize a financial response curve."""
    if movie is None or "year" not in movie:
        raise ValueError("Đường cong ngân sách cần metadata và năm của kịch bản đang dự đoán.")
    if gateway is None:
        from .data_gateway import get_gateway
        gateway = get_gateway()
    predictor = gateway.get_box_office_predictor(input_profile)
    if predictor is None:
        raise RuntimeError(f"Không nạp được model P04: {gateway.box_office_error}")
    scenario = dict(movie)
    scenario.setdefault("genre", genre)
    budgets = np.unique(np.r_[np.linspace(max(1e6, budget_usd * 0.25), budget_usd * 2, 25), budget_usd])
    frame = pd.DataFrame([{**scenario, "budget_usd": float(value)} for value in budgets])
    predictions = predictor.predict_raw(frame)
    x = budgets / 1e6
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=predictions.revenue_usd_p90 / 1e6,
                            mode="lines", line=dict(width=0), name="Cận P90", showlegend=False))
    fig.add_trace(go.Scatter(x=x, y=predictions.revenue_usd_p10 / 1e6,
                            mode="lines", line=dict(width=0), fill="tonexty",
                            fillcolor="rgba(16,44,87,0.12)", name="Khoảng P10–P90"))
    fig.add_trace(go.Scatter(x=x, y=predictions.revenue_usd / 1e6, name="Doanh thu dự báo",
                            line=dict(color=COLOR_SOICT_NAVY)))
    fig.add_trace(go.Scatter(x=x, y=predictions.expected_roi_pct, name="ROI dự báo (%)",
                            yaxis="y2", line=dict(color=COLOR_EMERALD, dash="dot")))
    current = predictions.iloc[int(np.flatnonzero(budgets == budget_usd)[0])]
    fig.add_trace(go.Scatter(x=[budget_usd / 1e6], y=[current.revenue_usd / 1e6],
                            mode="markers", marker=dict(size=11, color=COLOR_OSCAR_GOLD), name="Kịch bản hiện tại"))
    fig.update_layout(_budget_curve_layout())
    return fig


# [P10-SUB3-SIMULATOR] Phân hệ 3 (Mô phỏng phòng vé tiền phát hành): chạy dự báo P04, thác nước TreeSHAP & đường nhạy cảm Ngân sách-ROI
def render_subsystem3_view(gw: PlatformDataGateway, initial_scenario: Optional[str] = None) -> None:
    """Use the shipped P04 model with a compact prediction form."""
    st.subheader("Dự báo phòng vé & Studio Simulator — P04")
    if st.button("Nạp lại model và metadata P04"):
        gw._init_box_office_simulator()
        gw._p04_catalog_signature = None
        st.session_state.pop("p04_result", None)
        st.session_state.pop("p04_curve", None)
    if gw.box_office_predictor is None:
        st.error(f"Không nạp được model P04: {gw.box_office_error}")
        return
    mode = st.radio("Cách nhập dữ liệu", ["Chọn phim có sẵn", "Nhập phim / kịch bản mới"], horizontal=True)
    if st.session_state.get("p04_last_mode") != mode:
        st.session_state.pop("p04_result", None)
        st.session_state.pop("p04_curve", None)
        st.session_state.p04_last_mode = mode
    if mode == "Chọn phim có sẵn":
        st.caption("Thông tin phim được điền tự động. Có thể xem doanh thu thực tế để đối chiếu sau dự đoán.")
        try:
            metadata, _, _ = gw.get_box_office_catalog()
            split = gw.box_office_predictor.bundle.get("data", {})
            train_end = split.get("train_end_year", 2001)
            val_end = split.get("validation_end_year", 2009)
            show_all = st.checkbox("Hiển thị toàn bộ phim trong kho", value=False,
                                   help=f"Mặc định hiển thị phim từ {train_end + 1} đến {val_end}.")
            choices = metadata if show_all else metadata.loc[metadata.year.between(train_end + 1, val_end)]
            lookup = choices.set_index("movie_key")
            selected = st.selectbox("Tìm phim theo tên và năm", options=choices.movie_key.tolist(), index=None,
                                    placeholder="Gõ tên phim, ví dụ The Dark Knight",
                                    format_func=lambda key: f"{lookup.loc[key, 'title']} ({int(lookup.loc[key, 'year'])}) · {key}")
            compare_actual = st.checkbox("Hiển thị doanh thu thực tế sau dự đoán", value=True)
            if st.button("Dự đoán phim đã chọn", type="primary", disabled=selected is None):
                st.session_state.pop("p04_result", None)
                st.session_state.pop("p04_curve", None)
                with st.spinner("Đang nạp metadata và chạy model P04…"):
                    result = gw.simulate_box_office_catalog(selected)
                    movie = result["raw_movie"]
                    curve = build_budget_roi_curve(movie["budget_usd"], movie["genre"], gateway=gw, movie=movie)
                    if compare_actual:
                        result["actual_revenue_usd"] = gw.get_box_office_actual_revenue(selected)
                st.session_state.p04_result = result
                st.session_state.p04_curve = curve
        except (ValueError, TypeError, RuntimeError, KeyError, FileNotFoundError) as exc:
            st.error(f"Không thể dùng catalog: {exc}")
            st.caption("Nếu máy chưa có nguồn P01–P03, có thể chuyển sang Nhập phim / kịch bản mới.")
    else:
        defaults = {"p04_budget": 150_000_000, "p04_genre": "Science Fiction", "p04_month": 7}
        for key, value in defaults.items():
            st.session_state.setdefault(key, value)
        if initial_scenario == "scenario3" and not st.session_state.get("p04_initial_preset"):
            st.session_state.update(defaults)
            st.session_state.p04_initial_preset = True
        presets = [
            ("Khoa học viễn tưởng · $150M · tháng 7", 150_000_000, "Science Fiction", 7),
            ("Kinh dị · $15M · tháng 10", 15_000_000, "Horror", 10),
            ("Hoạt hình · $120M · tháng 11", 120_000_000, "Animation", 11),
        ]
        for column, (label, budget, genre, month) in zip(st.columns(3), presets):
            if column.button(label, width="stretch"):
                st.session_state.update(p04_budget=budget, p04_genre=genre, p04_month=month)
                st.session_state.pop("p04_result", None)
        with st.form("p04_movie_form"):
            left, right = st.columns(2)
            with left:
                budget = st.slider("Ngân sách sản xuất (USD)", 1_000_000, 350_000_000,
                                   step=1_000_000, key="p04_budget", format="$%d")
                genres = ["Science Fiction", "Action", "Adventure", "Animation", "Comedy", "Crime", "Drama",
                          "Family", "Fantasy", "History", "Horror", "Music", "Mystery", "Romance", "Thriller",
                          "War", "Western", "Documentary", "TV Movie"]
                genre = st.selectbox("Thể loại chính", genres, key="p04_genre")
                extra_genres = st.multiselect("Thể loại bổ sung (nếu biết)", genres)
                all_genres = ", ".join(dict.fromkeys([genre] + extra_genres))
                year = st.number_input("Năm phát hành", min_value=1900, max_value=2100, value=2026, step=1)
                month = st.select_slider("Tháng phát hành", options=list(range(1, 13)), key="p04_month")
                runtime = st.number_input("Thời lượng (phút; 0 = chưa biết)", min_value=0, max_value=1000, value=0)
                mpaa = st.selectbox("Phân loại độ tuổi", ["Chưa biết", "G", "PG", "PG-13", "R", "NC-17", "Unrated"])
            with right:
                company = st.text_input("Hãng sản xuất")
                country = st.text_input("Quốc gia sản xuất", placeholder="United States")
                language = st.text_input("Ngôn ngữ chính", placeholder="en")
                with st.expander("Điều chỉnh lạm phát (tùy chọn)"):
                    custom_cpi = st.checkbox("Cung cấp hệ số CPI có nguồn đối chiếu",
                                             help="Bỏ tích để tự tra CPI theo năm phát hành.")
                    cpi = st.number_input("CPI 2024 / CPI năm phát hành", min_value=0.0001,
                                          value=1.0, format="%.4f", help="Chỉ sử dụng khi tích ô cung cấp hệ số CPI.")
            with st.expander("Nhân sự và franchise (tùy chọn)"):
                st.caption("Điền đủ ba số đếm credits để dùng lịch sử nhân sự, hãng và franchise. "
                           "Nếu chưa biết, để trống phần này; mô hình vẫn dự đoán từ thông tin phía trên. "
                           "Tên được đối chiếu với lịch sử phim trước năm phát hành.")
                people, counts = st.columns(2)
                with people:
                    director = st.text_input("Đạo diễn (tên thật; để trống nếu chưa biết)")
                    star = st.text_input("Diễn viên chính (ngăn cách bằng dấu phẩy)")
                    franchise_status = st.selectbox("Thông tin franchise", ["Chưa biết", "Không thuộc franchise", "Có franchise"])
                    franchise = st.text_input("Tên franchise (nếu có)")
                with counts:
                    cast_count = st.number_input("Tổng số diễn viên trong credits", min_value=0, value=None, step=1)
                    director_count = st.number_input("Số đạo diễn", min_value=0, value=None, step=1)
                    lead_cast_count = st.number_input("Số diễn viên chính theo P02 (tối đa 5)", min_value=0, max_value=5, value=None, step=1)
            submitted = st.form_submit_button("Dự đoán bằng model P04", type="primary")
        if submitted:
            st.session_state.pop("p04_result", None)
            st.session_state.pop("p04_curve", None)
            try:
                with st.spinner("Đang dự đoán và giải thích bằng P04…"):
                    result = gw.simulate_box_office(
                        budget_usd=budget, primary_genre=all_genres, release_month=month, year=year,
                        runtime_minutes=runtime or None, director=director, star=star, company=company,
                        franchise_name=franchise if franchise_status != "Không thuộc franchise" else None,
                        franchise_known=0 if franchise_status == "Chưa biết" else 1,
                        cast_count=cast_count, director_count=director_count, lead_cast_count=lead_cast_count,
                        input_profile="sparse" if any(value is None for value in (cast_count, director_count, lead_cast_count)) else "complete",
                        mpaa=None if mpaa == "Chưa biết" else mpaa,
                        country=country, original_language=language, cpi_multiplier=cpi if custom_cpi else None,
                    )
                    curve = build_budget_roi_curve(budget, genre, gateway=gw, movie=result["raw_movie"], input_profile=result["input_profile"])
                st.session_state.p04_result = result
                st.session_state.p04_curve = curve
            except (ValueError, TypeError, RuntimeError, KeyError) as exc:
                st.error(f"Không thể dự đoán: {exc}")
    result = st.session_state.get("p04_result")
    if result is None:
        st.info("Chọn phim hoặc nhập thông tin rồi bấm Dự đoán.")
        return
    st.caption("Kết quả của lần bấm Dự đoán gần nhất; thay thông tin cần bấm lại.")
    if "catalog_title" in result:
        st.write(f"**{result['catalog_title']} ({int(result['raw_movie']['year'])})** — ngân sách "
                 f"${result['budget_usd'] / 1e6:.1f}M, nguồn metadata P01–P03.")
    if result.get("actual_revenue_usd") is not None:
        actual = result["actual_revenue_usd"]
        error = abs(result["revenue_usd"] - actual)
        st.info(f"Doanh thu thực tế trong snapshot: \\${actual / 1e6:.1f}M · "
                f"Sai lệch tuyệt đối: \\${error / 1e6:.1f}M ({100 * error / actual:.1f}%).")
    columns = st.columns(4)
    columns[0].metric("Doanh thu dự báo", f"${result['revenue_usd'] / 1e6:.1f}M")
    columns[1].metric("ROI dự báo", f"{result['expected_roi_pct']:.1f}%")
    columns[2].metric("P(doanh thu ≥ ngân sách)", f"{result['prob_breakeven']:.1%}")
    columns[3].metric("P(bom tấn: ROI ≥ 2,5)", f"{result['prob_blockbuster']:.1%}")
    st.write(f"Khoảng dự báo P10–P90: **\\${result['revenue_usd_p10'] / 1e6:.1f}M – "
             f"\\${result['revenue_usd_p90'] / 1e6:.1f}M**. "
             f"P(ROI ≥ 1): **{result['high_roi_score']:.1%}**.")
    st.caption("ROI = 100 × (doanh thu / ngân sách − 1). Bom tấn tương ứng doanh thu ≥ 3,5 lần ngân sách. "
               "Chưa trừ marketing, chia sẻ doanh thu rạp và các khoản chi khác; không phải lợi nhuận ròng.")
    left, right = st.columns([1, 2])
    with left:
        st.plotly_chart(build_blockbuster_gauge(result["prob_blockbuster"]), width="stretch", theme=None)
    with right:
        # Refresh presentation even when the last prediction is kept in session state.
        st.session_state.p04_curve.update_layout(_budget_curve_layout())
        st.plotly_chart(st.session_state.p04_curve, width="stretch", theme=None)
        st.caption("Giữ cùng metadata và năm, chỉ thay ngân sách rồi chạy lại model. "
                   "Đường cong không chứng minh tăng ngân sách sẽ làm tăng doanh thu thực tế.")
    st.markdown("---")
    st.plotly_chart(
        build_box_office_waterfall(result["shap_breakdown"], result["base_value_log"], result["tree_output_log"]),
        width="stretch",
        theme=None,
    )


build_budget_roi_sensitivity_chart = build_budget_roi_curve
render_subsystem3_simulator = render_subsystem3_view
