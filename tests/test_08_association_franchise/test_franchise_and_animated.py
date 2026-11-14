"""Sequel Decay, join franchise và các hàm xuất của P08."""
import importlib
import re

import numpy as np
import pandas as pd
import pytest

export = importlib.import_module("src.08_association_franchise.export")
franchise = importlib.import_module("src.08_association_franchise.franchise_dynamics")


def test_sequel_decay_three_films():
    assert franchise.sequel_decay_pct([100, 80, 60]) == pytest.approx(-0.225)


def test_sequel_decay_needs_at_least_two_films():
    assert np.isnan(franchise.sequel_decay_pct([100]))
    assert np.isnan(franchise.sequel_decay_slope_log([100]))
    assert franchise.sequel_decay_pct([100, 50]) == pytest.approx(-0.5)      # 2 phim vẫn tính được


def test_sequel_decay_slope_log_for_geometric_decline():
    assert franchise.sequel_decay_slope_log([100, 50, 25]) == pytest.approx(np.log(0.5))


def test_to_real_usd_uses_cpi_ratio():
    assert franchise.to_real_usd(100.0, 2001) == pytest.approx(100 * 314.4 / 177.1)
    assert franchise.to_real_usd(100.0, 2024) == pytest.approx(100.0)                 # năm gốc giữ nguyên
    assert franchise.to_real_usd(100.0, 2025) == pytest.approx(100 * 314.4 / 322.0)   # phim 2025 có doanh thu thực
    assert np.isnan(franchise.to_real_usd(100.0, 2030))                                # ngoài chuỗi CPI


def test_decay_real_removes_pure_inflation():
    # Doanh thu danh nghĩa tăng đúng bằng lạm phát -> danh nghĩa "tăng", thực bằng 0
    years = [2000, 2010, 2020]
    movies = pd.DataFrame({
        "franchise_name": ["X"] * 3, "release_year": years, "installment_order": [1, 2, 3],
        "is_final": [True] * 3,
        "worldwide_gross_usd": [franchise.CPI_U[y] for y in years],
    })
    row = franchise.movie_decay_table(movies).iloc[0]
    assert row["sequel_decay_slope_log"] > 0
    assert row["sequel_decay_slope_log_real"] == pytest.approx(0.0, abs=1e-12)
    assert row["sequel_decay_pct_real"] == pytest.approx(0.0, abs=1e-12)


def test_franchise_join_does_not_multiply_rows(tmp_path, monkeypatch):
    # Cùng tmdb_id 708 bị gán cho 2 phim khác năm; chỉ phim năm 1963 là phim thật của movie_key 708
    pd.DataFrame({
        "franchise_name": ["Bond", "Bond"], "tmdb_id": [708, 708],
        "title_source": ["Film 1962", "Film 1963"], "release_year": [1962, 1963],
        "worldwide_gross_usd": [10.0, 20.0], "movie_rank_in_franchise": [2, 1],
    }).to_parquet(tmp_path / "franchise_movie.parquet")
    pd.DataFrame({
        "movie_key": [708], "release_year": [1963], "release_date": [pd.Timestamp("1963-10-10")],
    }).to_parquet(tmp_path / "dim_movie.parquet")
    monkeypatch.setattr(franchise, "SILVER_FRANCHISE_MOVIE_PATH", tmp_path / "franchise_movie.parquet")
    monkeypatch.setattr(franchise, "DIM_MOVIE_PATH", tmp_path / "dim_movie.parquet")

    trusted = pd.DataFrame({"movie_key": [708], "franchise_name": ["Bond"]})
    movies = franchise.build_movie_table(trusted)
    assert len(movies) == 2                                        # không nhân dòng, không làm rơi phim nào
    assert movies["movie_key"].notna().sum() == 1
    assert movies.loc[movies["movie_key"].notna(), "release_year"].iloc[0] == 1963
    assert list(movies["installment_order"]) == [1, 2]            # xếp theo năm: 1962 trước 1963


def test_unreleased_films_are_flagged(tmp_path, monkeypatch):
    pd.DataFrame({
        "franchise_name": ["X", "X"], "tmdb_id": [1, 2], "title_source": ["Old", "Future"],
        "release_year": [2020, 2030], "worldwide_gross_usd": [5.0, 1.0], "movie_rank_in_franchise": [1, 2],
    }).to_parquet(tmp_path / "franchise_movie.parquet")
    pd.DataFrame({"movie_key": [999], "release_year": [1900], "release_date": [pd.Timestamp("1900-01-02")]}
                 ).to_parquet(tmp_path / "dim_movie.parquet")
    monkeypatch.setattr(franchise, "SILVER_FRANCHISE_MOVIE_PATH", tmp_path / "franchise_movie.parquet")
    monkeypatch.setattr(franchise, "DIM_MOVIE_PATH", tmp_path / "dim_movie.parquet")
    movies = franchise.build_movie_table(pd.DataFrame({"movie_key": [], "franchise_name": []}))
    assert list(movies["is_final"]) == [True, False]               # MAX_RELEASE_YEAR là 2025


def test_rule_metrics_counts_intra_franchise_rules():
    trusted = pd.DataFrame({"movie_key": [1, 2, 3, 4], "franchise_name": ["A", "A", "A", "B"]})
    rules = pd.DataFrame({"antecedent_keys": [[1], [1], [2], [4], [9]],
                          "consequent_keys": [[2], [4], [3], [1], [1]],
                          "lift": [2.0, 3.0, 1.8, 5.0, 9.0]})
    out = franchise.rule_metrics(rules, trusted).set_index("franchise_name")
    assert out.loc["A", "intra_rules_count"] == 2                  # 1=>2 và 2=>3; 1=>4 đi sang franchise B
    assert out.loc["A", "intra_max_lift"] == 2.0
    assert out.loc["B", "intra_rules_count"] == 0 and np.isnan(out.loc["B", "intra_max_lift"])


def test_rule_metrics_movie_in_two_franchises():
    # Phim 1 thuộc cả A và B (như The Avengers thuộc MCU và Avengers)
    trusted = pd.DataFrame({"movie_key": [1, 1, 2, 3], "franchise_name": ["A", "B", "A", "B"]})
    rules = pd.DataFrame({"antecedent_keys": [[1], [1], [2]],
                          "consequent_keys": [[2], [3], [3]],
                          "lift": [2.0, 4.0, 1.7]})
    out = franchise.rule_metrics(rules, trusted).set_index("franchise_name")
    assert out.loc["A", "intra_rules_count"] == 1 and out.loc["A", "intra_max_lift"] == 2.0   # 1=>2
    assert out.loc["B", "intra_rules_count"] == 1 and out.loc["B", "intra_max_lift"] == 4.0   # 1=>3


def test_parse_money():
    assert franchise.parse_money("$920,204,650") == 920204650.0


def test_make_run_id_format():
    assert re.fullmatch(r"p08-\d{8}T\d{6}Z", export.make_run_id())


def test_sha256_of_empty_file(tmp_path):
    path = tmp_path / "empty"
    path.write_bytes(b"")
    assert export.sha256_of(path) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_create_run_dir_refuses_to_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(export, "ARTIFACTS_DIR", tmp_path)
    export.create_run_dir("p08-test")
    with pytest.raises(FileExistsError):
        export.create_run_dir("p08-test")
