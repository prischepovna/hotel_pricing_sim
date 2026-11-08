import pytest
from sqlalchemy import select

from app.core.security import utcnow
from app.models import AuditLog, Dataset, Job, MLModel, ModelMetric, User
from tests.conftest import API


@pytest.fixture()
def dataset(db):
    analyst = db.scalar(select(User).where(User.login == "analyst"))
    ds = Dataset(name="hist", uploader_id=analyst.id, status="validated", row_count=100)
    db.add(ds)
    db.commit()
    return ds


def train(client, auth, dataset, algorithm="ridge"):
    return client.post(f"{API}/models/train", headers=auth("analyst"),
                       json={"dataset_id": dataset.id, "algorithm": algorithm})


def finish(db, model_id, ok=True):
    """Имитация работы ML-сервиса: результат обучения пишется прямо в БД."""
    model = db.get(MLModel, model_id)
    job = db.scalar(select(Job).where(Job.model_id == model_id))
    if ok:
        model.status, model.train_date = "trained", utcnow()
        db.add(ModelMetric(model_id=model_id, mae=2.0, rmse=3.0))
        job.status, job.finished_at = "completed", utcnow()
    else:
        model.status, job.status, job.error_code = "failed", "failed", "TRAIN_ERROR"
    db.commit()


def test_train_creates_job_and_model_atomically_and_dispatches(client, auth, ml, dataset, db):
    r = train(client, auth, dataset)
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["job"]["status"] == "queued" and body["job"]["attempt"] == 1
    assert body["model"]["status"] == "training" and body["model"]["version"] == "v1"
    assert ml.trainings == [{"job_id": body["job"]["id"], "model_id": body["model"]["id"], "dataset_id": dataset.id,
                             "algorithm": "ridge", "hyperparams": None}]
    assert db.scalar(select(AuditLog).where(AuditLog.action == "model.train.start"))


def test_train_requires_validated_dataset(client, auth, db, dataset):
    dataset.status = "rejected"
    db.commit()
    r = train(client, auth, dataset)
    assert r.status_code == 409 and r.json()["code"] == "DATASET_NOT_VALID"
    assert client.post(f"{API}/models/train", headers=auth("analyst"),
                       json={"dataset_id": 999, "algorithm": "ridge"}).status_code == 404
    assert client.post(f"{API}/models/train", headers=auth("analyst"),
                       json={"dataset_id": dataset.id, "algorithm": "magic"}).status_code == 422


def test_ml_unavailable_marks_job_failed_and_retry_works(client, auth, ml, dataset, db):
    ml.available = False
    body = train(client, auth, dataset).json()
    job_id = body["job"]["id"]
    job = client.get(f"{API}/jobs/{job_id}", headers=auth("analyst")).json()
    assert job["status"] == "failed" and job["error_code"] == "ML_UNAVAILABLE"
    assert client.get(f"{API}/models/{body['model']['id']}", headers=auth("analyst")).json()["status"] == "failed"

    ml.available = True
    r = client.post(f"{API}/jobs/{job_id}/retry", headers=auth("analyst"))
    assert r.status_code == 200 and r.json()["status"] == "queued" and r.json()["attempt"] == 2
    assert client.get(f"{API}/models/{body['model']['id']}", headers=auth("analyst")).json()["status"] == "training"
    assert len(ml.trainings) == 1


def test_retry_attempts_are_limited_and_non_retryable_errors_rejected(client, auth, ml, dataset, db):
    ml.available = False
    job_id = train(client, auth, dataset).json()["job"]["id"]
    for _ in range(2):  # 1 + 2 повтора = 3 попытки
        assert client.post(f"{API}/jobs/{job_id}/retry", headers=auth("analyst")).status_code == 200
    r = client.post(f"{API}/jobs/{job_id}/retry", headers=auth("analyst"))
    assert r.status_code == 409 and r.json()["code"] == "JOB_ATTEMPTS_EXHAUSTED"

    ml.available = True
    job = db.scalar(select(Job).where(Job.id == job_id))
    job.attempt, job.error_code = 1, "INSUFFICIENT_DATA"
    db.commit()
    r = client.post(f"{API}/jobs/{job_id}/retry", headers=auth("analyst"))
    assert r.status_code == 409 and r.json()["code"] == "JOB_NOT_RETRYABLE"


def test_cancel_only_queued_jobs(client, auth, ml, dataset, db):
    body = train(client, auth, dataset).json()
    jid = body["job"]["id"]
    r = client.post(f"{API}/jobs/{jid}/cancel", headers=auth("analyst"))
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert client.get(f"{API}/models/{body['model']['id']}", headers=auth("analyst")).json()["status"] == "cancelled"
    again = client.post(f"{API}/jobs/{jid}/cancel", headers=auth("analyst"))
    assert again.status_code == 409 and again.json()["code"] == "JOB_NOT_CANCELLABLE"


def test_publish_rules_and_single_active_version(client, auth, dataset, db):
    h = auth("analyst")
    m1 = train(client, auth, dataset).json()["model"]["id"]
    assert client.post(f"{API}/models/{m1}/publish", headers=h).json()["code"] == "MODEL_NOT_PUBLISHABLE"
    finish(db, m1)
    assert client.get(f"{API}/models/active", headers=h).json() is None
    assert client.post(f"{API}/models/{m1}/publish", headers=h).json()["is_active"] is True

    m2 = train(client, auth, dataset, "random_forest").json()["model"]["id"]
    finish(db, m2)
    assert client.post(f"{API}/models/{m2}/publish", headers=h).status_code == 200
    models = {m["id"]: m for m in client.get(f"{API}/models", headers=h).json()}
    assert models[m2]["is_active"] and not models[m1]["is_active"] and models[m1]["status"] == "retired"
    assert sum(m["is_active"] for m in models.values()) == 1
    assert client.get(f"{API}/models/active", headers=auth("student")).json()["id"] == m2

    # откат: прежняя версия снова публикуется, объекты старых шагов остаются привязаны к своим версиям
    assert client.post(f"{API}/models/{m1}/publish", headers=h).json()["is_active"] is True
    assert db.scalar(select(AuditLog).where(AuditLog.action == "model.publish"))


def test_publish_requires_metrics(client, auth, dataset, db):
    m = train(client, auth, dataset).json()["model"]["id"]
    model = db.get(MLModel, m)
    model.status = "trained"
    db.commit()
    r = client.post(f"{API}/models/{m}/publish", headers=auth("analyst"))
    assert r.status_code == 409 and r.json()["code"] == "MODEL_NO_METRICS"


def test_db_forbids_two_active_models(db, dataset):
    db.add(MLModel(version="a", algorithm="ridge", dataset_id=dataset.id, is_active=True, status="trained"))
    db.commit()
    db.add(MLModel(version="b", algorithm="ridge", dataset_id=dataset.id, is_active=True, status="trained"))
    with pytest.raises(Exception, match="UNIQUE|unique"):
        db.commit()
    db.rollback()


def test_metrics_importance_endpoints(client, auth, dataset, db):
    h = auth("analyst")
    m = train(client, auth, dataset).json()["model"]["id"]
    assert client.get(f"{API}/models/{m}/metrics", headers=h).json()["code"] == "METRICS_NOT_READY"
    finish(db, m)
    metrics = client.get(f"{API}/models/{m}/metrics", headers=h).json()
    assert metrics["mae"] == 2.0 and metrics["rmse"] == 3.0
    assert client.get(f"{API}/models/{m}/importance", headers=h).json() == []
    assert client.get(f"{API}/models/999/metrics", headers=h).status_code == 404
