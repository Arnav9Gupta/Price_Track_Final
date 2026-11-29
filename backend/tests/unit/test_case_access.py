"""Offline case-scoped authorization tests (deny-by-default)."""
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException

from price_track.services.case_access import CaseAccessContext, CaseAccessService


class FakeAssignments:
    def __init__(self, rows=None):
        self.rows = rows or {}

    def has_active_assignment(self, case_id, user_id):
        key = (str(case_id).lower(), str(user_id).lower())
        return key in self.rows

    def active_assignments(self, case_id, user_id):
        key = (str(case_id).lower(), str(user_id).lower())
        return self.rows.get(key, [])


class FakeAccessControl:
    def __init__(self, permissions=None):
        self.permissions = permissions or set()

    def user_has_permission(self, user_id, permission_key):
        return permission_key in self.permissions


def ctx(case=None, creator=None, draft_status='Editable'):
    case = case or uuid4()
    creator = creator or uuid4()
    return CaseAccessContext(
        case_id=case,
        created_by=creator,
        draft_id=uuid4(),
        draft_status=draft_status,
    )


def svc(user_id, assignments=None, permissions=None):
    principal = SimpleNamespace(user_id=user_id)
    return CaseAccessService(
        session=None,
        principal=principal,
        assignments=FakeAssignments(assignments),
        access_control=FakeAccessControl(permissions),
    )


def test_creator_read_and_write_allowed():
    user = uuid4()
    service = svc(user)
    context = ctx(creator=user)
    service.authorize(context, write=False)
    service.authorize(context, write=True)


def test_non_creator_denied_read_without_assignment():
    service = svc(uuid4())
    with pytest.raises(HTTPException) as err:
        service.authorize(ctx(), write=False)
    assert err.value.status_code == 403


def test_assignment_grants_read_not_write():
    case = uuid4()
    assignee = uuid4()
    creator = uuid4()
    rows = {(str(case).lower(), str(assignee).lower()): [{'assignment_role': 'Sales'}]}
    service = svc(assignee, assignments=rows)
    service.authorize(ctx(case=case, creator=creator), write=False)
    with pytest.raises(HTTPException) as err:
        service.authorize(ctx(case=case, creator=creator), write=True)
    assert err.value.status_code == 403


def test_global_read_permission_without_assignment():
    user = uuid4()
    service = svc(user, permissions={'pricing:case:read'})
    service.authorize(ctx(creator=uuid4()), write=False)


def test_global_write_permission_for_non_creator():
    user = uuid4()
    service = svc(user, permissions={'pricing:case:write'})
    service.authorize(ctx(creator=uuid4()), write=True)


def test_locked_draft_rejects_write_even_for_creator():
    user = uuid4()
    service = svc(user)
    with pytest.raises(HTTPException) as err:
        service.authorize(ctx(creator=user, draft_status='Locked'), write=True)
    assert err.value.status_code == 409


def test_resource_service_scope_integration():
    from price_track.services.resources import ResourceService

    actor = uuid4()
    creator = uuid4()
    case = uuid4()

    class Repo:
        def draft(self, case_id, write=False):
            return dict(
                draft_id=uuid4(),
                created_by=creator,
                draft_status='Editable',
            )

    assignee_rows = {(str(case).lower(), str(actor).lower()): [{}]}
    access = CaseAccessService(
        session=None,
        principal=SimpleNamespace(user_id=actor),
        assignments=FakeAssignments(assignee_rows),
        access_control=FakeAccessControl(),
    )
    resource = ResourceService(None, SimpleNamespace(user_id=actor), Repo(), case_access=access)
    assert resource.scope(case, write=False)
    with pytest.raises(HTTPException) as err:
        resource.scope(case, write=True)
    assert err.value.status_code == 403