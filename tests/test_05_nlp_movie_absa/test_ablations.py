"""Protocol invariants on fixtures; research results come from real Bronze runs."""
import importlib
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import silhouette_score

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
base = "src.05_nlp_movie_absa"
config_mod = importlib.import_module(base + ".studies.semantic.ablations.config")
reducers = importlib.import_module(base + ".studies.semantic.ablations.reducers")
representation = importlib.import_module(base + ".studies.semantic.ablations.representations")
metrics = importlib.import_module(base + ".studies.semantic.ablations.metrics")
experiment = importlib.import_module(base + ".studies.semantic.ablations.experiment")
runner = importlib.import_module(base + ".run_ablation")
reporting = importlib.import_module(base + ".studies.semantic.ablations.reporting")


@pytest.fixture
def fixture_data():
    rng = np.random.default_rng(4)
    themes = ["space alien galaxy planet", "murder detective crime police", "love wedding romance couple"]
    docs = [themes[i // 15] + " " + chr(97+i//26) + chr(97+i%26) for i in range(45)]
    tags = pd.DataFrame({"tag_key": [f"key{i}" for i in range(45)], "tag": docs})
    vectors = np.eye(8)[np.arange(45)//15] + rng.normal(0, .015, (45, 8))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    movies = pd.DataFrame({"document_id": range(15), "text": [" ".join(docs[i::15]) for i in range(15)]})
    return tags, movies, vectors


def test_config_and_output_guards(tmp_path):
    for seeds in ((1,), (1, 1)):
        with pytest.raises(ValueError, match="seeds"):
            config_mod.AblationConfig(seeds=seeds).validate()
    with pytest.raises(ValueError):
        config_mod.AblationConfig(tsne_iterations=249).validate()
    (tmp_path / "existing.txt").write_text("keep")
    with pytest.raises(ValueError, match="empty"):
        runner.run_ablation("unused.parquet", tmp_path)
    assert (tmp_path / "existing.txt").read_text() == "keep"


def test_weighting_never_mutates_shared_counts_or_labels(fixture_data):
    tags, _, _ = fixture_data
    labels = np.repeat(np.arange(3), 15)
    labels[-1] = -1
    digest = metrics.label_digest(labels)
    vectorizer, counts, ids = representation.class_counts(tags.tag.tolist(), labels, 500)
    original = counts.copy()
    for method in representation.WEIGHTINGS:
        topics, weights, _ = representation.keyword_representation(vectorizer, counts, ids, method, 5)
        assert set(topics) == {0, 1, 2}
        assert all(len(words) == 5 for words in topics.values())
        assert np.isfinite(weights.data).all()
        assert (counts != original).nnz == 0
        assert metrics.label_digest(labels) == digest


@pytest.mark.parametrize("method,dimensions", [("umap_5d", 5), ("umap_2d", 2),
                                               ("tsne_2d", 2), ("pca_5d", 5)])
def test_real_reducers_and_hdbscan(method, dimensions, fixture_data):
    _, _, vectors = fixture_data
    config = config_mod.AblationConfig(tsne_iterations=250, min_cluster_size=5, min_samples=2)
    _, reduced = reducers.reduce_embeddings(vectors, method, 11, config)
    _, labels = reducers.cluster_projection(reduced, config)
    assert reduced.shape == (len(vectors), dimensions)
    assert np.isfinite(reduced).all()
    assert len(labels) == len(vectors)


def test_original_geometry_and_missing_noise_metrics(fixture_data):
    _, _, vectors = fixture_data
    config = config_mod.AblationConfig(geometry_sample=100)
    labels = np.repeat(np.arange(3), 15)
    result = metrics.geometry_scores(vectors, labels, None, config)
    assert result["silhouette_original"] == pytest.approx(silhouette_score(vectors, labels, metric="cosine"))
    assert result["trustworthiness"] is None
    noise = metrics.geometry_scores(vectors, np.full(len(vectors), -1), vectors[:, :2], config)
    assert noise["coverage"] == 0
    assert noise["silhouette_original"] is None
    assert 0 <= noise["trustworthiness"] <= 1


def test_ari_permutation_and_noise_are_explicit():
    assignments = {("model", "demo", 11): np.array([0, 0, 1, 1, -1]),
                   ("model", "demo", 42): np.array([2, 2, 0, 0, -1])}
    row = metrics.seed_stability(assignments).iloc[0]
    assert row.ari_all == row.ari_common_nonnoise == 1
    assert row.common_nonnoise_fraction == .8
    noise = {("model", "demo", i): np.full(5, -1) for i in (11, 42)}
    row = metrics.seed_stability(noise).iloc[0]
    assert row.ari_all == 1 and pd.isna(row.ari_common_nonnoise)
    assert row.status.startswith("UNAVAILABLE")
    assignments["model", "demo", 42] = np.array([0])
    with pytest.raises(ValueError, match="same tag universe"):
        metrics.seed_stability(assignments)


def test_coherence_undefined_is_not_zero():
    result = metrics.coherence_scores({0: ["absent", "missing"]}, ["space galaxy"], str.split, 2)
    assert result["c_v"] is None and result["c_npmi"] is None
    assert result["word_reference_coverage"] == 0
    assert result["status"] == "UNAVAILABLE"


def test_multiseed_orchestration_match_k_and_fixed_labels(tmp_path, fixture_data, monkeypatch):
    tags, movies, vectors = fixture_data
    config = config_mod.AblationConfig(seeds=(11, 42), top_words=3, lda_iterations=2,
                                      min_cluster_size=5, min_samples=2, geometry_sample=45)
    # Reducer algorithms are exercised separately above; isolate orchestration here.
    monkeypatch.setattr(experiment, "reduce_embeddings",
                        lambda embeddings, method, seed, cfg: (None, embeddings[:, :5].copy()))
    results, stability = experiment.run_experiments(tags, movies, vectors, tmp_path, config)
    assert len(results) == 24  # (4 reducers + 5 weightings + 3 models) × 2 seeds
    assert len(stability) == 12
    for seed in config.seeds:
        rows = results[results.seed.eq(seed)]
        weights = rows[rows.group.eq("weighting")]
        baseline = rows[(rows.group == "reduction") & (rows.variant == "umap_5d")].iloc[0]
        assert weights.labels_sha256.nunique() == 1
        assert set(weights.fixed_cluster_labels_sha256) == {baseline.labels_sha256}
        models = rows[rows.group.eq("model")]
        assert set(models.match_k) == {baseline.n_topics}
        assert set(models.n_topics) == {baseline.n_topics}
        assert models[models.variant.str.startswith("lda")].trustworthiness.isna().all()
    for path in tmp_path.rglob("labels.parquet"):
        assert pd.read_parquet(path).tag_key.tolist() == tags.tag_key.tolist()
    reporting.save_report(tmp_path)
    assert (tmp_path / "figures/model.png").stat().st_size > 0
    assert (tmp_path / "figures/model.pdf").read_bytes().startswith(b"%PDF")
    assert "A3 — giới hạn đánh giá" in (tmp_path / "REPORT.md").read_text(encoding="utf-8")


def test_sampling_reproducible_and_movie_reference_uses_selected_tags():
    events = pd.DataFrame([(i % 10, f"key{i}", f"space tag{i}") for i in range(50)],
                          columns=["movielens_movie_id", "tag_key", "tag"])
    config = config_mod.AblationConfig(max_movies=5, max_tags=12)
    tags, movies = experiment.prepare_universe(events, config)
    other, _ = experiment.prepare_universe(events.sample(frac=1, random_state=19), config)
    pd.testing.assert_frame_equal(tags, other)
    assert len(tags) == 12 and len(movies) <= 5
    selected = events[events.tag_key.isin(tags.tag_key)]
    for row in movies.itertuples():
        expected = sorted(selected[selected.movielens_movie_id.eq(row.document_id)].tag.unique())
        assert row.text == " ".join(expected)


def test_failed_staging_does_not_publish_partial_artifacts(tmp_path, monkeypatch):
    output = tmp_path / "failed"
    def fail_after_partial_write(bronze_tags, stage, config, model):
        (stage / "results.csv").write_text("partial data")
        raise RuntimeError("fixture failure")
    monkeypatch.setattr(runner, "_run_ablation", fail_after_partial_write)
    with pytest.raises(RuntimeError, match="fixture failure"):
        runner.run_ablation("unused.parquet", output)
    assert not (output / "results.csv").exists()
    assert json.loads((output / "manifest.json").read_text())["status"] == "FAILED"
    assert not list(tmp_path.glob(".p05-ablation-*"))
