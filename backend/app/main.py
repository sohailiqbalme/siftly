"""FastAPI app. One health endpoint only (bootstrap skeleton)."""

import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.errors import ErrorResponse
from app.core.logging import configure_logging, new_request_id

configure_logging(settings.log_level)

app = FastAPI(title="AI-Based Investment Analysis", version="0.1.0")


@app.middleware("http")
async def add_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Give every request an ID, for the logs."""
    new_request_id()
    response = await call_next(request)
    response.headers["X-Request-Id"] = str(uuid.uuid4())
    return response


@app.get("/health")
def health() -> dict[str, str]:
    """Health check. Returns OK when the app runs."""
    return {"status": "ok"}


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    """Any unhandled error becomes the standard error shape, never a stack trace."""
    body = ErrorResponse(
        error="internal_error",
        message="Something went wrong. Please try again.",
    )
    return JSONResponse(status_code=500, content=body.model_dump())
