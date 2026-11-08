"""Генератор СИНТЕТИЧЕСКИХ исторических бронирований для демонстрации и тестов.

Данные не настоящие: сезонность, день недели и эластичность спроса заданы в коде.
Для реального обучения используйте открытый набор Hotel Booking Demand (Antonio et al., 2019).

Пример:  python scripts/generate_synthetic_bookings.py --out demo_bookings.csv --years 2
"""
import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

MONTH_FACTOR = {1: 0.7, 2: 0.75, 3: 0.85, 4: 0.95, 5: 1.0, 6: 1.15, 7: 1.4, 8: 1.45, 9: 1.1, 10: 0.95, 11: 0.8, 12: 0.9}
DOW_FACTOR = {0: 0.85, 1: 0.8, 2: 0.85, 3: 0.95, 4: 1.2, 5: 1.35, 6: 1.0}
STAY_WEIGHTS = [0.25, 0.30, 0.20, 0.10, 0.07, 0.05, 0.03]
ELASTICITY = -1.2


def generate(start: date, days: int, base_daily: float, base_price: float, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        season = MONTH_FACTOR[day.month] * DOW_FACTOR[day.weekday()]
        # цена выше в высокий сезон, но спрос при этом реагирует на отклонение цены от «обычной»
        price_level = (0.9 + 0.2 * (MONTH_FACTOR[day.month] - 0.7) / 0.75) * rng.normal(1.0, 0.08)
        demand = base_daily * season * max(price_level, 0.5) ** ELASTICITY
        n = int(rng.poisson(demand))
        lead = rng.exponential(25, n).astype(int)
        stay = rng.choice(np.arange(1, 8), size=n, p=STAY_WEIGHTS)
        price = np.round(base_price * price_level * rng.normal(1.0, 0.05, n), 2).clip(20)
        cancelled = (rng.random(n) < 0.25).astype(int)
        rows.append(pd.DataFrame({"arrival_date": day.isoformat(), "lead_time": lead, "price": price,
                                  "stay_length": stay, "is_canceled": cancelled}))
    return pd.concat(rows, ignore_index=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="demo_bookings.csv")
    p.add_argument("--years", type=float, default=2.0)
    p.add_argument("--start", default="2023-01-01")
    p.add_argument("--daily", type=float, default=40.0, help="среднее число бронирований в сутки")
    p.add_argument("--price", type=float, default=100.0, help="базовая цена за ночь")
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    frame = generate(date.fromisoformat(a.start), int(a.years * 365), a.daily, a.price, a.seed)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(a.out, index=False)
    print(f"{len(frame)} строк записано в {a.out}")


if __name__ == "__main__":
    main()
