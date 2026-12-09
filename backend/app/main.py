"""FastAPI app factory, request ID + security middleware, standard error handlers, and /api/v1."""

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.core.config import settings
from app.core.errors import standard_error_for_code
from app.core.logging import configure_logging, new_request_id, request_id_var
from app.core.security import build_security_headers
from app.modules.m1_acquisition.api import AcquisitionDomainError
from app.modules.m1_acquisition.router import router as acquisition_router
from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m2_validation.router import router as validation_router
from app.modules.m3_analysis.api import AnalysisDomainError
from app.modules.m3_analysis.router import router as analysis_router
from app.modules.m11_accounts.api import AuthDomainError
from app.modules.m11_accounts.router import router as auth_router


def _resolve_request_id(request: Request) -> str:
    """Return the active request ID from request state or logging context."""
    state_rid = getattr(request.state, "request_id", None)
    if isinstance(state_rid, str) and state_rid and state_rid != "-":
        return state_rid
    ctx_rid = request_id_var.get()
    if ctx_rid and ctx_rid != "-":
        return ctx_rid
    return new_request_id()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    configure_logging(settings.log_level)

    application = FastAPI(
        title="AI-Based Investment Analysis",
        version="0.1.0",
    )

    @application.middleware("http")
    async def attach_request_context(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Bind a single request ID to logs and response headers, plus security headers."""
        rid = new_request_id()
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        for header_name, header_value in build_security_headers().items():
            response.headers.setdefault(header_name, header_value)
        return response

    @application.get("/health")
    def health() -> dict[str, str]:
        """Health check. Returns OK when the app runs."""
        return {"status": "ok"}

    api_v1_router = APIRouter(prefix="/api/v1")

    @api_v1_router.get("/health")
    def api_v1_health() -> dict[str, str]:
        """Versioned health endpoint under /api/v1."""
        return {"status": "ok"}

    api_v1_router.include_router(acquisition_router)
    api_v1_router.include_router(validation_router)
    api_v1_router.include_router(analysis_router)
    api_v1_router.include_router(auth_router)
    application.include_router(api_v1_router)

    @application.exception_handler(AcquisitionDomainError)
    async def acquisition_error_handler(
        request: Request,
        exc: AcquisitionDomainError,
    ) -> JSONResponse:
        """Convert M1 acquisition errors into the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code(exc.code, request_id=rid)
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(ValidationDomainError)
    async def m2_validation_error_handler(
        request: Request,
        exc: ValidationDomainError,
    ) -> JSONResponse:
        """Convert M2 validation errors into the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code(exc.code, request_id=rid)
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(AnalysisDomainError)
    async def m3_analysis_error_handler(
        request: Request,
        exc: AnalysisDomainError,
    ) -> JSONResponse:
        """Convert M3 analysis errors into the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code(exc.code, request_id=rid)
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(AuthDomainError)
    async def auth_error_handler(
        request: Request,
        exc: AuthDomainError,
    ) -> JSONResponse:
        """Convert M11 domain errors into the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code(exc.code, request_id=rid)
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        """Convert HTTP errors (404, 401, etc.) to the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        code = "not_found" if exc.status_code == 404 else "http_error"
        body = standard_error_for_code(code, request_id=rid)
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        """Convert FastAPI 422 validation errors to the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code("validation_error", request_id=rid)
        return JSONResponse(
            status_code=422,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(Exception)
    async def unhandled_error(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """Any unhandled error becomes the standard bilingual error shape, never a stack trace."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code("internal_error", request_id=rid)
        return JSONResponse(
            status_code=500,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    return application


app = create_app()
