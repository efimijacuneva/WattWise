"""Domain errors and their mapping to a consistent JSON error envelope.

Every error response has the shape::

    {"error": {"code": "...", "message": "...", "details": [...]}}
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class WattWiseError(Exception):
    status_code: int = 400
    code: str = "bad_request"

    def __init__(self, message: str, details: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or []


class InvalidRequestError(WattWiseError):
    """The request is well-formed but semantically invalid (e.g. unknown market)."""

    status_code = 422
    code = "invalid_request"


class InsufficientDataError(WattWiseError):
    """There is not enough data to run the requested analysis reliably."""

    status_code = 422
    code = "insufficient_data"


class DataUnavailableError(WattWiseError):
    """The bundled dataset files are missing or unreadable."""

    status_code = 503
    code = "data_unavailable"


def _error_response(
    status_code: int, code: str, message: str, details: list[dict[str, Any]]
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": jsonable_encoder(details)}},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(WattWiseError)
    async def handle_domain_error(_: Request, exc: WattWiseError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "http_error"
        return _error_response(exc.status_code, code, str(exc.detail), [])

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": list(err.get("loc", [])), "message": err.get("msg"), "type": err.get("type")}
            for err in exc.errors()
        ]
        return _error_response(
            422, "request_validation_error", "Request validation failed.", details
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return _error_response(500, "internal_error", "An unexpected error occurred.", [])
