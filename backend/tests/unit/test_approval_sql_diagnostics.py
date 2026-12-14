"""Integrity error parsing for approval submit diagnostics."""
from sqlalchemy.exc import IntegrityError

from price_track.diagnostics.approval_sql import (
    integrity_error_details,
    primary_native_error_number,
    sqlalchemy_error_details,
)


def test_integrity_error_details_parses_null_column():
    orig = (
        '23000',
        "Cannot insert the value NULL into column 'reviewer_user_id', "
        "table 'PriceTrack_Dev.pt.approval_step'; column does not allow nulls.",
    )
    exc = IntegrityError('stmt', {}, orig)
    details = integrity_error_details(exc)
    assert details is not None
    assert details['null_column'] == 'reviewer_user_id'
    assert 'approval_step' in details['table']
    assert details.get('sqlstate') in ('23000', None)


def test_primary_native_error_prefers_515_over_3621():
    message = (
        "Cannot insert the value NULL into column 'calculated_at', "
        "table 'PriceTrack_Dev.pt.version_financial_result'; column does not allow nulls. (515)"
        "(3621)(SQLExecDirectW); The statement has been terminated."
    )
    assert primary_native_error_number(message) == 515
    details = sqlalchemy_error_details(
        IntegrityError('stmt', {}, ('23000', message)),
    )
    assert details['native_error'] == 515
    assert 'calculated_at' in details['message']