"""Experiment suite (ablation, benchmarks, metrics) and the collection-hit fix; no model needed."""

import importlib
import re

import numpy as np
import pandas as pd
import pytest

corpus_module = importlib.import_module("src.06_semantic_search.corpus")
exp = importlib.import_module("src.06_semantic_search.experiments")
eval_module = importlib.import_module("src.06_semantic_search.evaluation")
index_module = importlib.import_module("src.06_semantic_search.index")
search_module = importlib.import_module("src.06_semantic_search.search")
queries_module = importlib.import_module("src.06_semantic_search.freetext_queries")


def movie_row(**overrides):
    row = {
        "title": "Arrival",
        "release_year": 2016,
        "genres": "Drama, Science Fiction",
        "directors": "Denis Villeneuve",
        "top_cast": "Amy Adams, Jeremy Renner",
        "user_tags": "aliens, linguistics",
        "tagline": "Why are they here?",
        "overview": "A linguist is recruited to talk with alien visitors.",
        "omdb_plot": "Twelve spacecraft land around the world and a language expert must decode them.",
    }
    row.update(overrides)
    return pd.Series(row)


# --- document variants -------------------------------------------------------


def test_full_variant_reproduces_the_production_compose_text():
    row = movie_row()
    expected = corpus_module.compose_text(
        row.title, row.release_year, row.genres, row.tagline, row.overview,
        directors=row.directors, top_cast=row.top_cast, omdb_plot=row.omdb_plot, user_tags=row.user_tags,
    )
    assert exp.compose_variant_text(row, exp.VARIANTS["full"]) == expected


def test_title_placement_variants():
    row = movie_row()
    assert exp.compose_variant_text(row, exp.VARIANTS["full"]).startswith("Arrival (2016)")
    assert exp.compose_variant_text(row, exp.VARIANTS["title_end"]).endswith("Arrival (2016)")
    assert "Arrival" not in exp.compose_variant_text(row, exp.VARIANTS["no_title"])


def test_field_ablation_keeps_only_the_selected_fields():
    row = movie_row()
    plot_only = exp.compose_variant_text(row, exp.VARIANTS["plot_only"])
    assert plot_only == f"{row.overview} {row.omdb_plot}"
    with_genres = exp.compose_variant_text(row, exp.VARIANTS["plot_genres"])
    assert with_genres.startswith("Genres: Drama, Science Fiction.") and "Directed by" not in with_genres
    with_people = exp.compose_variant_text(row, exp.VARIANTS["plot_genres_people"])
    assert "Directed by Denis Villeneuve." in with_people and "Keywords" not in with_people


def test_held_out_rows_lose_their_omdb_plot_only():
    corpus = pd.DataFrame([movie_row(), movie_row(title="Sicario", release_year=2015)])
    docs = exp.build_documents(corpus, exp.VARIANTS["full"], held_out_rows={0})
    assert "Twelve spacecraft" not in docs[0]
    assert "Twelve spacecraft" in docs[1]


def test_variant_text_tolerates_missing_fields():
    row = movie_row(directors=None, top_cast=float("nan"), user_tags="", omdb_plot=None)
    text = exp.compose_variant_text(row, exp.VARIANTS["full"])
    assert "Directed by" not in text and "Starring" not in text and "nan" not in text


# --- benchmarks --------------------------------------------------------------


def test_paraphrase_candidates_skip_missing_and_near_copy_plots():
    overview = "A linguist is recruited by the army to talk with alien visitors who landed on Earth."
    corpus = pd.DataFrame(
        {
            "overview": [overview, overview, overview, overview],
            "omdb_plot": [
                "Twelve spacecraft touch down and a language expert races to decode their intent.",
                overview,  # identical copy
                "A linguist is recruited by the army to talk with alien visitors.",  # contained
                None,  # missing
            ],
        }
    )
    assert exp.paraphrase_candidates(corpus).tolist() == [0]


def test_collection_seeds_need_a_second_member_in_the_corpus():
    corpus = pd.DataFrame({"collection_name": ["Alien Collection", "Alien Collection", "Solo Saga", None, ""]})
    assert exp.collection_seeds(corpus).tolist() == [0, 1]


def test_resolve_freetext_targets_matches_title_and_year():
    corpus = pd.DataFrame({"title": ["Dune", "Dune", "Up"], "release_year": [1984, 2021, 2009]})
    rows, en, vi, missing = exp.resolve_freetext_targets(
        corpus, [("Dune", 2021, "sand planet", "hành tinh cát"), ("Heat", 1995, "heist", "cướp")]
    )
    assert rows.tolist() == [1] and en == ["sand planet"] and vi == ["hành tinh cát"]
    assert missing == ["Heat (1995)"]


def test_freetext_queries_are_bilingual_and_never_name_the_film():
    queries = queries_module.FREETEXT_QUERIES
    assert len(queries) == 30
    assert len({(t, y) for t, y, _, _ in queries}) == 30
    for title, year, english, vietnamese in queries:
        assert english.strip() and vietnamese.strip() and 1900 < year <= 2026
        title_words = {w for w in re.findall(r"[a-z]+", title.lower()) if len(w) > 2 and w != "the"}
        query_words = set(re.findall(r"[a-z]+", english.lower()))
        assert not title_words & query_words, f"{title}: query reveals {title_words & query_words}"


# --- metrics -----------------------------------------------------------------


def test_target_ranks_count_ties_against_the_target():
    scores = np.array([[0.9, 0.5, 0.1], [0.0, 0.0, 0.0], [0.2, 0.8, 0.8]])
    assert exp.target_ranks(scores, np.array([0, 1, 1])).tolist() == [1, 3, 2]


def test_recall_and_mean_reciprocal_rank():
    ranks = np.array([1, 2, 11, 4])
    assert exp.recall_at_k(ranks, 1) == 0.25
    assert exp.recall_at_k(ranks, 10) == 0.75
    assert exp.mean_reciprocal_rank(ranks) == pytest.approx((1 + 0.5 + 1 / 11 + 0.25) / 4)


def test_top_k_indices_are_sorted_by_score():
    scores = np.array([[0.1, 0.9, 0.5, 0.7], [0.4, 0.3, 0.2, 0.1]])
    assert exp.top_k_indices(scores, 3).tolist() == [[1, 3, 2], [0, 1, 2]]


def test_collection_hitrate_ignores_the_seed_itself():
    collections = np.array(["A", "A", "B", ""])
    top = np.array([[0, 2], [0, 3], [2, 3]])
    assert exp.collection_hitrate(top, np.array([0, 1, 2]), collections) == pytest.approx(1 / 3)


def test_title_overlap_rate_flags_results_named_after_query_words():
    titles = np.array(["Memory Lane", "Total Recall", "Mind Games"])
    rate = exp.title_overlap_rate(["a thriller about memory and mind games"], np.array([[0, 1, 2]]), titles)
    assert rate == pytest.approx(2 / 3)


# --- evaluation.py collection fix --------------------------------------------


class StubEmbedder:
    model_name = "stub"

    def encode_query(self, text):
        raise AssertionError("not used")


def test_evaluate_retrievers_counts_collection_hits_from_movie_keys():
    def unit(*values):
        v = np.zeros(384, dtype=np.float32)
        v[: len(values)] = values
        return v / np.linalg.norm(v)

    corpus = pd.DataFrame(
        {
            "movie_key": [1, 2, 3, 4],
            "title": ["Alien", "Aliens", "Heat", "Up"],
            "release_year": [1979, 1986, 1995, 2009],
            "genres": ["Horror", "Horror", "Crime", "Animation"],
            "overview": ["a", "b", "c", "d"],
            "collection_name": ["Alien Collection", "Alien Collection", None, None],
            "text": ["alien ship crew", "alien colony marines", "heist crew", "balloon house"],
        }
    )
    embeddings = np.vstack([unit(1, 0), unit(0.95, 0.05), unit(0, 1), unit(0.1, 0.9)]).astype(np.float32)
    engine = search_module.SemanticSearchEngine(
        index_module.SemanticIndex(corpus=corpus, embeddings=embeddings, model_name="stub"), StubEmbedder()
    )
    summary = eval_module.evaluate_retrievers(engine, sample_size=10, seed=0, top_k=1)
    # Alien and Aliens are each other's nearest neighbour, so both collection seeds hit.
    assert summary["sentence_bert"]["collection_hitrate@1"] == 1.0


# --- fine-tuning split ---------------------------------------------------------

finetune_module = importlib.import_module("src.06_semantic_search.finetune")


def test_training_pairs_exclude_benchmark_films_and_hide_the_anchor():
    overview = "A linguist is recruited by the army to talk with alien visitors who landed on Earth."
    plots = [f"Story number {i}: a crew of strangers survives a long winter in the mountains together." for i in range(4)]
    corpus = pd.DataFrame([movie_row(title=f"Film {i}", overview=overview, omdb_plot=plots[i]) for i in range(4)])
    bench = exp.Benchmarks(
        paraphrase_rows=np.array([1]), paraphrase_queries=[plots[1]], paraphrase_pool=4,
        collection_rows=np.array([], dtype=int), genre_rows=np.array([], dtype=int),
        freetext_rows=np.array([3]), freetext_en=["q"], freetext_vi=["q"], freetext_missing=[],
    )
    pairs = finetune_module.training_pairs(corpus, bench, "no_title")
    assert pairs.rows.tolist() == [0, 2]
    assert pairs.anchors == [plots[0], plots[2]]
    for anchor, positive in zip(pairs.anchors, pairs.positives):
        assert anchor not in positive and overview in positive and "Film" not in positive


def test_finetune_config_names_the_saved_model():
    cfg = finetune_module.FineTuneConfig(variant="full", epochs=2)
    assert cfg.name == "ft_minilm_full_e2"
    assert (cfg.learning_rate, cfg.batch_size, cfg.warmup_ratio) == (2e-5, 32, 0.1)
