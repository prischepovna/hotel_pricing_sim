"""Работа аналитика: наборы данных, версии моделей, фоновые задачи обучения."""
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import MLClient, analyst_only, any_user, get_ml_client
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError, conflict, not_found
from app.models import Dataset, FeatureImportance, Job, MLModel, ModelMetric, User
from app.schemas.domain import (
    DatasetOut,
    DatasetStats,
    ImportanceOut,
    JobOut,
    ModelMetricOut,
    ModelOut,
    TrainIn,
    TrainOut,
)
from app.services import audit, importer, training
from app.services.datasets import dataset_stats

datasets_router = APIRouter(prefix="/datasets", tags=["datasets"], dependencies=[Depends(analyst_only)])
models_router = APIRouter(prefix="/models", tags=["models"])
jobs_router = APIRouter(prefix="/jobs", tags=["jobs"], dependencies=[Depends(analyst_only)])
MAX_PAGE = 100


# ---- наборы данных
@datasets_router.post("/import", response_model=DatasetOut, status_code=201)
async def import_dataset(
    name: str = Form(min_length=1, max_length=150), file: UploadFile = File(...),
    user: User = Depends(analyst_only), db: Session = Depends(get_db),
):
    limit = get_settings().upload_max_mb * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise AppError("FILE_TOO_LARGE", f"Размер файла превышает {get_settings().upload_max_mb} МБ", 413)
    ds = importer.import_dataset(db, user.id, name, file.filename or "", content)
    audit.record(db, user.id, "dataset.import", "dataset", ds.id, {"rows": ds.row_count})
    db.commit()
    return ds


@datasets_router.get("", response_model=list[DatasetOut])
def list_datasets(
    limit: int = Query(50, ge=1, le=MAX_PAGE), offset: int = Query(0, ge=0), db: Session = Depends(get_db)
):
    return db.scalars(select(Dataset).order_by(Dataset.id.desc()).limit(limit).offset(offset)).all()


@datasets_router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise not_found("Набор данных")
    return ds


@datasets_router.get("/{dataset_id}/stats", response_model=DatasetStats)
def get_dataset_stats(dataset_id: int, db: Session = Depends(get_db)):
    return dataset_stats(db, dataset_id)


# ---- модели
@models_router.get("/active", response_model=ModelOut | None)
def active_model(_: User = Depends(any_user), db: Session = Depends(get_db)):
    return db.scalar(select(MLModel).where(MLModel.is_active.is_(True)))


@models_router.get("", response_model=list[ModelOut], dependencies=[Depends(analyst_only)])
def list_models(limit: int = Query(50, ge=1, le=MAX_PAGE), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    return db.scalars(select(MLModel).order_by(MLModel.id.desc()).limit(limit).offset(offset)).all()


@models_router.post("/train", response_model=TrainOut, status_code=202)
def train(
    data: TrainIn, user: User = Depends(analyst_only), db: Session = Depends(get_db),
    ml: MLClient = Depends(get_ml_client),
):
    job, model = training.start_training(db, ml, user, data)
    return TrainOut(job=JobOut.model_validate(job), model=ModelOut.model_validate(model))


def _model(db: Session, model_id: int) -> MLModel:
    model = db.get(MLModel, model_id)
    if model is None:
        raise not_found("Модель")
    return model


@models_router.get("/{model_id}", response_model=ModelOut, dependencies=[Depends(analyst_only)])
def get_model(model_id: int, db: Session = Depends(get_db)):
    return _model(db, model_id)


@models_router.get("/{model_id}/metrics", response_model=ModelMetricOut, dependencies=[Depends(analyst_only)])
def model_metrics(model_id: int, db: Session = Depends(get_db)):
    _model(db, model_id)
    metric = db.scalar(select(ModelMetric).where(ModelMetric.model_id == model_id).order_by(ModelMetric.id.desc()))
    if metric is None:
        raise conflict("METRICS_NOT_READY", "Метрики ещё не рассчитаны")
    return metric


@models_router.get("/{model_id}/importance", response_model=list[ImportanceOut], dependencies=[Depends(analyst_only)])
def model_importance(model_id: int, db: Session = Depends(get_db)):
    _model(db, model_id)
    return db.scalars(
        select(FeatureImportance).where(FeatureImportance.model_id == model_id)
        .order_by(FeatureImportance.importance_value.desc())
    ).all()


@models_router.post("/{model_id}/publish", response_model=ModelOut)
def publish(model_id: int, user: User = Depends(analyst_only), db: Session = Depends(get_db)):
    return training.publish_model(db, user, model_id)


# ---- задачи
@jobs_router.get("", response_model=list[JobOut])
def list_jobs(
    status: str | None = None, limit: int = Query(50, ge=1, le=MAX_PAGE), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Job).order_by(Job.id.desc()).limit(limit).offset(offset)
    if status:
        stmt = stmt.where(Job.status == status)
    return db.scalars(stmt).all()


@jobs_router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise not_found("Задача")
    return job


@jobs_router.post("/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: int, user: User = Depends(analyst_only), db: Session = Depends(get_db)):
    return training.cancel_job(db, user, job_id)


@jobs_router.post("/{job_id}/retry", response_model=JobOut)
def retry_job(
    job_id: int, user: User = Depends(analyst_only), db: Session = Depends(get_db),
    ml: MLClient = Depends(get_ml_client),
):
    return training.retry_job(db, ml, user, job_id)
