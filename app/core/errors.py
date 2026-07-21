import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import messages
from app.core.enums import ResponseType

logger = logging.getLogger(__name__)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "type": ResponseType.ERROR.value,
            "message": exc.detail,
            "result": None,
            "error": None,
            "code": exc.status_code,
        },
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    field_errors = [
        {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "type": ResponseType.ERROR.value,
            "message": messages.VALIDATION_FAILED,
            "result": None,
            "error": field_errors,
            "code": status.HTTP_422_UNPROCESSABLE_ENTITY,
        },
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception while processing request", exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": ResponseType.ERROR.value,
            "message": messages.INTERNAL_SERVER_ERROR,
            "result": None,
            "error": messages.INTERNAL_SERVER_ERROR,
            "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
        },
    )
