"""Sanitized approval-path SQL diagnostics for local development (no secrets)."""
from __future__ import annotations

import contextvars
import logging
import os
import re
import traceback
from contextlib import contextmanager
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

_approval_sql_phase: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    'approval_sql_phase',
    default=None,
)
_MSSQL_ERROR_NUM = re.compile(r'\((\d+)\)(?:\s*\])?\s*$')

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


def current_approval_sql_phase() -> str | None:
    return _approval_sql_phase.get()


def session_transaction_state(session) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        in_transaction = getattr(session, 'in_transaction', None)
        if callable(in_transaction):
            out['in_transaction'] = bool(in_transaction())
        get_transaction = getattr(session, 'get_transaction', None)
        if callable(get_transaction):
            txn = get_transaction()
            out['has_active_transaction'] = txn is not None
    except Exception as probe_exc:
        out['probe_error'] = type(probe_exc).__name__
    return out


def sqlalchemy_error_details(exc: SQLAlchemyError) -> dict[str, Any]:
    orig = getattr(exc, 'orig', None)
    sqlstate = None
    message = str(exc)
    native_error: int | None = None
    if orig is not None:
        args = getattr(orig, 'args', ()) or ()
        if args:
            sqlstate = args[0]
            if len(args) > 1 and args[1]:
                message = str(args[1])
            else:
                message = str(orig)
    match = _MSSQL_ERROR_NUM.search(message.strip())
    if match:
        try:
            native_error = int(match.group(1))
        except ValueError:
            native_error = None
    if _CONN_HINT.search(message):
        message = 'SQL Server error (connection details redacted)'
    return {
        'exc_type': type(exc).__name__,
        'sqlstate': sqlstate,
        'native_error': native_error,
        'message': message[:500],
    }


def _price_tx_depth(session) -> int | None:
    if session is None:
        return None
    info = getattr(session, 'info', None)
    if isinstance(info, dict) and 'price_tx_depth' in info:
        try:
            return int(info.get('price_tx_depth') or 0)
        except (TypeError, ValueError):
            return None
    bag = getattr(session, '_price_tx_info', None)
    if isinstance(bag, dict) and 'price_tx_depth' in bag:
        try:
            return int(bag.get('price_tx_depth') or 0)
        except (TypeError, ValueError):
            return None
    return None


def log_sqlalchemy_failure(
    logger: logging.Logger,
    *,
    operation: str,
    case_id: Any,
    session,
    exc: SQLAlchemyError,
    request_id: Any = None,
    stage: str | None = None,
) -> None:
    details = sqlalchemy_error_details(exc)
    db_name = active_database_name(session)
    txn = session_transaction_state(session) if session is not None else {}
    tx_depth = _price_tx_depth(session)
    phase = stage or current_approval_sql_phase()
    logger.error(
        'workspace_sql_failure operation=%s stage=%s case_id=%s request_id=%s database=%s '
        'exc_type=%s sqlstate=%s native_error=%s in_transaction=%s price_tx_depth=%s message=%s',
        operation,
        phase,
        case_id,
        request_id,
        db_name,
        details['exc_type'],
        details['sqlstate'],
        details.get('native_error'),
        txn.get('in_transaction'),
        tx_depth,
        details['message'],
    )
    formatted = ''.join(
        traceback.format_exception(type(exc), exc, exc.__traceback__),
    )
    if _CONN_HINT.search(formatted):
        formatted = 'Traceback redacted (possible connection metadata)'
    logger.error('workspace_sql_failure_trace operation=%s request_id=%s\n%s', operation, request_id, formatted)
    if os.environ.get('PT_DEBUG_TRACE', '').strip() == '1':
        print(
            f'workspace_sql_failure operation={operation} stage={phase} case_id={case_id} '
            f'request_id={request_id} database={db_name} '
            f'exc_type={details["exc_type"]} sqlstate={details["sqlstate"]!r} '
            f'native_error={details.get("native_error")} price_tx_depth={tx_depth} '
            f'message={details["message"][:240]}',
            flush=True,
        )


def development_503_detail(
    exc: SQLAlchemyError,
    *,
    operation: str,
    request_id: Any = None,
    case_id: Any = None,
    session=None,
    user_message: str = 'Approval database unavailable',
) -> dict[str, Any]:
    payload: dict[str, Any] = {'operation': operation, 'message': user_message}
    phase = current_approval_sql_phase()
    if phase:
        payload['stage'] = phase
    if request_id is not None:
        payload['request_id'] = str(request_id)
    if case_id is not None:
        payload['case_id'] = str(case_id)
    payload['sql_error'] = sqlalchemy_error_details(exc)
    payload['transaction'] = session_transaction_state(session) if session is not None else {}
    depth = _price_tx_depth(session)
    if depth is not None:
        payload['transaction']['price_tx_depth'] = depth
    return payload


@contextmanager
def approval_sql_phase(logger: logging.Logger, phase: str, case_id: Any, session):
    token = _approval_sql_phase.set(phase)
    try:
        yield
    except SQLAlchemyError as exc:
        log_sqlalchemy_failure(
            logger,
            operation=phase,
            case_id=case_id,
            session=session,
            exc=exc,
            stage=phase,
        )
        raise
    finally:
        _approval_sql_phase.reset(token)


workspace_sql_phase = approval_sql_phase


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