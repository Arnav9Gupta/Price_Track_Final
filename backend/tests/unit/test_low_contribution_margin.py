from decimal import Decimal

from price_track.calculations.low_contribution_margin import (
    LOW_OVERALL_CM_THRESHOLD,
    overall_cm_below_warning_threshold,
)
from price_track.services.low_cm_escalation import (
    build_low_cm_notification,
    escalation_dedupe_key,
)


def test_overall_cm_warning_threshold_boundaries():
    assert not overall_cm_below_warning_threshold(Decimal('0.1001'))
    assert overall_cm_below_warning_threshold(Decimal('0.10'))
    assert overall_cm_below_warning_threshold(Decimal('0.08'))
    assert overall_cm_below_warning_threshold(Decimal('0'))
    assert overall_cm_below_warning_threshold(Decimal('-0.05'))
    assert not overall_cm_below_warning_threshold(None)
    assert LOW_OVERALL_CM_THRESHOLD == Decimal('0.10')


def test_low_cm_notification_dedupes_submission_event(monkeypatch):
    from price_track.services import low_cm_escalation as mod

    mod.reset_escalation_dedupe_for_tests()
    monkeypatch.setattr(
        mod,
        'get_settings',
        lambda: type('S', (), {'app_env': 'development', 'price_track_database': 'PriceTrack_Dev', 'allow_remote_sql_server': False})(),
    )
    key = escalation_dedupe_key(case_id='c1', revision='rev-a', submission_event_id='evt-1')
    payload = build_low_cm_notification(
        case_id=__import__('uuid').UUID('00000000-0000-4000-8000-000000000001'),
        case_meta={'case_reference': 'PC-1'},
        revision='rev-a',
        version_number=1,
        submitter_name='Tech COE',
        submitter_email='aarav.rao@example.com',
        submitted_at='2026-01-01T00:00:00+00:00',
        overall_cm_pct=Decimal('0.08'),
        total_revenue=Decimal('100000'),
        total_project_cost=Decimal('92000'),
        submission_event_id='evt-1',
    )
    assert payload is not None
    assert 'evt-1' in payload.dedupe_key
    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as err:
        build_low_cm_notification(
            case_id=__import__('uuid').UUID('00000000-0000-4000-8000-000000000001'),
            case_meta={'case_reference': 'PC-1'},
            revision='rev-a',
            version_number=1,
            submitter_name='Tech COE',
            submitter_email='aarav.rao@example.com',
            submitted_at='2026-01-01T00:00:00+00:00',
            overall_cm_pct=Decimal('0.08'),
            total_revenue=Decimal('100000'),
            total_project_cost=Decimal('92000'),
            submission_event_id='evt-1',
        )
    assert err.value.status_code == 409