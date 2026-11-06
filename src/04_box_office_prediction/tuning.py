"""Tối ưu Huber bằng nhiều mốc thời gian trong tập train."""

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
    n_trials=25,
):
    """Tối ưu theo nhiều giai đoạn, sau đó đánh giá trên validation."""

    if not (
        X_train.index.equals(y_train.index)
        and X_train.index.equals(train_metadata.index)
    ):
        raise ValueError("Chỉ mục X, y và metadata của train không khớp.")

    years = train_metadata["year"]

    # Mỗi tuple gồm: năm kết thúc train nội bộ,
    # năm bắt đầu và năm kết thúc validation nội bộ.
    periods = [
        (1990, 1991, 1994),
        (1994, 1995, 1998),
        (1998, 1999, 2001),
    ]

    folds = []

    print("\n--- CAC MOC THOI GIAN BEN TRONG TRAIN ---")

    for train_end, valid_start, valid_end in periods:
        train_mask = years.le(train_end)
        valid_mask = years.between(valid_start, valid_end)

        if not train_mask.any() or not valid_mask.any():
            raise ValueError(
                f"Tập rỗng ở giai đoạn {valid_start}-{valid_end}."
            )

        print(
            f"Train den {train_end}: {train_mask.sum()} phim | "
            f"Validation {valid_start}-{valid_end}: "
            f"{valid_mask.sum()} phim"
        )

        folds.append((train_mask, valid_mask))

    # So sánh Huber ban đầu trên cùng các giai đoạn nội bộ.
    baseline_scores = []

    for train_mask, valid_mask in folds:
        baseline_model = make_pipeline(
            HuberRegressor(epsilon=1.35, max_iter=30000),
            scale=True,
        )
        baseline_model.fit(X_train.loc[train_mask], y_train.loc[train_mask])
        baseline_prediction = baseline_model.predict(X_train.loc[valid_mask])
        baseline_rmse = np.sqrt(
            mean_squared_error(y_train.loc[valid_mask], baseline_prediction)
        )
        baseline_scores.append(float(baseline_rmse))

    print("\n--- HUBER BAN DAU TREN CAC GIAI DOAN NOI BO ---")
    for period, score in zip(periods, baseline_scores):
        print(f"{period[1]}-{period[2]}: {score:.4f}")
    print("RMSE log trung binh:", round(float(np.mean(baseline_scores)), 4))

    def objective(trial):
        
        
        epsilon = trial.suggest_float("epsilon", 1.1, 2.5)
        alpha = trial.suggest_float("alpha", 1e-5, 10.0, log=True)

        fold_scores = []

        for train_mask, valid_mask in folds:
            model = make_pipeline(
                HuberRegressor(
                    epsilon=epsilon,
                    alpha=alpha,
                    max_iter=30000,
                ),
                scale=True,
            )

            model.fit(
                X_train.loc[train_mask],
                y_train.loc[train_mask],
            )

            prediction = model.predict(X_train.loc[valid_mask])

            rmse = np.sqrt(
                mean_squared_error(
                    y_train.loc[valid_mask],
                    prediction,
                )
            )
            fold_scores.append(float(rmse))

        # Giữ kết quả từng giai đoạn để xem độ ổn định.
        trial.set_user_attr("fold_rmse", fold_scores)

        return float(np.mean(fold_scores))

    sampler = optuna.samplers.TPESampler(seed=42)
    study = optuna.create_study(
        direction="minimize",
        sampler=sampler,
    )
    study.optimize(objective, n_trials=n_trials)

    # Sau khi chọn tham số, fit lại trên toàn bộ train.
    best_model = make_pipeline(
        HuberRegressor(
            **study.best_params,
            max_iter=30000,
        ),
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
