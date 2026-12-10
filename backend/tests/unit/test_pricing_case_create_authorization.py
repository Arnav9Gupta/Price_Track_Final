"""Pricing Case creation authorization (dbo.access_* grants; deny-by-default)."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from price_track.repositories.access_control import AccessControlRepository
from price_track.schemas.cases import CreateCase
from price_track.security.case_permissions import PRICING_CASE_CREATE, TECH_COE_ASSIGNMENT_ROLE
from price_track.security.dependencies import Principal, authenticated_principal, require_permission
from price_track.services.case_access import CaseAccessContext, CaseAccessService
from price_track.services.cases import CaseService
from tests.unit.test_access_control_repository import CaptureSession
from tests.unit.test_case_access import FakeAccessControl, FakeAssignments


class OpportunitySource:
    def __init__(self, *, exists=True, opportunity=None, user_active=True, active_user=None):
        self.exists = exists
        self.opportunity = opportunity or {
            'opportunity_id': '006TEST',
            'proposal_number': 'PROP',
            'name': 'Fictional',
            'stage': 'Discovery',
            'owner_id': None,
        }
        self.user_active = user_active
        self.active_user = active_user

    def get(self, opportunity_id):
        if not self.exists:
            raise HTTPException(404, 'Opportunity not found')
        return {**self.opportunity, 'opportunity_id': opportunity_id}

    def user_exists(self, user_id):
        if self.active_user is not None:
            return str(user_id).lower() == str(self.active_user).lower()
        return self.user_active


class CaseRepoStub:
    def __init__(self):
        self.by_opp = None
        self.inserted_case = None
        self.inserted_draft = None

    def by_opportunity(self, opportunity_id):
        return self.by_opp

    def insert_case(self, row):
        self.inserted_case = row

    def insert_draft(self, row):
        self.inserted_draft = row


def _payload(opportunity_id='006TEST'):
    return CreateCase(
        opportunity_id=opportunity_id,
        currency_code='USD',
        hours_per_month=160,
        bench_loading_pct=0.05,
    )


def test_require_permission_grants_when_access_control_positive():
    user = uuid4()
    session = CaptureSession(1)
    principal = require_permission(PRICING_CASE_CREATE)(
        Principal(user, frozenset()),
        session,
    )
    assert principal.user_id == user
    assert session.params['perm'] == PRICING_CASE_CREATE


def test_require_permission_denies_without_grant():
    user = uuid4()
    session = CaptureSession(0)
    with pytest.raises(HTTPException) as err:
        require_permission(PRICING_CASE_CREATE)(Principal(user, frozenset()), session)
    assert err.value.status_code == 403


def test_authenticated_inactive_user_rejected():
    user = uuid4()

    @contextmanager
    def price_sessions():
        yield CaptureSession(0)

    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                settings=SimpleNamespace(),
                databases=SimpleNamespace(price_sessions=price_sessions),
            ),
        ),
    )
    claims = {'sub': str(user), 'email': 'inactive@example.invalid'}
    with patch('price_track.security.dependencies.session_claims', return_value=claims):
        with pytest.raises(HTTPException) as err:
            authenticated_principal(request)
    assert err.value.status_code == 401


def test_case_service_rejects_missing_source_user():
    principal = Principal(uuid4(), frozenset())
    service = CaseService(session=None, source=OpportunitySource(user_active=False))
    with pytest.raises(HTTPException) as err:
        service.create(_payload(), principal)
    assert err.value.status_code == 403


def test_case_service_rejects_unknown_opportunity():
    principal = Principal(uuid4(), frozenset())
    service = CaseService(session=None, source=OpportunitySource(exists=False))
    with pytest.raises(HTTPException) as err:
        service.create(_payload(), principal)
    assert err.value.status_code == 404


def test_case_service_rejects_duplicate_opportunity():
    principal = Principal(uuid4(), frozenset())
    service = CaseService(session=None, source=OpportunitySource())
    repo = CaseRepoStub()
    repo.by_opp = {'opportunity_id': '006TEST'}

    @contextmanager
    def noop_tx(session):
        yield session

    with (
        patch('price_track.services.cases.CaseRepository', return_value=repo),
        patch('price_track.services.cases.price_transaction', noop_tx),
    ):
        with pytest.raises(HTTPException) as err:
            service.create(_payload(), principal)
        assert err.value.status_code == 409


def test_tech_coe_assignment_does_not_imply_pricing_create():
    case = uuid4()
    assignee = uuid4()
    rows = {
        (str(case).lower(), str(assignee).lower()): [{'assignment_role': TECH_COE_ASSIGNMENT_ROLE}],
    }
    access = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=assignee),
        assignments=FakeAssignments(rows),
        access_control=FakeAccessControl(),
    )
    assert access.access_control.user_has_permission(assignee, PRICING_CASE_CREATE) is False
    context = CaseAccessContext(case_id=case, created_by=uuid4(), draft_id=uuid4(), draft_status='Editable')
    access.authorize(context, write=True)


def test_permission_query_contract_for_pricing_create():
    repo = AccessControlRepository(CaptureSession(0))
    assert not repo.user_has_permission(uuid4(), PRICING_CASE_CREATE)