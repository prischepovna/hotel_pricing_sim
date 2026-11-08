import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-32b"

from datetime import date  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event, select  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.api.deps import get_ml_client, login_rate_limiter  # noqa: E402
from app.core import db as dbmod  # noqa: E402
from app.core.db import Base  # noqa: E402
from app.core.errors import AppError  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Dataset, MarketEvent, MLModel, ModelMetric, Role, RoomType, User  # noqa: E402
from app.services.ml_client import Prediction  # noqa: E402

PASSWORD = "Passw0rd!"
API = "/api/v1"


class FakeML:
    """Детерминированный ML-клиент: спрос падает с ростом цены и выше в пятницу–воскресенье."""

    def __init__(self):
        self.available = True
        self.calls: list = []
        self.trainings: list[dict] = []

    def _check(self):
        if not self.available:
            raise AppError("ML_UNAVAILABLE", "Модуль прогнозирования недоступен", 503)

    def predict(self, model_id, items):
        self._check()
        self.calls.append(items)
        out = []
        for i in items:
            index = (1.2 if i.date.weekday() >= 4 else 0.9) * i.price_rel ** -1.2
            out.append(Prediction(demand_index=round(index, 4), expected_bookings=index * 80, elasticity=-1.2))
        return out

    def start_training(self, payload):
        self._check()
        self.trainings.append(payload)

    def health(self):
        return self.available


@pytest.fixture()
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(eng, "connect")
    def _fk(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    dbmod.configure(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    with dbmod.get_session_factory()() as s:
        for code, name in (("student", "Ученик"), ("teacher", "Преподаватель"), ("analyst", "Аналитик")):
            s.add(Role(code=code, name=name))
        s.flush()
        roles = {r.code: r.id for r in s.scalars(select(Role))}
        for login, role in (("teacher", "teacher"), ("teacher2", "teacher"), ("analyst", "analyst"),
                            ("student", "student"), ("student2", "student")):
            s.add(User(login=login, password_hash=hash_password(PASSWORD), full_name=login.title(),
                       role_id=roles[role]))
        s.add_all([
            RoomType(name="Standard", capacity=2, base_price=100),
            RoomType(name="Deluxe", capacity=3, base_price=200),
            MarketEvent(name="Festival", type="event", influence_coefficient=0.5),
        ])
        s.commit()
        yield s


@pytest.fixture()
def ml():
    return FakeML()


@pytest.fixture()
def client(db, ml):
    app = create_app()
    app.dependency_overrides[get_ml_client] = lambda: ml
    login_rate_limiter.reset()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth(client):
    """Функция получения заголовков авторизации по логину."""
    cache: dict[str, dict] = {}

    def _auth(who: str) -> dict:
        if who not in cache:
            r = client.post("/api/v1/auth/login", json={"login": who, "password": PASSWORD})
            assert r.status_code == 200, r.text
            cache[who] = {"Authorization": f"Bearer {r.json()['access_token']}"}
        return cache[who]

    return _auth


@pytest.fixture()
def active_model(db):
    """Опубликованная модель (как будто обучена ML-сервисом)."""
    analyst = db.scalar(select(User).where(User.login == "analyst"))
    ds = Dataset(name="d", uploader_id=analyst.id, status="validated", row_count=1)
    db.add(ds)
    db.flush()
    model = MLModel(version="v1", algorithm="ridge", dataset_id=ds.id, status="trained", is_active=True)
    db.add(model)
    db.flush()
    db.add(ModelMetric(model_id=model.id, mae=1.5, rmse=2.0))
    db.commit()
    return model


@pytest.fixture()
def scenario_payload():
    return {
        "name": "Лето", "description": "тест", "period_start": date(2026, 7, 1).isoformat(),
        "period_end": date(2026, 7, 3).isoformat(),
        "competitor_params": {"price_index": 1.0, "sensitivity": 0.5}, "events": [],
    }


@pytest.fixture()
def room_ids(db):
    return {r.name: r.id for r in db.scalars(select(RoomType))}


@pytest.fixture()
def world(client, auth, db, scenario_payload, room_ids, active_model):
    t, s = auth("teacher"), auth("student")
    group = client.post(f"{API}/groups", headers=t, json={"name": "Группа 1"}).json()
    student = db.scalar(select(User).where(User.login == "student"))
    assert client.put(f"{API}/users/{student.id}", headers=t, json={"group_id": group["id"]}).status_code == 200
    scenario_payload["events"] = [{"event_id": 1, "date_start": "2026-07-02", "date_end": "2026-07-02"}]
    sc = client.post(f"{API}/scenarios", headers=t, json=scenario_payload)
    assert sc.status_code == 201, sc.text
    sc = sc.json()
    a = client.post(f"{API}/scenarios/{sc['id']}/assign", headers=t, json={"group_id": group["id"]})
    assert a.status_code == 201, a.text
    session = client.post(f"{API}/sessions", headers=s, json={"scenario_id": sc["id"]}).json()
    hotel = {
        "starting_capital": 50000,
        "rooms": [
            {"room_type_id": room_ids["Standard"], "quantity": 20, "fixed_cost": 10, "variable_cost": 5},
            {"room_type_id": room_ids["Deluxe"], "quantity": 10, "fixed_cost": 20, "variable_cost": 8},
        ],
    }
    r = client.put(f"{API}/sessions/{session['id']}/hotel", headers=s, json=hotel)
    assert r.status_code == 200, r.text
    return {"t": t, "s": s, "group": group, "scenario": sc, "session": session, "rooms": room_ids, "sid": session["id"]}
