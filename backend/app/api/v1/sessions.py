import secrets
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import MLClient, any_user, get_ml_client, student_only
from app.core.db import get_db
from app.core.errors import AppError, conflict, not_found
from app.core.security import utcnow
from app.models import Price, PriceConstraint, RoomType, Scenario, SessionRoom, SimSession, User
from app.schemas.domain import (
    ConstraintIn,
    ConstraintOut,
    DecisionRow,
    ForecastIn,
    ForecastOut,
    ForecastPoint,
    HotelIn,
    MetricsOut,
    PriceOut,
    PriceSetIn,
    ReportOut,
    RoomOut,
    SessionCreate,
    SessionOut,
    StepOut,
    StepResultOut,
)
from app.services import pricing, reports, simulation
from app.services.access import assignment_for_student, get_session_for

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionOut, status_code=201)
def create_session(data: SessionCreate, student: User = Depends(student_only), db: Session = Depends(get_db)):
    scenario = db.get(Scenario, data.scenario_id)
    assignment = assignment_for_student(db, student, data.scenario_id) if scenario else None
    if scenario is None or assignment is None:
        # неназначенный сценарий неотличим от несуществующего
        raise not_found("Сценарий")
    if assignment.deadline and assignment.deadline < utcnow().date():
        raise conflict("DEADLINE_PASSED", "Срок прохождения сценария истёк")
    session = SimSession(student_id=student.id, scenario_id=scenario.id, status="setup",
                         current_date=scenario.period_start,
                         rng_seed=secrets.randbits(31))
    db.add(session)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("SESSION_EXISTS", "Вы уже начали этот сценарий") from None
    return session


@router.get("", response_model=list[SessionOut])
def list_my_sessions(student: User = Depends(student_only), db: Session = Depends(get_db)):
    stmt = select(SimSession).where(SimSession.student_id == student.id).order_by(SimSession.id.desc())
    return db.scalars(stmt).all()


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    return get_session_for(db, user, session_id)


@router.put("/{session_id}/hotel", response_model=list[RoomOut])
def configure_hotel(
    session_id: int, data: HotelIn, student: User = Depends(student_only), db: Session = Depends(get_db)
):
    session = get_session_for(db, student, session_id, write=True)
    base_prices = {r.id: float(r.base_price) for r in db.scalars(select(RoomType))}
    pricing.configure_hotel(db, session, data, base_prices)
    return db.scalars(select(SessionRoom).where(SessionRoom.session_id == session.id)).unique().all()


@router.get("/{session_id}/hotel", response_model=list[RoomOut])
def get_hotel(session_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    session = get_session_for(db, user, session_id)
    return db.scalars(select(SessionRoom).where(SessionRoom.session_id == session.id)).unique().all()


@router.get("/{session_id}/prices", response_model=list[PriceOut])
def get_prices(
    session_id: int, date_from: date | None = None, date_to: date | None = None, room_type_id: int | None = None,
    user: User = Depends(any_user), db: Session = Depends(get_db),
):
    session = get_session_for(db, user, session_id)
    stmt = select(Price).where(Price.session_id == session.id)
    if date_from:
        stmt = stmt.where(Price.date >= date_from)
    if date_to:
        stmt = stmt.where(Price.date <= date_to)
    if room_type_id:
        stmt = stmt.where(Price.room_type_id == room_type_id)
    return db.scalars(stmt.order_by(Price.date, Price.room_type_id)).all()


@router.put("/{session_id}/prices")
def set_prices(session_id: int, data: PriceSetIn, student: User = Depends(student_only), db: Session = Depends(get_db)):
    session = get_session_for(db, student, session_id, write=True)
    return {"updated_days": pricing.set_prices(db, session, data)}


@router.get("/{session_id}/constraints", response_model=list[ConstraintOut])
def get_constraints(session_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    session = get_session_for(db, user, session_id)
    return db.scalars(select(PriceConstraint).where(PriceConstraint.session_id == session.id)).all()


@router.put("/{session_id}/constraints", response_model=ConstraintOut)
def set_constraints(
    session_id: int, data: ConstraintIn, student: User = Depends(student_only), db: Session = Depends(get_db)
):
    session = get_session_for(db, student, session_id, write=True)
    return pricing.set_constraints(db, session, data)


@router.post("/{session_id}/forecast", response_model=ForecastOut)
def forecast(
    session_id: int, data: ForecastIn, student: User = Depends(student_only), db: Session = Depends(get_db),
    ml: MLClient = Depends(get_ml_client),
):
    session = get_session_for(db, student, session_id, write=True)
    room = db.scalar(select(SessionRoom).where(SessionRoom.session_id == session.id,
                                               SessionRoom.room_type_id == data.room_type_id))
    if room is None:
        raise AppError("ROOM_TYPE_NOT_IN_HOTEL", "Категория номеров не входит в ваш отель", 422)
    scenario = session.scenario
    if data.date_from < scenario.period_start or data.date_to > scenario.period_end:
        raise AppError("DATE_OUT_OF_PERIOD", "Даты прогноза выходят за период сценария", 422)
    days = [data.date_from + timedelta(days=i) for i in range((data.date_to - data.date_from).days + 1)]
    points = simulation.forecast_for_range(db, ml, session, room, days, data.price)
    model = simulation.get_active_model(db)
    return ForecastOut(model_id=model.id, model_version=model.version, points=[ForecastPoint(**p) for p in points])


@router.post("/{session_id}/step", response_model=StepOut)
def step(
    session_id: int, student: User = Depends(student_only), db: Session = Depends(get_db),
    ml: MLClient = Depends(get_ml_client),
):
    session = get_session_for(db, student, session_id, write=True)
    day = session.current_date
    results = simulation.run_step(db, ml, session)
    return StepOut(
        date=day, status=session.status, next_date=session.current_date, capital=float(session.capital),
        results=[StepResultOut.model_validate(r) for r in results],
    )


@router.get("/{session_id}/metrics", response_model=MetricsOut)
def metrics(
    session_id: int, date_from: date | None = None, date_to: date | None = None, room_type_id: int | None = None,
    user: User = Depends(any_user), db: Session = Depends(get_db),
):
    session = get_session_for(db, user, session_id)
    return reports.metrics(db, session.id, date_from, date_to, room_type_id)


@router.get("/{session_id}/report", response_model=ReportOut)
def report(session_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    return reports.final_report(db, get_session_for(db, user, session_id))


@router.get("/{session_id}/report.csv")
def report_csv(session_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    session = get_session_for(db, user, session_id)
    rep = reports.final_report(db, session)
    body = reports.report_csv(rep, reports.metrics(db, session.id).points)
    return Response(body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="report_{session.id}.csv"'})


@router.get("/{session_id}/decisions", response_model=list[DecisionRow])
def decisions(session_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    return reports.decisions(db, get_session_for(db, user, session_id).id)

