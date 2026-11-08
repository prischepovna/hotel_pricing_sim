from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

MAX_PREDICT_ITEMS = 500


class TrainRequest(BaseModel):
    job_id: int
    model_id: int
    dataset_id: int
    algorithm: Literal["ridge", "random_forest", "gradient_boosting"]
    hyperparams: dict[str, Any] | None = Field(default=None, validate_default=True)

    @field_validator("hyperparams", mode="after")
    @classmethod
    def _empty_if_none(cls, value: dict[str, Any] | None) -> dict[str, Any]:
        return value or {}


class TrainAccepted(BaseModel):
    job_id: int
    status: Literal["accepted"] = "accepted"


class PredictItem(BaseModel):
    date: date
    price_rel: float = Field(gt=0)
    lead_time: float = Field(ge=0)
    stay_length: float = Field(ge=1)


class PredictRequest(BaseModel):
    model_id: int
    items: list[PredictItem] = Field(min_length=1, max_length=MAX_PREDICT_ITEMS)


class Prediction(BaseModel):
    demand_index: float
    expected_bookings: float
    elasticity: float


class PredictResponse(BaseModel):
    model_id: int
    version: str
    predictions: list[Prediction]


class HealthResponse(BaseModel):
    status: str
    db: bool
    models_cached: int
