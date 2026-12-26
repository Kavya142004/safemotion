"""Every error from the API has the same shape:

{"error": {"code": "not_found", "message": "...", "fields": {"email": "..."}}}
"""

import logging

from flask import Flask, request
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class Unauthorized(AppError):
    status = 401
    code = "unauthorized"


class Forbidden(AppError):
    status = 403
    code = "forbidden"


class NotFound(AppError):
    status = 404
    code = "not_found"


class Conflict(AppError):
    status = 409
    code = "conflict"


class RateLimited(AppError):
    status = 429
    code = "rate_limited"


def error_response(status: int, code: str, message: str, fields: dict | None = None):
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return {"error": error}, status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        return error_response(error.status, error.code, error.message)

    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        fields = {}
        for item in error.errors():
            name = ".".join(str(part) for part in item["loc"]) or "body"
            fields[name] = item["msg"].removeprefix("Value error, ")
        return error_response(422, "validation_error", "Please check the form.", fields)

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return error_response(error.code, "http_error", error.description)

    @app.errorhandler(Exception)
    def handle_unknown_error(error: Exception):
        # Log the details for us, but never show them to the user.
        logger.exception("Unexpected error on %s %s", request.method, request.path)
        return error_response(500, "internal_error", "Something went wrong. Please try again.")
