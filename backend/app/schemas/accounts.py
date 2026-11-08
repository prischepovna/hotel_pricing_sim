from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.security import password_is_strong

RoleCode = Literal["student", "teacher", "analyst"]
Email = Annotated[str, StringConstraints(max_length=150, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORM):
    id: int
    login: str
    full_name: str
    email: str | None
    status: str
    role_code: RoleCode
    group_id: int | None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


def _check_password(v: str) -> str:
    if not password_is_strong(v):
        raise ValueError("Пароль: не менее 8 символов, минимум одна буква и одна цифра")
    return v


class UserCreate(BaseModel):
    login: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str
    full_name: str = Field(min_length=2, max_length=150)
    email: Email | None = None
    role_code: RoleCode
    group_id: int | None = None

    _pw = field_validator("password")(_check_password)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: Email | None = None
    group_id: int | None = None
    role_code: RoleCode | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: Email | None = None


class PasswordChange(BaseModel):
    old_password: str
    new_password: str

    _pw = field_validator("new_password")(_check_password)


class GroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class GroupOut(ORM):
    id: int
    name: str
    teacher_id: int


class AuditOut(ORM):
    id: int
    user_id: int | None
    action: str
    entity_type: str | None
    entity_id: int | None
    details: dict | None
    created_at: datetime
