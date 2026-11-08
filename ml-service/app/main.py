import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from app.auth import require_service_key
from app.config import Settings
from app.db import create_db_engine, jobs, models
from app.errors import ApiError, register_error_handlers
from app.features import PRICE_FEATURE, build_features
from app.forecast import expected_bookings
from app.jobs import TrainingJobRunner, mark_interrupted_jobs
from app.registry import ModelRegistry
from app.schemas import (
    HealthResponse,
    Prediction,
    PredictRequest,
    PredictResponse,
    TrainAccepted,
    TrainRequest,
)

logger = logging.getLogger(__name__)

CORRELATION_HEADER = "X-Correlation-Id"
PREDICTION_DECIMALS = 6

router = APIRouter()
protected = APIRouter(dependencies=[Depends(require_service_key)])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> Response:
    try:
        with request.app.state.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        logger.exception("Health check: database is unavailable")
        db_ok = False
    body = HealthResponse(
        status="ok" if db_ok else "error", db=db_ok, models_cached=request.app.state.registry.cached_count
    )
    return JSONResponse(body.model_dump(), status_code=200 if db_ok else 503)


@protected.post("/train", status_code=202, response_model=TrainAccepted)
def train(payload: TrainRequest, request: Request) -> TrainAccepted:
    with request.app.state.engine.connect() as conn:
        job_exists = conn.execute(select(jobs.c.id).where(jobs.c.id == payload.job_id)).first() is not None
        model_exists = (
            conn.execute(select(models.c.id).where(models.c.id == payload.model_id)).first() is not None
        )
    if not job_exists:
        raise ApiError(404, "JOB_NOT_FOUND", "Задача не найдена")
    if not model_exists:
        raise ApiError(404, "MODEL_NOT_FOUND", "Модель не найдена")
    request.app.state.runner.submit(payload)
    return TrainAccepted(job_id=payload.job_id)


@protected.post("/predict", response_model=PredictResponse)
def predict(payload: PredictRequest, request: Request) -> PredictResponse:
    loaded = request.app.state.registry.get(payload.model_id)
    frame = pd.DataFrame([item.model_dump() for item in payload.items])
    forecast = expected_bookings(
        loaded.demand_model, build_features(frame), frame[PRICE_FEATURE], loaded.elasticity
    )
    predictions = [
        Prediction(
            demand_index=round(float(value) / loaded.scale, PREDICTION_DECIMALS),
            expected_bookings=round(float(value), PREDICTION_DECIMALS),
            elasticity=loaded.elasticity,
        )
        for value in forecast
    ]
    return PredictResponse(model_id=payload.model_id, version=loaded.version, predictions=predictions)


def create_app(settings: Settings | None = None) -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(settings.database_url)
        app.state.settings = settings
        app.state.engine = engine
        app.state.registry = ModelRegistry(engine)
        app.state.runner = TrainingJobRunner(engine, settings.artifacts_dir, settings.train_workers)
        mark_interrupted_jobs(engine)
        yield
        app.state.runner.shutdown()
        engine.dispose()

    app = FastAPI(title="Hotel pricing ML service", lifespan=lifespan)
    register_error_handlers(app)

    @app.middleware("http")
    async def correlation_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers[CORRELATION_HEADER] = request.headers.get(CORRELATION_HEADER) or str(uuid.uuid4())
        return response

    app.include_router(router)
    app.include_router(protected)
    return app
