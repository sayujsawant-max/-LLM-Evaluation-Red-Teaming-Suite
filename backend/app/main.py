"""FastAPI application factory for EvalForge AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app import metrics
from app.config import settings
from app.errors import register_exception_handlers
from app.logging_config import configure_logging, get_logger
from app.middleware import apply_security_headers, check_rate_limit
from app.routers import (
    analytics,
    baselines,
    ci_gates,
    datasets,
    eval_runs,
    eval_suites,
    health,
    providers,
    redteam,
    reports,
    synthetic,
    system,
)

configure_logging()
logger = get_logger("evalforge.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown hooks."""
    logger.info(
        "Starting %s v%s (%s)",
        settings.SERVICE_NAME,
        settings.VERSION,
        settings.ENVIRONMENT,
    )
    yield
    logger.info("Shutting down %s", settings.SERVICE_NAME)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=(
            "LLM Evaluation & Red-Teaming Suite — evaluate, benchmark, and "
            "adversarially test LLM applications."
        ),
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # CORS — allow the Next.js frontend (and any configured origins).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Rate limiting runs inside the security-headers wrapper so even a 429
    # response carries the hardening headers. (Middleware added later wraps
    # those added earlier.)
    @app.middleware("http")
    async def _rate_limit(request, call_next):  # noqa: ANN001
        limited = check_rate_limit(request)
        if limited is not None:
            return limited
        return await call_next(request)

    @app.middleware("http")
    async def _security_headers(request, call_next):  # noqa: ANN001
        response = await call_next(request)
        apply_security_headers(response, request.url.path)
        return response

    # Structured error envelope handlers.
    register_exception_handlers(app)

    # Mount routers under the versioned API prefix.
    prefix = settings.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(providers.router, prefix=prefix)
    app.include_router(datasets.router, prefix=prefix)
    app.include_router(eval_suites.router, prefix=prefix)
    app.include_router(eval_runs.router, prefix=prefix)
    app.include_router(redteam.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(baselines.router, prefix=prefix)
    app.include_router(ci_gates.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(synthetic.router, prefix=prefix)
    app.include_router(system.router, prefix=prefix)

    @app.get("/", tags=["root"], summary="Root")
    async def root() -> dict[str, str]:
        return {
            "service": settings.SERVICE_NAME,
            "version": settings.VERSION,
            "docs": "/docs",
            "health": f"{prefix}/health",
        }

    @app.get("/metrics", tags=["observability"], summary="Prometheus metrics")
    async def metrics_endpoint() -> Response:
        """Prometheus exposition. Empty body if prometheus_client isn't installed."""
        return Response(
            content=metrics.render_metrics(),
            media_type=metrics.CONTENT_TYPE_LATEST,
        )

    return app


app = create_app()
