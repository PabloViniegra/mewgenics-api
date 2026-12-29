"""One error shape for the whole API."""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from mewgenics_api.accounts.store import StoreUnavailable
from mewgenics_api.catalog.store import UnknownValue


class ErrorDetail(BaseModel):
    field: str
    message: str
    allowed: list[str] = []


class Error(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []


class ErrorResponse(BaseModel):
    error: Error


def _respond(
    status: int, message: str, details: list[ErrorDetail], headers: dict[str, str] | None = None
) -> JSONResponse:
    code = HTTPStatus(status).name.lower()
    body = ErrorResponse(error=Error(code=code, message=message, details=details))
    # Without it Firebase Hosting keeps a 404 for ten minutes.
    headers = {"Cache-Control": "no-store"} | (headers or {})
    return JSONResponse(body.model_dump(), status, headers)


def body_too_large() -> JSONResponse:
    return _respond(413, "Content Too Large", [])


def _http_error(_: Request, error: HTTPException) -> JSONResponse:
    headers = dict(error.headers) if error.headers else None
    return _respond(error.status_code, error.detail, [], headers)


def _invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    details = [
        ErrorDetail(field=".".join(map(str, problem["loc"][1:])), message=problem["msg"])
        for problem in error.errors()
    ]
    return _respond(422, "Invalid request parameters", details)


def _unknown_value(_: Request, error: UnknownValue) -> JSONResponse:
    detail = ErrorDetail(field=error.field, message=str(error), allowed=error.allowed)
    return _respond(422, "Invalid request parameters", [detail])


def _store_unavailable(_: Request, __: StoreUnavailable) -> JSONResponse:
    return _respond(503, "Accounts are temporarily unavailable", [], {"Retry-After": "30"})


def _unexpected(_: Request, __: Exception) -> JSONResponse:
    # This response is sent from outside the CORS middleware.
    return _respond(500, "Internal server error", [], {"Access-Control-Allow-Origin": "*"})


def add_error_handlers(app: FastAPI) -> None:
    app.exception_handler(HTTPException)(_http_error)
    app.exception_handler(RequestValidationError)(_invalid_request)
    app.exception_handler(UnknownValue)(_unknown_value)
    app.exception_handler(StoreUnavailable)(_store_unavailable)
    app.exception_handler(Exception)(_unexpected)
