
"""Shared pytest fixtures for Price Track backend tests."""

import pytest

from price_track.config import Settings


@pytest.fixture
def settings(monkeypatch):
    """Create isolated test settings using Windows Authentication."""

    # Remove any existing authentication environment variables
    # to prevent conflicts with the test configuration.
    for name in (
        "PRICE_TRACK_AUTH_METHOD",
        "PROJECT_TRACK_AUTH_METHOD",
        "PRICE_TRACK_DB_USER",
        "PRICE_TRACK_DB_PASSWORD",
        "PROJECT_TRACK_DB_USER",
        "PROJECT_TRACK_DB_PASSWORD",
    ):
        monkeypatch.delenv(name, raising=False)

    return Settings(
        _env_file=None,
        app_env="test",
        sql_server_host="localhost",
        price_track_database="PriceTrack_Dev",
        project_track_database="sandbox_project-track",
        price_track_auth_method="windows",
        project_track_auth_method="windows",
        price_track_db_user=None,
        price_track_db_password=None,
        project_track_db_user=None,
        project_track_db_password=None,
    )
 