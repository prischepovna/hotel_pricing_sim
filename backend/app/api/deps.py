import time
from collections import defaultdict, deque
from collections.abc import Callable

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError, forbidden
from app.core.security import decode_access_token
from app.models import User
from app.services.ml_client import MLClient, get_ml_client  # noqa: F401  (реэкспорт для роутеров)

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if creds is None:
        raise AppError("UNAUTHORIZED", "Требуется аутентификация", 401)
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError:
        raise AppError("TOKEN_EXPIRED", "Срок действия токена истёк", 401) from None
    except jwt.InvalidTokenError:
        raise AppError("UNAUTHORIZED", "Недействительный токен", 401) from None
    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != "active":
        raise AppError("UNAUTHORIZED", "Учётная запись недоступна", 401)
    return user


def require_roles(*codes: str) -> Callable[[User], User]:
    """Роль берётся из БД, а не из токена: подделать её в токене нельзя."""

    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role_code not in codes:
            raise forbidden("Операция недоступна для вашей роли")
        return user

    return dep


student_only = require_roles("student")
teacher_only = require_roles("teacher")
analyst_only = require_roles("analyst")
any_user = get_current_user


class RateLimiter:
    """Простое ограничение частоты запросов по IP (скользящее окно, в памяти процесса)."""

    def __init__(self, limit_getter: Callable[[], int], window_seconds: int = 60):
        self._limit_getter, self._window = limit_getter, window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def __call__(self, request: Request) -> None:
        now = time.monotonic()
        key = request.client.host if request.client else "unknown"
        hits = self._hits[key]
        while hits and now - hits[0] > self._window:
            hits.popleft()
        if len(hits) >= self._limit_getter():
            raise AppError("RATE_LIMITED", "Слишком много запросов, повторите позже", 429)
        hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


login_rate_limiter = RateLimiter(lambda: get_settings().login_rate_limit_per_min)
