"""One error format and request IDs for the whole API (PRD sections 9.3 and 11)."""
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.schemas.error import ErrorBody, ErrorResponse

logger = logging.getLogger("jira_copilot.api")

CODES = {
    400: "BAD_REQUEST",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "INVALID_STATE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    502: "DEPENDENCY_ERROR",
    503: "DEPENDENCY_ERROR",
    504: "DEPENDENCY_ERROR",
}


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or str(uuid.uuid4())


def _error(request: Request, status: int, code: str, message: str, details=None) -> JSONResponse:
    request_id = _request_id(request)
    body = ErrorResponse(error=ErrorBody(code=code, message=message,
                                         details=details or [], request_id=request_id))
    return JSONResponse(status_code=status, content=body.model_dump(),
                        headers={"X-Request-ID": request_id})


def register_error_handling(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_and_logging(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Request-ID"] = request.state.request_id
        # Never log transcripts or secrets: only route, status and timing.
        logger.info("request_id=%s method=%s path=%s status=%s duration_ms=%s",
                    request.state.request_id, request.method, request.url.path,
                    response.status_code, duration_ms)
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = CODES.get(exc.status_code, "ERROR")
        if isinstance(exc.detail, dict) and "code" in exc.detail:  # a route chose its own code
            extra = exc.detail.get("details")
            details = extra if isinstance(extra, list) else ([extra] if extra else None)
            return _error(request, exc.status_code, str(exc.detail["code"]),
                          str(exc.detail.get("message", "")), details)
        if isinstance(exc.detail, list):
            return _error(request, exc.status_code, code, "Validation failed", exc.detail)
        return _error(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"] if p != "body") or "body",
                    "message": e["msg"]} for e in exc.errors()]
        return _error(request, 422, "VALIDATION_ERROR", "Request validation failed", details)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.exception("Unhandled error, request_id=%s", _request_id(request))
        return _error(request, 500, "INTERNAL_ERROR", "Something went wrong on the server")
