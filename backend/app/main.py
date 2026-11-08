import logging

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import MLClient, get_ml_client
from app.api.v1 import analytics, auth, reference, scenarios, sessions, users
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import CorrelationIdMiddleware, install_error_handlers

API_PREFIX = "/api/v1"

system = APIRouter(tags=["system"])


@system.get("/health")
def health(db: Session = Depends(get_db), ml: MLClient = Depends(get_ml_client)):
    """Реальная проверка зависимостей: БД и ML-сервис."""
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    ml_ok = ml.health()
    return {"status": "ok" if db_ok and ml_ok else "degraded", "db": db_ok, "ml": ml_ok}


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_for_production()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = FastAPI(
        title="Hotel Pricing Simulator API", version="1.0.0",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None, openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
        allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Correlation-Id"],
    )
    app.add_middleware(CorrelationIdMiddleware)
    install_error_handlers(app)

    v1 = APIRouter(prefix=API_PREFIX)
    for router in (
        auth.router, auth.me_router, users.users_router, users.groups_router, users.audit_router,
        reference.router, scenarios.router, sessions.router, analytics.datasets_router,
        analytics.models_router, analytics.jobs_router, system,
    ):
        v1.include_router(router)
    app.include_router(v1)
    return app


app = create_app()
