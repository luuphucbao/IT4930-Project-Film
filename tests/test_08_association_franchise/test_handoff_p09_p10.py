"""Hợp đồng bàn giao của P08 cho P09 và P10: lớp CowatchFranchiseEngine và các tệp trong outputs/."""
import importlib
import json
import os
import re

import duckdb
import pandas as pd
import pytest
from PIL import Image

engine_mod = importlib.import_module("src.08_association_franchise.engine")
config = importlib.import_module("src.08_association_franchise.config")
metrics = importlib.import_module("src.08_association_franchise.association_metrics")

CowatchFranchiseEngine = engine_mod.CowatchFranchiseEngine
OUTPUT_DIR = config.OUTPUT_DIR

TEMPLATE_FIGURES = [
    "01_fpgrowth_vs_apriori_benchmark.png",
    "02_association_rules_support_conf_lift.png",
    "03_franchise_cowatch_network.png",
    "04_franchise_sequel_decay_trajectories.png",
    "05_top20_franchises_efficiency_matrix.png",
    "06_animated_box_office_dynamics.png",
]


# ---------------------------------------------------------------------------
# Engine trên bộ luật viết tay (không cần dữ liệu thật)
# ---------------------------------------------------------------------------

def toy_engine():
    """Phim 1, 2, 3 cùng franchise F; phim 10, 11 không thuộc franchise nào."""
    rules = pd.DataFrame({
        "antecedent_keys": [[1], [1], [1, 2], [10], [1]],
        "consequent_keys": [[2], [10], [3], [11], [3, 10]],      # luật cuối có vế phải 2 phim: engine bỏ qua
        "antecedent_support": [0.4, 0.4, 0.2, 0.3, 0.4],
        "consequent_support": [0.3, 0.2, 0.2, 0.2, 0.1],
        "support": [0.24, 0.12, 0.16, 0.12, 0.08],
        "confidence": [0.6, 0.3, 0.8, 0.4, 0.2],
        "lift": [2.0, 1.5, 4.0, 2.0, 2.0],
        "same_franchise": [True, False, True, False, False],
    })
    rules = metrics.add_rule_metrics(rules)
    franchise_metrics = pd.DataFrame({"franchise_name": ["F"]})
    movies = pd.DataFrame({"movie_key": [1.0, 2.0, 3.0, None], "franchise_name": ["F", "F", "F", "F"]})
    return CowatchFranchiseEngine(rules, franchise_metrics, movies)


def test_recommend_uses_only_rules_whose_antecedent_is_in_the_seeds():
    recs = toy_engine().recommend_cowatched([1])
    assert list(recs["movie_key"]) == [2, 10]          # luật {1, 2} => 3 chưa áp dụng được vì thiếu phim 2
    assert list(recs["cowatch_score"]) == [2.0, 1.5]
    assert list(recs["is_same_franchise"]) == [True, False]


def test_recommend_is_sorted_and_never_returns_a_seed():
    recs = toy_engine().recommend_cowatched([1, 2])
    assert list(recs["movie_key"]) == [3, 10]          # phim 2 là seed nên không được gợi ý lại
    assert recs["cowatch_score"].is_monotonic_decreasing
    assert recs.loc[0, "max_lift"] == 4.0 and recs.loc[0, "mean_confidence"] == pytest.approx(0.8)


def test_recommend_can_drop_same_franchise_movies():
    recs = toy_engine().recommend_cowatched([1, 2], include_intra_franchise=False)
    assert list(recs["movie_key"]) == [10]
    assert not recs["is_same_franchise"].any()


def test_recommend_with_unknown_seed_is_empty_but_keeps_columns():
    recs = toy_engine().recommend_cowatched([999])
    assert recs.empty
    assert list(recs.columns) == engine_mod.RECOMMEND_COLUMNS


def test_p09_scores_keep_candidate_order_and_give_zero_without_rules():
    scored = toy_engine().score_candidate_pairs_for_p09([1, 2], [10, 3, 999, 11])
    assert list(scored.columns) == engine_mod.P09_COLUMNS
    assert list(scored["movie_key"]) == [10, 3, 999, 11]
    assert list(scored["cowatch_lift_max"]) == [1.5, 4.0, 0.0, 0.0]     # luật 10 => 11 không áp dụng: chưa thích 10
    assert list(scored["p08_cowatch_score"]) == [0.3, 0.8, 0.0, 0.0]
    assert list(scored["same_franchise_bonus"]) == [0.0, 1.0, 0.0, 0.0]
    assert scored["p08_cowatch_score"].between(0, 1).all()


def test_movie_franchise_lookup():
    engine = toy_engine()
    assert engine.get_movie_franchise(1) == "F"
    assert engine.get_movie_franchise(10) is None


def test_legacy_attributes_read_by_p09_bridge():
    """P09 (corpus_bridge.build_cowatch_bridge) đọc _antecedent_index và movie_metadata của engine cũ."""
    engine = toy_engine()
    index = engine._antecedent_index
    assert sorted(index) == [1, 2, 10]                                  # mọi luật, kể cả vế phải 2 phim
    assert [r["consequent_keys"] for r in index[1]] == [[2], [10], [3], [3, 10]]
    assert index[2][0]["lift"] == 4.0 and index[2][0]["antecedent_keys"] == [1, 2]
    assert {"confidence", "lift", "zhang_metric"} <= set(index[10][0])
    assert engine.movie_metadata == {1: {"title": None, "franchise_name": "F"},
                                     2: {"title": None, "franchise_name": "F"},
                                     3: {"title": None, "franchise_name": "F"}}


# ---------------------------------------------------------------------------
# Các tệp đã công bố trong src/08_association_franchise/outputs/
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def engine():
    return CowatchFranchiseEngine.load()


@pytest.fixture(scope="module")
def findings():
    return json.loads((OUTPUT_DIR / "p08_key_findings.json").read_text(encoding="utf-8"))


def test_engine_loads_published_outputs(engine):
    rules = engine.get_association_rules()
    assert len(rules) > 0
    for column in ("support", "confidence", "lift", "leverage", "conviction", "zhang_metric", "rule_category"):
        assert column in rules.columns
    assert rules["zhang_metric"].between(-1, 1).all()
    assert len(engine.get_franchise_summary_for_p10()) == 20


def test_engine_recommends_from_published_rules(engine):
    seed = int(engine.get_association_rules().iloc[0]["antecedent_keys"][0])
    recs = engine.recommend_cowatched([seed], top_k=10)
    assert not recs.empty and len(recs) <= 10
    assert recs["title"].notna().all()
    assert (recs["cowatch_score"] > 0).all()
    assert recs["cowatch_score"].is_monotonic_decreasing


def test_engine_scores_unknown_movie_as_zero(engine):
    scored = engine.score_candidate_pairs_for_p09([155, 272], [155, 999999999])
    assert len(scored) == 2
    unknown = scored[scored["movie_key"] == 999999999].iloc[0]
    assert unknown["cowatch_lift_max"] == 0.0 and unknown["p08_cowatch_score"] == 0.0


def test_published_tables_are_readable_and_consistent(findings):
    con = duckdb.connect()
    count = lambda name: con.execute(f"SELECT count(*) FROM '{(OUTPUT_DIR / name).as_posix()}'").fetchone()[0]
    mining = findings["association_mining"]
    assert count("p08_association_rules.parquet") == mining["num_association_rules"]
    assert count("p08_association_rules.csv") == mining["num_association_rules"]
    assert count("p08_rules_for_recsys.parquet") == mining["num_rules_for_recsys"]
    assert count("p08_frequent_itemsets.parquet") == mining["num_frequent_itemsets"]
    assert count("p08_franchise_metrics.parquet") == 20
    assert count("p08_sequel_trajectories.parquet") == 217
    assert count("p08_animated_benchmarks.parquet") == 50


def test_key_findings_sections(findings):
    for section in ("metadata", "association_mining", "algorithm_benchmark", "franchise_dynamics",
                    "animated_trends", "recsys_evaluation"):
        assert section in findings
    mining = findings["association_mining"]
    assert mining["intra_franchise_rules_count"] + mining["cross_franchise_rules_count"] \
        == mining["num_association_rules"]


def test_benchmark_speedup_is_the_measured_ratio(findings):
    """Tỉ số tốc độ phải đúng bằng thời gian Apriori chia thời gian FP-Growth đã đo, không nhân hệ số."""
    records = findings["algorithm_benchmark"]["benchmark_records"]
    assert records
    for r in records:
        assert r["speedup_ratio_sparse"] == pytest.approx(r["apriori_sparse_seconds"] / r["fpgrowth_sparse_seconds"],
                                                          abs=1e-3)
        assert r["speedup_ratio_dense"] == pytest.approx(r["apriori_dense_seconds"] / r["fpgrowth_dense_seconds"],
                                                         abs=1e-3)
        assert r["all_configs_same_itemsets_count"]          # FP-Growth và Apriori tìm cùng số tập phổ biến


def test_network_html_exists():
    html = OUTPUT_DIR / "franchise_cowatch_network.html"
    assert html.exists() and html.stat().st_size > 10_000


@pytest.mark.parametrize("folder", [config.DOCS_FIGURES_DIR, config.OUTPUT_FIGURES_DIR])
@pytest.mark.parametrize("name", TEMPLATE_FIGURES)
def test_figures_exist_at_300_dpi(folder, name):
    path = folder / name
    assert path.exists(), f"thiếu hình {path}"
    dpi = Image.open(path).info.get("dpi")
    assert dpi is not None and dpi[0] >= 299 and dpi[1] >= 299


def test_readme_quick_consumption_code_runs(monkeypatch):
    """Chạy nguyên văn các khối code Python trong docs/08_p08/README.md."""
    readme = (config.REPO_ROOT / "docs" / "08_p08" / "README.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", readme, flags=re.S)
    assert blocks, "README không còn khối code Python nào"
    monkeypatch.chdir(config.REPO_ROOT)
    monkeypatch.setitem(os.environ, "PYTHONIOENCODING", "utf-8")
    for block in blocks:
        exec(compile(block, "docs/08_p08/README.md", "exec"), {"__name__": "readme_example"})
