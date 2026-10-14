"""Corpus scope and text composition for P06."""

import importlib

import pytest

from conftest import requires_gold

corpus = importlib.import_module("src.06_semantic_search.corpus")
config = importlib.import_module("src.06_semantic_search.config")


def test_compose_text_orders_title_genres_tagline_overview():
    text = corpus.compose_text(
        "Motor City", 2026, "Action, Crime", "Love will drive you mad.", "In 1970s Detroit a man falls for a gangster's girl."
    )
    assert text == (
        "Motor City (2026) Genres: Action, Crime. "
        "Love will drive you mad. "
        "In 1970s Detroit a man falls for a gangster's girl."
    )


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
    assert len(frame) > 5000
    assert frame["movie_key"].is_unique
    # The MovieLens archive rows carry no overview, so they must never appear.
    assert frame["overview"].notna().all()
    assert (frame["overview"].str.len() >= config.MIN_OVERVIEW_CHARS).all()
    assert set(frame["release_year"].unique()) == {2026}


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
    assert stats["mean_overview_chars"] > 0


@requires_gold
def test_min_overview_chars_filter_is_honoured():
    strict = corpus.load_corpus(min_overview_chars=200)
    loose = corpus.load_corpus()
    assert 0 < len(strict) < len(loose)
    assert (strict["overview"].str.len() >= 200).all()
