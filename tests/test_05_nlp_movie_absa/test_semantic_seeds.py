"""Model-seed repeats must preserve data, splits, references and seed provenance."""
import importlib
import json
from pathlib import Path
import sys

import joblib
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
base = 'src.05_nlp_movie_absa.studies.semantic'
pipeline = importlib.import_module(base + '.pipeline')
config_mod = importlib.import_module(base + '.topic_models')


def raw_tags():
    themes = ['space aliens planets galaxy', 'murder detective police crime', 'romance love wedding couple']
    return pd.DataFrame({'movielens_movie_id': range(60), 'movielens_user_id': [i % 5 for i in range(60)],
                         'tag': [themes[i % 3] for i in range(60)]})


def test_model_seed_does_not_change_sample_split_or_reference(tmp_path):
    inputs = []
    for seed in (11, 73):
        path = tmp_path / str(seed); path.mkdir()
        config = config_mod.TopicConfig(seed=seed, corpus_seed=7, n_topics=3, min_df=1)
        inputs.append(pipeline._prepare_topic_inputs(raw_tags(), path, config, 40, .2, 6))
    pd.testing.assert_frame_equal(inputs[0].corpus, inputs[1].corpus)
    assert inputs[0].references == inputs[1].references
    assert inputs[0].vectorizer.vocabulary_ == inputs[1].vectorizer.vocabulary_


@pytest.mark.parametrize('seeds', [(42,), (42, 42)])
def test_repeated_run_rejects_invalid_seeds_before_reading_source(tmp_path, seeds):
    with pytest.raises(ValueError, match='distinct seeds'):
        pipeline.run_comparison('unused.parquet', tmp_path, model_seeds=seeds)
    assert json.loads((tmp_path / 'manifest.json').read_text())['status'] == 'FAILED'


def test_repeated_classical_run_retains_child_manifests_and_fixed_inputs(tmp_path):
    bronze = tmp_path / 'tags.parquet'; raw_tags().to_parquet(bronze, index=False)
    output = tmp_path / 'semantic_study'
    config = config_mod.TopicConfig(n_topics=3, min_df=1, lda_iterations=2, top_words=3, corpus_seed=7)
    pipeline.run_comparison(bronze, output, config, ['lda', 'nmf'], max_documents=60,
                            coherence_documents=12, model_seeds=[11, 42, 73])
    manifest = json.loads((output / 'manifest.json').read_text())
    protocol = manifest['seed_study']
    assert protocol['status'] == 'PASS'
    assert protocol['model_seeds'] == [11, 42, 73]
    assert protocol['primary_seed'] == 42 and protocol['corpus_seed'] == 7
    assert len(pd.read_csv(output / 'seed_metrics.csv')) == 6
    summary = pd.read_csv(output / 'seed_summary.csv')
    assert summary.coherence_cv_count.eq(3).all()
    for seed in [11, 42, 73]:
        directory = output if seed == 42 else output / 'seed_runs' / f'seed_{seed}'
        child = json.loads((directory / 'manifest.json').read_text())
        assert child['status'] == 'COMPLETE' and child['config']['seed'] == seed
        assert child['config']['corpus_seed'] == 7
        assert child['corpus_sha256'] == manifest['corpus_sha256']
        for model in ['lda', 'nmf']:
            assert joblib.load(directory / f'models/{model}.joblib')['model'].random_state == seed
    assert (output / 'figures/seed_comparison.pdf').read_bytes().startswith(b'%PDF')
