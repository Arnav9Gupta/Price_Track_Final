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
_MSSQL_ERROR_NUM_ALL = re.compile(r'\((\d+)\)')
_STATEMENT_TERMINATED_CODES = frozenset({3621})
_NULL_INSERT = re.compile(
    r"Cannot insert the value NULL into column '([^']+)'.*table '([^']+)'",
    re.IGNORECASE | re.DOTALL,
)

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


def integrity_error_details(exc: BaseException) -> dict[str, Any] | None:
    """Parse pyodbc/SQL Server NOT NULL and constraint violations from IntegrityError chains."""
    from sqlalchemy.exc import IntegrityError, SQLAlchemyError

    chain: list[BaseException] = [exc]
    seen: set[int] = set()
    while chain:
        current = chain.pop(0)
        ident = id(current)
        if ident in seen:
            continue
        seen.add(ident)
        if isinstance(current, SQLAlchemyError):
            details = sqlalchemy_error_details(current)
            message = details.get('message') or str(current)
            match = _NULL_INSERT.search(message)
            if match:
                details['null_column'] = match.group(1)
                details['table'] = match.group(2)
            if isinstance(current, IntegrityError) or match:
                details['integrity'] = True
                return details
        else:
            message = str(current)
            match = _NULL_INSERT.search(message)
            if match:
                return {
                    'exc_type': type(current).__name__,
                    'message': message[:500],
                    'null_column': match.group(1),
                    'table': match.group(2),
                    'integrity': True,
                }
        cause = getattr(current, '__cause__', None)
        if cause is not None:
            chain.append(cause)
        context = getattr(current, '__context__', None)
        if context is not None:
            chain.append(context)
        orig = getattr(current, 'orig', None)
        if orig is not None:
            if isinstance(orig, BaseException):
                if id(orig) not in seen:
                    chain.append(orig)
            elif isinstance(orig, tuple) and len(orig) > 1:
                message = str(orig[1])
                match = _NULL_INSERT.search(message)
                if match:
                    return {
                        'exc_type': type(current).__name__,
                        'sqlstate': orig[0] if orig else None,
                        'message': message[:500],
                        'null_column': match.group(1),
                        'table': match.group(2),
                        'integrity': True,
                    }
    return None


def _native_error_numbers(message: str) -> list[int]:
    numbers: list[int] = []
    for match in _MSSQL_ERROR_NUM_ALL.finditer(message or ''):
        try:
            numbers.append(int(match.group(1)))
        except ValueError:
            continue
    return numbers


def primary_native_error_number(message: str) -> int | None:
    """Prefer root cause (e.g. 515) over statement-termination wrapper (3621)."""
    numbers = _native_error_numbers(message)
    if not numbers:
        tail = _MSSQL_ERROR_NUM.search((message or '').strip())
        return int(tail.group(1)) if tail else None
    for number in numbers:
        if number not in _STATEMENT_TERMINATED_CODES:
            return number
    return numbers[0]


def _message_before_statement_terminated(message: str) -> str:
    marker = 'The statement has been terminated'
    if marker in message:
        return message.split(marker, 1)[0].strip()
    return message


def sqlalchemy_error_details(exc: SQLAlchemyError) -> dict[str, Any]:
    orig = getattr(exc, 'orig', None)
    sqlstate = None
    message = str(exc)
    native_error: int | None = None
    if orig is not None:
        if isinstance(orig, tuple) and orig:
            sqlstate = orig[0]
            if len(orig) > 1 and orig[1]:
                message = str(orig[1])
            else:
                message = str(orig)
        else:
            args = getattr(orig, 'args', ()) or ()
            if args:
                sqlstate = args[0]
                if len(args) > 1 and args[1]:
                    message = str(args[1])
                else:
                    message = str(orig)
    message = _message_before_statement_terminated(message)
    native_error = primary_native_error_number(message)
    hy104 = sqlstate == 'HY104' or 'Invalid precision value' in (message or '')
    if hy104 and (native_error is None or native_error == 0):
        if 'Invalid precision value (0)' in (message or ''):
            native_error = 0
    if _CONN_HINT.search(message):
        message = 'SQL Server error (connection details redacted)'
    out: dict[str, Any] = {
        'exc_type': type(exc).__name__,
        'sqlstate': sqlstate,
        'native_error': native_error,
        'message': message[:500],
    }
    if hy104:
        out['odbc_bind_error'] = True
        out['hy104'] = True
    return out


def log_sql_decimal_bind_context(
    logger: logging.Logger,
    *,
    operation: str,
    bindings: list[dict],
    exc: BaseException,
) -> None:
    phase = current_approval_sql_phase() or operation
    if isinstance(exc, SQLAlchemyError):
        sql_details = sqlalchemy_error_details(exc)
    else:
        sql_details = {'exc_type': type(exc).__name__, 'message': str(exc)[:500]}
    logger.error(
        'approval_sql_decimal_bind_failure operation=%s phase=%s exc_type=%s sqlstate=%s '
        'native_error=%s bindings=%s message=%s',
        operation,
        phase,
        sql_details.get('exc_type'),
        sql_details.get('sqlstate'),
        sql_details.get('native_error'),
        bindings,
        sql_details.get('message'),
    )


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


@contextmanager
def sql_phase_marker(phase: str):
    """Record the active persistence phase without logging or intercepting errors."""
    token = _approval_sql_phase.set(phase)
    try:
        yield
    finally:
        _approval_sql_phase.reset(token)


resource_sql_phase_marker = sql_phase_marker


def log_resource_persistence_failure(
    logger: logging.Logger,
    *,
    operation: str,
    case_id: Any,
    session,
    exc: BaseException,
    resource_id: Any = None,
    request_id: Any = None,
    persistence_phase: str | None = None,
    transaction_committed: bool = False,
) -> None:
    """Sanitized resource create/update/delete SQL diagnostics (generic HTTP responses unchanged)."""
    from sqlalchemy.exc import IntegrityError

    phase = persistence_phase or current_approval_sql_phase() or 'resource_unknown'
    if isinstance(exc, IntegrityError):
        log_submission_integrity_failure(
            logger,
            case_id=case_id,
            session=session,
            exc=exc,
            stage=phase,
        )
    elif isinstance(exc, SQLAlchemyError):
        log_sqlalchemy_failure(
            logger,
            operation=operation,
            case_id=case_id,
            session=session,
            exc=exc,
            request_id=request_id,
            stage=phase,
        )
    details: dict[str, Any]
    if isinstance(exc, SQLAlchemyError):
        details = sqlalchemy_error_details(exc)
    else:
        details = integrity_error_details(exc) or {
            'exc_type': type(exc).__name__,
            'message': str(exc)[:500],
        }
    txn = session_transaction_state(session) if session is not None else {}
    tx_depth = _price_tx_depth(session)
    logger.error(
        'resource_sql_failure operation=%s persistence_phase=%s case_id=%s resource_id=%s request_id=%s '
        'database=%s exc_type=%s sqlstate=%s native_error=%s in_transaction=%s price_tx_depth=%s '
        'transaction_committed=%s message=%s',
        operation,
        phase,
        case_id,
        resource_id,
        request_id,
        active_database_name(session),
        details.get('exc_type'),
        details.get('sqlstate'),
        details.get('native_error'),
        txn.get('in_transaction'),
        tx_depth,
        transaction_committed,
        details.get('message'),
    )
    formatted = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    if _CONN_HINT.search(formatted):
        formatted = 'Traceback redacted (possible connection metadata)'
    logger.error(
        'resource_sql_failure_trace operation=%s request_id=%s persistence_phase=%s\n%s',
        operation,
        request_id,
        phase,
        formatted,
    )


def log_submission_integrity_failure(
    logger: logging.Logger,
    *,
    case_id: Any,
    session,
    exc: BaseException,
    stage: str | None = None,
) -> dict[str, Any]:
    phase = stage or current_approval_sql_phase() or 'approval_submit'
    integrity = integrity_error_details(exc)
    if integrity:
        logger.error(
            'approval_submit_integrity_failure stage=%s case_id=%s database=%s '
            'sqlstate=%s native_error=%s table=%s null_column=%s message=%s',
            phase,
            case_id,
            active_database_name(session),
            integrity.get('sqlstate'),
            integrity.get('native_error'),
            integrity.get('table'),
            integrity.get('null_column'),
            integrity.get('message'),
        )
        return integrity
    logger.error(
        'approval_submit_unhandled_failure stage=%s case_id=%s database=%s exc_type=%s message=%s',
        phase,
        case_id,
        active_database_name(session),
        type(exc).__name__,
        str(exc)[:500],
    )
    logger.error(
        'approval_submit_unhandled_trace case_id=%s\n%s',
        case_id,
        ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
    )
    return {'exc_type': type(exc).__name__, 'message': str(exc)[:500]}


def development_submission_failure_detail(
    exc: BaseException,
    *,
    case_id: Any,
    session,
    stage: str | None = None,
) -> dict[str, Any]:
    phase = stage or current_approval_sql_phase() or 'approval_submit'
    payload: dict[str, Any] = {
        'message': 'Approval submission failed',
        'operation': 'approval_submit',
        'stage': phase,
        'case_id': str(case_id),
    }
    integrity = integrity_error_details(exc)
    if integrity:
        payload['sql_error'] = integrity
    elif isinstance(exc, SQLAlchemyError):
        payload['sql_error'] = sqlalchemy_error_details(exc)
    else:
        message = str(exc)[:500]
        payload['sql_error'] = {'exc_type': type(exc).__name__, 'message': message}
        if 'does not fit NUMERIC' in message or 'non-finite decimal' in message:
            payload['phase'] = 'decimal_normalization'
    if isinstance(payload.get('sql_error'), dict):
        sql_err = payload['sql_error']
        if sql_err.get('sqlstate'):
            payload['sqlstate'] = sql_err['sqlstate']
        if sql_err.get('hy104'):
            payload['hy104'] = True
    payload['transaction'] = session_transaction_state(session) if session is not None else {}
    return payload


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