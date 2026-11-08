from typing import Any

import numpy as np
import pandas as pd


def expected_bookings(
    demand_model: Any, features: pd.DataFrame, price_rel: Any, elasticity: float
) -> np.ndarray:
    """Итоговый прогноз: спрос без цены * price_rel ** e."""
    demand = np.maximum(np.asarray(demand_model.predict(features), dtype=float), 0.0)
    return demand * np.power(np.asarray(price_rel, dtype=float), elasticity)
