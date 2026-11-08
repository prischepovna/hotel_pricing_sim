import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, insert, select, update

from app.db import feature_importance, historical_bookings, jobs, model_metrics, models
from app.registry import save_artifact
from app.schemas import TrainRequest
from app.training import TrainingError, TrainResult, train_model

logger = logging.getLogger(__name__)

UNEXPECTED_ERROR_MESSAGE = "Не удалось обучить модель из-за внутренней ошибки"


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class TrainingJobRunner:
    def __init__(self, engine: Engine, artifacts_dir: Path, workers: int) -> None:
        self._engine = engine
        self._artifacts_dir = artifacts_dir
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="train")

    def submit(self, request: TrainRequest) -> None:
        self._executor.submit(self._run_safely, request)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run_safely(self, request: TrainRequest) -> None:
        try:
            self.run(request)
        except Exception:
            logger.exception("Training job %s crashed while updating state", request.job_id)

    def run(self, request: TrainRequest) -> None:
        if not self._claim(request.job_id):
            return
        try:
            result = train_model(
                self._load_bookings(request.dataset_id), request.algorithm, request.hyperparams
            )
        except TrainingError as exc:
            logger.warning("Job %s failed: %s", request.job_id, exc.code)
            self._fail(request, exc.code, exc.message)
        except Exception:
            logger.exception("Job %s failed unexpectedly", request.job_id)
            self._fail(request, "TRAIN_ERROR", UNEXPECTED_ERROR_MESSAGE)
        else:
            self._complete(request, result)

    def _claim(self, job_id: int) -> bool:
        with self._engine.begin() as conn:
            claimed = conn.execute(
                update(jobs)
                .where(jobs.c.id == job_id, jobs.c.status == "queued")
                .values(status="running", started_at=utc_now())
            )
        if claimed.rowcount != 1:
            logger.info("Job %s is not queued anymore, skipping", job_id)
        return claimed.rowcount == 1

    def _load_bookings(self, dataset_id: int) -> pd.DataFrame:
        query = select(
            historical_bookings.c.checkin_date,
            historical_bookings.c.booking_depth,
            historical_bookings.c.price,
            historical_bookings.c.stay_length,
            historical_bookings.c.is_cancelled,
        ).where(historical_bookings.c.dataset_id == dataset_id)
        with self._engine.connect() as conn:
            rows = conn.execute(query).all()
        return pd.DataFrame(
            rows, columns=["checkin_date", "booking_depth", "price", "stay_length", "is_cancelled"]
        )

    def _complete(self, request: TrainRequest, result: TrainResult) -> None:
        path, sha256 = save_artifact(result.artifact, self._artifacts_dir, request.model_id)
        now = utc_now()
        with self._engine.begin() as conn:
            finished = conn.execute(
                update(jobs)
                .where(jobs.c.id == request.job_id, jobs.c.status == "running")
                .values(status="completed", finished_at=now)
            )
            if finished.rowcount != 1:
                conn.rollback()
                path.unlink(missing_ok=True)
                logger.info("Job %s was cancelled during training, result discarded", request.job_id)
                return
            conn.execute(
                insert(model_metrics).values(
                    model_id=request.model_id, mae=result.mae, rmse=result.rmse, calc_date=now
                )
            )
            conn.execute(
                insert(feature_importance),
                [
                    {"model_id": request.model_id, "feature_name": name, "importance_value": value}
                    for name, value in result.importance.items()
                ],
            )
            conn.execute(
                update(models)
                .where(models.c.id == request.model_id)
                .values(
                    status="trained",
                    train_date=now,
                    artifact_path=str(path),
                    artifact_sha256=sha256,
                    feature_schema=result.feature_schema,
                    hyperparams=request.hyperparams,
                )
            )
        logger.info("Job %s completed", request.job_id)

    def _fail(self, request: TrainRequest, code: str, message: str) -> None:
        with self._engine.begin() as conn:
            failed = conn.execute(
                update(jobs)
                .where(jobs.c.id == request.job_id, jobs.c.status == "running")
                .values(status="failed", finished_at=utc_now(), error_code=code, error_message=message)
            )
            if failed.rowcount == 1:
                conn.execute(update(models).where(models.c.id == request.model_id).values(status="failed"))


def mark_interrupted_jobs(engine: Engine) -> int:
    """Потоки обучения умирают вместе с процессом: зависшие running-задачи помечаются failed."""
    with engine.begin() as conn:
        stuck = conn.execute(
            select(jobs.c.id, jobs.c.model_id).where(jobs.c.type == "train", jobs.c.status == "running")
        ).all()
        for job_id, model_id in stuck:
            conn.execute(
                update(jobs)
                .where(jobs.c.id == job_id)
                .values(
                    status="failed",
                    finished_at=utc_now(),
                    error_code="INTERRUPTED",
                    error_message="Обучение прервано перезапуском сервиса",
                )
            )
            if model_id is not None:
                conn.execute(update(models).where(models.c.id == model_id).values(status="failed"))
    if stuck:
        logger.warning("Marked %d interrupted training jobs as failed", len(stuck))
    return len(stuck)
