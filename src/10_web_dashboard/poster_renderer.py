# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/poster_renderer.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Tạo poster phim dạng SVG mã hóa Base64 hoạt động 100% ngoại tuyến và dựng thẻ HTML hiển thị ảnh poster trong giao diện web.
# ==============================================================================

"""Offline-Safe Dynamic SVG Movie Poster Card Renderer.
"""

from __future__ import annotations

import base64
import html
import sys
from pathlib import Path
from typing import Optional, Set

# Ensure project root in sys.path and set __package__ if executed standalone
_proj_root = str(Path(__file__).resolve().parent.parent.parent)
if _proj_root not in sys.path:
    sys.path.insert(0, _proj_root)
if not __package__:
    __package__ = "src.10_web_dashboard"

from .theme_config import COLOR_OSCAR_GOLD, COLOR_SOICT_NAVY, GENRE_COLOR_MAP

IMDB_GENRE_COLOR_FALLBACK = {
    "Sci-Fi": "#0077B6",
    "Biography": "#457B9D",
    "Film-Noir": "#355070",
    "Musical": "#E9C46A",
    "Music": "#E9C46A",
    "Sport": "#E63946",
    "History": "#6D597A",
    "War": "#800F2F",
    "Western": "#F4A261",
    "Documentary": "#2A9D8F",
    "Family": "#2A9D8F",
    "Short": "#5D6D7E",
}


# Dựng poster điện ảnh dạng SVG theo tên phim, năm phát hành, thể loại, điểm số và đạo diễn rồi mã hóa thành chuỗi Data URI Base64.
def generate_svg_poster_base64(
    title: str,
    release_year: Optional[int] = None,
    genres: Optional[Set[str] | list] = None,
    rating: Optional[float] = None,
    director: Optional[str] = None,
) -> str:
    """Generate a self-contained SVG theatrical poster encoded in Base64 Data URI."""
    clean_title = html.escape(str(title or "Untitled Film").strip())
    year_str = str(release_year) if release_year else "N/A"
    rating_badge_text = f"★ {rating:.1f} / 10" if rating is not None else "★ N/A"
    director_str = html.escape(str(director or "").strip())
    if director_str.lower() == "unknown":
        director_str = ""

    genre_list = sorted(list(genres or [])) if isinstance(genres, set) else list(genres or [])
    primary_genre = genre_list[0] if genre_list else "Drama"
    accent_color = GENRE_COLOR_MAP.get(
        primary_genre,
        IMDB_GENRE_COLOR_FALLBACK.get(primary_genre, "#0077B6"),
    )

    # Word wrap title for SVG (split into 2 lines if > 22 chars)
    words = clean_title.split()
    line1, line2 = clean_title, ""
    if len(clean_title) > 22 and len(words) > 1:
        mid = len(words) // 2
        line1 = " ".join(words[:mid])
        line2 = " ".join(words[mid:])

    svg_content = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 450" width="300" height="450">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0A1128" />
      <stop offset="45%" stop-color="{COLOR_SOICT_NAVY}" />
      <stop offset="100%" stop-color="{accent_color}" stop-opacity="0.85" />
    </linearGradient>
    <radialGradient id="lightGlow" cx="50%" cy="30%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.12" />
      <stop offset="100%" stop-color="#000000" stop-opacity="0.4" />
    </radialGradient>
  </defs>

  <!-- Background Card -->
  <rect width="300" height="450" rx="14" fill="url(#bgGrad)" />
  <rect width="300" height="450" rx="14" fill="url(#lightGlow)" />
  <rect x="6" y="6" width="288" height="438" rx="10" fill="none" stroke="{COLOR_OSCAR_GOLD}" stroke-width="1.5" stroke-opacity="0.6" />

  <!-- Top Clapperboard Film Motif -->
  <g transform="translate(110, 35)" opacity="0.35">
    <rect x="0" y="0" width="80" height="50" rx="4" fill="#FFFFFF" />
    <polygon points="5,5 25,5 15,20 0,20" fill="#0A1128" />
    <polygon points="30,5 50,5 40,20 20,20" fill="#0A1128" />
    <polygon points="55,5 75,5 65,20 45,20" fill="#0A1128" />
  </g>

  <!-- Cinema Star Emblem -->
  <circle cx="150" cy="140" r="46" fill="#0A1128" fill-opacity="0.6" stroke="{COLOR_OSCAR_GOLD}" stroke-width="2" />
  <path d="M 150 106 L 158 130 L 183 130 L 163 145 L 171 169 L 150 154 L 129 169 L 137 145 L 117 130 L 142 130 Z" fill="{COLOR_OSCAR_GOLD}" />

  <!-- Theatrical Title -->
  <text x="150" y="{230 if line2 else 245}" text-anchor="middle" font-family="sans-serif" font-weight="800" font-size="20" fill="#FFFFFF" letter-spacing="0.5">
    {line1}
  </text>
  {f'<text x="150" y="258" text-anchor="middle" font-family="sans-serif" font-weight="800" font-size="18" fill="#FFFFFF">{line2}</text>' if line2 else ''}

  <!-- Director / Year -->
  {f'<text x="150" y="295" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#E2E8F0" opacity="0.9">Đạo diễn: {director_str[:28]}</text>' if director_str else ''}
  <text x="150" y="320" text-anchor="middle" font-family="sans-serif" font-weight="600" font-size="14" fill="{COLOR_OSCAR_GOLD}">
    — {year_str} —
  </text>

  <!-- Genre Badge -->
  <g transform="translate(75, 345)">
    <rect width="150" height="26" rx="13" fill="#FFFFFF" fill-opacity="0.15" stroke="#FFFFFF" stroke-opacity="0.3" stroke-width="1" />
    <text x="75" y="18" text-anchor="middle" font-family="sans-serif" font-size="12" font-weight="600" fill="#FFFFFF">
      {html.escape(primary_genre)}
    </text>
  </g>

  <!-- Quality Rating Badge -->
  <g transform="translate(100, 390)">
    <rect width="100" height="28" rx="6" fill="{COLOR_OSCAR_GOLD}" />
    <text x="50" y="19" text-anchor="middle" font-family="sans-serif" font-weight="800" font-size="13" fill="#0A1128">
      {rating_badge_text}
    </text>
  </g>
</svg>"""

    b64 = base64.b64encode(svg_content.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64}"


# Trả về URI ảnh poster của phim; mặc định dựng SVG ngoại tuyến hoặc trả về URL ảnh TMDB khi tắt chế độ ngoại tuyến.
def get_movie_poster_uri(
    title: str,
    release_year: Optional[int] = None,
    genres: Optional[Set[str] | list] = None,
    rating: Optional[float] = None,
    director: Optional[str] = None,
    poster_path: Optional[str] = None,
    force_offline: bool = True,
) -> str:
    """Return image URI for poster, defaulting safely to offline SVG."""
    if not force_offline and poster_path and str(poster_path).strip() not in ["", "None", "nan"]:
        clean_path = str(poster_path).strip().lstrip("/")
        return f"https://image.tmdb.org/t/p/w500/{clean_path}"

    return generate_svg_poster_base64(
        title=title,
        release_year=release_year,
        genres=genres,
        rating=rating,
        director=director,
    )


# Backward-compatible aliases and HTML card helpers
render_offline_poster_svg_data_uri = generate_svg_poster_base64


# Bọc chuỗi Data URI của poster SVG vào đoạn HTML căn giữa với kích thước và đổ bóng tùy chỉnh để nhúng vào giao diện.
def render_poster_card_html(
    title: str,
    release_year: Optional[int] = None,
    genres: Optional[Set[str] | list] = None,
    rating: Optional[float] = None,
    director: Optional[str] = None,
    width_px: int = 180,
    height_px: int = 270,
) -> str:
    """Render an HTML card embedding the dynamic SVG poster."""
    uri = generate_svg_poster_base64(
        title=title,
        release_year=release_year,
        genres=genres,
        rating=rating,
        director=director,
    )
    return f"""<div style="text-align: center; margin: 8px 0;">
        <img src="{uri}" alt="{html.escape(title)}" style="width: {width_px}px; height: {height_px}px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.18); object-fit: cover;" />
    </div>"""

