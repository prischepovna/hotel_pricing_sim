import pandas as pd

FEATURES = ["day_of_week", "month", "lead_time", "stay_length"]
PRICE_FEATURE = "price_rel"
DAILY_COLUMNS = ["date", "bookings", PRICE_FEATURE, "lead_time", "stay_length"]


def aggregate_daily(bookings: pd.DataFrame) -> pd.DataFrame:
    """Агрегирует брони по дате заезда; price_rel — средняя цена дня к средней цене набора."""
    if bookings.empty:
        return pd.DataFrame(columns=DAILY_COLUMNS)
    overall_price = bookings["price"].mean()
    frame = bookings.assign(active=~bookings["is_cancelled"].astype(bool))
    daily = (
        frame.groupby("checkin_date")
        .agg(
            bookings=("active", "sum"),
            price=("price", "mean"),
            lead_time=("booking_depth", "mean"),
            stay_length=("stay_length", "mean"),
        )
        .reset_index()
        .rename(columns={"checkin_date": "date"})
    )
    daily["date"] = pd.to_datetime(daily["date"])
    daily["bookings"] = daily["bookings"].astype(float)
    daily[PRICE_FEATURE] = daily["price"] / overall_price
    return daily.sort_values("date").reset_index(drop=True)[DAILY_COLUMNS]


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Признаки спроса (без цены) из столбцов date, lead_time, stay_length."""
    dates = pd.to_datetime(frame["date"])
    return pd.DataFrame(
        {
            "day_of_week": dates.dt.day_of_week.astype(float),
            "month": dates.dt.month.astype(float),
            "lead_time": frame["lead_time"].astype(float),
            "stay_length": frame["stay_length"].astype(float),
        },
        index=frame.index,
    )[FEATURES]
