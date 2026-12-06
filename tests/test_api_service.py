"""Integration tests for the FastAPI service covering all 5 subsystems and Entity Crosswalk."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
os.chdir(BACKEND_ROOT)

from api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["movies_indexed"] > 90000
    assert data["p09_ready"] is True


def test_crosswalk_resolve_inception(client):
    res = client.post(
        "/api/v1/resolve-entity",
        json={"title": "Inception", "original_title": "Inception", "year": 2010},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["matched"] is True
    assert data["movie_key"] is not None
    assert "Inception" in data["title"]


def test_subsystem1_next_up_and_semantic_search(client):
    res = client.post(
        "/api/v1/recommend/next-up",
        json={
            "seed": {"title": "Inception", "original_title": "Inception", "year": 2010},
            "top_k": 5,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert len(data["recommendations"]) == 5
    assert "reason_pills" in data["recommendations"][0]

    # Also test fallback when seed is unmatched (e.g. local drama)
    res_unmatched = client.post(
        "/api/v1/recommend/next-up",
        json={
            "seed": {
                "title": "Phim Bộ Không Có Trong Lakehouse XYZ",
                "genres": ["Hành Động", "Hình Sự"],
                "description": "A detective investigates a crime syndicate",
            },
            "top_k": 5,
        },
    )
    assert res_unmatched.status_code == 200
    assert len(res_unmatched.json()["recommendations"]) > 0

    s_res = client.get("/api/v1/search/semantic", params={"q": "astronaut survival space", "top_k": 5})
    assert s_res.status_code == 200
    assert len(s_res.json()["items"]) > 0

    # Unmatched seed with genres/history must NOT hijack primary_seed from history
    dl = client.post(
        "/api/v1/recommend/next-up",
        json={
            "seed": {
                "title": "Đấu La Đại Lục",
                "original_title": "Soul Land",
                "year": 2018,
                "genres": ["Khoa Học", "Viễn Tưởng", "Phiêu Lưu"],
            },
            "history": [
                {"title": "Bố Già 1", "original_title": "The Godfather", "year": 1972}
            ],
            "allow_history_seed_fallback": False,
            "top_k": 5,
        },
    )
    assert dl.status_code == 200
    dl_data = dl.json()
    assert dl_data["seed_matched"] is False
    for rec in dl_data["recommendations"]:
        assert "Crime" not in rec["genres"]
        assert "Hình Sự" not in " ".join(rec.get("reason_pills") or [])

    # Home multi-history blending should interleave picks across multiple watched seeds
    blend = client.post(
        "/api/v1/recommend/next-up",
        json={
            "seed": {"title": "Bố Già 1", "original_title": "The Godfather", "year": 1972},
            "history": [
                {"title": "Toy Story", "original_title": "Toy Story", "year": 1995},
                {"title": "Inception", "original_title": "Inception", "year": 2010},
            ],
            "allow_history_seed_fallback": True,
            "top_k": 9,
        },
    )
    assert blend.status_code == 200
    blend_data = blend.json()
    assert blend_data["engine_source"] == "p09_multi_history_blend"
    blend_genres = {g for r in blend_data["recommendations"] for g in (r.get("genres") or [])}
    assert "Animation" in blend_genres or "Science Fiction" in blend_genres

    # Ensure different-director recs do not claim shared director/style
    gf = client.post(
        "/api/v1/recommend/next-up",
        json={"seed": {"title": "Bố Già 1", "original_title": "The Godfather", "year": 1972}, "top_k": 6},
    )
    assert gf.status_code == 200
    for rec in gf.json()["recommendations"]:
        joined_pills = " ".join(rec.get("reason_pills") or [])
        assert "Cùng phong cách" not in joined_pills
        if rec.get("director") != "Francis Ford Coppola":
            assert "Cùng đạo diễn" not in joined_pills


def test_subsystem2_movie_intelligence_and_cinema_dna(client):
    res = client.get("/api/v1/movies/19995/intelligence")
    assert res.status_code == 200
    data = res.json()
    sp = data["sentiment_prestige"]
    assert len(sp["aspects"]) == 5
    assert "expectation_summary" in sp

    # Regression: movie with 'N/A' strings in OMDb/P05 prestige metadata must not raise ValueError
    na_res = client.get("/api/v1/movies/1302904/intelligence")
    assert na_res.status_code in (200, 404)
    if na_res.status_code == 200:
        assert len(na_res.json()["sentiment_prestige"]["aspects"]) == 5

    dna = client.post(
        "/api/v1/user/cinema-dna",
        json={
            "items": [
                {"title": "Inception", "year": 2010},
                {"title": "Avatar", "year": 2009},
            ]
        },
    )
    assert dna.status_code == 200
    assert dna.json()["matched_count"] >= 1


def test_franchise_roadmap(client):
    f_res = client.get("/api/v1/benchmarks/franchise", params={"title": "Avatar"})
    assert f_res.status_code == 200
    f = f_res.json()
    assert f["found"] is True
    assert len(f["installments"]) >= 2


def test_complete_genre_crosswalk(client):
    from api.crosswalk import GENRE_EN_TO_VI, translate_genres_to_en

    expected_lakehouse_genres = {
        "Action", "Adult", "Adventure", "Animation", "Biography", "Comedy",
        "Crime", "Documentary", "Drama", "Family", "Fantasy", "Film-Noir",
        "Game-Show", "History", "Horror", "Music", "Musical", "Mystery",
        "News", "Reality-TV", "Romance", "Sci-Fi", "Science Fiction", "Short",
        "Sport", "Talk-Show", "Thriller", "TV Movie", "War", "Western",
    }
    assert expected_lakehouse_genres.issubset(set(GENRE_EN_TO_VI.keys()))

    kkphim_genres = [
        "Bí Ẩn", "Chiến Tranh", "Chính Kịch", "Cổ Trang", "Gia Đình",
        "Hài Hước", "Hành Động", "Hình Sự", "Học Đường", "Khoa Học",
        "Kinh Dị", "Kinh Điển", "Lịch Sử", "Miền Tây", "Phim 18+",
        "Phim Ngắn", "Phiêu Lưu", "Thần Thoại", "Thể Thao", "Trẻ Em",
        "Tài Liệu", "Tâm Lý", "Tình Cảm", "Viễn Tưởng", "Võ Thuật", "Âm Nhạc",
    ]
    for g in kkphim_genres:
        assert len(translate_genres_to_en([g])) >= 1

    sci_fi_mapped = set(translate_genres_to_en(["Khoa Học", "Viễn Tưởng"]))
    assert {"Science Fiction", "Sci-Fi"}.issubset(sci_fi_mapped)

    # Multi-genre search should rank strict AND matches (Action + Sci-Fi/Science Fiction) ahead of OR matches
    multi = client.get(
        "/api/v1/search/semantic",
        params=[("q", "future battle"), ("genres", "Hành Động"), ("genres", "Viễn Tưởng"), ("top_k", "8")],
    )
    assert multi.status_code == 200
    multi_items = multi.json()["items"]
    assert len(multi_items) > 0
    seen_or_only = False
    for it in multi_items:
        gs = set(it.get("genres") or [])
        is_strict_and = ("Action" in gs) and bool(gs & {"Science Fiction", "Sci-Fi"})
        if not is_strict_and:
            seen_or_only = True
        else:
            assert not seen_or_only, "Strict AND genre match appeared after an OR-only match"
