from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.services.administration import AdministrationService, administration_access_for_header


@pytest.fixture(autouse=True)
def _admin_settings(monkeypatch):
    monkeypatch.setattr(
        'price_track.services.administration.get_settings',
        lambda: SimpleNamespace(
            project_track_database='sandbox_project-track',
            price_track_database='PriceTrack_Dev',
        ),
    )


def test_administration_denied_without_grant_or_role():
    principal = SimpleNamespace(user_id=uuid4(), email='priya.menon@example.com')
    service = AdministrationService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
        repo=SimpleNamespace(active_admin_role=lambda *_: False),
    )
    with pytest.raises(HTTPException) as err:
        service.authorize()
    assert err.value.status_code == 403


def test_administration_allowed_with_admin_role():
    principal = SimpleNamespace(user_id=uuid4(), email='asha.verma@example.com')
    service = AdministrationService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: False),
        repo=SimpleNamespace(active_admin_role=lambda uid: True),
    )
    service.authorize()


def test_header_access_from_permissions_or_admin_role(monkeypatch):
    principal = SimpleNamespace(user_id=uuid4(), email='other@example.com')
    access = SimpleNamespace(user_has_permission=lambda _u, key: key == 'pricing:admin:read')
    repo = SimpleNamespace(active_admin_role=lambda _u: False)
    monkeypatch.setattr(
        'price_track.services.administration.AccessControlRepository',
        lambda _s: access,
    )
    monkeypatch.setattr(
        'price_track.services.administration.AdministrationRepository',
        lambda _s: repo,
    )
    assert administration_access_for_header(object(), principal) is True


def test_reference_approval_policy_has_four_bands():
    principal = SimpleNamespace(user_id=uuid4(), email='asha.verma@example.com')
    service = AdministrationService(
        session=None,
        principal=principal,
        access_control=SimpleNamespace(user_has_permission=lambda *_: True),
        repo=SimpleNamespace(
            governance_snapshot=lambda: {'active': False, 'versions': [], 'bands': []},
        ),
    )
    payload = service.approval_policy()
    assert len(payload['reference_bands']) == 4
    assert payload['discrepancy_note']