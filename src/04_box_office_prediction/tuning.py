# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/tuning.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Tối ưu siêu tham số cho HuberRegressor và so sánh các họ mô hình (Huber, Logistic,
#            LightGBM, CatBoost) cùng các hàm mất mát robust trên các fold mở rộng theo thời
#            gian.
# ==============================================================================

"""Tối ưu Huber bằng nhiều mốc thời gian trong tập train."""

import numpy as np
try:
    import optuna
except ImportError:
    optuna = None

from sklearn.linear_model import HuberRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .experiments import make_pipeline


# Xây dựng danh sách mặt nạ fold mở rộng trong tập train dựa trên FOLD_PERIODS đã cấu hình và xác
# thực thứ tự thời gian.
def _configured_folds(years):
    """Build expanding train folds using only data within the configured train."""
    from . import config

    if not np.isfinite(years.to_numpy(dtype=float)).all() or years.gt(config.TRAIN_END_YEAR).any():
        raise ValueError(f"Nam train phai huu han va khong vuot {config.TRAIN_END_YEAR}.")
    folds = []
    previous_end = None
    for train_end, valid_start, valid_end in config.FOLD_PERIODS:
        if (train_end != valid_start - 1 or valid_start > valid_end
                or valid_end > config.TRAIN_END_YEAR
                or (previous_end is not None and valid_start <= previous_end)):
            raise ValueError("Cac fold phai theo thu tu, khong chong lan va nam trong train.")
        train_mask = years.le(train_end)
        valid_mask = years.between(valid_start, valid_end)
        if not train_mask.any() or not valid_mask.any():
            raise ValueError(f"Tap rong o giai doan {valid_start}-{valid_end}.")
        folds.append((train_mask, valid_mask))
        previous_end = valid_end
    if len(folds) < 2:
        raise ValueError("Can it nhat hai fold trong train.")
    return folds


# Tối ưu tham số epsilon và alpha của HuberRegressor bằng Optuna trên các fold train theo thời gian
# rồi đánh giá trên validation.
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
        and X_valid.index.equals(y_valid.index)
    ):
        raise ValueError("Chỉ mục X, y và metadata của train không khớp.")
    if (not X_train.index.is_unique or not X_valid.index.is_unique
            or not X_train.index.intersection(X_valid.index).empty):
        raise ValueError("Chi muc train va validation bi trung hoac chong lan.")
    if not X_train.columns.equals(X_valid.columns):
        raise ValueError("Dac trung train va validation khong khop.")

    years = train_metadata["year"]

    # Mỗi tuple gồm: năm kết thúc train nội bộ,
    # năm bắt đầu và năm kết thúc validation nội bộ.
    from . import config
    periods = config.FOLD_PERIODS

    folds = _configured_folds(years)

    print("\n--- CAC MOC THOI GIAN BEN TRONG TRAIN ---")

    for (train_end, valid_start, valid_end), (train_mask, valid_mask) in zip(periods, folds):
        print(
            f"Train den {train_end}: {train_mask.sum()} phim | "
            f"Validation {valid_start}-{valid_end}: "
            f"{valid_mask.sum()} phim"
        )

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

    # Hàm mục tiêu Optuna tính RMSE trung bình qua các fold thời gian cho một bộ siêu tham số
    # (epsilon, alpha) của HuberRegressor.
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

    if optuna is None:
        raise ImportError("Cần cài đặt optuna để tối ưu siêu tham số: pip install optuna")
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


# Tinh chỉnh và so sánh hồi cứu các mô hình hồi quy và phân loại (Huber, Logistic, LightGBM,
# CatBoost) trên các fold train rồi báo cáo validation.
def compare_tuned_models(
    X_train, y_reg_train, y_class_train, metadata, X_valid,
    y_reg_valid, y_class_valid, *, n_trials=10, regression_choice=None,
    test_data=None,
):
    """So sánh hồi cứu theo ba giai đoạn train; không dùng test.

    Mặc định hồi quy chọn RMSE nội bộ nhỏ nhất; phân loại chọn average
    precision nội bộ lớn nhất. Test chỉ đánh giá nếu được truyền rõ ràng.
    """
    import pandas as pd
    from catboost import CatBoostClassifier, CatBoostRegressor
    from lightgbm import LGBMClassifier, LGBMRegressor
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score

    if not (
        X_train.index.equals(y_reg_train.index)
        and X_train.index.equals(y_class_train.index)
        and X_train.index.equals(metadata.index)
        and X_valid.index.equals(y_reg_valid.index)
        and X_valid.index.equals(y_class_valid.index)
    ):
        raise ValueError("Chi muc du lieu, muc tieu va metadata khong khop.")
    if not X_train.index.is_unique or not X_valid.index.is_unique:
        raise ValueError("Chi muc train hoac validation bi trung.")
    if not X_train.index.intersection(X_valid.index).empty:
        raise ValueError("Train va validation co chi muc trung nhau.")
    if not X_train.columns.equals(X_valid.columns):
        raise ValueError("Dac trung train va validation khong khop.")
    if test_data is not None:
        X_test, y_reg_test, y_class_test = test_data
        if not (X_test.index.equals(y_reg_test.index) and X_test.index.equals(y_class_test.index)):
            raise ValueError("Chi muc du lieu va nhan test khong khop.")
        if not X_test.index.is_unique or not X_test.index.intersection(X_train.index).empty or not X_test.index.intersection(X_valid.index).empty:
            raise ValueError("Chi muc test bi trung hoac chong lan tap khac.")
        if not X_train.columns.equals(X_test.columns):
            raise ValueError("Dac trung train va test khong khop.")

    years = metadata["year"]
    folds = _configured_folds(years)
    for train_mask, valid_mask in folds:
        if not train_mask.any() or not valid_mask.any():
            raise ValueError("Mot giai doan noi bo rong.")
        if y_class_train.loc[train_mask].nunique() != 2 or y_class_train.loc[valid_mask].nunique() != 2:
            raise ValueError("Cac giai doan phan loai can du hai lop.")

    # Khởi tạo pipeline tương ứng với tên mô hình và bộ siêu tham số truyền vào.
    def make_model(name, params):
        if name == "huber":
            return make_pipeline(HuberRegressor(epsilon=1.35, max_iter=30000), scale=True)
        if name == "huber_tuned":
            return make_pipeline(HuberRegressor(max_iter=30000, **params), scale=True)
        if name == "logistic":
            return make_pipeline(LogisticRegression(max_iter=2000, **params), scale=True)
        if name == "lightgbm_reg":
            return make_pipeline(LGBMRegressor(random_state=42, n_jobs=2, verbosity=-1, **params))
        if name == "lightgbm_class":
            return make_pipeline(LGBMClassifier(random_state=42, n_jobs=2, verbosity=-1, **params))
        if name == "catboost_reg":
            return make_pipeline(CatBoostRegressor(random_seed=42, thread_count=2, verbose=False, allow_writing_files=False, **params))
        if name == "catboost_class":
            return make_pipeline(CatBoostClassifier(random_seed=42, thread_count=2, verbose=False, allow_writing_files=False, **params))
        raise ValueError(f"Mo hinh khong ho tro: {name}")

    # Lấy mẫu không gian siêu tham số từ Optuna trial cho từng họ mô hình.
    def sample_params(trial, name):
        if name == "huber_tuned":
            return {
                "epsilon": trial.suggest_float("epsilon", 1.1, 2.5),
                "alpha": trial.suggest_float("alpha", 1e-5, 10.0, log=True),
            }
        if name == "logistic":
            return {"C": trial.suggest_float("C", 0.01, 100.0, log=True)}
        if name.startswith("lightgbm"):
            return {
                "n_estimators": trial.suggest_int("n_estimators", 100, 400, step=100),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
                "num_leaves": trial.suggest_int("num_leaves", 7, 31),
                "min_child_samples": trial.suggest_int("min_child_samples", 20, 100, step=20),
                "reg_lambda": trial.suggest_float("reg_lambda", 0.01, 10.0, log=True),
            }
        return {
            "iterations": trial.suggest_int("iterations", 100, 400, step=100),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.15, log=True),
            "depth": trial.suggest_int("depth", 3, 7),
            "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 0.1, 10.0, log=True),
        }

    # Đánh giá một cấu hình mô hình qua tất cả các fold thời gian, trả về điểm fold (AP hoặc RMSE)
    # cùng dự đoán ngoài mẫu.
    def fold_scores(name, params, is_classification):
        scores, predictions, labels = [], [], []
        target = y_class_train if is_classification else y_reg_train
        for train_mask, valid_mask in folds:
            model = make_model(name, params)
            model.fit(X_train.loc[train_mask], target.loc[train_mask])
            if is_classification:
                prediction = model.predict_proba(X_train.loc[valid_mask])[:, 1]
                scores.append(average_precision_score(target.loc[valid_mask], prediction))
                predictions.extend(prediction.tolist())
                labels.extend(target.loc[valid_mask].tolist())
            else:
                prediction = model.predict(X_train.loc[valid_mask])
                scores.append(np.sqrt(mean_squared_error(target.loc[valid_mask], prediction)))
        return scores, predictions, labels

    rows, parameters = [], {}
    for name in ["huber", "huber_tuned", "lightgbm_reg", "catboost_reg", "logistic", "lightgbm_class", "catboost_class"]:
        is_classification = name in {"logistic", "lightgbm_class", "catboost_class"}
        print(f"Dang so sanh tren ba giai doan train: {name}", flush=True)
        if name == "huber":
            best_params = {}
        else:
            # Hàm mục tiêu Optuna lấy mẫu siêu tham số và trả về điểm trung bình trên các fold.
            def objective(trial):
                params = sample_params(trial, name)
                scores, _, _ = fold_scores(name, params, is_classification)
                return float(np.mean(scores))

            if optuna is None:
                raise ImportError("Cần cài đặt optuna để tối ưu siêu tham số: pip install optuna")
            study = optuna.create_study(
                direction="maximize" if is_classification else "minimize",
                sampler=optuna.samplers.TPESampler(seed=42),
            )
            study.optimize(objective, n_trials=n_trials)
            best_params = study.best_params

        scores, probabilities, labels = fold_scores(name, best_params, is_classification)
        parameters[name] = best_params
        rows.append({"model": name, "task": "phan_loai" if is_classification else "hoi_quy", "mean_cv": float(np.mean(scores)), "fold_scores": [round(float(s), 4) for s in scores]})

    ranking = pd.DataFrame(rows)
    best_reg = ranking.loc[ranking["task"].eq("hoi_quy")].sort_values(["mean_cv", "model"]).iloc[0]["model"]
    best_class = ranking.loc[ranking["task"].eq("phan_loai")].sort_values(["mean_cv", "model"], ascending=[False, True]).iloc[0]["model"]
    if regression_choice is not None:
        if regression_choice not in {"huber", "huber_tuned", "lightgbm_reg", "catboost_reg"}:
            raise ValueError("Lua chon hoi quy khong hop le.")
        best_reg = regression_choice
    _, probabilities, labels = fold_scores(best_class, parameters[best_class], True)
    threshold_rows = []
    for threshold in np.arange(0.10, 0.81, 0.05):
        rounded = round(float(threshold), 2)
        threshold_rows.append((f1_score(labels, np.asarray(probabilities) >= rounded, zero_division=0), rounded))
    selected_threshold = sorted(threshold_rows, key=lambda row: (-row[0], row[1]))[0][1]

    validation_rows = []
    for row in rows:
        name = row["model"]
        model = make_model(name, parameters[name])
        if row["task"] == "hoi_quy":
            model.fit(X_train, y_reg_train)
            prediction = model.predict(X_valid)
            validation_rows.append({
                "model": name, "task": "hoi_quy",
                "mae_log": float(mean_absolute_error(y_reg_valid, prediction)),
                "rmse_log": float(np.sqrt(mean_squared_error(y_reg_valid, prediction))),
                "r2_log": float(r2_score(y_reg_valid, prediction)),
            })
        else:
            model.fit(X_train, y_class_train)
            probability = model.predict_proba(X_valid)[:, 1]
            validation_rows.append({
                "model": name, "task": "phan_loai",
                "average_precision": float(average_precision_score(y_class_valid, probability)),
            })

    reg_model = make_model(best_reg, parameters[best_reg])
    class_model = make_model(best_class, parameters[best_class])
    reg_model.fit(X_train, y_reg_train)
    class_model.fit(X_train, y_class_train)
    reg_pred = reg_model.predict(X_valid)
    class_prob = class_model.predict_proba(X_valid)[:, 1]
    class_pred = class_prob >= selected_threshold
    metrics = {
        "regression_model": best_reg,
        "regression_params": parameters[best_reg],
        "mae_log": float(mean_absolute_error(y_reg_valid, reg_pred)),
        "rmse_log": float(np.sqrt(mean_squared_error(y_reg_valid, reg_pred))),
        "r2_log": float(r2_score(y_reg_valid, reg_pred)),
        "classification_model": best_class,
        "classification_params": parameters[best_class],
        "threshold": selected_threshold,
        "average_precision": float(average_precision_score(y_class_valid, class_prob)),
        "precision": float(precision_score(y_class_valid, class_pred, zero_division=0)),
        "recall": float(recall_score(y_class_valid, class_pred, zero_division=0)),
        "f1": float(f1_score(y_class_valid, class_pred, zero_division=0)),
    }
    test_metrics = None
    if test_data is not None:
        from sklearn.metrics import confusion_matrix

        X_test, y_reg_test, y_class_test = test_data
        test_reg_pred = reg_model.predict(X_test)
        test_class_prob = class_model.predict_proba(X_test)[:, 1]
        test_class_pred = test_class_prob >= selected_threshold
        tn, fp, fn, tp = confusion_matrix(y_class_test, test_class_pred, labels=[0, 1]).ravel()
        test_metrics = {
            "regression_model": best_reg,
            "classification_model": best_class,
            "threshold": selected_threshold,
            "mae_log": float(mean_absolute_error(y_reg_test, test_reg_pred)),
            "rmse_log": float(np.sqrt(mean_squared_error(y_reg_test, test_reg_pred))),
            "r2_log": float(r2_score(y_reg_test, test_reg_pred)),
            "average_precision": float(average_precision_score(y_class_test, test_class_prob)),
            "precision": float(precision_score(y_class_test, test_class_pred, zero_division=0)),
            "recall": float(recall_score(y_class_test, test_class_pred, zero_division=0)),
            "f1": float(f1_score(y_class_test, test_class_pred, zero_division=0)),
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        }
    return ranking, parameters, pd.DataFrame(validation_rows), metrics, test_metrics


# So sánh các hàm mất mát robust (Huber/L1) của LightGBM, CatBoost và Huber tuyến tính trên các fold
# thời gian rồi báo cáo trên validation.
def compare_robust_tree_losses(
    X_train,
    y_train,
    train_metadata,
    X_valid,
    y_valid,
    validation_metadata,
    *,
    periods=None,
    n_trials=12,
    random_seed=42,
):
    """Compare robust losses on train-time folds, then report validation.

    Each tuple in ``periods`` is (train_end, validation_start, validation_end).
    The caller must supply an outer validation set later than all training
    data. No test data are accepted by this function. Results are
    retrospective when the supplied features are P02 candidates.

    Returns (summary, trials): one selected configuration per model in the
    first frame and every configuration's fold scores in the second frame.
    Configurations are selected by equal-weight mean fold RMSE, before the
    selected models are scored on outer validation.
    """
    import pandas as pd
    from catboost import CatBoostRegressor
    from lightgbm import LGBMRegressor

    if periods is None:
        from . import config
        periods = config.FOLD_PERIODS

    if not (
        X_train.index.equals(y_train.index)
        and X_train.index.equals(train_metadata.index)
        and X_valid.index.equals(y_valid.index)
        and X_valid.index.equals(validation_metadata.index)
    ):
        raise ValueError("Chi muc du lieu, muc tieu va metadata khong khop.")
    if (
        not X_train.index.is_unique
        or not X_valid.index.is_unique
        or not X_train.index.intersection(X_valid.index).empty
        or not X_train.columns.equals(X_valid.columns)
    ):
        raise ValueError("Chi muc bi trung hoac dac trung khong khop.")
    if n_trials < 1 or not periods:
        raise ValueError("Can it nhat mot cau hinh va mot giai doan.")
    if "movie_key" in train_metadata and "movie_key" in validation_metadata:
        train_keys = train_metadata["movie_key"]
        valid_keys = validation_metadata["movie_key"]
        if train_keys.isna().any() or valid_keys.isna().any() or not train_keys.is_unique or not valid_keys.is_unique:
            raise ValueError("Ma phim thieu hoac trung trong mot tap.")
        if set(train_keys) & set(valid_keys):
            raise ValueError("Ma phim train va validation chong lan.")

    years = train_metadata["year"]
    if not np.isfinite(years.to_numpy(dtype=float)).all():
        raise ValueError("Nam train phai la so huu han.")
    validation_years = validation_metadata["year"]
    if not np.isfinite(validation_years.to_numpy(dtype=float)).all() or years.max() >= validation_years.min():
        raise ValueError("Thu tu thoi gian train/validation khong hop le.")
    folds = []
    last_valid_end = None
    for train_end, valid_start, valid_end in periods:
        if not train_end < valid_start <= valid_end:
            raise ValueError("Thu tu nam trong giai doan khong hop le.")
        if valid_end >= validation_years.min():
            raise ValueError("Giai doan noi bo cham moc validation ben ngoai.")
        if last_valid_end is not None and valid_start <= last_valid_end:
            raise ValueError("Cac giai doan validation phai tang va khong trung.")
        train_mask = years.le(train_end)
        valid_mask = years.between(valid_start, valid_end)
        if not train_mask.any() or not valid_mask.any():
            raise ValueError("Mot tap noi bo rong.")
        folds.append((train_mask, valid_mask))
        last_valid_end = valid_end

    # Tạo pipeline mô hình hồi quy với hàm mất mát robust theo loại mô hình và tham số.
    def make_model(kind, parameters):
        if kind == "huber_linear":
            return make_pipeline(
                HuberRegressor(epsilon=1.35, max_iter=30000), scale=True
            )
        if kind == "catboost_huber":
            return make_pipeline(
                CatBoostRegressor(
                    **parameters, eval_metric="RMSE", random_seed=random_seed,
                    thread_count=2, verbose=False, allow_writing_files=False,
                )
            )
        return make_pipeline(
            LGBMRegressor(**parameters, random_state=random_seed, n_jobs=2, verbosity=-1)
        )

    # Sinh ngẫu nhiên một cấu hình siêu tham số hợp lệ cho CatBoost hoặc LightGBM hàm mất mát
    # robust.
    def sample_parameters(rng, kind):
        if kind == "catboost_huber":
            return {
                "iterations": int(rng.choice([150, 250, 400])),
                "depth": int(rng.choice([3, 4, 5, 6])),
                "learning_rate": float(rng.choice([0.02, 0.05, 0.1])),
                "l2_leaf_reg": float(rng.choice([1.0, 3.0, 10.0])),
                "loss_function": "Huber:delta=" + str(float(rng.choice([0.7, 1.35, 2.0]))),
            }
        parameters = {
            "n_estimators": int(rng.choice([150, 250, 400])),
            "num_leaves": int(rng.choice([7, 15, 23, 31])),
            "min_child_samples": int(rng.choice([20, 40, 80])),
            "learning_rate": float(rng.choice([0.02, 0.05, 0.1])),
            "reg_lambda": float(rng.choice([1.0, 3.0, 10.0])),
            "objective": "huber" if kind == "lightgbm_huber" else "regression_l1",
        }
        if kind == "lightgbm_huber":
            parameters["alpha"] = float(rng.choice([0.75, 0.9, 0.95]))
        return parameters

    rng = np.random.default_rng(random_seed)
    trials = []
    selected = []
    for kind in ("huber_linear", "catboost_huber", "lightgbm_huber", "lightgbm_l1"):
        print(f"Dang thu loss theo ba giai doan train: {kind}", flush=True)
        configurations = [{}] if kind == "huber_linear" else [
            sample_parameters(rng, kind) for _ in range(n_trials)
        ]
        model_trials = []
        for trial_number, parameters in enumerate(configurations):
            scores = []
            for train_mask, valid_mask in folds:
                model = make_model(kind, parameters)
                model.fit(X_train.loc[train_mask], y_train.loc[train_mask])
                prediction = model.predict(X_train.loc[valid_mask])
                scores.append(float(np.sqrt(mean_squared_error(y_train.loc[valid_mask], prediction))))
            row = {
                "model": kind,
                "trial": trial_number,
                "parameters": parameters,
                "fold_rmse_log": scores,
                "mean_fold_rmse_log": float(np.mean(scores)),
            }
            model_trials.append(row)
            trials.append(row)

        best = min(model_trials, key=lambda row: (row["mean_fold_rmse_log"], row["trial"]))
        model = make_model(kind, best["parameters"])
        model.fit(X_train, y_train)
        prediction = model.predict(X_valid)
        selected.append({
            **best,
            "validation_mae_log": float(mean_absolute_error(y_valid, prediction)),
            "validation_rmse_log": float(np.sqrt(mean_squared_error(y_valid, prediction))),
            "validation_r2_log": float(r2_score(y_valid, prediction)),
        })

    return pd.DataFrame(selected), pd.DataFrame(trials)
