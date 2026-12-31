"""FastAPI app factory, request ID + security middleware, standard error handlers, and /api/v1."""

import logging

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.core.config import load_domain_config, request_body_limits_from_config, settings
from app.core.errors import standard_error_for_code
from app.core.logging import configure_logging, new_request_id, request_id_var
from app.core.security import (
    RateLimitExceededError,
    RequestBodyLimitMiddleware,
    build_security_headers,
    cacheable_headers_for_body,
    is_cross_site_cookie_request,
    is_immutable_read_path,
    matches_if_none_match,
)
from app.core.source_status import HealthResponse, build_sources_status
from app.modules.m1_acquisition.api import AcquisitionDomainError, configured_price_provider
from app.modules.m1_acquisition.router import router as acquisition_router
from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m2_validation.router import router as validation_router
from app.modules.m3_analysis.api import AnalysisDomainError
from app.modules.m3_analysis.router import router as analysis_router
from app.modules.m4_risk.api import RiskDomainError
from app.modules.m4_risk.router import router as risk_router
from app.modules.m5_peers.api import PeerDomainError
from app.modules.m5_peers.router import router as peers_router
from app.modules.m6_evidence.api import ReportDomainError
from app.modules.m6_evidence.router import router as evidence_router
from app.modules.m7_explain_verify.api import ExplainDomainError, local_llm_configured
from app.modules.m7_explain_verify.router import router as explain_router
from app.modules.m8_assistant.api import AssistantDomainError
from app.modules.m8_assistant.router import router as assistant_router
from app.modules.m11_accounts.api import AuthDomainError
from app.modules.m11_accounts.router import router as auth_router

logger = logging.getLogger(__name__)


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
        # Interactive docs and the raw schema are disabled in production;
        # the generated OpenAPI file (FR-22) is still produced by
        # `make openapi`.
        docs_url=None if settings.app_env == "production" else "/docs",
        redoc_url=None if settings.app_env == "production" else "/redoc",
        openapi_url=None if settings.app_env == "production" else "/openapi.json",
    )

    @application.middleware("http")
    async def attach_request_context(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Bind a single request ID to logs and response headers, plus security headers.

        Immutable stored reads (see `is_immutable_read_path`) get cacheable
        headers (ETag/Last-Modified) instead of `no-store`, and a matching
        If-None-Match is answered with 304; every other response keeps
        `Cache-Control: no-store`.
        """
        rid = new_request_id()
        request.state.request_id = rid
        if is_cross_site_cookie_request(
            method=request.method,
            origin=request.headers.get("origin"),
            host=request.headers.get("host"),
            has_session_cookie=settings.auth_cookie_name in request.cookies,
            allowed_origin=settings.frontend_url,
        ):
            csrf_body = standard_error_for_code("forbidden", request_id=rid)
            return JSONResponse(
                status_code=403,
                content=csrf_body.model_dump(),
                headers={"X-Request-Id": rid, **build_security_headers()},
            )
        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        for header_name, header_value in build_security_headers().items():
            response.headers.setdefault(header_name, header_value)
        if (
            request.method == "GET"
            and response.status_code == 200
            and is_immutable_read_path(request.url.path)
        ):
            # `call_next` returns Starlette's private _StreamingResponse, whose
            # body_iterator is not on the public Response type: read it
            # defensively. The allowlisted endpoints are JSON endpoints, so
            # the stream yields bytes; a non-bytes message (e.g. pathsend)
            # means the body cannot be hashed, and the response is left alone.
            body_iterator = getattr(response, "body_iterator", None)
            if body_iterator is None:
                return response
            chunks: list[bytes] = []
            async for chunk in body_iterator:
                if isinstance(chunk, bytes):
                    chunks.append(chunk)
                elif isinstance(chunk, (bytearray, memoryview)):
                    chunks.append(bytes(chunk))
                elif isinstance(chunk, str):
                    chunks.append(chunk.encode("utf-8"))
                else:
                    return response
            body = b"".join(chunks)
            cache_headers = cacheable_headers_for_body(body)
            etag = cache_headers["ETag"]
            if matches_if_none_match(request.headers.get("if-none-match"), etag):
                return Response(
                    status_code=304,
                    headers={
                        "X-Request-Id": rid,
                        **build_security_headers(),
                        **cache_headers,
                    },
                )
            for header_name, header_value in cache_headers.items():
                response.headers[header_name] = header_value
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
        return response

    _body_max_bytes, _voice_body_max_bytes = request_body_limits_from_config()
    application.add_middleware(
        RequestBodyLimitMiddleware,
        max_bytes=_body_max_bytes,
        voice_max_bytes=_voice_body_max_bytes,
    )

    def _health() -> HealthResponse:
        """App status plus configured sources (booleans only, no keys)."""
        try:
            providers_config: dict[str, object] | None = load_domain_config("providers.yaml")
        except (FileNotFoundError, ValueError):
            providers_config = None
        return HealthResponse(
            status="ok",
            sources=build_sources_status(
                sec_user_agent=settings.sec_user_agent,
                price_provider=configured_price_provider(),
                twelve_data_key_present=bool(
                    settings.twelve_data_api_key.get_secret_value().strip()
                ),
                massive_key_present=bool(settings.massive_api_key.get_secret_value().strip()),
                bea_key_present=bool(settings.bea_api_key.get_secret_value().strip()),
                gemini_key_present=bool(settings.gemini_api_key.get_secret_value().strip()),
                groq_key_present=bool(settings.groq_api_key.get_secret_value().strip()),
                local_llm_configured=local_llm_configured(),
                providers_config=providers_config,
            ),
        )

    @application.get("/health")
    def health() -> HealthResponse:
        """Health check: OK plus which sources are configured."""
        return _health()

    api_v1_router = APIRouter(prefix="/api/v1")

    @api_v1_router.get("/health")
    def api_v1_health() -> HealthResponse:
        """Versioned health endpoint under /api/v1."""
        return _health()

    api_v1_router.include_router(acquisition_router)
    api_v1_router.include_router(validation_router)
    api_v1_router.include_router(analysis_router)
    api_v1_router.include_router(risk_router)
    api_v1_router.include_router(peers_router)
    api_v1_router.include_router(evidence_router)
    api_v1_router.include_router(explain_router)
    api_v1_router.include_router(assistant_router)
    api_v1_router.include_router(auth_router)
    application.include_router(api_v1_router)

    @application.exception_handler(AcquisitionDomainError)
    @application.exception_handler(ValidationDomainError)
    @application.exception_handler(AnalysisDomainError)
    @application.exception_handler(RiskDomainError)
    @application.exception_handler(PeerDomainError)
    @application.exception_handler(ReportDomainError)
    @application.exception_handler(ExplainDomainError)
    @application.exception_handler(AssistantDomainError)
    @application.exception_handler(AuthDomainError)
    async def domain_error_handler(
        request: Request,
        exc: AcquisitionDomainError
        | ValidationDomainError
        | AnalysisDomainError
        | RiskDomainError
        | PeerDomainError
        | ReportDomainError
        | ExplainDomainError
        | AssistantDomainError
        | AuthDomainError,
    ) -> JSONResponse:
        """Convert any module domain error into the standard bilingual error shape."""
        rid = _resolve_request_id(request)
        body = standard_error_for_code(exc.code, request_id=rid)
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    @application.exception_handler(RateLimitExceededError)
    async def rate_limit_error_handler(
        request: Request,
        exc: RateLimitExceededError,
    ) -> JSONResponse:
        """Per-IP compute rate limit (FR-23.7) in the standard bilingual shape."""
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
        """Any unhandled error becomes the standard bilingual error shape, never a stack trace.

        The exception itself is logged server-side with the request ID
        so a 500 can be traced; the client response stays generic.
        """
        rid = _resolve_request_id(request)
        logger.error("unhandled exception request_id=%s", rid, exc_info=exc)
        body = standard_error_for_code("internal_error", request_id=rid)
        return JSONResponse(
            status_code=500,
            content=body.model_dump(),
            headers={"X-Request-Id": rid, **build_security_headers()},
        )

    return application


app = create_app()
