from importlib import import_module
from types import SimpleNamespace

import numpy as np
import pytest

bridge = import_module("src.09_hybrid_recommender.corpus_bridge")
cold_start = import_module("src.09_hybrid_recommender.cold_start")


@pytest.mark.parametrize(
    "user_id, expected_mode, user_known",
    [
        (40, cold_start.ColdStartMode.WARM_HYBRID, True),
        (25, cold_start.ColdStartMode.COLD_USER_WITH_SEED, False),
        (100, cold_start.ColdStartMode.COLD_USER_WITH_SEED, False),
    ],
)
def test_router_checks_id_at_svd_insertion_position(user_id, expected_mode, user_known):
    catalog = bridge.UnifiedMovieCatalog()
    catalog.movies[15] = bridge.MovieMetadata(15, "Seed", 2010)
    catalog.svd_model = SimpleNamespace(user_ids=np.array([10, 40, 90]))

    decision = cold_start.ColdStartRouter(catalog).route(user_id=user_id, seed_movie_key=15)

    assert decision.mode == expected_mode
    assert decision.user_known is user_known
