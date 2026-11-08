"""Фоновые задачи обучения и реестр версий моделей (на стороне backend).

Сам расчёт выполняет ML-сервис; backend создаёт задачу и версию модели одной транзакцией,
передаёт задачу ML-сервису, управляет повторами/отменой и публикацией версии.
"""
import logging

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, conflict, not_found
from app.core.security import utcnow
from app.models import Dataset, Job, MLModel, ModelMetric, User
from app.schemas.domain import TrainIn
from app.services import audit
from app.services.ml_client import MLClient

log = logging.getLogger("app.training")

# коды ошибок, после которых повторный запуск не имеет смысла
NON_RETRYABLE = {"INSUFFICIENT_DATA", "DATASET_EMPTY"}


def _next_version(db: Session) -> str:
    return f"v{(db.scalar(select(func.max(MLModel.id))) or 0) + 1}"


def start_training(db: Session, ml: MLClient, user: User, data: TrainIn) -> tuple[Job, MLModel]:
    ds = db.get(Dataset, data.dataset_id)
    if ds is None:
        raise not_found("Набор данных")
    if ds.status != "validated":
        raise conflict("DATASET_NOT_VALID", "Обучение возможно только на проверенном наборе данных")
    model = MLModel(version=_next_version(db), algorithm=data.algorithm, dataset_id=ds.id,
                    status="training", hyperparams=data.hyperparams)
    db.add(model)
    db.flush()
    job = Job(type="train", status="queued", created_by=user.id, dataset_id=ds.id, model_id=model.id)
    db.add(job)
    audit.record(db, user.id, "model.train.start", "model", model.id,
                 {"dataset_id": ds.id, "algorithm": data.algorithm})
    db.commit()
    dispatch(db, ml, job, model)
    return job, model


def dispatch(db: Session, ml: MLClient, job: Job, model: MLModel) -> None:
    """Передаёт задачу ML-сервису. Недоступность сервиса переводит задачу в failed (с возможностью повтора)."""
    job.attempt += 1
    db.commit()
    try:
        ml.start_training({
            "job_id": job.id, "model_id": model.id, "dataset_id": job.dataset_id,
            "algorithm": model.algorithm, "hyperparams": model.hyperparams,
        })
    except AppError as err:
        log.warning("job %s dispatch failed: %s", job.id, err.code)
        job.status, job.finished_at = "failed", utcnow()
        job.error_code, job.error_message = err.code, err.message
        model.status = "failed"
        db.commit()


def retry_job(db: Session, ml: MLClient, user: User, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise not_found("Задача")
    if job.status != "failed":
        raise conflict("JOB_NOT_RETRYABLE", "Повторить можно только задачу в состоянии «ошибка»")
    if job.error_code in NON_RETRYABLE:
        raise conflict("JOB_NOT_RETRYABLE", "Ошибка не допускает повторного запуска")
    if job.attempt >= get_settings().job_max_attempts:
        raise conflict("JOB_ATTEMPTS_EXHAUSTED", "Исчерпано число попыток")
    model = db.get(MLModel, job.model_id)
    job.status, job.error_code, job.error_message = "queued", None, None
    job.started_at = job.finished_at = None
    model.status = "training"
    audit.record(db, user.id, "job.retry", "job", job.id, {"attempt": job.attempt + 1})
    db.commit()
    dispatch(db, ml, job, model)
    return job


def cancel_job(db: Session, user: User, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise not_found("Задача")
    if job.status != "queued":
        raise conflict("JOB_NOT_CANCELLABLE", "Отменить можно только задачу в очереди")
    job.status, job.finished_at = "cancelled", utcnow()
    if job.model_id:
        db.get(MLModel, job.model_id).status = "cancelled"
    audit.record(db, user.id, "job.cancel", "job", job.id)
    db.commit()
    return job


def publish_model(db: Session, user: User, model_id: int) -> MLModel:
    """Атомарно делает версию активной; прежняя активная получает статус retired."""
    model = db.scalar(select(MLModel).where(MLModel.id == model_id).with_for_update())
    if model is None:
        raise not_found("Модель")
    if model.status not in ("trained", "retired"):
        raise conflict("MODEL_NOT_PUBLISHABLE", "Публиковать можно только обученную версию модели")
    if db.scalar(select(ModelMetric.id).where(ModelMetric.model_id == model.id).limit(1)) is None:
        raise conflict("MODEL_NO_METRICS", "Для версии не рассчитаны метрики качества")
    if model.is_active:
        return model
    previous = db.scalar(select(MLModel.id).where(MLModel.is_active.is_(True)))
    db.execute(update(MLModel).where(MLModel.is_active.is_(True)).values(is_active=False, status="retired"))
    model.is_active, model.status = True, "trained"
    audit.record(db, user.id, "model.publish", "model", model.id, {"previous_model_id": previous})
    db.commit()
    return model
