"""Sanitized SQL diagnostics for submit-preview failures."""
import logging
from types import SimpleNamespace

from sqlalchemy.exc import ProgrammingError

from price_track.diagnostics.approval_sql import (
    log_sqlalchemy_failure,
    sqlalchemy_error_details,
)


def test_sqlalchemy_error_details_extracts_sqlstate():
    orig = SimpleNamespace(args=(207, "Invalid column name 'example'."))
    exc = ProgrammingError('stmt', {}, orig)
    details = sqlalchemy_error_details(exc)
    assert details['sqlstate'] == 207
    assert 'Invalid column' in details['message']


def test_log_sqlalchemy_failure_emits_trace(caplog):
    caplog.set_level(logging.ERROR)
    orig = SimpleNamespace(args=(207, "Invalid column name 'example'."))
    exc = ProgrammingError('SELECT x', {}, orig)

    class Session:
        def scalar(self, _sql):
            return 'PriceTrack_Dev'

    log_sqlalchemy_failure(
        logging.getLogger('test.approval'),
        operation='provisional_snapshot',
        case_id='case-1',
        session=Session(),
        exc=exc,
    )
    joined = caplog.text
    assert 'workspace_sql_failure' in joined
    assert 'sqlstate=207' in joined
    assert 'database=PriceTrack_Dev' in joined
    assert 'workspace_sql_failure_trace' in joined
    assert 'Invalid column' in joined