from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException


class ApiError(HTTPException):
    def __init__(
        self, status: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(status, message, headers)
        self.code = code


def invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "Invalid credentials", {"WWW-Authenticate": "Bearer"})


def invalid_session() -> ApiError:
    return ApiError(401, "invalid_session", "Invalid or expired session", {"WWW-Authenticate": "Bearer"})


def error_response(
    status: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
    fields: dict[str, str] | None = None,
) -> JSONResponse:
    error: dict[str, object] = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return JSONResponse({"error": error}, status, headers={"Cache-Control": "no-store", **(headers or {})})


async def handle_http_error(_request: Request, error: HTTPException) -> JSONResponse:
    if isinstance(error, ApiError):
        return error_response(error.status_code, error.code, error.detail, error.headers)
    return error_response(error.status_code, "http_error", str(error.detail), error.headers)


async def handle_validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    fields = {
        ".".join(str(part) for part in item["loc"][:-1])
        if item["type"] == "extra_forbidden"
        else ".".join(str(part) for part in item["loc"]): item["type"]
        for item in error.errors()
    }
    return error_response(422, "validation_error", "Invalid request data", fields=fields)


async def handle_database_error(_request: Request, _error: SQLAlchemyError) -> JSONResponse:
    return error_response(503, "database_unavailable", "Database unavailable")
