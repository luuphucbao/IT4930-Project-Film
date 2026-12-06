from importlib import import_module

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingRegressor

config = import_module("src.09_hybrid_recommender.config")


def test_batch_treeshap_matches_signed_contributions_for_each_row():
    rng = np.random.default_rng(42)
    features = pd.DataFrame(rng.normal(size=(40, len(config.HYBRID_FEATURE_COLUMNS))), columns=config.HYBRID_FEATURE_COLUMNS)
    targets = features.iloc[:, 0] - 0.5 * features.iloc[:, 1]
    model = GradientBoostingRegressor(n_estimators=12, max_depth=2, random_state=42).fit(features, targets)
    explainer = shap.TreeExplainer(model)
    candidates = features.iloc[[19, 2, 37]]

    batch = explainer(candidates)
    per_row = np.stack([explainer(candidates.iloc[[i]]).values[0] for i in range(len(candidates))])

    assert np.any(batch.values < 0) and np.any(batch.values > 0)
    np.testing.assert_allclose(batch.values, per_row, rtol=1e-9, atol=1e-10)
    np.testing.assert_allclose(batch.base_values + batch.values.sum(axis=1), model.predict(candidates), rtol=1e-9, atol=1e-10)
