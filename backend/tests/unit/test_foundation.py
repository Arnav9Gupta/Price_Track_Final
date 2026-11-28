
"""Unit tests for Price Track backend foundation."""

from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from price_track.config import Settings
from price_track.db.connections import make_url
from price_track.db.transactions import price_transaction
from price_track.security.dependencies import (
    Principal,
    authenticated_principal,
    require_role,
)


# --------------------------------------------------
# 1. Windows Authentication Configuration
# --------------------------------------------------

def test_windows_authentication(settings):
    """Both development databases support Windows Authentication."""

    assert settings.price_track_auth_method == "windows"
    assert settings.project_track_auth_method == "windows"

    assert settings.price_track_db_user is None
    assert settings.price_track_db_password is None

    assert settings.project_track_db_user is None
    assert settings.project_track_db_password is None


# --------------------------------------------------
# 2. SQL Authentication Requires Credentials
# --------------------------------------------------

def test_missing_credentials(settings):
    """SQL password authentication must reject missing credentials."""

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            sql_server_host="localhost",
            price_track_auth_method="sql_password",
            project_track_auth_method="sql_password",
            price_track_db_user=None,
            price_track_db_password=None,
            project_track_db_user=None,
            project_track_db_password=None,
        )


# --------------------------------------------------
# 3. Unsafe Configuration Must Be Rejected
# --------------------------------------------------

@pytest.mark.parametrize(
    "override",
    [
        {"sql_server_host": "production.company.com"},
        {"price_track_database": "master"},
        {"project_track_database": "PriceTrack_Dev"},
        {"project_track_db_user": "unauthorized_user"},
    ],
)
def test_rejects_unsafe_configuration(settings, override):
    """Reject unsafe database names, hosts and Windows credentials."""

    values = settings.model_dump(
        exclude={
            "price_track_db_password",
            "project_track_db_password",
        }
    )

    values.update(override)

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            **values,
        )


# --------------------------------------------------
# 4. SQLAlchemy Connection URLs
# --------------------------------------------------

def test_urls_distinct_and_redacted(settings):
    """Verify separate database targets and Windows Authentication."""

    rw = make_url(settings, project=False)
    ro = make_url(settings, project=True)

    rw_connection = rw.query["odbc_connect"]
    ro_connection = ro.query["odbc_connect"]

    # Each engine must target the correct database.
    assert "DATABASE=PriceTrack_Dev;" in rw_connection
    assert "DATABASE=sandbox_project-track;" in ro_connection

    # Connections must remain distinct.
    assert rw_connection != ro_connection

    # Both use Windows Authentication.
    assert "Trusted_Connection=yes;" in rw_connection
    assert "Trusted_Connection=yes;" in ro_connection

    # SQL usernames and passwords must not be present.
    for connection_string in (rw_connection, ro_connection):
        assert "UID=" not in connection_string
        assert "PWD=" not in connection_string

    # The SQLAlchemy URL must not contain test passwords.
    assert "not-real" not in str(rw)
    assert "not-real" not in str(ro)


# --------------------------------------------------
# 5. Transaction Rollback
# --------------------------------------------------

def test_rollback_on_failure():
    """Verify that failed transactions are rolled back."""

    db = create_engine("sqlite+pysqlite:///:memory:")

    try:
        with Session(db) as session:
            with pytest.raises(RuntimeError):
                with price_transaction(session):
                    session.execute(text("SELECT 1"))
                    raise RuntimeError("rollback")

            assert not session.in_transaction()

    finally:
        db.dispose()


# --------------------------------------------------
# 6. Authentication and Authorization
# --------------------------------------------------

def test_auth_closed_without_provider(settings):
    """Reject requests without authentication or required roles."""
    from types import SimpleNamespace

    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(settings=settings)),
        cookies={},
        url=SimpleNamespace(hostname='127.0.0.1', scheme='http'),
        client=SimpleNamespace(host='127.0.0.1'),
        method='GET',
        headers={},
    )

    with pytest.raises(HTTPException) as err:
        authenticated_principal(request)

    assert err.value.status_code == 401

    with pytest.raises(HTTPException) as err:
        require_role("admin")(
            Principal(
                uuid4(),
                frozenset({"viewer"}),
            )
        )

    assert err.value.status_code == 403
