"""Controlled fixtures verify baselines/protocol; reported results use real data."""
import importlib
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
base = "src.05_nlp_movie_absa"
embedding_mod = importlib.import_module(base + ".shared.embeddings")
corpus_mod = importlib.import_module(base + ".studies.semantic.corpus")
topic_mod = importlib.import_module(base + ".studies.semantic.topic_models")
eval_mod = importlib.import_module(base + ".studies.semantic.evaluation")
sentiment = importlib.import_module(base + ".studies.sentiment.models")
awards = importlib.import_module(base + ".studies.prestige.awards_regex")


@pytest.fixture
def corpus():
    texts = ["space aliens planets galaxy", "murder detective police crime", "romance love wedding couple"]
    tags = pd.DataFrame([(i, i, texts[i % 3]) for i in range(60)],
                        columns=["movie_key", "movielens_movie_id", "tag"])
    return corpus_mod.split_corpus(corpus_mod.build_corpus(tags, 60))


def test_corpus_reproducible_and_split_disjoint(corpus):
    assert set(corpus[corpus.split.eq("train")].document_id).isdisjoint(corpus[corpus.split.eq("test")].document_id)
    assert corpus.document_id.is_unique
    pd.testing.assert_frame_equal(corpus, corpus_mod.split_corpus(corpus.drop(columns="split")))
    assert corpus_mod.corpus_digest(corpus) == corpus_mod.corpus_digest(corpus.copy())


@pytest.mark.parametrize("name", ["lda", "nmf"])
def test_classical_shared_vocabulary_and_oov(name, corpus, tmp_path):
    config = topic_mod.TopicConfig(n_topics=3, min_df=1, top_words=3, lda_iterations=3)
    train = corpus[corpus.split.eq("train")].text.tolist()
    test = corpus[corpus.split.eq("test")].text.tolist() + ["the and 123"]
    vectorizer, train_counts, test_counts = topic_mod.vectorize(train, test, config)
    result = topic_mod.fit_classical(name, vectorizer, train_counts, test_counts, config)
    assert len(result.topics) == 3
    assert result.test_labels[-1] == -1
    metrics, per_topic = eval_mod.topic_metrics(result.topics, result.test_labels, test,
                                               vectorizer.build_analyzer(), 3)
    assert metrics["coherence_cv"] is not None
    assert len(per_topic) == 3
    assert metrics["test_noise_fraction"] > 0
    # Persistence coverage belongs to the active LDA implementation.
    import joblib
    path = tmp_path / f"{name}.joblib"
    joblib.dump(result.model, path)
    restored = joblib.load(path)
    restored_counts = restored["vectorizer"].transform(test)
    assert (restored_counts != test_counts).nnz == 0
    matrix = restored["tfidf"].transform(restored_counts) if name == "nmf" else restored_counts
    np.testing.assert_allclose(
        restored["model"].transform(matrix),
        result.model["model"].transform(matrix))
    if name == "nmf":
        from sklearn.feature_extraction.text import TfidfTransformer
        np.testing.assert_allclose(restored["tfidf"].idf_, TfidfTransformer().fit(train_counts).idf_)
        assert result.extra["heldout_perplexity"] is None


def test_sentiment_no_ground_truth_and_leakage():
    assert sentiment.evaluate_sentiment()["vader"]["macro_f1"] is None
    frame = pd.DataFrame({"tag": ["Good", "good"], "label": ["positive", "positive"], "split": ["train", "test"]})
    with pytest.raises(ValueError, match="leakage"):
        sentiment.evaluate_sentiment(frame)


def test_vader_polarity_without_obsolete_topic_model():
    predictions, scores = sentiment.vader_predictions(["excellent", "not good", "the and"])
    assert predictions.tolist() == ["positive", "negative", "neutral"]
    assert scores[0] >= .05 and scores[1] <= -.05 and scores[2] == 0


def test_sentiment_dummy_evaluated_against_independent_labels():
    frame = pd.DataFrame({"tag": ["excellent", "awful", "camera", "great", "terrible", "cinema"],
                          "label": ["positive", "negative", "neutral"] * 2,
                          "split": ["train"] * 3 + ["test"] * 3})
    result = sentiment.evaluate_sentiment(frame)
    assert result["status"] == "EVALUATED"
    for method in ("vader", "most_frequent"):
        assert 0 <= result[method]["macro_f1"] <= 1
    assert set(result) == {"status", "train_tags", "test_tags", "label_order", "vader", "most_frequent"}
    assert result == sentiment.evaluate_sentiment(frame)


def test_awards_regex_keeps_missing_and_ambiguous_counts():
    assert awards.parse_awards_text("N/A")["oscar_wins"] is None
    result = awards.parse_awards_text("Won 2 Oscars. Another 10 wins & 5 nominations.")
    assert result["oscar_wins"] == 2 and result["generic_wins"] == 10
    assert result["oscar_nominations"] is None
    assert awards.parse_awards_text("Nominated for 1 Oscar.")["oscar_nominations"] == 1
    assert awards.parse_awards_text("1 win and 2 wins")["parse_status"] == "ambiguous"
    frame = pd.DataFrame({"awards_raw": ["Won 2 Oscars.", "N/A"], "oscar_wins": [2, 0]}, index=[10, 20])
    assert awards.evaluate_awards(frame)["fields"]["oscar_wins"]["exact_match"] == .5


def test_bertopic_real_clustering_with_controlled_embeddings(corpus):
    pytest.importorskip("bertopic")
    config = topic_mod.TopicConfig(n_topics=25, min_df=1, top_words=3, min_cluster_size=5, min_samples=2, n_neighbors=5)
    mask = corpus.split.eq("train").to_numpy()
    train, test = corpus.loc[mask].text.tolist(), corpus.loc[~mask].text.tolist()
    train = [text + " sci-fi pièce" for text in train]
    vectorizer, _, _ = topic_mod.vectorize(train, test, config)
    rng = np.random.default_rng(42)
    # Fixtures test clustering mechanics; embeddings are not used as research results.
    embeddings = rng.normal(0, .01, (len(corpus), 8))
    embeddings[np.arange(len(corpus)), corpus.document_id.to_numpy() % 3] += 3
    result = topic_mod.fit_bertopic(train, test, vectorizer, embeddings[mask], embeddings[~mask], config)
    # Classical K=25 must not force, merge or reject the three natural clusters.
    assert len(result.topics) == 3
    assert len(set(result.train_labels) - {-1}) == 3
    assert result.extra["initial_topic_count"] == 3
    assert result.extra["requested_topic_count"] is None
    assert result.model.nr_topics is None
    np.testing.assert_array_equal(result.train_labels == -1, result.model.hdbscan_model.labels_ == -1)
    assert len(result.test_labels) == len(test)
    assert result.extra["outliers_reassigned"] is False


def test_runner_end_to_end_without_bertopic_download(tmp_path):
    runner = importlib.import_module(base + ".studies.semantic.pipeline")
    output = tmp_path / "comparison"
    bronze_path = tmp_path / "tags.parquet"
    themes = ["space aliens planets galaxy", "murder detective police crime", "romance love wedding couple"]
    # Semantic needs only raw tag events: no Awards/Wikipedia/Lakehouse fixture.
    pd.DataFrame({"movielens_movie_id": range(60), "movielens_user_id": np.arange(60) % 5,
                  "tag": [themes[i % 3] for i in range(60)]}).to_parquet(bronze_path, index=False)
    runner.run_comparison(bronze_path, output, topic_mod.TopicConfig(
        n_topics=3, min_df=1, top_words=3, lda_iterations=2), models=["lda", "nmf"],
        max_documents=60, coherence_documents=12)
    import json, hashlib
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["status"] == "COMPLETE"
    assert manifest["train_document_count"] == 48
    assert manifest["test_document_count"] == 12
    assert manifest["tag_filter"]["input_events"] == 60
    assert (output / "tag_filter/canonical_tags.parquet").exists()
    assert manifest["study"] == "semantic"
    assert set(manifest["input_summary"]) == {"tags"}
    assert not (output / "sentiment_metrics.json").exists()
    assert not (output / "awards_metrics.json").exists()
    assert set(pd.read_csv(output / "comparison.csv").model) == {"lda", "nmf"}
    assert (output / "models/nmf.joblib").is_file()
    assert (output / "nmf_topics.csv").is_file()
    assert (output / "figures/comparison.pdf").is_file()
    for name, info in manifest["files"].items():
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == info["sha256"]


def test_runner_failure_marks_output_incomplete(tmp_path, monkeypatch):
    runner = importlib.import_module(base + ".studies.semantic.pipeline")
    def fail(*args, **kwargs):
        raise RuntimeError("controlled failure")
    monkeypatch.setattr(runner, "_run_comparison", fail)
    with pytest.raises(RuntimeError, match="controlled failure"):
        runner.run_comparison(None, tmp_path)
    import json
    assert json.loads((tmp_path / "manifest.json").read_text())["status"] == "FAILED"


def test_embedding_chunks_are_pooled_without_truncating(monkeypatch):
    st = pytest.importorskip("sentence_transformers")
    class Tokenizer:
        def num_special_tokens_to_add(self, **kwargs):
            return 2
        def encode(self, text, **kwargs):
            return list(range(len(text)))
        def decode(self, ids, **kwargs):
            return "x" * len(ids)
    class Encoder:
        tokenizer = Tokenizer()
        max_seq_length = 6
        def encode(self, chunks, **kwargs):
            assert all(len(chunk) <= 4 for chunk in chunks)
            return np.array([[len(chunk), 1.] for chunk in chunks])
    monkeypatch.setattr(st, "SentenceTransformer", lambda *a, **kw: Encoder())
    vectors, metadata = embedding_mod.embed_documents(["abcdefghi", "z"], "fixture", topic_mod.TopicConfig())
    expected = np.array([33./9., 1.])
    expected /= np.linalg.norm(expected)
    assert np.allclose(vectors[0], expected)
    assert metadata["embedding_chunks"] == 4
    assert metadata["multi_chunk_documents"] == 1


def test_coherence_missing_reference_words_are_explicit():
    from sklearn.feature_extraction.text import CountVectorizer
    analyzer = CountVectorizer().build_analyzer()
    topics = {0: ["space", "galaxy", "unobserved"], 1: ["missing", "alsoabsent"]}
    result, per_topic = eval_mod.topic_metrics(topics, np.array([0, -1]),
                                              ["space galaxy", "space planets", "murder crime"], analyzer, 3)
    assert result["topic_word_reference_coverage"] == .4
    assert result["coherence_evaluated_topics"] == 1
    assert result["coherence_excluded_topics"] == 1
    assert per_topic[1] is None
    assert result["coherence_status"].startswith("PARTIAL")


def test_coherence_all_noise_is_unavailable():
    result, values = eval_mod.topic_metrics({}, [-1, -1], ["space galaxy"], str.split)
    assert result["coherence_cv"] is None
    assert result["test_noise_fraction"] == 1
    assert values == {}
