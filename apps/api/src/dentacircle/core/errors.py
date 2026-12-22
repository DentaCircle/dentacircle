"""One JSON shape for every error response."""

import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.requests import Request

from dentacircle.core.request_id import current_request_id

GENERIC_ERROR_MESSAGE = "Something went wrong."

# A caller can send any number of unknown fields with names of any length, and each one is
# an error, so the message lists only the first few and shortens long locations.
MAX_LISTED_ERRORS = 20
MAX_LOCATION_LENGTH = 100

_STATUS_CODES = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    422: "validation_error",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    503: "service_unavailable",
}

# Fixed client text. HTTPException.detail is never returned: a route can put submitted
# values in it, and error bodies must not echo those.
_CLIENT_MESSAGES = {
    400: "Bad request",
    401: "Sign in required.",
    403: "You do not have access.",
    404: "Not Found",
    405: "Method Not Allowed",
    409: "That name is already in use.",
    413: "That file is too large.",
    415: "That file type is not allowed.",
    422: "The request is not valid.",
    503: "Database is not ready.",
}


def code_for_status(status_code: int) -> str:
    return _STATUS_CODES.get(status_code, "http_error")


def error_response(status_code: int, code: str, message: str, request_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "request_id": request_id}},
    )


def unhandled_error_response(request_id: str, exc: Exception) -> JSONResponse:
    """Log the exception class only. The traceback is logged at DEBUG, for local work."""
    logger = logging.getLogger("dentacircle.errors")
    logger.error("unhandled exception_class=%s request_id=%s", type(exc).__name__, request_id)
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug("traceback request_id=%s", request_id, exc_info=exc)
    return error_response(500, "internal_error", GENERIC_ERROR_MESSAGE, request_id)


class CodedHttpError(HTTPException):
    """An HTTP error with a fixed code and message. Neither may contain a submitted value."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.error_code = code
        self.error_message = message
        super().__init__(status_code=status_code)


def handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, HTTPException):
        return unhandled_error_response(current_request_id(request), exc)
    request_id = current_request_id(request)
    if isinstance(exc, CodedHttpError):
        return error_response(exc.status_code, exc.error_code, exc.error_message, request_id)
    message = _CLIENT_MESSAGES.get(exc.status_code, "Request failed")
    return error_response(exc.status_code, code_for_status(exc.status_code), message, request_id)


def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        return unhandled_error_response(current_request_id(request), exc)
    # `msg` and `input` can repeat the submitted value. Locations and rule names do not,
    # but the location of an unknown field ends with the name the caller sent.
    parts: list[str] = []
    for error in exc.errors()[:MAX_LISTED_ERRORS]:
        location = ".".join(str(part) for part in error["loc"])[:MAX_LOCATION_LENGTH]
        parts.append(f"{location}: {error['type']}")
    message = "; ".join(parts)
    return error_response(422, "validation_error", message, current_request_id(request))


def register_exception_handlers(application: FastAPI) -> None:
    application.add_exception_handler(HTTPException, handle_http_exception)
    application.add_exception_handler(RequestValidationError, handle_validation_error)
