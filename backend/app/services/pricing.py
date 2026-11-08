from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, conflict
from app.models import Price, PriceConstraint, SessionRoom, SimSession, StepResult
from app.schemas.domain import ConstraintIn, HotelIn, PriceSetIn


def _daterange(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def _room(db: Session, session_id: int, room_type_id: int) -> SessionRoom:
    room = db.scalar(
        select(SessionRoom).where(SessionRoom.session_id == session_id, SessionRoom.room_type_id == room_type_id)
    )
    if room is None:
        raise AppError("ROOM_TYPE_NOT_IN_HOTEL", "Категория номеров не входит в ваш отель", 422)
    return room


def _has_steps(db: Session, session_id: int) -> bool:
    return db.scalar(select(StepResult.id).where(StepResult.session_id == session_id).limit(1)) is not None


def configure_hotel(db: Session, session: SimSession, data: HotelIn, known_room_types: dict[int, float]) -> None:
    """Задаёт номерной фонд и издержки; создаёт границы цен по умолчанию. До первого шага."""
    if session.status == "completed" or _has_steps(db, session.id):
        raise conflict("HOTEL_LOCKED", "Параметры отеля нельзя менять после начала симуляции")
    for r in data.rooms:
        if r.room_type_id not in known_room_types:
            raise AppError("ROOM_TYPE_NOT_FOUND", f"Категория номеров {r.room_type_id} не найдена", 422)
    db.query(SessionRoom).filter(SessionRoom.session_id == session.id).delete()
    db.query(PriceConstraint).filter(PriceConstraint.session_id == session.id).delete()
    db.query(Price).filter(Price.session_id == session.id).delete()
    for r in data.rooms:
        base = known_room_types[r.room_type_id]
        db.add(SessionRoom(session_id=session.id, room_type_id=r.room_type_id, quantity=r.quantity,
                           fixed_cost=r.fixed_cost, variable_cost=r.variable_cost))
        db.add(PriceConstraint(session_id=session.id, room_type_id=r.room_type_id, min_los=1,
                               price_floor=round(base * 0.5, 2), price_ceiling=round(base * 3, 2)))
    session.capital = session.initial_capital = data.starting_capital
    session.status = "active"
    db.commit()


def _bounds(db: Session, session_id: int, room_type_id: int) -> PriceConstraint:
    c = db.scalar(
        select(PriceConstraint).where(
            PriceConstraint.session_id == session_id, PriceConstraint.room_type_id == room_type_id
        )
    )
    if c is None:  # не должно происходить: границы создаются вместе с отелем
        raise AppError("CONSTRAINTS_MISSING", "Не заданы ограничения цены", 409)
    return c


def set_prices(db: Session, session: SimSession, data: PriceSetIn) -> int:
    if session.status != "active":
        raise conflict("SESSION_NOT_ACTIVE", "Сеанс не активен")
    _room(db, session.id, data.room_type_id)
    sc = session.scenario
    if data.date_from < session.current_date:
        raise AppError("PAST_DATE", "Нельзя менять цены на даты, которые уже прошли", 409)
    if data.date_to > sc.period_end:
        raise AppError("DATE_OUT_OF_PERIOD", "Дата вне периода сценария", 422)
    c = _bounds(db, session.id, data.room_type_id)
    if not (c.price_floor <= data.price <= c.price_ceiling):
        raise AppError(
            "PRICE_OUT_OF_BOUNDS",
            f"Цена должна быть в границах [{c.price_floor}; {c.price_ceiling}]",
            422,
        )
    days = _daterange(data.date_from, data.date_to)
    existing = {
        p.date: p
        for p in db.scalars(
            select(Price).where(
                Price.session_id == session.id, Price.room_type_id == data.room_type_id, Price.date.in_(days)
            )
        )
    }
    for d in days:
        if d in existing:
            existing[d].price = data.price
        else:
            db.add(Price(session_id=session.id, room_type_id=data.room_type_id, date=d, price=data.price))
    db.commit()
    return len(days)


def set_constraints(db: Session, session: SimSession, data: ConstraintIn) -> PriceConstraint:
    if session.status == "completed":
        raise conflict("SESSION_NOT_ACTIVE", "Сценарий завершён")
    _room(db, session.id, data.room_type_id)
    out_of_bounds = db.scalars(
        select(Price.date).where(
            Price.session_id == session.id, Price.room_type_id == data.room_type_id,
            Price.date >= session.current_date,
            (Price.price < data.price_floor) | (Price.price > data.price_ceiling),
        )
    ).all()
    if out_of_bounds:
        raise AppError(
            "PRICES_OUT_OF_NEW_BOUNDS",
            "Уже назначенные цены выходят за новые границы — сначала измените их",
            422,
            {"dates": [d.isoformat() for d in out_of_bounds[:20]], "count": len(out_of_bounds)},
        )
    c = _bounds(db, session.id, data.room_type_id)
    c.min_los, c.price_floor, c.price_ceiling = data.min_los, data.price_floor, data.price_ceiling
    db.commit()
    return c
