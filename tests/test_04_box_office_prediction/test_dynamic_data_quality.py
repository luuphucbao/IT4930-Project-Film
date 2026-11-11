"""Kiểm tra ràng buộc ngân sách khi nhận snapshot P02/P03 mới."""

import importlib

import numpy as np
import pandas as pd
import pytest


checks = importlib.import_module("src.04_box_office_prediction.data_checks")


def test_matching_or_missing_p02_budgets_are_allowed():
    frame = pd.DataFrame({"movie_key": [1, 2], "budget": [100.0, 200.0],
                          "budget_log1p": [np.log1p(100), np.nan]})
    checks.validate_candidate_budgets(frame)


def test_conflicting_budget_is_rejected_with_movie_key():
    frame = pd.DataFrame({"movie_key": [9], "budget": [100.0],
                          "budget_log1p": [np.log1p(300)]})
    with pytest.raises(ValueError, match="khong khop.*9"):
        checks.validate_candidate_budgets(frame)


@pytest.mark.parametrize("budget,feature", [(0.0, 0.0), (np.nan, 0.0), (1.0, np.inf)])
def test_invalid_budget_rejected(budget, feature):
    frame = pd.DataFrame({"movie_key": [1], "budget": [budget], "budget_log1p": [feature]})
    with pytest.raises(ValueError, match="Ngan sach"):
        checks.validate_candidate_budgets(frame)
