from datetime import date

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models import Dataset, HistoricalBooking
from app.schemas.domain import DatasetStats, MonthStat

hb = HistoricalBooking


def _month_expr(db: Session):
    """Номер месяца заезда; EXTRACT в PostgreSQL, strftime в SQLite (тесты)."""
    if db.get_bind().dialect.name == "postgresql":
        return func.extract("month", hb.checkin_date)
    return cast(func.strftime("%m", hb.checkin_date), Integer)


def _as_date(value) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def dataset_stats(db: Session, dataset_id: int) -> DatasetStats:
    if db.get(Dataset, dataset_id) is None:
        raise not_found("Набор данных")
    cancelled = cast(hb.is_cancelled, Integer)
    month = _month_expr(db)
    by_month = db.execute(
        select(month.label("m"), func.count(hb.id), func.avg(cancelled), func.avg(hb.booking_depth),
               func.avg(hb.price))
        .where(hb.dataset_id == dataset_id)
        .group_by("m")
        .order_by("m")
    ).all()
    total, cancel_avg, first, last = db.execute(
        select(func.count(hb.id), func.avg(cancelled), func.min(hb.checkin_date), func.max(hb.checkin_date))
        .where(hb.dataset_id == dataset_id)
    ).one()
    return DatasetStats(
        dataset_id=dataset_id, rows=int(total or 0), cancel_rate=round(float(cancel_avg or 0), 4),
        date_from=_as_date(first), date_to=_as_date(last),
        by_month=[
            MonthStat(month=int(m), bookings=int(n), cancel_rate=round(float(c or 0), 4),
                      avg_lead_time=round(float(lt or 0), 1), avg_price=round(float(p or 0), 2))
            for m, n, c, lt, p in by_month
        ],
    )
