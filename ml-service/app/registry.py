import hashlib
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
from sqlalchemy import Engine, select

from app.db import models
from app.errors import ApiError

logger = logging.getLogger(__name__)

SERVABLE_STATUSES = ("trained", "retired")
_CHUNK_SIZE = 1 << 20


@dataclass(frozen=True)
class LoadedModel:
    version: str
    scale: float
    demand_model: Any
    elasticity: float


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def save_artifact(artifact: dict[str, Any], artifacts_dir: Path, model_id: int) -> tuple[Path, str]:
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    path = (artifacts_dir / f"model_{model_id}.joblib").resolve()
    temp_path = path.with_suffix(".tmp")
    joblib.dump(artifact, temp_path)
    os.replace(temp_path, path)
    return path, file_sha256(path)


def _corrupted(model_id: int, reason: str) -> ApiError:
    logger.error("Artifact of model %s is unusable: %s", model_id, reason)
    return ApiError(409, "ARTIFACT_CORRUPTED", "Артефакт модели повреждён или отсутствует")


class ModelRegistry:
    """Загружает артефакты моделей с проверкой SHA-256; кэш по (model_id, sha256)."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._cache: dict[tuple[int, str], LoadedModel] = {}
        self._lock = threading.Lock()

    @property
    def cached_count(self) -> int:
        return len(self._cache)

    def get(self, model_id: int) -> LoadedModel:
        with self._engine.connect() as conn:
            row = conn.execute(select(models).where(models.c.id == model_id)).one_or_none()
        if row is None:
            raise ApiError(404, "MODEL_NOT_FOUND", "Модель не найдена")
        if row.status not in SERVABLE_STATUSES:
            raise ApiError(409, "MODEL_NOT_READY", "Модель ещё не обучена или недоступна")
        if not row.artifact_path or not row.artifact_sha256 or not Path(row.artifact_path).is_file():
            raise _corrupted(model_id, "file or checksum is missing")

        path = Path(row.artifact_path)
        if file_sha256(path) != row.artifact_sha256:
            raise _corrupted(model_id, "checksum mismatch")
        key = (model_id, row.artifact_sha256)
        with self._lock:
            cached = self._cache.get(key)
        if cached is not None:
            return cached
        return self._load(key, path, row.version, row.feature_schema)

    def _load(
        self, key: tuple[int, str], path: Path, version: str, feature_schema: dict[str, Any]
    ) -> LoadedModel:
        try:
            artifact = joblib.load(path)
            loaded = LoadedModel(
                version=version,
                scale=float(feature_schema["scale"]),
                demand_model=artifact["demand_model"],
                elasticity=float(artifact["elasticity"]),
            )
        except Exception as exc:
            raise _corrupted(key[0], f"cannot deserialize ({type(exc).__name__})") from exc
        with self._lock:
            self._cache[key] = loaded
        return loaded
