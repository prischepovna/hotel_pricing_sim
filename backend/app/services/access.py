"""Проверки владения объектами (защита от подмены идентификаторов)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import forbidden, not_found
from app.models import Group, Scenario, ScenarioAssignment, SimSession, User


def get_session_for(db: Session, user: User, session_id: int, *, write: bool = False) -> SimSession:
    """Возвращает сеанс, если он доступен пользователю.

    Ученик — только свои сеансы (запись — только владельцу); преподаватель — чтение сеансов
    учеников своих групп и по своим сценариям. Чужой сеанс неотличим от несуществующего (404).
    """
    session = db.get(SimSession, session_id)
    if session is None:
        raise not_found("Сеанс")
    if user.role_code == "student":
        if session.student_id != user.id:
            raise not_found("Сеанс")
        return session
    if write:
        raise forbidden("Изменять сеанс может только его владелец")
    if user.role_code == "teacher":
        student = db.get(User, session.student_id)
        in_my_group = bool(
            student and student.group_id
            and db.scalar(select(Group.id).where(Group.id == student.group_id, Group.teacher_id == user.id))
        )
        if in_my_group or session.scenario.author_id == user.id:
            return session
    raise not_found("Сеанс")


def assignment_for_student(db: Session, student: User, scenario_id: int) -> ScenarioAssignment | None:
    """Назначение сценария ученику напрямую или через его группу."""
    conds = [ScenarioAssignment.user_id == student.id]
    if student.group_id:
        conds.append(ScenarioAssignment.group_id == student.group_id)
    rows = db.scalars(
        select(ScenarioAssignment).where(ScenarioAssignment.scenario_id == scenario_id).where(
            conds[0] if len(conds) == 1 else conds[0] | conds[1]
        )
    ).all()
    return rows[0] if rows else None


def get_own_scenario(db: Session, teacher: User, scenario_id: int) -> Scenario:
    scenario = db.get(Scenario, scenario_id)
    if scenario is None or scenario.author_id != teacher.id:
        raise not_found("Сценарий")
    return scenario
