"""Аналитика и отчётность: агрегирующие SQL-запросы по результатам шагов."""
import csv
import io
from datetime import date

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.errors import conflict
from app.models import RoomType, SessionRoom, SimSession, StepResult, User
from app.schemas.domain import (
    DecisionRow,
    LeaderboardRow,
    MetricsOut,
    MetricsPoint,
    ReportOut,
    RoomBreakdown,
    Totals,
)

MARKET_OCCUPANCY = 0.65  # допущение для расчёта базового рыночного RevPAR, если он не задан в сценарии


def _ratio(a: float, b: float) -> float:
    return round(a / b, 4) if b else 0.0


def _money_ratio(a: float, b: float) -> float:
    return round(a / b, 2) if b else 0.0


def _totals(days: int, bookings: int, capacity: int, revenue: float, profit: float) -> Totals:
    return Totals(
        days=days, bookings=bookings, revenue=round(revenue, 2), profit=round(profit, 2),
        occupancy=_ratio(bookings, capacity), adr=_money_ratio(revenue, bookings),
        revpar=_money_ratio(revenue, capacity),
    )


def _agg_columns():
    return (
        func.sum(StepResult.bookings), func.sum(StepResult.capacity),
        func.sum(StepResult.revenue), func.sum(StepResult.profit),
    )


def metrics(
    db: Session, session_id: int, date_from: date | None = None, date_to: date | None = None,
    room_type_id: int | None = None,
) -> MetricsOut:
    q: Select = select(StepResult.date, *_agg_columns()).where(StepResult.session_id == session_id)
    if date_from:
        q = q.where(StepResult.date >= date_from)
    if date_to:
        q = q.where(StepResult.date <= date_to)
    if room_type_id:
        q = q.where(StepResult.room_type_id == room_type_id)
    rows = db.execute(q.group_by(StepResult.date).order_by(StepResult.date)).all()
    points = [
        MetricsPoint(
            date=d, bookings=int(b), capacity=int(c), occupancy=_ratio(b, c), adr=_money_ratio(r, b),
            revpar=_money_ratio(r, c), revenue=round(float(r), 2), profit=round(float(p), 2),
        )
        for d, b, c, r, p in rows
    ]
    b, c = sum(p.bookings for p in points), sum(p.capacity for p in points)
    rev, prof = sum(p.revenue for p in points), sum(p.profit for p in points)
    return MetricsOut(points=points, totals=_totals(len(points), b, c, rev, prof))


def _market_revpar(db: Session, session: SimSession) -> float:
    if session.scenario.base_market_index:
        return float(session.scenario.base_market_index)
    rows = db.execute(
        select(RoomType.base_price, SessionRoom.quantity)
        .join(SessionRoom, SessionRoom.room_type_id == RoomType.id)
        .where(SessionRoom.session_id == session.id)
    ).all()
    rooms = sum(q for _, q in rows)
    avg_price = sum(p * q for p, q in rows) / rooms if rooms else 0.0
    return round(avg_price * MARKET_OCCUPANCY, 2)


def final_report(db: Session, session: SimSession) -> ReportOut:
    if session.status != "completed":
        raise conflict("REPORT_NOT_READY", "Итоговый отчёт доступен после завершения периода сценария")
    m = metrics(db, session.id)
    by_room = db.execute(
        select(StepResult.room_type_id, RoomType.name, func.count(StepResult.id), *_agg_columns())
        .join(RoomType, RoomType.id == StepResult.room_type_id)
        .where(StepResult.session_id == session.id)
        .group_by(StepResult.room_type_id, RoomType.name)
        .order_by(RoomType.name)
    ).all()
    mae = db.scalar(
        select(func.avg(func.abs(StepResult.bookings - StepResult.forecast_demand))).where(
            StepResult.session_id == session.id
        )
    )
    market = _market_revpar(db, session)
    return ReportOut(
        session_id=session.id, scenario_name=session.scenario.name,
        period_start=session.scenario.period_start, period_end=session.scenario.period_end,
        totals=m.totals, market_revpar=market,
        revpar_vs_market=_money_ratio(m.totals.revpar - market, market) if market else 0.0,
        forecast_mae=round(float(mae or 0.0), 3),
        by_room_type=[
            RoomBreakdown(room_type_id=rid, room_type=name, totals=_totals(n, int(b), int(c), float(r), float(p)))
            for rid, name, n, b, c, r, p in by_room
        ],
        final_capital=float(session.capital), initial_capital=float(session.initial_capital),
    )


def report_csv(report: ReportOut, points: list[MetricsPoint]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["date", "bookings", "capacity", "occupancy", "adr", "revpar", "revenue", "profit"])
    for p in points:
        w.writerow([p.date, p.bookings, p.capacity, p.occupancy, p.adr, p.revpar, p.revenue, p.profit])
    w.writerow([])
    t = report.totals
    w.writerow(["TOTAL", t.bookings, "", t.occupancy, t.adr, t.revpar, t.revenue, t.profit])
    w.writerow(["market_revpar", report.market_revpar])
    return buf.getvalue()


def leaderboard(db: Session, scenario_id: int, student_ids: list[int]) -> list[LeaderboardRow]:
    """Рейтинг по суммарной прибыли за сценарий; при равенстве — по RevPAR."""
    if not student_ids:
        return []
    rows = db.execute(
        select(
            User.id, User.full_name, SimSession.id, SimSession.status,
            func.count(func.distinct(StepResult.date)), *_agg_columns(),
        )
        .join(SimSession, SimSession.student_id == User.id)
        .outerjoin(StepResult, StepResult.session_id == SimSession.id)
        .where(SimSession.scenario_id == scenario_id, User.id.in_(student_ids))
        .group_by(User.id, User.full_name, SimSession.id, SimSession.status)
    ).all()
    items = []
    for uid, name, sid, status, days, b, c, r, p in rows:
        t = _totals(int(days or 0), int(b or 0), int(c or 0), float(r or 0), float(p or 0))
        items.append((uid, name, sid, status, t))
    items.sort(key=lambda x: (-x[4].profit, -x[4].revpar, x[1]))
    return [
        LeaderboardRow(rank=i, student_id=uid, full_name=name, session_id=sid, status=status,
                       days_played=t.days, profit=t.profit, revpar=t.revpar, occupancy=t.occupancy)
        for i, (uid, name, sid, status, t) in enumerate(items, start=1)
    ]


def decisions(db: Session, session_id: int) -> list[DecisionRow]:
    rows = db.execute(
        select(StepResult, RoomType.name)
        .join(RoomType, RoomType.id == StepResult.room_type_id)
        .where(StepResult.session_id == session_id)
        .order_by(StepResult.date, RoomType.name)
    ).all()
    return [
        DecisionRow(
            date=s.date, room_type_id=s.room_type_id, room_type=name, price=float(s.price),
            bookings=s.bookings, occupancy=float(s.occupancy), revenue=float(s.revenue),
            profit=float(s.profit), forecast_demand=float(s.forecast_demand),
        )
        for s, name in rows
    ]
