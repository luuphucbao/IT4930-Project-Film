"""Corpus scope and text composition for P06."""

import importlib

import pytest

from conftest import requires_gold

corpus = importlib.import_module("src.06_semantic_search.corpus")
config = importlib.import_module("src.06_semantic_search.config")


def test_compose_text_orders_title_genres_tagline_overview():
    text = corpus.compose_text(
        "Motor City",
        2026,
        "Action, Crime",
        "Love will drive you mad.",
        "In 1970s Detroit a man falls for a gangster's girl.",
    )
    assert text == (
        "Motor City (2026) Genres: Action, Crime. "
        "Love will drive you mad. "
        "In 1970s Detroit a man falls for a gangster's girl."
    )


def test_compose_text_with_enrichments():
    text = corpus.compose_text(
        "Inception",
        2010,
        "Action, Sci-Fi",
        "Your mind is the scene of the crime.",
        "Cobb steals corporate secrets through dream-sharing technology.",
        directors="Christopher Nolan",
        top_cast="Leonardo DiCaprio, Joseph Gordon-Levitt, Elliot Page",
        omdb_plot="A thief who steals corporate secrets through the use of dream-sharing technology is given the inverse task of planting an idea into the mind of a C.E.O.",
        user_tags="dream, mindfuck, heist, reality",
    )
    assert "Directed by Christopher Nolan." in text
    assert "Starring: Leonardo DiCaprio" in text
    assert "Keywords: dream, mindfuck" in text
    assert "Your mind is the scene of the crime." in text
    assert "Cobb steals corporate secrets" in text


def test_compose_text_does_not_double_the_trailing_period():
    text = corpus.compose_text("Dusk", 2026, "Horror", "Fear the dark.", "Something stirs.")
    assert ".." not in text


def test_compose_text_skips_missing_optional_parts():
    text = corpus.compose_text("Dusk", 2026, "", "", "When a series of unexplained events begin.")
    assert text == "Dusk (2026) When a series of unexplained events begin."


def test_compose_text_tolerates_missing_year():
    assert corpus.compose_text("Untitled", None, "", "", "Plot.") == "Untitled Plot."


@requires_gold
def test_corpus_is_restricted_to_the_tmdb_slice():
    frame = corpus.load_corpus()
    assert len(frame) >= 10000
    assert frame["movie_key"].is_unique
    # The MovieLens archive rows carry no overview, so they must never appear.
    assert (
        (frame["overview"].str.len().fillna(0) >= config.MIN_OVERVIEW_CHARS)
        | (frame["omdb_plot"].str.len().fillna(0) >= config.MIN_OVERVIEW_CHARS)
    ).all()
    # The updated lakehouse covers 100 years of cinema (1920 to 2026)
    assert frame["release_year"].min() <= 1950
    assert frame["release_year"].max() >= 2026
    assert frame["release_year"].nunique() >= 90

    # Ensure classic benchmark titles are present for interactive demo
    titles = set(frame["title"].values)
    for expected in ["Inception", "Interstellar", "Arrival", "Contact", "The Matrix", "Memento", "The Prestige"]:
        assert expected in titles, f"{expected} missing from enriched corpus"


@requires_gold
def test_corpus_text_is_never_blank_and_carries_the_title():
    frame = corpus.load_corpus()
    assert frame["text"].str.strip().str.len().gt(0).all()
    assert frame.apply(lambda row: row["title"] in row["text"], axis=1).all()


@requires_gold
def test_corpus_stats_report_the_scope_handed_to_p09():
    stats = corpus.corpus_stats(corpus.load_corpus())
    assert stats["catalog_source"] == config.CATALOG_SOURCE
    assert stats["movies"] > stats["with_genres"] > 0
    assert stats["with_directors"] > 0
    assert stats["distinct_years"] >= 90
    assert stats["mean_overview_chars"] > 0


@requires_gold
def test_min_overview_chars_filter_is_honoured():
    strict = corpus.load_corpus(min_overview_chars=200)
    loose = corpus.load_corpus()
    assert 0 < len(strict) < len(loose)
    assert ((strict["overview"].str.len() >= 200) | (strict["omdb_plot"].str.len() >= 200)).all()
