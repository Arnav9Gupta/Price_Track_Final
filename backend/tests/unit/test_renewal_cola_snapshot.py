from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from price_track.services.renewal_review import RenewalReviewService, _calendar_shift_months


def test_calendar_month_shift_leap_year_feb():
    end = date(2024, 1, 31)
    shifted = _calendar_shift_months(end, 1)
    assert shifted == date(2023, 12, 31)


def test_calendar_month_shift_march_31():
    end = date(2025, 5, 31)
    assert _calendar_shift_months(end, 3) == date(2025, 2, 28)


def test_renewal_advance_only_three_month_when_inside_window():
    """When already within 3 months, only the 3-month threshold applies (logic in service)."""
    today = datetime.now(timezone.utc).date()
    end = _calendar_shift_months(today, 2)
    in3 = today >= _calendar_shift_months(end, 3)
    in4 = today >= _calendar_shift_months(end, 4)
    lead = 3 if in3 else 4 if in4 else None
    assert lead == 3


def test_evaluate_alerts_skips_advance_when_sow_expiry_missing(monkeypatch):
    case_id = uuid4()

    class Repo:
        def assigned_tech_coe_user_id(self, _):
            return uuid4()

        def optional_case_utilization(self, _):
            return {
                'contract_end_date': None,
                'prior_sow_weekly_hours': Decimal('320'),
                'actual_weekly_hours': Decimal('360'),
            }

    class Notifications:
        def schema_ok(self):
            return True

        def insert_in_app(self, **_kwargs):
            return None

    svc = RenewalReviewService(SimpleNamespace(), SimpleNamespace(user_id=uuid4()))
    svc.repo = Repo()
    svc.notifications = Notifications()
    svc._scope = lambda _cid: uuid4()
    svc._is_renewal = lambda _cid: (True, {'close_date': date(2027, 2, 1), 'name': 'Demo'})
    svc._evaluate_renewal_advance = lambda *_a, **_k: pytest.fail('advance should not run without SOW expiry')
    out = svc.evaluate_alerts(case_id)
    assert out['alerts_created'] >= 0


def test_advance_recipients_dedupe_evp_ceo(monkeypatch):
    uid = uuid4()
    evp = uuid4()
    ceo = uuid4()

    class Repo:
        def assigned_tech_coe_user_id(self, _):
            return uid

        def assigned_client_partner_user_id(self, _):
            return uid

        def assigned_bu_head_user_id(self, _):
            return uuid4()

        def user_id_for_email(self, email):
            if email == 'evp@example.com':
                return evp
            if email == 'ceo@example.com':
                return ceo
            return None

    svc = RenewalReviewService(SimpleNamespace(), SimpleNamespace(user_id=uuid4()))
    svc.repo = Repo()
    recipients, bu_missing = svc._advance_recipients(uuid4())
    assert len(recipients) == 4
    assert bu_missing is False
    assert recipients.count(uid) == 1


def test_administration_cola_authorization_rejects_tech_coe(monkeypatch):
    from fastapi import HTTPException

    from price_track.services.administration_edits import AdministrationEditService

    dev_settings = SimpleNamespace(
        app_env='development',
        price_track_database='PriceTrack_Dev',
        allow_remote_sql_server=False,
        local_dev_nine_personas_case_access=True,
    )
    monkeypatch.setattr('price_track.services.administration.get_settings', lambda: dev_settings)
    monkeypatch.setattr('price_track.services.administration_edits.get_settings', lambda: dev_settings)
    principal = SimpleNamespace(user_id=uuid4(), email='sales.lead@example.com')
    svc = AdministrationEditService(
        SimpleNamespace(),
        principal,
    )
    svc.authorize = lambda: None
    svc.access_control = SimpleNamespace(user_has_permission=lambda *_: False)
    svc.repo = SimpleNamespace(active_admin_role=lambda *_: False)
    with pytest.raises(HTTPException) as exc:
        svc.authorize_cola_master_write()
    assert exc.value.status_code == 403


def test_fraction_zero_percent():
    frac = Decimal('0')
    from price_track.domain.cola_pct import display_percent_to_storage

    assert display_percent_to_storage(Decimal('0')) == frac