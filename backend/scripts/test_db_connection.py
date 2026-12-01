"""
Standalone SQL Server connectivity check (on-prem / remote SQL).
Uses Windows integrated auth by default (Trusted_Connection).
Does not read .env — edit CONFIG below, then run.

PowerShell (from Price_Track_Final\\backend, with project venv active):

    .\\.venv\\Scripts\\python.exe scripts\\test_db_connection.py

Run this script while signed in to Windows as the account that has access on SQL Server.
"""
from __future__ import annotations

import getpass
import os
import sys
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text

# -----------------------------------------------------------------------------
# Windows authentication — no SQL login or password required.
# -----------------------------------------------------------------------------
CONFIG = {
    # Remote SQL host (not "localhost" unless SQL runs on this PC).
    # Examples: "192.168.1.10", "SQLHOST\\SQLEXPRESS", "myserver,1433"
    "sql_server_host": "",
    "sql_server_instance": "",  # optional; or include in host as HOST\\INSTANCE
    "database": "",  # e.g. PriceTrack_Dev
    "auth_method": "windows",  # "windows" | "sql_password"
    # Only if auth_method is "sql_password":
    "db_user": "",
    "db_password": "",
    "odbc_driver": "ODBC Driver 18 for SQL Server",
    "odbc_encrypt": "yes",
    "odbc_trust_server_certificate": "yes",
    "connection_timeout": 15,
}

# Optional second database. Leave "database" empty to skip.
CONFIG_PROJECT_TRACK = {
    "database": "",
    "auth_method": "",  # blank = same as CONFIG
    "db_user": "",
    "db_password": "",
}


def _server_host(cfg: dict) -> str:
    host = cfg["sql_server_host"].strip()
    instance = (cfg.get("sql_server_instance") or "").strip()
    if instance:
        return f"{host}\\{instance}"
    return host


def _resolve_auth(cfg: dict) -> str:
    return (cfg.get("auth_method") or "windows").strip().lower()


def _odbc_connect_string(
    cfg: dict,
    *,
    database: str,
    user: str | None,
    password: str | None,
) -> str:
    if not cfg["sql_server_host"].strip():
        raise ValueError("sql_server_host is empty — set CONFIG in this file.")
    if not database.strip():
        raise ValueError("database name is empty.")

    parts = [
        f"DRIVER={{{cfg['odbc_driver']}}}",
        f"SERVER={_server_host(cfg)}",
        f"DATABASE={database}",
        f"Encrypt={cfg['odbc_encrypt']}",
        f"TrustServerCertificate={cfg['odbc_trust_server_certificate']}",
        f"Connection Timeout={cfg['connection_timeout']}",
    ]
    auth = _resolve_auth(cfg)
    if auth == "windows":
        parts.append("Trusted_Connection=yes")
    elif auth == "sql_password":
        if not user or not password:
            raise ValueError('SQL auth requires db_user and db_password, or set auth_method to "windows".')
        parts.append(f"UID={user}")
        parts.append(f"PWD={password}")
    else:
        raise ValueError(f'Unsupported auth_method: {auth!r} (use "windows" or "sql_password")')
    return ";".join(parts) + ";"


def _engine(cfg: dict, *, database: str, user: str | None = None, password: str | None = None):
    odbc = _odbc_connect_string(cfg, database=database, user=user, password=password)
    url = f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc)}"
    return create_engine(
        url,
        connect_args={"timeout": cfg["connection_timeout"]},
        pool_pre_ping=True,
    )


def _probe(label: str, engine) -> bool:
    print(f"\n=== {label} ===")
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT DB_NAME() AS db_name, SUSER_SNAME() AS [login], @@VERSION AS version")
            ).mappings().one()
            print("  Connected: yes")
            print(f"  Database:  {row['db_name']}")
            print(f"  Login:     {row['login']}")
            print(f"  Version:   {str(row['version'])[:120]}...")
            try:
                n = conn.execute(text("SELECT COUNT_BIG(*) FROM pt.pricing_case")).scalar_one()
                print(f"  pt.pricing_case rows: {n}")
            except Exception as table_err:
                print(f"  pt.pricing_case: skipped ({table_err.__class__.__name__}: {table_err})")
        engine.dispose()
        return True
    except Exception as exc:
        print("  Connected: NO")
        print(f"  Error: {exc.__class__.__name__}: {exc}")
        try:
            engine.dispose()
        except Exception:
            pass
        return False


def main() -> int:
    print("Windows session (this process will authenticate as):")
    print(f"  {os.environ.get('USERDOMAIN', '')}\\{getpass.getuser()}")

    cfg = CONFIG
    ok = _probe(
        "Price Track database",
        _engine(
            cfg,
            database=cfg["database"],
            user=cfg.get("db_user") or None,
            password=cfg.get("db_password") or None,
        ),
    )

    pt = CONFIG_PROJECT_TRACK
    pt_db = (pt.get("database") or "").strip()
    if pt_db:
        pt_auth = (pt.get("auth_method") or "").strip()
        pt_cfg = {**cfg, **{k: v for k, v in pt.items() if v not in ("", None)}}
        if not pt_auth:
            pt_cfg["auth_method"] = _resolve_auth(cfg)
        ok_pt = _probe(
            "Project Track database",
            _engine(
                pt_cfg,
                database=pt_db,
                user=pt.get("db_user") or cfg.get("db_user"),
                password=pt.get("db_password") or cfg.get("db_password"),
            ),
        )
        ok = ok and ok_pt

    print(
        "\nResult:",
        "SUCCESS — connected with Windows/SQL auth as reported above."
        if ok
        else "FAILED — see errors above. For Windows auth, confirm this PC's user is a login on SQL Server.",
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())