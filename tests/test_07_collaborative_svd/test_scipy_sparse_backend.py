"""Checks that P07 uses SciPy Sparse COO without losing observed events."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np

module_model = importlib.import_module("src.07_collaborative_svd.model")


def test_scipy_sparse_backend_available() -> None:
    assert module_model.SCIPY_SPARSE_AVAILABLE
    assert module_model.coo_matrix is not None


def test_sparse_batch_preserves_duplicate_rating_events() -> None:
    # Two rows share the same user/movie cell; COO must retain both events.
    users = np.asarray([0, 0, 1], dtype=np.int32)
    movies = np.asarray([2, 2, 1], dtype=np.int32)
    ratings = np.asarray([4.0, 3.5, 5.0], dtype=np.float32)
    matrix = module_model._as_sparse_interaction_batch(
        users, movies, ratings, n_users=2, n_movies=3
    )
    assert matrix.shape == (2, 3)
    assert matrix.nnz == 3
    assert sorted(matrix.data.tolist()) == [3.5, 4.0, 5.0]
    assert matrix.toarray()[0, 2] == 7.5  # demonstrates duplicate coordinate meaning when densified
