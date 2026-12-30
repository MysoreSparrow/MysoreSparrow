"""Stable error body: code, safe message, retryable flag and correlation ID. Nothing the
client sent is echoed back, and internal detail only goes to the log."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode

log = logging.getLogger("bhaashekali")

_STATUS = {
    ErrorCode.CONTENT_UNAVAILABLE: 404,
    ErrorCode.INVALID_INPUT: 422,
    ErrorCode.ACTION_NOT_ALLOWED: 403,
    ErrorCode.SOURCE_NOT_CONFIRMED: 409,
    ErrorCode.MEDIA_LIMIT_EXCEEDED: 413,
    ErrorCode.PROVIDER_TIMEOUT: 504,
}


def _body(error: BhaasheKaliError) -> dict[str, object]:
    return {
        "code": error.code.value,
        "message": error.user_message,
        "retryable": error.retryable,
        "correlation_id": error.correlation_id,
    }


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(BhaasheKaliError)
    async def _known(_: Request, error: BhaasheKaliError) -> JSONResponse:
        log.warning("%s %s detail=%s", error.correlation_id, error.code.value, error.detail)
        return JSONResponse(_body(error), status_code=_STATUS.get(error.code, 500))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, __: RequestValidationError) -> JSONResponse:
        error = BhaasheKaliError(ErrorCode.INVALID_INPUT)
        return JSONResponse(_body(error), status_code=422)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        error = BhaasheKaliError(ErrorCode.INTERNAL_ERROR, type(exc).__name__)
        log.exception("%s unexpected error", error.correlation_id)
        return JSONResponse(_body(error), status_code=500)
