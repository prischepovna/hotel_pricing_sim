import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.features import FEATURES, PRICE_FEATURE, aggregate_daily, build_features
from app.forecast import expected_bookings

logger = logging.getLogger(__name__)

RANDOM_STATE = 42
MIN_DAYS = 60
TRAIN_SHARE = 0.8
PRIOR_ELASTICITY = -1.2
ELASTICITY_BOUNDS = (-3.0, -0.3)
MIN_ELASTICITY_ROWS = 30
OOF_FOLDS = 5
PERMUTATION_REPEATS = 5
SCHEMA_VERSION = 1


class TrainingError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Elasticity:
    value: float
    source: str


@dataclass(frozen=True)
class TrainResult:
    artifact: dict[str, Any]
    mae: float
    rmse: float
    importance: dict[str, float]
    feature_schema: dict[str, Any]


def temporal_split(daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Первые 80 % дат — обучение, последние 20 % — тест; без перемешивания."""
    ordered = daily.sort_values("date").reset_index(drop=True)
    boundary = int(len(ordered) * TRAIN_SHARE)
    return ordered.iloc[:boundary], ordered.iloc[boundary:]


def _supported(estimator_class: type[BaseEstimator], hyperparams: dict[str, Any]) -> dict[str, Any]:
    """Оставляет только гиперпараметры, которые знает алгоритм."""
    known = estimator_class().get_params()
    ignored = sorted(set(hyperparams) - set(known))
    if ignored:
        logger.warning("Ignoring unsupported hyperparams for %s: %s", estimator_class.__name__, ignored)
    return {key: value for key, value in hyperparams.items() if key in known}


def make_demand_model(algorithm: str, hyperparams: dict[str, Any]) -> BaseEstimator:
    if algorithm == "ridge":
        preprocess = ColumnTransformer(
            [
                ("calendar", OneHotEncoder(handle_unknown="ignore"), ["day_of_week", "month"]),
                ("numeric", StandardScaler(), ["lead_time", "stay_length"]),
            ]
        )
        return Pipeline([("prepare", preprocess), ("ridge", Ridge(**_supported(Ridge, hyperparams)))])
    if algorithm == "random_forest":
        return RandomForestRegressor(
            **{"random_state": RANDOM_STATE, "n_jobs": 1, **_supported(RandomForestRegressor, hyperparams)}
        )
    if algorithm == "gradient_boosting":
        return GradientBoostingRegressor(
            **{"random_state": RANDOM_STATE, **_supported(GradientBoostingRegressor, hyperparams)}
        )
    raise TrainingError("TRAIN_ERROR", f"Неизвестный алгоритм: {algorithm}")


def estimate_elasticity(model: BaseEstimator, train: pd.DataFrame) -> Elasticity:
    """Наклон OLS в log-log: log(bookings / season_pred_oof) ~ log(price_rel)."""
    prior = Elasticity(PRIOR_ELASTICITY, "prior")
    if len(train) < MIN_ELASTICITY_ROWS:
        return prior
    features, target = build_features(train), train["bookings"]
    cv = KFold(n_splits=OOF_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    season_oof = cross_val_predict(clone(model), features, target, cv=cv)
    usable = (target.to_numpy() > 0) & (season_oof > 0) & (train[PRICE_FEATURE].to_numpy() > 0)
    if usable.sum() < MIN_ELASTICITY_ROWS:
        return prior
    log_price = np.log(train[PRICE_FEATURE].to_numpy()[usable])
    if np.std(log_price) < 1e-6:
        return prior
    log_ratio = np.log(target.to_numpy()[usable] / season_oof[usable])
    slope = float(np.polyfit(log_price, log_ratio, 1)[0])
    if not np.isfinite(slope) or slope >= 0:
        return prior
    return Elasticity(float(np.clip(slope, *ELASTICITY_BOUNDS)), "estimated")


def _rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def permutation_importance(model: BaseEstimator, elasticity: float, test: pd.DataFrame) -> dict[str, float]:
    """Рост RMSE итогового прогноза при перемешивании признака, нормированный на сумму 1."""
    rng = np.random.default_rng(RANDOM_STATE)
    features = build_features(test)
    price = test[PRICE_FEATURE].to_numpy()
    actual = test["bookings"].to_numpy()
    baseline = _rmse(actual, expected_bookings(model, features, price, elasticity))

    def degradation(name: str) -> float:
        deltas = []
        for _ in range(PERMUTATION_REPEATS):
            shuffled_features, shuffled_price = features, price
            if name == PRICE_FEATURE:
                shuffled_price = rng.permutation(price)
            else:
                shuffled_features = features.assign(**{name: rng.permutation(features[name].to_numpy())})
            deltas.append(
                _rmse(actual, expected_bookings(model, shuffled_features, shuffled_price, elasticity))
                - baseline
            )
        return max(float(np.mean(deltas)), 0.0)

    raw = {name: degradation(name) for name in [*FEATURES, PRICE_FEATURE]}
    total = sum(raw.values())
    if total <= 0:
        return {name: 1.0 / len(raw) for name in raw}
    return {name: value / total for name, value in raw.items()}


def train_model(bookings: pd.DataFrame, algorithm: str, hyperparams: dict[str, Any]) -> TrainResult:
    daily = aggregate_daily(bookings)
    if len(daily) < MIN_DAYS:
        raise TrainingError(
            "INSUFFICIENT_DATA",
            f"Недостаточно данных: {len(daily)} суток, нужно не менее {MIN_DAYS}",
        )
    train, test = temporal_split(daily)
    model = make_demand_model(algorithm, hyperparams)
    model.fit(build_features(train), train["bookings"])
    elasticity = estimate_elasticity(model, train)

    forecast = expected_bookings(model, build_features(test), test[PRICE_FEATURE], elasticity.value)
    errors = test["bookings"].to_numpy() - forecast
    feature_schema = {
        "version": SCHEMA_VERSION,
        "features": FEATURES,
        "scale": float(train["bookings"].mean()),
        "elasticity": elasticity.value,
        "elasticity_source": elasticity.source,
        "train_rows": len(train),
        "test_rows": len(test),
        "train_period": [train["date"].iloc[0].date().isoformat(), train["date"].iloc[-1].date().isoformat()],
    }
    logger.info("Model trained: algorithm=%s train_rows=%d test_rows=%d", algorithm, len(train), len(test))
    return TrainResult(
        artifact={
            "version": SCHEMA_VERSION,
            "demand_model": model,
            "elasticity": elasticity.value,
            "features": FEATURES,
        },
        mae=float(np.mean(np.abs(errors))),
        rmse=float(np.sqrt(np.mean(errors**2))),
        importance=permutation_importance(model, elasticity.value, test),
        feature_schema=feature_schema,
    )
