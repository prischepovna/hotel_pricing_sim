import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings

_PASSWORD_RE = re.compile(r"^(?=.*[A-Za-zА-Яа-я])(?=.*\d).{8,128}$")


def utcnow() -> datetime:
    """Наивное UTC-время: единый формат для SQLite и PostgreSQL (TIMESTAMP без зоны)."""
    return datetime.now(UTC).replace(tzinfo=None)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


def password_is_strong(password: str) -> bool:
    """Не менее 8 символов, минимум одна буква и одна цифра."""
    return bool(_PASSWORD_RE.match(password))


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    s = get_settings()
    exp = datetime.now(UTC) + timedelta(minutes=s.access_ttl_minutes)
    payload = {"sub": str(user_id), "role": role, "exp": exp, "type": "access"}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm), s.access_ttl_minutes * 60


def decode_access_token(token: str) -> dict:
    s = get_settings()
    payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def new_refresh_token() -> tuple[str, str]:
    """Возвращает (токен для клиента, sha256-хеш для хранения)."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_refresh_token(raw)


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
