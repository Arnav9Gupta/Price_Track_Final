from __future__ import annotations

"""SQL Server connections for local Price Track development."""

from dataclasses import dataclass

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import Session, sessionmaker

from price_track.config import Settings


def make_url(settings: Settings, *, project: bool) -> URL:
    """Build a SQL Server connection URL using ODBC."""

    method = (
        settings.project_track_auth_method
        if project
        else settings.price_track_auth_method
    )

    user = (
        settings.project_track_db_user
        if project
        else settings.price_track_db_user
    )

    secret = (
        settings.project_track_db_password
        if project
        else settings.price_track_db_password
    )

    database = (
        settings.project_track_database
        if project
        else settings.price_track_database
    )

    host = settings.sql_server_host

    if settings.sql_server_instance:
        host += f"\\{settings.sql_server_instance}"

    connection_parts = [
        f"DRIVER={{{settings.odbc_driver}}}",
        f"SERVER={host}",
        f"DATABASE={database}",
        f"Encrypt={settings.odbc_encrypt}",
        (
            "TrustServerCertificate="
            f"{settings.odbc_trust_server_certificate}"
        ),
        f"Connection Timeout={settings.db_connection_timeout}",
    ]

    if method == "windows":
        connection_parts.append("Trusted_Connection=yes")

    else:
        if not user or not secret:
            raise ValueError(
                "SQL Server credentials are required"
            )

        connection_parts.append(f"UID={user}")
        connection_parts.append(
            f"PWD={secret.get_secret_value()}"
        )

    connection_string = ";".join(connection_parts) + ";"

    return URL.create(
        "mssql+pyodbc",
        query={"odbc_connect": connection_string},
    )


@dataclass
class DatabaseConnections:
    """SQLAlchemy engines and session factories."""

    price_engine: Engine
    project_engine: Engine
    price_sessions: sessionmaker[Session]
    project_sessions: sessionmaker[Session]

    def dispose(self) -> None:
        """Close both SQLAlchemy connection pools."""

        self.price_engine.dispose()
        self.project_engine.dispose()


def create_connections(settings: Settings) -> DatabaseConnections:
    """Create separate SQL Server connections for both databases."""

    options = {
        "pool_pre_ping": True,
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_recycle": settings.db_pool_recycle,
        "connect_args": {
            "timeout": settings.db_connection_timeout,
        },
    }

    # Price Track database engine
    price = create_engine(
        make_url(settings, project=False),
        **options,
    )

    # Project Track database engine
    try:
        project = create_engine(
            make_url(settings, project=True),
            **options,
        )

    except Exception:
        price.dispose()
        raise

    # Configure query timeout on the pyodbc connection.
    # pyodbc.Cursor does not support assigning cursor.timeout.

    for engine in (price, project):

        @event.listens_for(engine, "connect")
        def configure_connection(
            dbapi_connection,
            connection_record,
        ):
            dbapi_connection.timeout = settings.db_query_timeout

    return DatabaseConnections(
        price_engine=price,
        project_engine=project,
        price_sessions=sessionmaker(
            bind=price,
            expire_on_commit=False,
        ),
        project_sessions=sessionmaker(
            bind=project,
            expire_on_commit=False,
        ),
    )


def validate_database(
    engine: Engine,
    expected: str,
    schema: str,
    count: int,
) -> dict:
    """Verify the selected database and expected schema."""

    with engine.connect() as conn:

        # Reject elevated server-level principals.
        if conn.scalar(
            text("SELECT IS_SRVROLEMEMBER('sysadmin')")
        ) == 1:
            raise RuntimeError(
                "Elevated server principal is prohibited"
            )

        # Verify database name.
        name = conn.scalar(
            text("SELECT DB_NAME()")
        )

        if name != expected:
            raise RuntimeError(
                "Unexpected database selected"
            )

        # Verify schema exists.
        actual_schema = conn.scalar(
            text("SELECT SCHEMA_ID(:schema)"),
            {"schema": schema},
        )

        if actual_schema is None:
            raise RuntimeError(
                "Expected schema is missing"
            )

        # Verify expected table count.
        found = conn.scalar(
            text(
                "SELECT COUNT_BIG(*) "
                "FROM sys.tables "
                "WHERE schema_id = SCHEMA_ID(:schema)"
            ),
            {"schema": schema},
        )

        if found != count:
            raise RuntimeError(
                "Expected table count does not match"
            )

    return {
        "database": expected,
        "tables": found,
    }
