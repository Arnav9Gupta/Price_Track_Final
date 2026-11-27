
"""Health endpoints for Price Track backend."""

import logging

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text

router = APIRouter(tags=["health"])

logger = logging.getLogger(__name__)


# -----------------------------------------
# Basic Application Health
# -----------------------------------------

@router.get("/health")
def health() -> dict[str, str]:
    """Check whether the FastAPI application is running."""

    return {"status": "ok"}


# -----------------------------------------
# SQL Server Database Health
# -----------------------------------------

@router.get("/health/db")
def database_health(request: Request) -> dict[str, object]:
    """
    Verify connectivity to both SQL Server development databases.

    PriceTrack_Dev:
        Price Track development database.

    sandbox_project-track:
        Project Track synthetic reference database.

    No database credentials or connection strings
    are exposed in API responses.
    """

    databases = request.app.state.databases

    checks = (
        (
            "price_track",
            databases.price_engine,
            "PriceTrack_Dev",
        ),
        (
            "project_track",
            databases.project_engine,
            "sandbox_project-track",
        ),
    )

    result: dict[str, str] = {}

    for label, engine, expected in checks:

        try:
            with engine.connect() as connection:

                # Verify SQL Server connectivity
                connection.execute(text("SELECT 1"))

                # Verify the selected database
                actual_database = connection.scalar(
                    text("SELECT DB_NAME()")
                )

            if actual_database == expected:

                result[label] = "ok"

                logger.info(
                    "Database health check passed for %s",
                    label,
                )

            else:

                result[label] = "unavailable"

                logger.warning(
                    "Database health check failed for %s: "
                    "unexpected database selected",
                    label,
                )

        except Exception as exc:

            result[label] = "unavailable"

            # Log only the exception class.
            # Raw SQLAlchemy/ODBC exceptions can contain
            # connection details or sensitive information.
            logger.error(
                "Database health check failed for %s: %s",
                label,
                type(exc).__name__,
            )

    overall = (
        "ok"
        if all(status == "ok" for status in result.values())
        else "unavailable"
    )

    response = {
        "status": overall,
        "databases": result,
    }

    if overall != "ok":

        raise HTTPException(
            status_code=503,
            detail=response,
        )

    return response
