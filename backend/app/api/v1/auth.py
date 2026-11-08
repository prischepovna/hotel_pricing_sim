from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import any_user, login_rate_limiter
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.models import User
from app.schemas.accounts import LoginIn, PasswordChange, ProfileUpdate, TokenOut, UserOut
from app.services import audit, auth

router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(prefix="/me", tags=["profile"])

COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _set_cookie(response: Response, raw: str) -> None:
    s = get_settings()
    response.set_cookie(COOKIE, raw, max_age=s.refresh_ttl_days * 86400, httponly=True, samesite="strict",
                        secure=s.is_production, path=COOKIE_PATH)


def _token_out(user: User, access: str, ttl: int) -> TokenOut:
    return TokenOut(access_token=access, expires_in=ttl, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut, dependencies=[Depends(login_rate_limiter)])
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = auth.authenticate(db, data.login, data.password)
    access, ttl, raw = auth.issue_tokens(db, user)
    _set_cookie(response, raw)
    return _token_out(user, access, ttl)


@router.post("/refresh", response_model=TokenOut)
def refresh(response: Response, refresh_token: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    user, access, ttl, raw = auth.rotate_refresh(db, refresh_token)
    _set_cookie(response, raw)
    return _token_out(user, access, ttl)


@router.post("/logout", status_code=204)
def logout(response: Response, refresh_token: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    auth.revoke_refresh(db, refresh_token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@me_router.get("", response_model=UserOut)
def get_me(user: User = Depends(any_user)):
    return user


@me_router.put("", response_model=UserOut)
def update_me(data: ProfileUpdate, user: User = Depends(any_user), db: Session = Depends(get_db)):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    return user


@me_router.post("/password", status_code=204)
def change_password(data: PasswordChange, user: User = Depends(any_user), db: Session = Depends(get_db)):
    if not verify_password(data.old_password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "Неверный текущий пароль", 400)
    user.password_hash = hash_password(data.new_password)
    audit.record(db, user.id, "auth.password_changed", "user", user.id)
    auth.revoke_all(db, user.id)
    db.commit()
