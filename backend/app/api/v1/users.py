from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import teacher_only
from app.core.db import get_db
from app.core.errors import AppError, conflict, not_found
from app.core.security import hash_password
from app.models import AuditLog, Group, Role, User
from app.schemas.accounts import AuditOut, GroupIn, GroupOut, UserCreate, UserOut, UserUpdate
from app.services import audit, auth

users_router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(teacher_only)])
groups_router = APIRouter(prefix="/groups", tags=["groups"])
audit_router = APIRouter(prefix="/audit", tags=["audit"])

MAX_PAGE = 100


def _role_id(db: Session, code: str) -> int:
    role = db.scalar(select(Role).where(Role.code == code))
    if role is None:  # справочник ролей создаётся миграцией
        raise AppError("ROLE_NOT_FOUND", "Роль не найдена", 422)
    return role.id


def _check_group(db: Session, group_id: int | None) -> None:
    if group_id is not None and db.get(Group, group_id) is None:
        raise AppError("GROUP_NOT_FOUND", "Группа не найдена", 422)


@users_router.get("", response_model=list[UserOut])
def list_users(
    role: str | None = None, group_id: int | None = None, status: str | None = None, q: str | None = None,
    sort: str = Query("login", pattern="^-?(login|full_name|id)$"),
    limit: int = Query(50, ge=1, le=MAX_PAGE), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(User).join(Role)
    if role:
        stmt = stmt.where(Role.code == role)
    if group_id:
        stmt = stmt.where(User.group_id == group_id)
    if status:
        stmt = stmt.where(User.status == status)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(User.login.ilike(like) | User.full_name.ilike(like))
    col = getattr(User, sort.lstrip("-"))
    stmt = stmt.order_by(col.desc() if sort.startswith("-") else col).limit(limit).offset(offset)
    return db.scalars(stmt).unique().all()


@users_router.post("", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    _check_group(db, data.group_id)
    user = User(login=data.login, password_hash=hash_password(data.password), full_name=data.full_name,
                email=data.email, role_id=_role_id(db, data.role_code), group_id=data.group_id)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise conflict("LOGIN_TAKEN", "Пользователь с таким логином уже существует") from None
    audit.record(db, teacher.id, "user.create", "user", user.id, {"role": data.role_code})
    db.commit()
    return db.get(User, user.id)


@users_router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("Пользователь")
    return user


@users_router.put("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("Пользователь")
    changes = data.model_dump(exclude_unset=True)
    if "group_id" in changes:
        _check_group(db, changes["group_id"])
    if "role_code" in changes:
        if user.id == teacher.id:
            raise AppError("CANNOT_CHANGE_OWN_ROLE", "Нельзя изменить собственную роль", 422)
        user.role_id = _role_id(db, changes.pop("role_code"))
    for field, value in changes.items():
        setattr(user, field, value)
    audit.record(db, teacher.id, "user.update", "user", user.id,
                 {"fields": sorted(data.model_dump(exclude_unset=True))})
    db.commit()
    return db.get(User, user.id)


def _set_status(db: Session, teacher: User, user_id: int, status: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise not_found("Пользователь")
    if user.id == teacher.id:
        raise AppError("CANNOT_BLOCK_SELF", "Нельзя заблокировать собственную учётную запись", 422)
    user.status = status
    if status == "blocked":
        auth.revoke_all(db, user.id)  # закрываем все активные сессии
    else:
        # разблокировка должна снимать и временную блокировку по неудачным попыткам входа
        user.failed_attempts, user.locked_until = 0, None
    audit.record(db, teacher.id, f"user.{'block' if status == 'blocked' else 'unblock'}", "user", user.id)
    db.commit()
    return user


@users_router.post("/{user_id}/block", response_model=UserOut)
def block_user(user_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return _set_status(db, teacher, user_id, "blocked")


@users_router.post("/{user_id}/unblock", response_model=UserOut)
def unblock_user(user_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return _set_status(db, teacher, user_id, "active")


# ---- группы
@groups_router.get("", response_model=list[GroupOut])
def list_groups(teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return db.scalars(select(Group).where(Group.teacher_id == teacher.id).order_by(Group.name)).all()


@groups_router.post("", response_model=GroupOut, status_code=201)
def create_group(data: GroupIn, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    group = Group(name=data.name, teacher_id=teacher.id)
    db.add(group)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("GROUP_EXISTS", "Группа с таким названием уже существует") from None
    return group


def _own_group(db: Session, teacher: User, group_id: int) -> Group:
    group = db.get(Group, group_id)
    if group is None or group.teacher_id != teacher.id:
        raise not_found("Группа")
    return group


@groups_router.put("/{group_id}", response_model=GroupOut)
def rename_group(group_id: int, data: GroupIn, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    group = _own_group(db, teacher, group_id)
    group.name = data.name
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("GROUP_EXISTS", "Группа с таким названием уже существует") from None
    return group


@groups_router.delete("/{group_id}", status_code=204)
def delete_group(group_id: int, teacher: User = Depends(teacher_only), db: Session = Depends(get_db)):
    group = _own_group(db, teacher, group_id)
    db.delete(group)
    db.commit()


@audit_router.get("", response_model=list[AuditOut], dependencies=[Depends(teacher_only)])
def list_audit(
    action: str | None = None, user_id: int | None = None,
    limit: int = Query(50, ge=1, le=MAX_PAGE), offset: int = Query(0, ge=0), db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if user_id:
        stmt = stmt.where(AuditLog.user_id == user_id)
    return db.scalars(stmt).all()
