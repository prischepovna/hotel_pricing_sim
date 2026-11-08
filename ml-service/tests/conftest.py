import time
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, insert, select

from app.config import Settings
from app.db import create_db_engine, historical_bookings, jobs, metadata, models
from app.main import create_app

SERVICE_KEY = "test-key"
HEADERS = {"X-Service-Key": SERVICE_KEY}
TRUE_ELASTICITY = -1.5
FAST_HYPERPARAMS = {
    "ridge": {"alpha": 1.0},
    "random_forest": {"n_estimators": 15, "max_depth": 6},
    "gradient_boosting": {"n_estimators": 25, "max_depth": 3},
}


def generate_bookings(start: date, days: int, seed: int = 7) -> list[dict]:
    """Брони с сезонностью по месяцу и дню недели, ценой, слегка зависящей от сезона, и шумом."""
    rng = np.random.default_rng(seed)
    rows: list[dict] = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        season = 1 + 0.4 * np.sin((day.month - 3) / 12 * 2 * np.pi)
        weekday = 1.3 if day.weekday() >= 4 else 0.9
        price = 100 * (1 + 0.1 * (season - 1)) * float(np.exp(rng.normal(0, 0.08)))
        demand = 30 * season * weekday * (price / 100) ** TRUE_ELASTICITY
        for _ in range(int(rng.poisson(demand))):
            rows.append(
                {
                    "checkin_date": day,
                    "booking_depth": int(rng.integers(0, 60)),
                    "price": round(price * float(rng.uniform(0.97, 1.03)), 2),
                    "stay_length": int(rng.integers(1, 5)),
                    "is_cancelled": bool(rng.random() < 0.15),
                }
            )
    return rows


@pytest.fixture(scope="session")
def bookings_rows() -> list[dict]:
    return generate_bookings(date(2023, 1, 1), 760)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'ml.db'}",
        ml_service_key=SERVICE_KEY,
        artifacts_dir=tmp_path / "artifacts",
        train_workers=2,
    )


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    db_engine = create_db_engine(settings.database_url)
    metadata.create_all(db_engine)
    yield db_engine
    db_engine.dispose()


@pytest.fixture
def client(settings: Settings, engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def seed_bookings(engine: Engine, rows: list[dict], dataset_id: int = 1) -> int:
    with engine.begin() as conn:
        conn.execute(insert(historical_bookings), [{**row, "dataset_id": dataset_id} for row in rows])
    return dataset_id


def create_job_and_model(
    engine: Engine, dataset_id: int = 1, algorithm: str = "ridge", job_status: str = "queued"
) -> tuple[int, int]:
    with engine.begin() as conn:
        model_id = conn.execute(
            insert(models).values(
                version=f"v-{algorithm}-{time.monotonic_ns()}",
                algorithm=algorithm,
                dataset_id=dataset_id,
                status="training",
                is_active=False,
            )
        ).inserted_primary_key[0]
        job_id = conn.execute(
            insert(jobs).values(
                type="train",
                status=job_status,
                created_by=1,
                dataset_id=dataset_id,
                model_id=model_id,
                attempt=0,
            )
        ).inserted_primary_key[0]
    return job_id, model_id


def get_job(engine: Engine, job_id: int):
    with engine.connect() as conn:
        return conn.execute(select(jobs).where(jobs.c.id == job_id)).one()


def get_model(engine: Engine, model_id: int):
    with engine.connect() as conn:
        return conn.execute(select(models).where(models.c.id == model_id)).one()


def wait_for_job(engine: Engine, job_id: int, timeout: float = 90.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = get_job(engine, job_id)
        if job.status in ("completed", "failed", "cancelled"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish in {timeout}s")


def train_via_api(client: TestClient, engine: Engine, algorithm: str, dataset_id: int = 1) -> tuple[int, int]:
    job_id, model_id = create_job_and_model(engine, dataset_id, algorithm)
    response = client.post(
        "/train",
        headers=HEADERS,
        json={
            "job_id": job_id,
            "model_id": model_id,
            "dataset_id": dataset_id,
            "algorithm": algorithm,
            "hyperparams": FAST_HYPERPARAMS[algorithm],
        },
    )
    assert response.status_code == 202
    wait_for_job(engine, job_id)
    return job_id, model_id
