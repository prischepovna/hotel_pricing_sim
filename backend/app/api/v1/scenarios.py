from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import student_only, teacher_only
from app.core.db import get_db
from app.core.errors import AppError, conflict, not_found
from app.models import (
    Group,
    MarketEvent,
    Scenario,
    ScenarioAssignment,
    ScenarioEvent,
    SimSession,
    User,
)
from app.schemas.domain import (
    AssignIn,
    AssignmentOut,
    LeaderboardRow,
    MyScenarioOut,
    ScenarioIn,
    ScenarioOut,
)
from app.services import audit, reports
from app.services.access import get_own_scenario

router = APIRouter(tags=["scenarios"])
MAX_PAGE = 100


def _events(db: Session, data: ScenarioIn) -> list[ScenarioEvent]:
    ids = {e.event_id for e in data.events}
    found = set(db.scalars(select(MarketEvent.id).where(MarketEvent.id.in_(ids)))) if ids else set()
    if ids - found:
        raise AppError("EVENT_NOT_FOUND", f"Рыночные события не найдены: {sorted(ids - found)}", 422)
    return [ScenarioEvent(event_id=e.event_id, date_start=e.date_start, date_end=e.date_end) for e in data.events]


def _has_sessions(db: Session, scenario_id: int) -> bool:
    return db.scalar(select(SimSession.id).where(SimSession.scenario_id == scenario_id).limit(1)) is not None


# ---- преподаватель
@router.get("/scenarios", response_model=list[ScenarioOut])
def list_scenarios(
    q: str | None = None, limit: int = Query(50, ge=1, le=MAX_PAGE), offset: int = Query(0, ge=0),
    teacher: User = Depends(teacher_only), db: Session = Depends(get_db),
):
    stmt = select(Scenario).where(Scenario.author_id == teacher.id)
    if q:
        stmt = stmt.where(Scenario.name.ilike(f"%{q}%"))
    return db.scalars(stmt.order_by(Scenario.id.desc()).limit(limit).offset(offset)).unique().all()


@router.post("/scenarios", response_model=ScenarioOut, status_code=201)
def create_scenario(data: ScenarioIn, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    sc = Scenario(
        name=data.name, description=data.description, period_start=data.period_start, period_end=data.period_end,
        author_id=teacher.id, base_market_index=data.base_market_index,
        competitor_params=data.competitor_params.model_dump() if data.competitor_params else None,
        events=_events(db, data),
    )
    db.add(sc)
    audit.record(db, teacher.id, "scenario.create", "scenario", None, {"name": data.name})
    db.commit()
    return sc


@router.get("/scenarios/{scenario_id}", response_model=ScenarioOut)
def get_scenario(scenario_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return get_own_scenario(db, teacher, scenario_id)


@router.put("/scenarios/{scenario_id}", response_model=ScenarioOut)
def update_scenario(
    scenario_id: int, data: ScenarioIn, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)
):
    sc = get_own_scenario(db, teacher, scenario_id)
    if _has_sessions(db, sc.id):
        raise conflict("SCENARIO_IN_USE", "Сценарий уже проходят ученики — изменение невозможно")
    sc.name, sc.description = data.name, data.description
    sc.period_start, sc.period_end = data.period_start, data.period_end
    sc.base_market_index = data.base_market_index
    sc.competitor_params = data.competitor_params.model_dump() if data.competitor_params else None
    sc.events = _events(db, data)
    audit.record(db, teacher.id, "scenario.update", "scenario", sc.id)
    db.commit()
    return sc


@router.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    sc = get_own_scenario(db, teacher, scenario_id)
    if _has_sessions(db, sc.id):
        raise conflict("SCENARIO_IN_USE", "Сценарий уже проходят ученики — удаление невозможно")
    db.delete(sc)
    audit.record(db, teacher.id, "scenario.delete", "scenario", scenario_id)
    db.commit()


@router.post("/scenarios/{scenario_id}/assign", response_model=AssignmentOut, status_code=201)
def assign_scenario(
    scenario_id: int, data: AssignIn, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)
):
    sc = get_own_scenario(db, teacher, scenario_id)
    if data.user_id is not None:
        student = db.get(User, data.user_id)
        if student is None or student.role_code != "student":
            raise AppError("STUDENT_NOT_FOUND", "Ученик не найден", 422)
    else:
        group = db.get(Group, data.group_id)
        if group is None or group.teacher_id != teacher.id:
            raise AppError("GROUP_NOT_FOUND", "Группа не найдена", 422)
    a = ScenarioAssignment(scenario_id=sc.id, user_id=data.user_id, group_id=data.group_id, deadline=data.deadline)
    db.add(a)
    audit.record(db, teacher.id, "scenario.assign", "scenario", sc.id,
                 {"user_id": data.user_id, "group_id": data.group_id})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("ALREADY_ASSIGNED", "Сценарий уже назначен этому получателю") from None
    return a


@router.get("/scenarios/{scenario_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(scenario_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    sc = get_own_scenario(db, teacher, scenario_id)
    return db.scalars(select(ScenarioAssignment).where(ScenarioAssignment.scenario_id == sc.id)).unique().all()


@router.delete("/scenarios/{scenario_id}/assignments/{assignment_id}", status_code=204)
def delete_assignment(
    scenario_id: int, assignment_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)
):
    sc = get_own_scenario(db, teacher, scenario_id)
    a = db.get(ScenarioAssignment, assignment_id)
    if a is None or a.scenario_id != sc.id:
        raise not_found("Назначение")
    db.delete(a)
    db.commit()


@router.get("/scenarios/{scenario_id}/leaderboard", response_model=list[LeaderboardRow])
def scenario_leaderboard(
    scenario_id: int, group_id: int | None = None,
    teacher: User = Depends(teacher_only), db: Session = Depends(get_db),
):
    """Рейтинг по сценарию: ученики своих групп и назначенные напрямую."""
    sc = get_own_scenario(db, teacher, scenario_id)
    my_groups = select(Group.id).where(Group.teacher_id == teacher.id)
    direct = select(ScenarioAssignment.user_id).where(ScenarioAssignment.scenario_id == sc.id)
    stmt = select(User.id).where(or_(User.group_id.in_(my_groups), User.id.in_(direct)))
    if group_id:
        own_group = db.scalar(select(Group.id).where(Group.id == group_id, Group.teacher_id == teacher.id))
        if own_group is None:
            raise not_found("Группа")
        stmt = stmt.where(User.group_id == group_id)
    return reports.leaderboard(db, sc.id, list(db.scalars(stmt)))


# ---- ученик
@router.get("/me/scenarios", response_model=list[MyScenarioOut])
def my_scenarios(student: User = Depends(student_only), db: Session = Depends(get_db)):
    conds = ScenarioAssignment.user_id == student.id
    if student.group_id:
        conds = conds | (ScenarioAssignment.group_id == student.group_id)
    assignments = db.scalars(select(ScenarioAssignment).where(conds)).unique().all()
    sessions = {s.scenario_id: s for s in db.scalars(select(SimSession).where(SimSession.student_id == student.id))}
    seen: dict[int, MyScenarioOut] = {}
    for a in assignments:
        sess = sessions.get(a.scenario_id)
        if a.scenario_id not in seen:
            seen[a.scenario_id] = MyScenarioOut(
                scenario=ScenarioOut.model_validate(a.scenario), deadline=a.deadline,
                session_id=sess.id if sess else None, session_status=sess.status if sess else None,
            )
    return sorted(seen.values(), key=lambda m: m.scenario.id, reverse=True)

