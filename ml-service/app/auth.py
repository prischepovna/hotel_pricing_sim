import secrets
from typing import Annotated

from fastapi import Header, Request

from app.errors import ApiError


def require_service_key(request: Request, x_service_key: Annotated[str | None, Header()] = None) -> None:
    expected: str = request.app.state.settings.ml_service_key
    if x_service_key is None or not secrets.compare_digest(x_service_key.encode(), expected.encode()):
        raise ApiError(401, "UNAUTHORIZED", "Неверный или отсутствующий ключ сервиса")
