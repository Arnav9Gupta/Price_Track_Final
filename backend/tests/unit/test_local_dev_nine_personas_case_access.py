"""Offline tests for development persona case-read policy."""
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.config import Settings
from price_track.policies.local_dev_nine_personas import (
    NINE_DEV_PERSONA_EMAILS,
    dev_persona_effective_rate_write_enabled,
    dev_persona_shared_case_read_enabled,
    is_nine_persona_email,
)
from price_track.security.case_permissions import PRICING_CASE_WRITE
from price_track.services.case_access import CaseAccessService


def test_nine_roster_complete():
    assert len(NINE_DEV_PERSONA_EMAILS) == 9
    assert is_nine_persona_email('aarav.rao@example.com')
    assert not is_nine_persona_email('other@example.com')


def test_dev_policy_flag_requires_development_db():
    settings = Settings(
        sql_server_host='localhost',
        dev_multi_account_auth_enabled=True,
        dev_session_signing_key='x' * 32,
        local_dev_nine_personas_case_access=True,
        app_env='development',
        price_track_database='PriceTrack_Dev',
        project_track_database='sandbox_project-track',
    )
    assert dev_persona_shared_case_read_enabled(settings, 'ceo@example.com')
    assert dev_persona_effective_rate_write_enabled(settings, 'hr.spoc1@example.com')
    settings_prod = settings.model_copy(update={'app_env': 'test'})
    assert not dev_persona_shared_case_read_enabled(settings_prod, 'ceo@example.com')


def test_case_access_allows_read_via_dev_policy(monkeypatch):
    settings = SimpleNamespace(
        local_dev_nine_personas_case_access=True,
        app_env='development',
        price_track_database='PriceTrack_Dev',
        allow_remote_sql_server=False,
    )
    monkeypatch.setattr('price_track.services.case_access.get_settings', lambda: settings)
    user = uuid4()
    principal = SimpleNamespace(user_id=user, email='hr.spoc1@example.com')
    service = CaseAccessService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
    )
    from price_track.services.case_access import CaseAccessContext

    ctx = CaseAccessContext(case_id=uuid4(), created_by=uuid4(), draft_id=uuid4(), draft_status='Editable')
    service.authorize(ctx, write=False)


def test_case_access_write_still_uses_write_grant():
    user = uuid4()
    service = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=user, email='ceo@example.com'),
        access_control=SimpleNamespace(
            user_has_permission=lambda _uid, key: key == PRICING_CASE_WRITE,
        ),
    )
    from price_track.services.case_access import CaseAccessContext

    ctx = CaseAccessContext(case_id=uuid4(), created_by=uuid4(), draft_id=uuid4(), draft_status='Editable')
    service.authorize(ctx, write=True)


def test_case_access_dev_policy_denied_when_flag_off(monkeypatch):
    settings = SimpleNamespace(
        local_dev_nine_personas_case_access=False,
        app_env='development',
        price_track_database='PriceTrack_Dev',
        allow_remote_sql_server=False,
    )
    monkeypatch.setattr('price_track.services.case_access.get_settings', lambda: settings)
    service = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=uuid4(), email='ceo@example.com'),
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
    )
    from price_track.services.case_access import CaseAccessContext

    with pytest.raises(HTTPException) as err:
        service.authorize(CaseAccessContext(uuid4(), uuid4(), uuid4(), 'Editable'), write=False)
    assert err.value.status_code == 403


def test_can_write_effective_rates_dev_persona(monkeypatch):
    from price_track.services.case_access import CaseAccessContext

    settings = SimpleNamespace(
        local_dev_nine_personas_case_access=True,
        app_env='development',
        price_track_database='PriceTrack_Dev',
        allow_remote_sql_server=False,
    )
    monkeypatch.setattr('price_track.services.case_access.get_settings', lambda: settings)
    service = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=uuid4(), email='hr.spoc1@example.com'),
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
    )
    editable = CaseAccessContext(uuid4(), uuid4(), uuid4(), 'Editable')
    assert service.can_write_resources(editable) is False
    assert service.can_write_effective_rates(editable) is True