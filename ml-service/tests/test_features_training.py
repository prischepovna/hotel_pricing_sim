from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.features import FEATURES, aggregate_daily, build_features
from app.training import (
    ELASTICITY_BOUNDS,
    PRIOR_ELASTICITY,
    TrainingError,
    estimate_elasticity,
    make_demand_model,
    temporal_split,
    train_model,
)


def test_aggregate_daily_counts_only_active_bookings_and_normalizes_price():
    raw = pd.DataFrame(
        {
            "checkin_date": [date(2024, 1, 1)] * 3 + [date(2024, 1, 2)],
            "booking_depth": [10, 20, 30, 5],
            "price": [100.0, 120.0, 80.0, 100.0],
            "stay_length": [1, 2, 3, 2],
            "is_cancelled": [False, False, True, False],
        }
    )
    daily = aggregate_daily(raw)

    assert daily["bookings"].tolist() == [2.0, 1.0]
    first = daily.iloc[0]
    assert first["lead_time"] == pytest.approx(20.0)
    assert first["stay_length"] == pytest.approx(2.0)
    assert first["price_rel"] == pytest.approx(100.0 / 100.0)
    assert daily["price_rel"].iloc[1] == pytest.approx(1.0)


def test_build_features_has_calendar_columns_without_price():
    frame = pd.DataFrame({"date": ["2024-07-14"], "lead_time": [14], "stay_length": [2.5]})
    features = build_features(frame)

    assert list(features.columns) == FEATURES
    assert features.iloc[0]["day_of_week"] == 6
    assert features.iloc[0]["month"] == 7


def test_temporal_split_never_leaks_future(bookings_rows):
    daily = aggregate_daily(pd.DataFrame(bookings_rows))
    shuffled = daily.sample(frac=1, random_state=1)
    train, test = temporal_split(shuffled)

    assert train["date"].max() < test["date"].min()
    assert len(train) == int(len(daily) * 0.8)
    assert len(train) + len(test) == len(daily)


def test_elasticity_is_estimated_within_bounds(bookings_rows):
    daily = aggregate_daily(pd.DataFrame(bookings_rows))
    train, _ = temporal_split(daily)
    model = make_demand_model("random_forest", {"n_estimators": 15, "max_depth": 6})
    model.fit(build_features(train), train["bookings"])

    elasticity = estimate_elasticity(model, train)

    assert elasticity.source == "estimated"
    assert ELASTICITY_BOUNDS[0] <= elasticity.value <= ELASTICITY_BOUNDS[1]


def test_elasticity_falls_back_to_prior_when_price_is_constant(bookings_rows):
    daily = aggregate_daily(pd.DataFrame(bookings_rows))
    train, _ = temporal_split(daily)
    train = train.assign(price_rel=1.0)
    model = make_demand_model("ridge", {})
    model.fit(build_features(train), train["bookings"])

    elasticity = estimate_elasticity(model, train)

    assert (elasticity.value, elasticity.source) == (PRIOR_ELASTICITY, "prior")


def test_elasticity_falls_back_to_prior_when_slope_is_not_negative(bookings_rows):
    daily = aggregate_daily(pd.DataFrame(bookings_rows))
    train, _ = temporal_split(daily)
    rng = np.random.default_rng(0)
    train = train.assign(price_rel=np.exp(rng.normal(0, 0.1, len(train))))
    train["bookings"] = train["bookings"] * train["price_rel"] ** 2
    model = make_demand_model("random_forest", {"n_estimators": 10})
    model.fit(build_features(train), train["bookings"])

    assert estimate_elasticity(model, train).source == "prior"


@pytest.mark.parametrize("algorithm", ["ridge", "random_forest", "gradient_boosting"])
def test_train_model_is_reproducible_and_importance_is_normalized(bookings_rows, algorithm):
    raw = pd.DataFrame(bookings_rows)
    params = {"n_estimators": 10} if algorithm != "ridge" else {}

    first = train_model(raw, algorithm, params)
    second = train_model(raw, algorithm, params)

    assert first.rmse == pytest.approx(second.rmse)
    assert sum(first.importance.values()) == pytest.approx(1.0)
    assert set(first.importance) == {*FEATURES, "price_rel"}
    assert first.rmse >= first.mae > 0


def test_train_model_rejects_short_history(bookings_rows):
    short = pd.DataFrame([row for row in bookings_rows if row["checkin_date"] < date(2023, 2, 15)])

    with pytest.raises(TrainingError) as error:
        train_model(short, "ridge", {})

    assert error.value.code == "INSUFFICIENT_DATA"
