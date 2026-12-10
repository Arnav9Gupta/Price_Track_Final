"""Workspace SQL diagnostic payload shape."""
from types import SimpleNamespace
from unittest.mock import MagicMock

from sqlalchemy.exc import ProgrammingError

from price_track.diagnostics.approval_sql import development_503_detail, sqlalchemy_error_details


def test_sqlalchemy_error_details_extracts_native_number():
    orig = SimpleNamespace(args=('42000', "Invalid column name 'x' (207)"))
    exc = ProgrammingError('stmt', {}, orig)
    details = sqlalchemy_error_details(exc)
    assert details['sqlstate'] == '42000'
    assert details['native_error'] == 207
    assert 'Invalid column' in details['message']


def test_development_503_detail_includes_request_and_stage():
    orig = SimpleNamespace(args=('42000', "Invalid column name 'x' (207)"))
    exc = ProgrammingError('stmt', {}, orig)
    session = MagicMock()
    session.in_transaction.return_value = True
    session.info = {'price_tx_depth': 0}
    detail = development_503_detail(
        exc,
        operation='draft_revision',
        request_id='6e623dbb-0e14-4482-994b-a9d334301105',
        case_id='4cc647a8-0ff6-574e-9225-2d9235c1be11',
        session=session,
        user_message='Working Draft revision is unavailable',
    )
    assert detail['request_id'] == '6e623dbb-0e14-4482-994b-a9d334301105'
    assert detail['sql_error']['native_error'] == 207
    assert detail['transaction']['in_transaction'] is True