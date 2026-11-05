"""Tối ưu Huber bằng cách chia dữ liệu train theo thời gian."""

import numpy as np
import optuna

from sklearn.linear_model import HuberRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .experiments import make_pipeline


def tune_huber(
    X_train,
    y_train,
    train_metadata,
    X_valid,
    y_valid,
    *,
    inner_train_end_year=1997,
    n_trials=25,
):
    """Chọn tham số trên train nội bộ, sau đó đánh giá trên validation."""
    if not (
        X_train.index.equals(y_train.index)
        and X_train.index.equals(train_metadata.index)
    ):
        raise ValueError("Chỉ mục X, y và metadata của train không khớp.")

    years = train_metadata["year"]
    inner_train = years.le(inner_train_end_year)
    inner_valid = years.gt(inner_train_end_year)

    if not inner_train.any() or not inner_valid.any():
        raise ValueError("Một tập trong phép chia train nội bộ đang rỗng.")

    print("\n--- CHIA TRAIN NOI BO CHO OPTUNA ---")
    print(
        f"Train noi bo: {inner_train.sum()} phim, "
        f"nam {years[inner_train].min()}-{years[inner_train].max()}"
    )
    print(
        f"Validation noi bo: {inner_valid.sum()} phim, "
        f"nam {years[inner_valid].min()}-{years[inner_valid].max()}"
    )

    def objective(trial):
        epsilon = trial.suggest_float("epsilon", 1.1, 2.5)
        alpha = trial.suggest_float("alpha", 1e-5, 10.0, log=True)
        model = make_pipeline(
            HuberRegressor(epsilon=epsilon, alpha=alpha, max_iter=30000),
            scale=True,
        )
        model.fit(X_train.loc[inner_train], y_train.loc[inner_train])
        prediction = model.predict(X_train.loc[inner_valid])
        return np.sqrt(mean_squared_error(y_train.loc[inner_valid], prediction))

    sampler = optuna.samplers.TPESampler(seed=42)
    study = optuna.create_study(direction="minimize", sampler=sampler)
    study.optimize(objective, n_trials=n_trials)

    best_model = make_pipeline(
        HuberRegressor(**study.best_params, max_iter=30000),
        scale=True,
    )
    best_model.fit(X_train, y_train)
    prediction = best_model.predict(X_valid)
    metrics = {
        "mae_log": mean_absolute_error(y_valid, prediction),
        "rmse_log": np.sqrt(mean_squared_error(y_valid, prediction)),
        "r2_log": r2_score(y_valid, prediction),
    }
    return study, best_model, metrics
