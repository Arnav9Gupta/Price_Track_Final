
"""Tests for FastAPI health endpoints."""

from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from price_track.main import create_app
from price_track.security.dependencies import (
    Principal,
    authenticated_principal,
)


class FakeEngine:
    def __init__(self, database: str, fail: bool = False):
        self.database = database
        self.fail = fail

    def connect(self):
        if self.fail:
            raise OSError("password=secret; server=private")

        return FakeConnection(self.database)


class FakeConnection:
    def __init__(self, database: str):
        self.database = database

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query):
        return 1

    def scalar(self, query):
        return self.database


def app_for(
    settings,
    failure: bool = False,
    wrong_database: bool = False,
):
    fake = SimpleNamespace(
        price_engine=FakeEngine("PriceTrack_Dev"),
        project_engine=FakeEngine(
            "wrong-db"
            if wrong_database
            else "sandbox_project-track",
            fail=failure,
        ),
    )

    app = create_app(settings, databases=fake)

    app.dependency_overrides[authenticated_principal] = (
        lambda: Principal(uuid4(), frozenset())
    )

    return app


def test_basic_health(settings):
    with TestClient(app_for(settings)) as client:
        result = client.get("/health")

        assert result.status_code == 200
        assert result.json() == {"status": "ok"}
        assert result.headers.get("X-Request-ID")


def test_db_health_success(settings):
    with TestClient(app_for(settings)) as client:
        result = client.get("/health/db")

        assert result.status_code == 200
        assert result.json() == {
            "status": "ok",
            "databases": {
                "price_track": "ok",
                "project_track": "ok",
            },
        }


def test_wrong_database_returns_503(settings):
    with TestClient(
        app_for(settings, wrong_database=True)
    ) as client:
        result = client.get("/health/db")

        assert result.status_code == 503
        assert (
            result.json()["detail"]["databases"]["project_track"]
            == "unavailable"
        )


def test_db_health_unavailable_is_redacted(settings):
    with TestClient(app_for(settings, failure=True)) as client:
        result = client.get("/health/db")

        assert result.status_code == 503
        assert "secret" not in result.text
        assert "private" not in result.text


def test_db_health_registered(settings):
    with TestClient(app_for(settings)) as client:
        schema = client.get("/openapi.json").json()

        assert "/health/db" in schema["paths"]
