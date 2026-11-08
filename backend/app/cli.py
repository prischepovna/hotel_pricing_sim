"""Служебные команды: python -m app.cli bootstrap | create-user."""
import argparse
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.security import hash_password, password_is_strong
from app.models import Role, User


def create_user(login: str, password: str, full_name: str, role: str) -> int:
    if not password_is_strong(password):
        print("Пароль: не менее 8 символов, буква и цифра", file=sys.stderr)
        return 2
    with get_session_factory()() as db:
        if db.scalar(select(User).where(User.login == login)):
            print(f"Пользователь {login} уже существует")
            return 0
        role_row = db.scalar(select(Role).where(Role.code == role))
        if role_row is None:
            print("Справочник ролей пуст: сначала примените миграции (alembic upgrade head)", file=sys.stderr)
            return 3
        db.add(User(login=login, password_hash=hash_password(password), full_name=full_name, role_id=role_row.id))
        db.commit()
    print(f"Создан пользователь {login} ({role})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("bootstrap", help="создать первого преподавателя из BOOTSTRAP_LOGIN/BOOTSTRAP_PASSWORD")
    cu = sub.add_parser("create-user")
    cu.add_argument("login")
    cu.add_argument("password")
    cu.add_argument("--name", default="")
    cu.add_argument("--role", choices=["student", "teacher", "analyst"], required=True)
    args = parser.parse_args(argv)
    if args.cmd == "bootstrap":
        s = get_settings()
        if not (s.bootstrap_login and s.bootstrap_password):
            print("BOOTSTRAP_LOGIN и BOOTSTRAP_PASSWORD не заданы — пропуск")
            return 0
        return create_user(s.bootstrap_login, s.bootstrap_password, "Преподаватель", "teacher")
    return create_user(args.login, args.password, args.name or args.login, args.role)


if __name__ == "__main__":
    sys.exit(main())
