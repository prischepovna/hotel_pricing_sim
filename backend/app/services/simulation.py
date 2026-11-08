"""Расчётное ядро симуляции (чистые функции) и выполнение шага.

Формула числа бронирований (2.1):  B = min(max(0, round(D·k + ε)), N_св)
  D — ожидаемый спрос (номеров) по модели; k — коэффициент условий сценария
  (события × конкуренты × доля гостей, чей срок проживания не меньше MinLOS);
  ε — случайная составляющая; N_св — остаток свободных номеров.
"""
import random
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, conflict
from app.models import (
    Forecast,
    MLModel,
    Price,
    PriceConstraint,
    ScenarioEvent,
    SessionRoom,
    SimSession,
    StepResult,
)
from app.services.ml_client import MLClient, PredictItem

BASE_OCCUPANCY = 0.6   # загрузка при «среднем» спросе модели и базовой цене
LEAD_TIME_DAYS = 14    # допущение о глубине бронирования в симуляции
AVG_STAY = 2.5         # допущение о среднем сроке проживания, ночей
# распределение сроков проживания гостей (ночи -> доля), используется для MinLOS
STAY_WEIGHTS = {1: 0.25, 2: 0.30, 3: 0.20, 4: 0.10, 5: 0.07, 6: 0.05, 7: 0.03}
COMPETITOR_FACTOR_RANGE = (0.5, 1.5)


@dataclass(frozen=True)
class DayKpi:
    bookings: int
    occupancy: float
    revenue: float
    adr: float
    revpar: float
    profit: float


def stay_share(min_los: int) -> float:
    """Доля потока гостей, готовых проживать не менее min_los ночей."""
    return sum(w for n, w in STAY_WEIGHTS.items() if n >= min_los)


def event_coefficient(events: Iterable[ScenarioEvent], day: date) -> float:
    k = 1.0
    for ev in events:
        if ev.date_start <= day <= ev.date_end:
            k *= 1.0 + float(ev.event.influence_coefficient)
    return k


def competitor_factor(params: dict | None, base_price: float, price: float) -> float:
    """Реакция потока на цену относительно конкурентов: дороже конкурентов — меньше спрос."""
    params = params or {}
    index = float(params.get("price_index", 1.0))
    sensitivity = float(params.get("sensitivity", 0.5))
    factor = ((base_price * index) / price) ** sensitivity
    lo, hi = COMPETITOR_FACTOR_RANGE
    return min(max(factor, lo), hi)


def model_demand(demand_index: float, quantity: int) -> float:
    """Ожидаемый спрос в номерах по индексу модели (1.0 — средний день при базовой цене)."""
    return demand_index * quantity * BASE_OCCUPANCY


def noise(seed: int, day: date, room_type_id: int, scale: float) -> float:
    """Детерминированная случайная составляющая: один seed → один и тот же результат."""
    return random.Random(f"{seed}:{day.toordinal()}:{room_type_id}").gauss(0.0, scale)


def compute_bookings(demand: float, k: float, eps: float, free_rooms: int) -> int:
    return int(min(max(0, round(demand * k + eps)), free_rooms))


def day_kpi(bookings: int, capacity: int, price: float, fixed_cost: float, variable_cost: float) -> DayKpi:
    revenue = bookings * price
    costs = fixed_cost * capacity + variable_cost * bookings
    return DayKpi(
        bookings=bookings,
        occupancy=bookings / capacity,
        revenue=round(revenue, 2),
        adr=round(revenue / bookings, 2) if bookings else 0.0,
        revpar=round(revenue / capacity, 2),
        profit=round(revenue - costs, 2),
    )


def get_active_model(db: Session) -> MLModel:
    model = db.scalar(select(MLModel).where(MLModel.is_active.is_(True)))
    if model is None:
        raise conflict("NO_ACTIVE_MODEL", "Нет опубликованной модели прогнозирования")
    return model


def _load_hotel(db: Session, session: SimSession):
    rooms = list(db.scalars(select(SessionRoom).where(SessionRoom.session_id == session.id)))
    if not rooms:
        raise conflict("HOTEL_NOT_CONFIGURED", "Сначала настройте параметры отеля")
    constraints = {
        c.room_type_id: c
        for c in db.scalars(select(PriceConstraint).where(PriceConstraint.session_id == session.id))
    }
    return rooms, constraints


def _price_for(db: Session, session_id: int, room_type_id: int, day: date, base_price: float) -> float:
    price = db.scalar(
        select(Price.price).where(
            Price.session_id == session_id, Price.room_type_id == room_type_id, Price.date == day
        )
    )
    return float(price) if price is not None else float(base_price)


def forecast_for_range(
    db: Session, ml: MLClient, session: SimSession, room: SessionRoom, days: list[date], price: float | None
) -> list[dict]:
    """Прогноз спроса и загрузки на даты (модель + известные события сценария)."""
    model = get_active_model(db)
    base = float(room.room_type.base_price)
    prices = [price if price is not None else _price_for(db, session.id, room.room_type_id, d, base) for d in days]
    items = [PredictItem(d, p / base, LEAD_TIME_DAYS, AVG_STAY) for d, p in zip(days, prices, strict=True)]
    preds = ml.predict(model.id, items)
    events = session.scenario.events
    result = []
    for d, p, pred in zip(days, prices, preds, strict=True):
        demand = model_demand(pred.demand_index, room.quantity) * event_coefficient(events, d)
        result.append(
            {
                "date": d,
                "price": p,
                "expected_demand": round(demand, 3),
                "expected_occupancy": round(min(demand, room.quantity) / room.quantity, 4),
                "elasticity": pred.elasticity,
            }
        )
        db.add(Forecast(model_id=model.id, session_id=session.id, room_type_id=room.room_type_id,
                        date=d, price_input=p, expected_demand=round(demand, 3)))
    db.commit()
    return result


def run_step(db: Session, ml: MLClient, session: SimSession) -> list[StepResult]:
    """Выполняет шаг симуляции за текущую дату. Все изменения сохраняются одной транзакцией."""
    if session.status != "active":
        raise conflict("SESSION_NOT_ACTIVE", "Сеанс не активен (не настроен отель или сценарий завершён)")
    day = session.current_date
    if db.scalar(select(StepResult.id).where(StepResult.session_id == session.id, StepResult.date == day).limit(1)):
        raise conflict("STEP_ALREADY_DONE", "Шаг для этой даты уже выполнен")

    rooms, constraints = _load_hotel(db, session)
    model = get_active_model(db)

    prices: dict[int, float] = {}
    for room in rooms:
        price = _price_for(db, session.id, room.room_type_id, day, room.room_type.base_price)
        c = constraints.get(room.room_type_id)
        if c and not (c.price_floor <= price <= c.price_ceiling):
            raise AppError(
                "PRICE_OUT_OF_BOUNDS",
                f"Цена {price:.2f} для «{room.room_type.name}» вне границ [{c.price_floor}; {c.price_ceiling}]",
                422,
            )
        prices[room.room_type_id] = price

    # интеграция: запрос ожидаемого спроса у активной версии модели (до любых записей в БД)
    items = [
        PredictItem(day, prices[r.room_type_id] / float(r.room_type.base_price), LEAD_TIME_DAYS, AVG_STAY)
        for r in rooms
    ]
    preds = ml.predict(model.id, items)

    events = session.scenario.events
    comp = session.scenario.competitor_params
    results: list[StepResult] = []
    for room, pred in zip(rooms, preds, strict=True):
        price = prices[room.room_type_id]
        c = constraints.get(room.room_type_id)
        demand = model_demand(pred.demand_index, room.quantity)
        k = (
            event_coefficient(events, day)
            * competitor_factor(comp, float(room.room_type.base_price), price)
            * stay_share(c.min_los if c else 1)
        )
        eps = noise(session.rng_seed, day, room.room_type_id, 0.07 * demand * k + 0.3)
        booked = compute_bookings(demand, k, eps, room.quantity)
        kpi = day_kpi(booked, room.quantity, price, float(room.fixed_cost), float(room.variable_cost))
        results.append(
            StepResult(
                session_id=session.id, room_type_id=room.room_type_id, model_id=model.id, date=day,
                price=price, bookings=kpi.bookings, capacity=room.quantity,
                forecast_demand=round(demand * event_coefficient(events, day), 3),
                occupancy=round(kpi.occupancy, 4), revenue=kpi.revenue, adr=kpi.adr,
                revpar=kpi.revpar, profit=kpi.profit,
            )
        )
        db.add(Forecast(model_id=model.id, session_id=session.id, room_type_id=room.room_type_id, date=day,
                        price_input=price, expected_demand=round(demand, 3)))
    db.add_all(results)
    session.capital = round(float(session.capital) + sum(r.profit for r in results), 2)
    if day >= session.scenario.period_end:
        session.status = "completed"
    else:
        session.current_date = date.fromordinal(day.toordinal() + 1)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("STEP_ALREADY_DONE", "Шаг для этой даты уже выполнен") from None
    return results
