"""Импорт исторических бронирований из CSV/XLSX с построчной валидацией.

Поддерживаются два формата колонок:
  • свой:   arrival_date, lead_time, price, stay_length, is_canceled;
  • Hotel Booking Demand (Antonio et al., 2019): arrival_date_year/month/day_of_month, lead_time, adr,
    stays_in_weekend_nights + stays_in_week_nights, is_canceled.
Файл принимается целиком или отклоняется целиком: частичного сохранения нет.
"""
import io
from dataclasses import dataclass

import pandas as pd
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Dataset, HistoricalBooking

MAX_ERRORS = 50
MAX_ROWS = 500_000
MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
     "November", "December"], start=1)}
CHUNK = 5000


@dataclass
class ParsedFile:
    frame: pd.DataFrame
    errors: list[dict]


def read_table(filename: str, content: bytes) -> pd.DataFrame:
    name = filename.lower()
    try:
        if name.endswith(".csv"):
            return pd.read_csv(io.BytesIO(content), sep=None, engine="python", encoding="utf-8-sig")
        if name.endswith(".xlsx"):
            return pd.read_excel(io.BytesIO(content), engine="openpyxl")
    except Exception as exc:  # noqa: BLE001 - любой сбой разбора = некорректный файл
        raise AppError("FILE_UNREADABLE", "Не удалось прочитать файл: проверьте формат и кодировку", 422) from exc
    raise AppError("UNSUPPORTED_FILE_TYPE", "Допустимы только файлы .csv и .xlsx", 415)


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=lambda c: str(c).strip().lower())
    if "arrival_date" in df.columns:
        arrival = pd.to_datetime(df["arrival_date"], errors="coerce")
    elif {"arrival_date_year", "arrival_date_month", "arrival_date_day_of_month"} <= set(df.columns):
        month = df["arrival_date_month"].map(lambda m: MONTHS.get(str(m).strip().capitalize(), m))
        arrival = pd.to_datetime(
            pd.DataFrame({"year": df["arrival_date_year"], "month": pd.to_numeric(month, errors="coerce"),
                          "day": df["arrival_date_day_of_month"]}),
            errors="coerce",
        )
    else:
        raise AppError("MISSING_COLUMNS", "Нет колонки arrival_date (или year/month/day_of_month)", 422)

    price_col = "price" if "price" in df.columns else "adr" if "adr" in df.columns else None
    if "stay_length" in df.columns:
        stay = pd.to_numeric(df["stay_length"], errors="coerce")
    elif {"stays_in_weekend_nights", "stays_in_week_nights"} <= set(df.columns):
        stay = pd.to_numeric(df["stays_in_weekend_nights"], errors="coerce") + pd.to_numeric(
            df["stays_in_week_nights"], errors="coerce")
    else:
        stay = None
    missing = [n for n, ok in [("price|adr", price_col), ("stay_length", stay is not None),
                               ("lead_time", "lead_time" in df.columns),
                               ("is_canceled", "is_canceled" in df.columns)] if not ok]
    if missing:
        raise AppError("MISSING_COLUMNS", f"Не найдены обязательные колонки: {', '.join(missing)}", 422)
    return pd.DataFrame({
        "checkin_date": arrival,
        "booking_depth": pd.to_numeric(df["lead_time"], errors="coerce"),
        "price": pd.to_numeric(df[price_col], errors="coerce"),
        "stay_length": stay,
        "is_cancelled": pd.to_numeric(df["is_canceled"], errors="coerce"),
    })


def validate(df: pd.DataFrame) -> ParsedFile:
    if df.empty:
        raise AppError("EMPTY_FILE", "Файл не содержит данных", 422)
    if len(df) > MAX_ROWS:
        raise AppError("FILE_TOO_LARGE", f"Слишком много строк (максимум {MAX_ROWS})", 413)
    n = _normalize(df)
    rules = {
        "checkin_date": n["checkin_date"].notna(),
        "booking_depth": n["booking_depth"].between(0, 1000),
        "price": n["price"].gt(0) & n["price"].lt(10000),
        "stay_length": n["stay_length"].between(1, 60),
        "is_cancelled": n["is_cancelled"].isin([0, 1]),
    }
    messages = {
        "checkin_date": "некорректная дата заезда",
        "booking_depth": "глубина бронирования должна быть числом от 0 до 1000",
        "price": "цена должна быть числом больше 0 и меньше 10000",
        "stay_length": "срок проживания должен быть числом от 1 до 60",
        "is_cancelled": "признак отмены должен быть 0 или 1",
    }
    errors: list[dict] = []
    bad = pd.Series(False, index=n.index)
    for col, ok in rules.items():
        bad |= ~ok
        for idx in n.index[~ok][: max(0, MAX_ERRORS - len(errors))]:
            errors.append({"row": int(idx) + 2, "column": col, "message": messages[col]})  # +2: шапка и 1-based
    errors.sort(key=lambda e: e["row"])
    if bad.any() and len(errors) >= MAX_ERRORS:
        errors.append({"row": None, "column": None, "message": f"Показаны первые {MAX_ERRORS} ошибок"})
    return ParsedFile(frame=n, errors=errors if bad.any() else [])


def import_dataset(db: Session, user_id: int, name: str, filename: str, content: bytes) -> Dataset:
    try:
        parsed = validate(read_table(filename, content))
    except AppError as err:
        _save_rejected(db, user_id, name, [{"row": None, "column": None, "message": err.message}])
        raise
    if parsed.errors:
        _save_rejected(db, user_id, name, parsed.errors)
        raise AppError("DATASET_INVALID", "Файл содержит ошибки, набор данных не сохранён", 422, parsed.errors)
    ds = Dataset(name=name, uploader_id=user_id, status="validated", row_count=len(parsed.frame))
    db.add(ds)
    db.flush()
    records = [
        {"dataset_id": ds.id, "checkin_date": r.checkin_date.date(), "booking_depth": int(r.booking_depth),
         "price": float(r.price), "stay_length": int(r.stay_length), "is_cancelled": bool(r.is_cancelled)}
        for r in parsed.frame.itertuples(index=False)
    ]
    for i in range(0, len(records), CHUNK):
        db.execute(insert(HistoricalBooking), records[i:i + CHUNK])
    db.commit()
    return ds


def _save_rejected(db: Session, user_id: int, name: str, errors: list[dict]) -> None:
    db.rollback()
    db.add(Dataset(name=name, uploader_id=user_id, status="rejected", row_count=0, error_report=errors))
    db.commit()
