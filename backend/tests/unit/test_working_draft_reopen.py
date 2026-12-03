from contextlib import contextmanager
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException

@contextmanager
def _null_tx(session):
    yield session


import price_track.services.working_draft_revise as working_draft_revise

from price_track.services.working_draft_revise import WorkingDraftReviseService, _approval_blocks_reopen

working_draft_revise.price_transaction = _null_tx


class _Session:
    @contextmanager
    def begin(self):
        yield


class _Cases:
    def __init__(self, status):
        self.status = status

    def get(self, _case_id):
        return {'case_status': self.status}


class _Approvals:
    def __init__(self, status):
        self.status = status

    def latest_request_status(self, _case_id):
        return self.status


class _Repo:
    def lock_draft(self, _draft_id):
        return None

    def reopen_locked_draft(self, _case_id, _draft_id):
        return {'draft_status': 'Editable'}

    def current_state(self, draft_id):
        return {
            'draft': {
                'draft_id': str(draft_id),
                'case_id': str(uuid4()),
                'draft_status': 'Editable',
                'vertical': None,
                'currency_code': 'USD',
                'hours_per_month': Decimal(160),
                'bench_loading_pct': Decimal('0.05'),
                'discount_pct': None,
                'calculation_revision': 't',
                'applied_scenario_id': None,
            },
            'resources': [],
            'costs': [],
            'catalog': [],
        }


class _ScopeRepo:
    def __init__(self, draft_row):
        self.draft_row = draft_row

    def draft(self, _case_id, write=False):
        return dict(self.draft_row)


class _Access:
    def authorize(self, *_args, **_kwargs):
        return None

    def can_reopen_locked_draft(self, _ctx):
        return True

    def can_write_resources(self, ctx):
        return ctx.draft_status == 'Editable'

    def can_write_effective_rates(self, ctx):
        return ctx.draft_status == 'Editable'


class _Scope:
    def __init__(self, draft_row):
        self.repo = _ScopeRepo(draft_row)
        self.case_access = _Access()


def _service(case_status='In Progress', approval='ChangesRequested', draft_status='Locked'):
    case = uuid4()
    creator = uuid4()
    draft_id = uuid4()
    draft_row = {'draft_id': draft_id, 'draft_status': draft_status, 'created_by': creator}
    scope = _Scope(draft_row)
    repo = _Repo()
    return WorkingDraftReviseService(
        _Session(),
        type('P', (), {'user_id': creator})(),
        repository=repo,
        scope_service=scope,
        approvals=_Approvals(approval),
        cases=_Cases(case_status),
    ), case, draft_id, draft_row


def test_approval_blocks_reopen():
    assert _approval_blocks_reopen('In Progress', 'Pending') is True
    assert _approval_blocks_reopen('Rework Required', 'Pending') is False
    assert _approval_blocks_reopen('In Progress', 'ChangesRequested') is False


def test_reopen_policy_denies_approved_case():
    svc, case, _draft, draft_row = _service(case_status='Approved')
    permitted, reason = svc.reopen_policy(case, draft_row)
    assert permitted is False
    assert 'Approved' in (reason or '')


def test_reopen_policy_blocks_implicit_rework_reopen():
    svc, case, _draft, draft_row = _service(case_status='Rework Required', approval='ChangesRequested')
    permitted, reason = svc.reopen_policy(case, draft_row)
    assert permitted is False
    assert 'explicit' in (reason or '').casefold()


def test_reopen_idempotent_when_editable():
    svc, case, draft_id, draft_row = _service(draft_status='Editable')
    svc.scope.repo.draft_row = draft_row
    result = svc.reopen(case)
    assert result['revised'] is False
    assert result['draft_status'] == 'Editable'


def test_reopen_locked_success():
    svc, case, _draft_id, draft_row = _service()
    svc.scope.repo.draft_row = draft_row
    result = svc.reopen(case)
    assert result['revised'] is True
    assert result['draft_status'] == 'Editable'
    assert result['resources_writable'] is True


def test_reopen_denied_without_write():
    svc, case, _draft, draft_row = _service()
    svc.scope.case_access.can_reopen_locked_draft = lambda _ctx: False  # type: ignore[method-assign]
    permitted, reason = svc.reopen_policy(case, draft_row)
    assert permitted is False
    with pytest.raises(HTTPException) as err:
        svc.reopen(case)
    assert err.value.status_code == 409


def test_reopen_pending_blocks_in_progress():
    svc, case, _draft, draft_row = _service(case_status='In Progress', approval='Pending')
    permitted, reason = svc.reopen_policy(case, draft_row)
    assert permitted is False
    assert reason and 'pending' in reason.lower()