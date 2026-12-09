
"""Main FastAPI application for Price Track."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from price_track.api.v1.scenarios import router as scenarios_router
from price_track.api.v1.approvals import router as approvals_router
from price_track.api.v1.agreements import router as agreements_router
from price_track.api.v1.additional_costs import router as additional_costs_router
from price_track.api.v1.versions import router as versions_router
from price_track.api.v1.version_cola import router as version_cola_router
from price_track.security.local_auth import router as auth_router
from starlette.middleware.base import BaseHTTPMiddleware

from price_track.api.v1.financial import router as financial_router
from price_track.api.v1.resources import router as resources_router
from price_track.api.v1.health import router as health_router
from price_track.api.v1.cases import router as cases_router
from price_track.api.v1.administration import router as administration_router
from price_track.api.v1.notifications import router as notifications_router
from price_track.api.v1.renewal_review import router as renewal_review_router
from price_track.api.v1.hr_employee_cost import router as hr_employee_cost_router

from price_track.config import Settings, get_settings
from price_track.db.connections import create_connections
from price_track.errors import unhandled_error
from price_track.observability import (
    configure_logging,
    correlation_id,
)


def create_app(
    settings: Settings | None = None,
    databases=None,
) -> FastAPI:
    """Create and configure the Price Track FastAPI application."""

    config = settings or get_settings()

    configure_logging(config.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Initialize and dispose database connections."""

        app.state.databases = (
            databases
            if databases is not None
            else create_connections(config)
        )

        try:
            yield

        finally:
            if databases is None:
                app.state.databases.dispose()

    app = FastAPI(
        title="Price Track API",
        lifespan=lifespan,
    )
    app.state.settings = config

    # Middleware
    app.add_middleware(
        BaseHTTPMiddleware,
        dispatch=correlation_id,
    )

    # Global exception handling
    app.add_exception_handler(
        Exception,
        unhandled_error,
    )

    # Step 6B - Health endpoints
    app.include_router(health_router)

    # Step 6C - Opportunity and Pricing Case endpoints
    app.include_router(cases_router)
    app.include_router(resources_router)
    app.include_router(scenarios_router)
    app.include_router(financial_router)
    app.include_router(approvals_router)
    app.include_router(notifications_router)
    app.include_router(agreements_router)
    app.include_router(additional_costs_router)
    app.include_router(versions_router)
    app.include_router(version_cola_router)
    app.include_router(auth_router)
    app.include_router(administration_router)
    app.include_router(renewal_review_router)
    app.include_router(hr_employee_cost_router)
    app.mount('/ui', StaticFiles(directory=Path(__file__).resolve().parents[3] / 'frontend',
                                 html=True), name='wireframe_ui')

    return app


def app_factory() -> FastAPI:
    """Application factory used by Uvicorn."""

    return create_app()
