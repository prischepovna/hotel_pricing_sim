"""ДЕМО-наполнение: справочники и тестовые пользователи. Не запускается автоматически и запрещено в production.

    python -m app.seed_demo
"""
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.security import hash_password
from app.models import MarketEvent, Role, RoomType, User

DEMO_PASSWORD = "Demo12345"
DEMO_USERS = [
    ("teacher", "Демо Преподаватель", "teacher"),
    ("analyst", "Демо Аналитик", "analyst"),
    ("student1", "Демо Ученик 1", "student"),
    ("student2", "Демо Ученик 2", "student"),
]
ROOM_TYPES = [("Standard", 2, 100.0), ("Superior", 3, 140.0), ("Suite", 4, 250.0)]
EVENTS = [
    ("Международная конференция", "conference", 0.35),
    ("Музыкальный фестиваль", "festival", 0.5),
    ("Экономический кризис", "crisis", -0.3),
    ("Наплыв туристов", "tourism", 0.25),
    ("Ремонт улицы у отеля", "local", -0.1),
]


def main() -> int:
    if get_settings().is_production:
        print("seed_demo запрещён в production", file=sys.stderr)
        return 1
    with get_session_factory()() as db:
        roles = {r.code: r.id for r in db.scalars(select(Role))}
        if not roles:
            print("Сначала примените миграции: alembic upgrade head", file=sys.stderr)
            return 2
        for login, name, role in DEMO_USERS:
            if not db.scalar(select(User).where(User.login == login)):
                db.add(User(login=login, password_hash=hash_password(DEMO_PASSWORD), full_name=name,
                            role_id=roles[role]))
        for name, capacity, price in ROOM_TYPES:
            if not db.scalar(select(RoomType).where(RoomType.name == name)):
                db.add(RoomType(name=name, capacity=capacity, base_price=price))
        for name, kind, coef in EVENTS:
            if not db.scalar(select(MarketEvent).where(MarketEvent.name == name)):
                db.add(MarketEvent(name=name, type=kind, influence_coefficient=coef))
        db.commit()
    print(f"Демо-данные созданы. Пароль демо-пользователей: {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
