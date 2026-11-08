from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    utcnow,
    verify_password,
)
from app.models import RefreshToken, User
from app.services import audit

_INVALID = AppError("INVALID_CREDENTIALS", "Неверный логин или пароль", 401)
# хеш для выравнивания времени ответа при несуществующем логине (защита от перебора логинов)
_DUMMY_HASH = hash_password("dummy-password-1")


def authenticate(db: Session, login: str, password: str) -> User:
    s = get_settings()
    user = db.scalar(select(User).where(User.login == login))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise _INVALID
    now = utcnow()
    if user.locked_until and user.locked_until > now:
        raise AppError("ACCOUNT_LOCKED", "Учётная запись временно заблокирована из-за неудачных попыток входа", 423)
    if user.status != "active":
        raise AppError("ACCOUNT_BLOCKED", "Учётная запись заблокирована преподавателем", 403)
    if not verify_password(password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= s.max_failed_attempts:
            user.locked_until = now + timedelta(minutes=s.lock_minutes)
            user.failed_attempts = 0
            audit.record(db, user.id, "auth.locked", "user", user.id)
        audit.record(db, user.id, "auth.login_failed", "user", user.id)
        db.commit()
        raise _INVALID
    user.failed_attempts, user.locked_until = 0, None
    audit.record(db, user.id, "auth.login", "user", user.id)
    db.commit()
    return user


def issue_tokens(db: Session, user: User) -> tuple[str, int, str]:
    access, ttl = create_access_token(user.id, user.role_code)
    raw, digest = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=digest,
                        expires_at=utcnow() + timedelta(days=get_settings().refresh_ttl_days)))
    db.commit()
    return access, ttl, raw


def rotate_refresh(db: Session, raw: str | None) -> tuple[User, str, int, str]:
    """Обмен refresh-токена на новую пару; использованный токен отзывается."""
    if not raw:
        raise AppError("UNAUTHORIZED", "Сессия не найдена", 401)
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw)))
    now = utcnow()
    if token is None or token.expires_at < now:
        raise AppError("UNAUTHORIZED", "Сессия истекла", 401)
    if token.revoked_at is not None:
        # повторное использование отозванного токена — признак кражи: закрываем все сессии пользователя
        revoke_all(db, token.user_id)
        raise AppError("UNAUTHORIZED", "Сессия недействительна", 401)
    user = db.get(User, token.user_id)
    if user is None or user.status != "active":
        raise AppError("UNAUTHORIZED", "Учётная запись недоступна", 401)
    token.revoked_at = now
    access, ttl, new_raw = issue_tokens(db, user)
    return user, access, ttl, new_raw


def revoke_refresh(db: Session, raw: str | None) -> None:
    if not raw:
        return
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw), RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def revoke_all(db: Session, user_id: int) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()
