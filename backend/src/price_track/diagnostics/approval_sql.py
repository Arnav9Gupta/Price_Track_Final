"""Sanitized approval-path SQL diagnostics for local development (no secrets)."""
from __future__ import annotations

import logging
import os
import re
import traceback
from contextlib import contextmanager
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

_CONN_HINT = re.compile(
    r'(password|pwd|connection string|DRIVER=|SERVER=|UID=|Trusted_Connection)',
    re.I,
)


def active_database_name(session) -> str | None:
    try:
        scalar = getattr(session, 'scalar', None)
        if callable(scalar):
            name = scalar(text('SELECT DB_NAME()'))
            return str(name) if name else None
    except Exception:
        return None
    return None


def sqlalchemy_error_details(exc: SQLAlchemyError) -> dict[str, Any]:
    orig = getattr(exc, 'orig', None)
    sqlstate = None
    message = str(exc)
    if orig is not None:
        args = getattr(orig, 'args', ()) or ()
        if args:
            sqlstate = args[0]
            if len(args) > 1 and args[1]:
                message = str(args[1])
            else:
                message = str(orig)
    if _CONN_HINT.search(message):
        message = 'SQL Server error (connection details redacted)'
    return {
        'exc_type': type(exc).__name__,
        'sqlstate': sqlstate,
        'message': message[:500],
    }


def log_sqlalchemy_failure(
    logger: logging.Logger,
    *,
    operation: str,
    case_id: Any,
    session,
    exc: SQLAlchemyError,
) -> None:
    details = sqlalchemy_error_details(exc)
    db_name = active_database_name(session)
    logger.error(
        'approval_sql_failure operation=%s case_id=%s database=%s exc_type=%s sqlstate=%s message=%s',
        operation,
        case_id,
        db_name,
        details['exc_type'],
        details['sqlstate'],
        details['message'],
    )
    formatted = ''.join(
        traceback.format_exception(type(exc), exc, exc.__traceback__),
    )
    if _CONN_HINT.search(formatted):
        formatted = 'Traceback redacted (possible connection metadata)'
    logger.error('approval_sql_failure_trace operation=%s\n%s', operation, formatted)
    if os.environ.get('PT_DEBUG_TRACE', '').strip() == '1':
        print(
            f'approval_sql_failure operation={operation} case_id={case_id} database={db_name} '
            f'exc_type={details["exc_type"]} sqlstate={details["sqlstate"]!r} '
            f'message={details["message"][:240]}',
            flush=True,
        )


@contextmanager
def approval_sql_phase(logger: logging.Logger, phase: str, case_id: Any, session):
    try:
        yield
    except SQLAlchemyError as exc:
        log_sqlalchemy_failure(logger, operation=phase, case_id=case_id, session=session, exc=exc)
        raise


def log_unhandled_preview_failure(logger: logging.Logger, *, case_id: Any, session, exc: Exception) -> None:
    db_name = active_database_name(session)
    logger.error(
        'submit_preview_unhandled case_id=%s database=%s exc_type=%s message=%s',
        case_id,
        db_name,
        type(exc).__name__,
        str(exc)[:500],
    )
    logger.error(
        'submit_preview_unhandled_trace case_id=%s\n%s',
        case_id,
        ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
    )