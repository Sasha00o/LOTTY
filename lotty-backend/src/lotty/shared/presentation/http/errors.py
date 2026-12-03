from collections.abc import Mapping

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class AuthentificationError(HTTPException):
    def __init__(self, code: str) -> None:
        super().__init__(status_code=401, headers={"WWW-Authenticate": "Bearer"})
        self.code = code


def error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: dict[str, object] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    response = JSONResponse(
        status_code=status_code,
        content={
            "error": {"code": code, "message": message, "details": details or {}},
            "request_id": request_id,
        },
        headers=headers,
    )
    response.headers["X-Request-ID"] = request_id
    return response


async def not_found_error_handler(request: Request, _exc: Exception):
    return error_response(
        status_code=404,
        code="not_found",
        message="Not found",
        request_id=request.state.request_id,
    )


async def validation_error_handler(request: Request, exc: RequestValidationError):
    fields = []
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"])
        fields.append({"field": field, "message": "Invalid value"})

    return error_response(
        status_code=422,
        code="validation_error",
        message="Validation error",
        request_id=request.state.request_id,
        details={"fields": fields},
    )


async def not_allowed_method_error_handler(request: Request, exc: Exception):
    if not isinstance(exc, HTTPException):
        raise exc

    return error_response(
        status_code=405,
        code="not_allowed",
        message="This http method is not supported",
        request_id=request.state.request_id,
        headers=exc.headers,
    )


async def internal_server_error_handler(request: Request, exc: Exception):
    return error_response(
        status_code=500,
        code="internal_server_error",
        message="Internal server error",
        request_id=request.state.request_id,
    )


async def authentication_error_handler(request: Request, exc: AuthentificationError):
    return error_response(
        status_code=401,
        code=exc.code,
        message="Authentification error",
        request_id=request.state.request_id,
        headers=exc.headers,
    )
