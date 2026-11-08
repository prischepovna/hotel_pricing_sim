from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import feature_importance, model_metrics
from app.main import create_app
from app.registry import file_sha256
from tests.conftest import (
    HEADERS,
    create_job_and_model,
    get_job,
    get_model,
    seed_bookings,
    train_via_api,
    wait_for_job,
)

ALGORITHMS = ["ridge", "random_forest", "gradient_boosting"]


def predict_payload(model_id: int, price_rels: list[float]) -> dict:
    return {
        "model_id": model_id,
        "items": [
            {"date": date(2026, 7, 14).isoformat(), "price_rel": price, "lead_time": 14, "stay_length": 2.5}
            for price in price_rels
        ],
    }


@pytest.fixture
def trained(client, engine, bookings_rows):
    seed_bookings(engine, bookings_rows)
    _, model_id = train_via_api(client, engine, "random_forest")
    return model_id


def test_health_is_public(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": True, "models_cached": 0}
    assert response.headers["X-Correlation-Id"]


def test_endpoints_require_service_key(client):
    assert client.post("/predict", json={}).status_code == 401
    wrong = client.post("/train", json={}, headers={"X-Service-Key": "nope"})
    assert wrong.status_code == 401
    assert wrong.json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_training_persists_results(client, engine, bookings_rows, algorithm):
    seed_bookings(engine, bookings_rows)

    job_id, model_id = train_via_api(client, engine, algorithm)

    job, model = get_job(engine, job_id), get_model(engine, model_id)
    assert job.status == "completed" and job.started_at and job.finished_at
    assert model.status == "trained" and model.train_date
    assert model.feature_schema["version"] == 1
    assert model.feature_schema["elasticity_source"] in ("estimated", "prior")
    assert -3.0 <= model.feature_schema["elasticity"] <= -0.3
    assert model.feature_schema["test_rows"] > 0
    with engine.connect() as conn:
        metrics = conn.execute(select(model_metrics).where(model_metrics.c.model_id == model_id)).all()
        importances = (
            conn.execute(
                select(feature_importance.c.importance_value).where(feature_importance.c.model_id == model_id)
            )
            .scalars()
            .all()
        )
    assert len(metrics) == 1 and metrics[0].mae > 0 and metrics[0].rmse >= metrics[0].mae
    assert len(importances) == 5
    assert sum(importances) == pytest.approx(1.0, abs=1e-6)
    artifact = model.artifact_path
    assert artifact and file_sha256(Path(artifact)) == model.artifact_sha256


def test_predict_is_deterministic_and_decreases_with_price(client, trained):
    payload = predict_payload(trained, [0.8, 1.0, 1.2, 1.5])

    first = client.post("/predict", json=payload, headers=HEADERS)
    second = client.post("/predict", json=payload, headers=HEADERS)

    assert first.status_code == 200
    assert first.json() == second.json()
    predictions = first.json()["predictions"]
    bookings = [item["expected_bookings"] for item in predictions]
    assert bookings == sorted(bookings, reverse=True) and bookings[0] > bookings[-1]
    assert all(item["demand_index"] > 0 and item["elasticity"] < 0 for item in predictions)
    assert client.get("/health").json()["models_cached"] == 1


def test_predict_unknown_model_is_404(client):
    response = client.post("/predict", json=predict_payload(999, [1.0]), headers=HEADERS)

    assert response.status_code == 404
    assert response.json()["code"] == "MODEL_NOT_FOUND"


def test_predict_untrained_model_is_409(client, engine):
    _, model_id = create_job_and_model(engine)

    response = client.post("/predict", json=predict_payload(model_id, [1.0]), headers=HEADERS)

    assert response.status_code == 409
    assert response.json()["code"] == "MODEL_NOT_READY"


@pytest.mark.parametrize("corruption", ["modify", "delete"])
def test_predict_detects_corrupted_artifact(client, trained, engine, corruption):
    path = Path(get_model(engine, trained).artifact_path)
    client.post("/predict", json=predict_payload(trained, [1.0]), headers=HEADERS)
    if corruption == "modify":
        path.write_bytes(path.read_bytes() + b"x")
    else:
        path.unlink()

    response = client.post("/predict", json=predict_payload(trained, [1.0]), headers=HEADERS)

    assert response.status_code == 409
    assert response.json()["code"] == "ARTIFACT_CORRUPTED"


@pytest.mark.parametrize(
    "payload",
    [
        {"model_id": 1, "items": []},
        {"model_id": 1, "items": [{"date": "2026-07-14", "price_rel": 0, "lead_time": 1, "stay_length": 1}]},
        {"model_id": 1, "items": [{"date": "bad", "price_rel": 1, "lead_time": 1, "stay_length": 1}]},
        {
            "model_id": 1,
            "items": [{"date": "2026-07-14", "price_rel": 1, "lead_time": 1, "stay_length": 1}] * 501,
        },
    ],
)
def test_predict_validates_input(client, payload):
    response = client.post("/predict", json=payload, headers=HEADERS)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_train_validates_algorithm_and_existence(client, engine):
    bad = client.post(
        "/train", headers=HEADERS, json={"job_id": 1, "model_id": 1, "dataset_id": 1, "algorithm": "svm"}
    )
    missing = client.post(
        "/train", headers=HEADERS, json={"job_id": 1, "model_id": 1, "dataset_id": 1, "algorithm": "ridge"}
    )

    assert bad.status_code == 422
    assert missing.status_code == 404


def test_insufficient_data_fails_job_and_model(client, engine, bookings_rows):
    seed_bookings(engine, [row for row in bookings_rows if row["checkin_date"] < date(2023, 2, 1)])

    job_id, model_id = train_via_api(client, engine, "ridge")

    job = get_job(engine, job_id)
    assert job.status == "failed" and job.error_code == "INSUFFICIENT_DATA"
    assert get_model(engine, model_id).status == "failed"


def test_cancelled_job_is_not_trained(client, engine, bookings_rows, settings):
    seed_bookings(engine, bookings_rows)
    job_id, model_id = create_job_and_model(engine, job_status="cancelled")

    response = client.post(
        "/train",
        headers=HEADERS,
        json={"job_id": job_id, "model_id": model_id, "dataset_id": 1, "algorithm": "ridge"},
    )
    assert response.status_code == 202
    client.app.state.runner._executor.shutdown(wait=True)

    assert get_job(engine, job_id).status == "cancelled"
    assert get_model(engine, model_id).status == "training"
    assert not settings.artifacts_dir.exists() or not list(settings.artifacts_dir.iterdir())


def test_running_jobs_are_marked_interrupted_on_startup(settings, engine):
    job_id, model_id = create_job_and_model(engine, job_status="running")

    with TestClient(create_app(settings)):
        job = wait_for_job(engine, job_id, timeout=5)

    assert job.status == "failed" and job.error_code == "INTERRUPTED"
    assert get_model(engine, model_id).status == "failed"
