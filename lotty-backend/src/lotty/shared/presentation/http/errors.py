from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: dict[str, object] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {"code": code, "message": message, "details": details or {}},
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )


async def not_found_handler(request: Request, _exc: Exception):
    return error_response(
        status_code=404,
        code="not_found",
        message="Not found",
        request_id=request.state.request_id,
    )


async def validation_handler(request: Request, exc: RequestValidationError):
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
