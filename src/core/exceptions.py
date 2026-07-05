from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import ORJSONResponse


class APIException(Exception):
    status_code: int = 400
    default_code: str = "error"
    default_detail: str = "Something went wrong."
    headers: dict[str, str] | None = None

    def __init__(
        self,
        detail: str | None = None,
        code: str | None = None,
        values: dict[str, Any] | None = None,
        status_code: int | None = None,
    ):
        self.detail = detail or self.default_detail
        self.code = code or self.default_code
        self.values = values or {}
        self.status_code = status_code or self.status_code

        super().__init__(self.detail)


class BadRequestError(APIException):
    status_code = 400
    default_code = "bad_request"
    default_detail = "Bad request."


class UnauthorizedError(APIException):
    status_code = 401
    default_code = "unauthorized"
    default_detail = "Not authenticated."
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(APIException):
    status_code = 403
    default_code = "forbidden"
    default_detail = "Operation is not allowed."


class NotFoundError(APIException):
    status_code = 404
    default_code = "not_found"
    default_detail = "Resource not found."


class ConflictError(APIException):
    status_code = 409
    default_code = "conflict"
    default_detail = "Resource already exists."


class TooManyRequestsError(APIException):
    status_code = 429
    default_code = "too_many_requests"
    default_detail = "Too many requests, try again later."


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIException)
    async def _handle_api_exceptions(request: Request, exc: APIException) -> ORJSONResponse:
        return ORJSONResponse(
            status_code=exc.status_code,
            content={
                "detail": exc.detail,
                "code": exc.code,
                "variables": exc.values,
            },
            headers=exc.headers,
        )
