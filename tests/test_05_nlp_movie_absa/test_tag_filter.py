"""Test normalization, union support, ranking and actual Parquet integration."""
import importlib
from pathlib import Path
import sys
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
module = importlib.import_module("src.05_nlp_movie_absa.studies.semantic.tag_filter")


def test_soft_and_hard_unicode_normalization():
    assert module.soft_normalize("  ＳＣＩ-ＦＩ\t Movie \n") == "sci-fi movie"
    assert module.hard_normalize(" Sci-Fi ") == module.hard_normalize("sci fi") == "scifi"
    assert module.hard_normalize("Not good!") == "notgood"
    assert module.hard_normalize("điện ảnh") == "điệnảnh"
    assert module.hard_normalize(" !!! ") == ""
    assert module.soft_normalize(None) == module.soft_normalize(pd.NA) == ""


def test_ranking_uses_distinct_users_not_event_volume_and_union_support():
    # One user floods sci-fi; three users choose sci fi. A user can use both.
    rows = [(1, i, " SCI-FI ") for i in range(10)] + [(u, 1, "sci fi") for u in (1, 2, 3)]
    rows += [(None, 1, "scifi"), (4, 1, "!!!"), (5, 1, None)]
    frame = pd.DataFrame(rows, columns=["movielens_user_id", "movielens_movie_id", "tag"])
    result = module.filter_tags(frame)
    winner = result.canonical_tags.iloc[0]
    assert winner.tag == "sci fi"
    assert winner.representative_user_count == 3
    assert winner.distinct_user_count == 3  # union, not 1 + 3
    assert winner.event_count == 14
    assert result.events.tag.eq("sci fi").all()
    assert result.metrics["rejected_events"] == 2
    assert len(result.events) + result.metrics["rejected_events"] == len(frame)
    assert result.events.tag_original.iloc[0] == " SCI-FI "


def test_ties_are_deterministic_event_count_then_lexical():
    frame = pd.DataFrame([(1, 1, "sci-fi"), (1, 2, "sci-fi"), (2, 1, "sci fi")],
                         columns=["movielens_user_id", "movielens_movie_id", "tag"])
    result = module.filter_tags(frame)
    assert result.canonical_tags.iloc[0].tag == "sci-fi"
    tied = frame.iloc[[0, 2]]
    a = module.filter_tags(tied).canonical_tags
    b = module.filter_tags(tied.iloc[::-1]).canonical_tags
    pd.testing.assert_frame_equal(a, b)
    assert a.iloc[0].tag == "sci fi"


def test_missing_user_column_is_not_guessed():
    with pytest.raises(ValueError, match="movielens_user_id"):
        module.filter_tags(pd.DataFrame({"tag": ["x"], "movielens_movie_id": [1]}))


def test_parquet_source_and_exports_never_modified(tmp_path):
    source = tmp_path / "bronze.parquet"
    frame = pd.DataFrame({"movielens_user_id": [1, 2], "movielens_movie_id": [10, 20],
                          "tag": ["Sci-Fi", "sci fi"]})
    frame.to_parquet(source, index=False)
    before = source.read_bytes()
    result = module.filter_bronze_tags(source)
    output = tmp_path / "output"
    result.save(output)
    assert source.read_bytes() == before
    assert len(result.metrics["source_sha256"]) == 64
    canonical = pd.read_parquet(output / "canonical_tags.parquet")
    assert canonical.tag_key.is_unique
    for path in output.glob("*.parquet"):
        assert "movielens_user_id" not in pd.read_parquet(path).columns
    assert pd.read_parquet(output / "movie_tag_counts.parquet").event_count.sum() == 2


def test_empty_and_punctuation_only_inputs(tmp_path):
    for values in ([], ["!!", None, "  "]):
        frame = pd.DataFrame({"movielens_user_id": [1]*len(values),
                              "movielens_movie_id": [1]*len(values), "tag": values})
        result = module.filter_tags(frame)
        assert result.canonical_tags.empty and result.events.empty
        result.save(tmp_path / f"empty-{len(values)}")


def test_hard_key_collisions_remain_auditable():
    frame = pd.DataFrame({"movielens_user_id": [1, 2], "movielens_movie_id": [10, 20], "tag": ["c++", "c#"]})
    result = module.filter_tags(frame)
    assert result.canonical_tags.iloc[0].tag_key == "c"
    assert set(result.variants.tag_soft) == {"c++", "c#"}
    assert result.metrics["keys_with_multiple_variants"] == 1


def test_annotation_aliases_cannot_cross_splits():
    sentiment = importlib.import_module("src.05_nlp_movie_absa.studies.sentiment.models")
    frame = pd.DataFrame({"tag": ["sci-fi", "sci fi"], "label": ["neutral", "neutral"], "split": ["train", "test"]})
    with pytest.raises(ValueError, match="leakage"):
        sentiment.evaluate_sentiment(frame)


def test_reviewed_splits_preserve_meaning_and_original_variants():
    values = ['3', ':3', '<3', 's word', 's-word', 'sword', 'disney', 'disney+']
    frame = pd.DataFrame({'tag': values, 'movielens_user_id': range(len(values)),
                          'movielens_movie_id': [1] * len(values)})
    result = module.filter_tags(frame)
    keys = result.events.set_index('tag_original').tag_key
    assert len(set(keys.loc[['3', ':3', '<3']])) == 3
    assert keys['s word'] == keys['s-word'] != keys['sword']
    assert keys['disney'] != keys['disney+']
    assert set(result.variants.tag_soft) == set(values)
    assert result.events.tag_original.tolist() == values


def test_reviewed_display_override_keeps_distinct_support_and_encoding():
    values = ['alternating time lines', 'alternating time lines', 'alternating timelines',
              'alternative time line', 'alternative timeline', "did'nt get it",
              'almodãƒâ3var', 'almodãƒâ3var!!!!']
    frame = pd.DataFrame({'tag': values, 'movielens_user_id': [1, 1, 2, 3, 4, 5, 6, 7],
                          'movielens_movie_id': range(len(values))})
    result = module.filter_tags(frame)
    canonical = result.canonical_tags.set_index('tag_key')
    assert canonical.loc['alternatingtimelines', 'tag'] == 'alternating timelines'
    assert canonical.loc['alternatingtimelines', 'distinct_user_count'] == 2
    assert canonical.loc['alternatingtimelines', 'event_count'] == 3
    assert canonical.loc['alternativetimeline', 'tag'] == 'alternative timeline'
    assert canonical.loc['didntgetit', 'tag'] == "didn't get it"
    # Preserve snapshot representative even if ranking differs in a new sample.
    assert canonical.loc['almodãƒâ3var', 'tag'] == 'almodãƒâ3var!!!!'
    assert result.policy_audit.tag_soft.eq('alternating time lines').any()


def test_filmaffinity_scale_and_unknown_values():
    values = ['55 filmaffinity', '5.5-filmaffinity', '6,2-filmaffinity',
              '6.2-filmaffinity', '10-filmaffinity', '100 filmaffinity',
              '0-filmaffinity', '999-filmaffinity', 'filmaffinity top pick']
    frame = pd.DataFrame({'tag': values, 'movielens_user_id': range(len(values)),
                          'movielens_movie_id': [1] * len(values)})
    result = module.filter_tags(frame)
    events = result.events.set_index('tag_original')
    assert events.loc['55 filmaffinity', 'tag'] == '5.5-filmaffinity'
    assert events.loc['55 filmaffinity', 'tag_key'] == events.loc['5.5-filmaffinity', 'tag_key']
    assert events.loc['6,2-filmaffinity', 'tag'] == '6.2-filmaffinity'
    assert events.loc['100 filmaffinity', 'tag'] == '10-filmaffinity'
    assert events.loc['0-filmaffinity', 'tag'] == '0-filmaffinity'
    assert events.loc['999-filmaffinity', 'tag'] == '999-filmaffinity'
    assert events.loc['filmaffinity top pick', 'tag'] == 'filmaffinity top pick'
