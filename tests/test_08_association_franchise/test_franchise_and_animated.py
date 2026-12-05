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


def test_trajectory_panels_scale_to_peak_and_follow_slope_order():
    viz = importlib.import_module("src.08_association_franchise.visualizations")
    rows = []
    for name, gross in (("Giam", [100, 80, 60, 40, 20, 10]), ("Tang", [10, 20, 30, 40, 50, 60]), ("It phim", [5, 4])):
        for k, g in enumerate(gross, start=1):
            rows.append({"franchise_name": name, "installment_order": k, "is_final": True,
                         "worldwide_gross_usd": float(g), "worldwide_gross_real_usd": float(g)})
    movies = pd.DataFrame(rows)
    movies.loc[len(movies)] = ["Giam", 7, False, 999.0, 999.0]           # phim chưa chiếu xong phải bị bỏ
    metrics = pd.DataFrame({"franchise_name": ["Giam", "Tang", "It phim"], "n_films_used": [6, 6, 2],
                            "sequel_decay_slope_log_real": [-0.4, 0.3, -0.2]})
    panels = viz.trajectory_panels(movies, metrics)
    assert [p[0] for p in panels] == ["Tang", "Giam"]                    # bỏ franchise ít phim, tăng xếp trước
    assert panels[1][1].tolist() == [100, 80, 60, 40, 20, 10]
    assert panels[1][2] == pytest.approx(100 * (np.exp(-0.4) - 1))
    with pytest.raises(ValueError):
        viz.trajectory_panels(movies, metrics.assign(n_films_used=[7, 6, 2]))


def test_decay_sensitivity_drop_films_is_strict_and_largest_step():
    sens = importlib.import_module("src.08_association_franchise.decay_sensitivity")
    movies = pd.DataFrame({"franchise_name": ["A"] * 4 + ["B"], "title_source": ["a1", "a2", "a3", "a4", "a2"],
                           "installment_order": [1, 2, 3, 4, 1], "is_final": True,
                           "worldwide_gross_usd": [10.0, 20.0, 1.0, 101.0, 5.0]})
    left = sens.drop_films(movies, "A", ["a2"])
    assert left["title_source"].tolist() == ["a1", "a3", "a4", "a2"]          # phim trùng tên của B được giữ
    with pytest.raises(ValueError):
        sens.drop_films(movies, "A", ["không có"])
    step = sens.largest_step(movies, "A")
    assert (step["from"], step["to"]) == ("a3", "a4")
    assert step["change_ratio"] == pytest.approx(100)
    assert step["contribution_to_mean"] == pytest.approx(100 / 3)


def test_short_title_shortens_harry_potter_prefix():
    viz = importlib.import_module("src.08_association_franchise.visualizations")
    assert viz.short_title("Harry Potter and the Chamber of Secrets (2002)") == "Harry Potter: Chamber of Secrets (2002)"
    assert viz.short_title("Kill Bill: Vol. 1 (2003)") == "Kill Bill: Vol. 1 (2003)"


def test_pair_relations_priority_and_unique_pairs():
    rel = importlib.import_module("src.08_association_franchise.pair_relations")
    rules = pd.DataFrame({"antecedent_key": [1, 2, 3, 5, 7], "consequent_key": [2, 1, 4, 6, 8],
                          "confidence": [0.7, 0.6, 0.5, 0.5, 0.5], "lift": [8.0, 8.0, 6.0, 5.0, 4.0]})
    pairs = rel.unique_pairs(rules)
    assert len(pairs) == 4 and pairs.loc[0, "antecedent_key"] == 1          # giữ chiều confidence cao hơn
    out = rel.classify_pairs(pairs, collection_of={1: 10, 2: 10, 3: 20, 4: 21},
                             directors_of={3: {100}, 4: {100}, 5: {200}, 6: {201}})
    assert out["relation"].tolist() == ["same_series", "same_director", "hidden", "hidden"]
    both = rel.classify_pairs(pairs.head(1), collection_of={1: 10, 2: 10}, directors_of={1: {9}, 2: {9}})
    assert both["relation"].tolist() == ["same_series"]                     # cùng loạt được xét trước
