from fastapi.responses import JSONResponse


def error_response(
    *, status_code: int, code: str, message: str, request_id: str
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {"code": code, "message": message, "details": {}},
            "request_id": request_id,
        },
        headers={"X-Request-ID": request_id},
    )
