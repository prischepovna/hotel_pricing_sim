"""Единый формат ошибок API: code, message, details, correlation_id."""
import logging
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

log = logging.getLogger("app")

CORRELATION_HEADER = "X-Correlation-Id"


class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, details: Any = None):
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details


def not_found(what: str = "Объект") -> AppError:
    return AppError("NOT_FOUND", f"{what} не найден", 404)


def forbidden(message: str = "Недостаточно прав") -> AppError:
    return AppError("FORBIDDEN", message, 403)


def conflict(code: str, message: str, details: Any = None) -> AppError:
    return AppError(code, message, 409, details)


def _cid(request: Request) -> str:
    return getattr(request.state, "correlation_id", "-")


def _body(request: Request, code: str, message: str, details: Any = None) -> dict:
    return {"code": code, "message": message, "details": details, "correlation_id": _cid(request)}


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        cid = request.headers.get(CORRELATION_HEADER) or uuid.uuid4().hex
        request.state.correlation_id = cid
        response = await call_next(request)
        response.headers[CORRELATION_HEADER] = cid
        return response


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return JSONResponse(_body(request, exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()
        ]
        return JSONResponse(_body(request, "VALIDATION_ERROR", "Некорректные входные данные", details), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        code = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(
            exc.status_code, "HTTP_ERROR"
        )
        return JSONResponse(_body(request, code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled error cid=%s", _cid(request))
        return JSONResponse(_body(request, "INTERNAL_ERROR", "Внутренняя ошибка сервера"), status_code=500)
