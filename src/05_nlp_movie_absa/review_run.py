# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/review_run.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Kiểm thử nghiệm thu toàn vẹn manifest, mã băm SHA-256, độ khớp dự đoán từ checkpoint cảm xúc và quy tắc thiếu CPI.
# ==============================================================================
"""Verify saved P05 run inventories and sentiment predictions/checkpoints.

This acceptance check describes one run; it does not validate future inputs or
replace scientific review of topic meaning, labels, or source conflicts.
"""
from pathlib import Path
import argparse
import hashlib
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score


# Kiểm tra chéo toàn bộ manifest, dung lượng/SHA-256 tệp, dự đoán từ checkpoint cảm xúc và điều kiện thiếu điểm uy tín CPI.
def verify(root):
    root = Path(root)
    checked = 0
    for path in root.rglob('manifest.json'):
        manifest = json.loads(path.read_text())
        assert manifest['status'] == 'COMPLETE', str(path)
        for name, entry in manifest.get('files', {}).items():
            target = path.parent / name
            assert target.stat().st_size == entry['bytes'], str(target)
            assert hashlib.sha256(target.read_bytes()).hexdigest() == entry['sha256'], str(target)
            checked += 1
        for name, digest in manifest.get('seed_study', {}).get('nested_manifest_sha256', {}).items():
            target = path.parent / name
            if target.is_dir():
                target /= 'manifest.json'
            assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
    aggregate = json.loads((root / 'studies_manifest.json').read_text())
    assert aggregate['status'] == 'COMPLETE'
    for child in aggregate['studies'].values():
        assert hashlib.sha256((root / child['manifest']).read_bytes()).hexdigest() == child['manifest_sha256']
    directory = root / 'sentiment_study'
    predictions = pd.read_csv(directory / 'test_predictions.csv')
    scores = pd.read_csv(directory / 'metrics.csv')
    for row in scores.itertuples():
        sample = predictions[(predictions.dataset == row.dataset) & (predictions.seed == row.seed)
                             & (predictions.model == row.model)]
        assert len(sample) == row.test_tags
        assert np.isclose(accuracy_score(sample.label, sample.prediction), row.accuracy)
        assert np.isclose(f1_score(sample.label, sample.prediction, labels=['negative','neutral','positive'],
                                  average='macro', zero_division=0), row.macro_f1)
    order = pd.read_csv(directory / 'embedding_order.csv').tag_key.tolist()
    vectors = dict(zip(order, np.load(directory / 'embeddings.npy')))
    fitted_count = 0
    splits = 0
    for path in directory.glob('*_seed_*_models.joblib'):
        name = path.name.removesuffix('_models.joblib')
        dataset, seed = name.rsplit('_seed_', 1)
        frame = pd.read_csv(directory / f'{name}_split.csv')
        train, test = frame[frame.split == 'train'], frame[frame.split == 'test']
        assert not set(train.tag_key) & set(test.tag_key)
        fitted = joblib.load(path)  # Only locally created, trusted checkpoints.
        for model, estimator in fitted.items():
            values = (np.zeros((len(test), 1)) if model == 'most_frequent' else
                      np.stack([vectors[key] for key in test.tag_key]) if model == 'minilm_logreg' else test.tag)
            actual = estimator.predict(values)
            expected = predictions[(predictions.dataset == dataset) & (predictions.seed == int(seed))
                                   & (predictions.model == model)].set_index('tag_key').loc[test.tag_key, 'prediction']
            assert np.array_equal(actual, expected.to_numpy()), (name, model)
            fitted_count += 1
        splits += 1
    features = pd.read_parquet(root / 'prestige_study/movie_prestige.parquet')
    assert features.loc[~features.has_award_evidence, 'prestige_index'].isna().all()
    assert features.loc[features.has_award_evidence, 'prestige_index'].notna().all()
    errors = pd.read_csv(directory / 'errors_for_review.csv')
    assert len(errors) == int(predictions.label.ne(predictions.prediction).sum())
    return {'status': 'PASS', 'inventory_entries_verified': checked,
            'sentiment_metric_rows': len(scores), 'sentiment_prediction_rows': len(predictions),
            'checkpoint_models_verified': fitted_count, 'disjoint_splits_verified': splits,
            'prestige_missing_cpi': int(features.prestige_index.isna().sum()),
            'scope': 'saved run accounting/checkpoints; topic and source meaning require accompanying review'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--outputs-root', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.outputs_root)
    target = args.outputs_root / 'reviews' / 'acceptance.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
