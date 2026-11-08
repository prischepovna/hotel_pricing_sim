"""Импорт всех моделей регистрирует их в Base.metadata (нужно для Alembic и тестов)."""
from app.models.accounts import AuditLog, Group, RefreshToken, Role, User
from app.models.ml import Dataset, FeatureImportance, HistoricalBooking, Job, MLModel, ModelMetric
from app.models.scenarios import MarketEvent, RoomType, Scenario, ScenarioAssignment, ScenarioEvent
from app.models.simulation import Forecast, Price, PriceConstraint, SessionRoom, SimSession, StepResult

__all__ = [
    "AuditLog", "Dataset", "FeatureImportance", "Forecast", "Group", "HistoricalBooking", "Job",
    "MLModel", "MarketEvent", "ModelMetric", "Price", "PriceConstraint", "RefreshToken", "Role",
    "RoomType", "Scenario", "ScenarioAssignment", "ScenarioEvent", "SessionRoom", "SimSession",
    "StepResult", "User",
]
