
"""Fail-closed, local-development-only configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from price_track.policies.base_scenario_policy import parse_rollout_utc


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    app_env: Literal["development", "test"] = "development"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)

    # SQL Server configuration
    sql_server_host: str = Field(min_length=1)
    sql_server_instance: str = ""
    # Explicit opt-in for Azure SQL or other remote hosts (see .env.example).
    allow_remote_sql_server: bool = False

    price_track_database: str = "PriceTrack_Dev"
    project_track_database: str = "sandbox_project-track"

    # Both databases support Windows Authentication
    price_track_auth_method: Literal[
        "sql_password", "windows"
    ] = "windows"

    project_track_auth_method: Literal[
        "sql_password", "windows"
    ] = "windows"

    # Optional SQL Server credentials
    price_track_db_user: str | None = None
    price_track_db_password: SecretStr | None = None

    project_track_db_user: str | None = None
    project_track_db_password: SecretStr | None = None

    # ODBC configuration
    odbc_driver: str = "ODBC Driver 18 for SQL Server"
    odbc_encrypt: Literal["yes", "no"] = "yes"
    odbc_trust_server_certificate: Literal["yes", "no"] = "yes"

    # Database connection settings
    db_connection_timeout: int = Field(default=5, ge=1, le=30)
    db_query_timeout: int = Field(default=10, ge=1, le=120)
    db_pool_size: int = Field(default=3, ge=1, le=30)
    db_max_overflow: int = Field(default=2, ge=0, le=30)
    db_pool_recycle: int = Field(
        default=1800, ge=30, le=86400
    )

    # Logging
    log_level: Literal[
        "DEBUG", "INFO", "WARNING", "ERROR"
    ] = "INFO"

    health_diagnostic_key: SecretStr | None = None
    dev_auth_enabled: bool = False
    dev_auth_email: str | None = None
    dev_auth_password_hash: SecretStr | None = None
    dev_session_signing_key: SecretStr | None = None
    # Multi-account PriceTrack_Dev login against dbo.auth_password_credentials (@example.com roster).
    dev_multi_account_auth_enabled: bool = False
    # When false, rely on dbo.access_role_permission pricing:case:read grants (SQL script).
    local_dev_nine_personas_case_access: bool = False

    # ISO-8601 UTC instant (Z or explicit offset). Unset disables automatic Base Scenario capture.
    base_capture_eligible_since_utc: str | None = Field(default=None, max_length=64)

    # When true, FIN-03 enforces exactly 5% bench on snapshots/submit; default false for E2E testing.
    fin03_mandatory_bench_policy: bool = False

    @field_validator('base_capture_eligible_since_utc', mode='before')
    @classmethod
    def validate_base_capture_rollout(cls, value):
        if value is None:
            return None
        text = str(value).strip()
        if not text:
            return None
        parse_rollout_utc(text)
        return text

    @model_validator(mode="after")
    def validate_development_boundary(self):
        if self.local_dev_nine_personas_case_access and self.app_env != 'development':
            raise ValueError('local_dev_nine_personas_case_access is allowed only in development')
        if self.dev_multi_account_auth_enabled:
            if self.app_env != 'development' or self.price_track_database != 'PriceTrack_Dev':
                raise ValueError('dev_multi_account_auth_enabled requires development and PriceTrack_Dev')
            if not self.dev_session_signing_key or len(self.dev_session_signing_key.get_secret_value()) < 32:
                raise ValueError('dev_multi_account_auth_enabled requires DEV_SESSION_SIGNING_KEY')
        if self.dev_auth_enabled:
            if self.app_env != 'development':
                raise ValueError('Development authentication requires app_env=development')
            if not self.dev_session_signing_key or len(self.dev_session_signing_key.get_secret_value()) < 32:
                raise ValueError('Development authentication requires a session signing key')
            if not self.dev_multi_account_auth_enabled:
                if not self.dev_auth_email or not self.dev_auth_email.endswith('@example.invalid'):
                    raise ValueError('Development authentication requires an explicit synthetic email')
                if not self.dev_auth_password_hash:
                    raise ValueError('Development authentication requires a password hash')

        host = self.sql_server_host.strip().lower()
        local_hosts = ("localhost", "127.0.0.1", ".", "(local)")

        if not self.allow_remote_sql_server:
            if (
                self.price_track_database != "PriceTrack_Dev"
                or self.project_track_database != "sandbox_project-track"
            ):
                raise ValueError(
                    "Only the two approved local development "
                    "database names are supported"
                )
            if host not in local_hosts:
                raise ValueError(
                    "SQL_SERVER_HOST must identify "
                    "this local development machine"
                )
        else:
            if host in local_hosts:
                pass
            elif "," in host or "." in host:
                if self.odbc_encrypt != "yes":
                    raise ValueError(
                        "Remote SQL Server requires ODBC_ENCRYPT=yes"
                    )
            else:
                raise ValueError(
                    "Remote SQL_SERVER_HOST must be a hostname or "
                    "host,port (Azure SQL)"
                )

        # Validate Microsoft SQL Server ODBC driver
        if (
            not self.odbc_driver.startswith("ODBC Driver ")
            or "for SQL Server" not in self.odbc_driver
        ):
            raise ValueError(
                "A Microsoft ODBC Driver for "
                "SQL Server is required"
            )

        # Windows Authentication is allowed for both
        # development databases.
        #
        # IMPORTANT:
        # Both connections use the same Windows identity.
        # This does not guarantee Project Track read-only access.

        for name, method, user, password in (
            (
                "PRICE_TRACK",
                self.price_track_auth_method,
                self.price_track_db_user,
                self.price_track_db_password,
            ),
            (
                "PROJECT_TRACK",
                self.project_track_auth_method,
                self.project_track_db_user,
                self.project_track_db_password,
            ),
        ):

            if method == "sql_password":
                if (
                    not user
                    or not password
                    or not password.get_secret_value()
                ):
                    raise ValueError(
                        f"{name} database credentials are required"
                    )

            if method == "windows":
                if user or password:
                    raise ValueError(
                        f"{name} Windows authentication "
                        "cannot specify SQL credentials"
                    )

        # Prevent reuse of the same explicit SQL login
        if (
            self.price_track_auth_method == "sql_password"
            and self.project_track_auth_method == "sql_password"
            and self.price_track_db_user
            == self.project_track_db_user
        ):
            raise ValueError(
                "Price Track and Project Track must "
                "use different SQL principals"
            )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
