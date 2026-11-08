"""Клиент ML-сервиса: единственная точка интеграции backend ↔ модуль прогнозирования."""
import logging
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

log = logging.getLogger("app.ml")


@dataclass(frozen=True)
class PredictItem:
    date: date
    price_rel: float
    lead_time: int
    stay_length: float


@dataclass(frozen=True)
class Prediction:
    demand_index: float
    expected_bookings: float
    elasticity: float


class MLClient(Protocol):
    def predict(self, model_id: int, items: list[PredictItem]) -> list[Prediction]: ...

    def start_training(self, payload: dict[str, Any]) -> None: ...

    def health(self) -> bool: ...


class HttpMLClient:
    RETRIES = 2

    def __init__(self, base_url: str, key: str, timeout: float, train_timeout: float):
        self._base, self._key, self._timeout, self._train_timeout = base_url.rstrip("/"), key, timeout, train_timeout

    def _post(self, path: str, json: dict, timeout: float, retries: int) -> dict:
        last: Exception | None = None
        for _ in range(retries + 1):
            try:
                r = httpx.post(
                    f"{self._base}{path}", json=json, timeout=timeout, headers={"X-Service-Key": self._key}
                )
            except httpx.HTTPError as exc:
                last = exc
                continue
            if r.status_code >= 500:
                last = RuntimeError(f"ML status {r.status_code}")
                continue
            if r.status_code >= 400:
                body = _safe_json(r)
                raise AppError(
                    "ML_REJECTED",
                    body.get("message") or "Модуль прогнозирования отклонил запрос",
                    503 if r.status_code in (401, 403) else 409,
                    {"ml_code": body.get("code")},
                )
            return r.json()
        log.warning("ML service unavailable: %s", last)
        raise AppError("ML_UNAVAILABLE", "Модуль прогнозирования недоступен", 503)

    def predict(self, model_id: int, items: list[PredictItem]) -> list[Prediction]:
        body = {
            "model_id": model_id,
            "items": [
                {"date": i.date.isoformat(), "price_rel": i.price_rel, "lead_time": i.lead_time,
                 "stay_length": i.stay_length}
                for i in items
            ],
        }
        data = self._post("/predict", body, self._timeout, self.RETRIES)
        preds = [Prediction(p["demand_index"], p["expected_bookings"], p["elasticity"]) for p in data["predictions"]]
        if len(preds) != len(items):
            raise AppError("ML_BAD_RESPONSE", "Некорректный ответ модуля прогнозирования", 503)
        return preds

    def start_training(self, payload: dict[str, Any]) -> None:
        self._post("/train", payload, self._train_timeout, self.RETRIES)

    def health(self) -> bool:
        try:
            return httpx.get(f"{self._base}/health", timeout=self._timeout).status_code == 200
        except httpx.HTTPError:
            return False


def _safe_json(r: httpx.Response) -> dict:
    try:
        data = r.json()
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def get_ml_client() -> MLClient:
    s = get_settings()
    return HttpMLClient(s.ml_service_url, s.ml_service_key, s.ml_timeout_seconds, s.ml_train_timeout_seconds)
