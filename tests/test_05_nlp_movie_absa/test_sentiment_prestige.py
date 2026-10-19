"""No invented gold labels: test split isolation, accounting and source resolution."""
import importlib
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
base='src.05_nlp_movie_absa'
prestige=importlib.import_module(base+'.studies.prestige.scoring')
awards=importlib.import_module(base+'.studies.prestige.awards_knowledge')
sentiment=importlib.import_module(base+'.studies.sentiment.models')


def movie(text='N/A',title='Example',year='2020',imdb='tt1'):
    return pd.DataFrame([{'tmdb_id':1,'imdb_id':imdb,'omdb_title':title,'year':year,'awards':text}])


def wiki(rows=()):
    return pd.DataFrame(rows,columns=['title','release_year','awards','nominations'])


def score(frame,reference=None):
    return awards.AwardsKnowledgeExtractor().reconcile(frame,wiki() if reference is None else reference)


def test_missing_awards_cpi_is_null_not_numeric_base():
    row=score(movie()).movie_features.iloc[0]
    assert pd.isna(row.prestige_index)
    assert row.score_status=='missing_award_evidence'
    assert pd.isna(row.oscar_wins) and pd.isna(row.generic_wins)
    assert not row.has_award_evidence


@pytest.mark.parametrize('word,generic', [('total',4),('additional',5)])
def test_named_counts_not_double_counted(word,generic):
    text='Won 1 Oscar. '+('5 wins total' if word=='total' else 'Another 5 wins')
    row=score(movie(text)).movie_features.iloc[0]
    assert row.other_wins_used==generic
    assert row.prestige_index==pytest.approx(10+10*np.log(2)+np.log(1+generic))


def test_wiki_nominations_include_wins_and_do_not_add_sources():
    row=score(movie('10 wins & 7 nominations total'),wiki([('Example',2020,3,5)])).movie_features.iloc[0]
    assert row.oscar_wins_used==3 and row.oscar_nonwinning_nominations_used==2
    assert row.other_wins_used==7 and row.other_nonwinning_nominations_used==5
    assert row.oscar_counts_source=='wikipedia_exact_title_year'


def test_oscar_source_conflict_quarantined():
    row=score(movie('Won 2 Oscars.'),wiki([('Example',2020,3,5)])).movie_features.iloc[0]
    assert row.oscar_source_conflict
    assert pd.notna(row.prestige_index)
    assert row.score_status == 'needs_review_partial_evidence'
    assert row.oscar_wins_used==2
    assert row.reconciliation_status=='oscar_count_conflict'


def test_ambiguous_wikipedia_counts_and_wrong_year_not_joined():
    row=score(movie(),wiki([('Example',2020,3,5),('Example',2020,4,6)])).movie_features.iloc[0]
    assert row.match_status=='conflicting_wikipedia_duplicates'
    assert pd.isna(row.prestige_index)
    assert score(movie(),wiki([('Example',2021,3,5)])).movie_features.iloc[0].match_status=='unmatched'


def test_exact_duplicate_rows_collapsed_and_omdb_collision_quarantined():
    reference=wiki([('Example',2020,3,5),('Example',2020,3,5)])
    assert score(movie(),reference).movie_features.iloc[0].oscar_wins_used==3
    both=pd.concat([movie(),movie(imdb='tt2')],ignore_index=True)
    assert score(both,reference).movie_features.match_status.eq('ambiguous_multiple_omdb_movies').all()


def test_alias_requires_same_year_and_named_weights_ordered():
    aliases=pd.DataFrame([{'tmdb_id':1,'release_date':'2020-03-01','title':'Example','original_title':'Alias'}])
    match=prestige.resolve_oscars(movie(),wiki([('Alias',2020,2,3)]),aliases)
    assert match.iloc[0].match_status=='exact_title_year'
    assert score(movie('Won 1 Oscar.')).movie_features.iloc[0].prestige_index > score(movie('Won 1 BAFTA Award.')).movie_features.iloc[0].prestige_index


def test_parsed_awards_facade_and_invalid_counts():
    extractor=awards.AwardsKnowledgeExtractor()
    parsed=extractor.parse_awards(movie('Won 1 Oscar.').assign(movie_key=1).rename(columns={'awards':'awards_raw'}))
    result=extractor.reconcile(parsed,wiki())
    assert result.movie_features.columns.is_unique
    assert result.movie_features.iloc[0].oscar_wins_used==1
    bad=score(movie(),wiki([('Example',2020,4,2)])).movie_features.iloc[0]
    assert bad.match_status=='invalid_wikipedia_counts'
    assert pd.isna(bad.oscar_wins_used)


def test_sentiment_training_only_vocabulary_and_prediction_shapes():
    train=pd.DataFrame({'tag':['great movie','excellent film','boring movie','bad film','space travel','police story'],
                        'label':['positive','positive','negative','negative','neutral','neutral'],
                        'tag_key':['a','b','c','d','e','f']})
    test=pd.DataFrame({'tag':['unseenholdout excellent','unseenholdout bad','unseenholdout space'],
                       'tag_key':['g','h','i']})
    embeddings={key:np.random.default_rng(i).normal(size=8) for i,key in enumerate('abcdefghi')}
    predictions,fitted=sentiment.fit_predict(train,test,42,embeddings)
    assert set(predictions) == {"vader", "most_frequent", "tfidf_logreg", "minilm_logreg"}
    assert set(fitted) == {"most_frequent", "tfidf_logreg", "minilm_logreg"}
    assert all(len(values)==3 for values in predictions.values())
    assert 'unseenholdout' not in fitted['tfidf_logreg'][0].vocabulary_
    assert set(fitted['minilm_logreg'].classes_)=={'positive','negative','neutral'}


def test_delivered_annotations_complete_traceable_and_disjoint():
    directory=Path(__file__).resolve().parents[2]/'data/p05_sentiment_annotation'
    original=pd.read_csv(directory/'sentiment_random_sample.csv')
    balanced=pd.read_csv(directory/'sentiment_curated_balanced.csv')
    sentiment._validate_annotations(original)
    sentiment._validate_annotations(balanced)
    assert original.label.notna().all() and balanced.label.notna().all()
    assert balanced.label.value_counts().nunique()==1
    assert not set(original.tag_key)&set(balanced.tag_key)
    assert original.review_status.eq('user_reviewed').all()
    assert balanced.review_status.eq('user_reviewed').all()
    for frame in [original,balanced,pd.concat([original,balanced])]:
        train,test=sentiment._split_annotations(frame,42)
        assert not set(train.tag_key)&set(test.tag_key)


@pytest.mark.parametrize('statuses,expected', [
    (['user_reviewed', 'user_reviewed'], 'USER_REVIEWED'),
    (['user_reviewed', 'pending_user_review'], 'PROVISIONAL_PENDING_USER_REVIEW'),
    (None, 'PROVISIONAL_PENDING_USER_REVIEW'),
    ([], 'PROVISIONAL_PENDING_USER_REVIEW'),
])
def test_reference_review_requires_explicit_review_of_every_row(statuses, expected):
    frame = pd.DataFrame({'tag': ['good', 'bad']}) if statuses is None else pd.DataFrame({'review_status': statuses})
    assert sentiment.annotation_reference_status(frame) == expected


@pytest.mark.parametrize('text', ['N/A', None, '', 'Unrecognized award text'])
def test_no_usable_award_evidence_never_creates_base_score(text):
    result = score(movie(text))
    row = result.movie_features.iloc[0]
    assert pd.isna(row.prestige_index)
    assert not row.has_award_evidence
    assert result.metrics['missing_prestige_scores'] == 1
    assert row.formula_version == prestige.FORMULA_VERSION


def test_explicit_zero_evidence_can_score_base_and_null_survives_export(tmp_path):
    frame = pd.concat([movie('0 wins & 0 nominations total'), movie(imdb='tt2')], ignore_index=True)
    result = score(frame)
    assert result.movie_features.iloc[0].prestige_index == 10
    assert result.movie_features.iloc[0].has_award_evidence
    for suffix in ['csv', 'parquet']:
        path = tmp_path / f'scores.{suffix}'
        if suffix == 'csv':
            result.movie_features.to_csv(path, index=False)
            restored = pd.read_csv(path)
        else:
            result.movie_features.to_parquet(path, index=False)
            restored = pd.read_parquet(path)
        assert restored.iloc[0].prestige_index == 10
        assert pd.isna(restored.iloc[1].prestige_index)


def test_correlations_exclude_missing_cpi_and_report_support():
    evaluate = importlib.import_module(base + '.studies.prestige.evaluation')
    frame = pd.DataFrame({'prestige_index': [11., 12., 13., np.nan],
                          'has_award_evidence': [True, True, True, False],
                          'imdb_rating': [3., 4., 5., 10.], 'metascore': [30., 40., 50., 100.]})
    result = evaluate.correlations(frame)
    assert result.n.eq(3).all()
    np.testing.assert_allclose(result.spearman_rho, 1.)


def test_prestige_figures_allow_all_scores_missing(tmp_path):
    evaluate = importlib.import_module(base + '.studies.prestige.evaluation')
    figures = importlib.import_module(base + '.studies.prestige.figures')
    frame = score(movie()).movie_features.assign(imdb_rating=8., metascore=70.)
    sensitivity = pd.DataFrame({'variant': ['primary'], 'rank_spearman': [None]})
    figures.plots(frame, evaluate.correlations(frame), sensitivity, tmp_path)
    assert len(list((tmp_path / 'figures').glob('*.png'))) == 4
    assert len(list((tmp_path / 'figures').glob('*.pdf'))) == 4
