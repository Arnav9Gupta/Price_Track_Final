"""Base Scenario capture on Save Draft — offline transaction fakes."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

POLICY_ROLLOUT_PATCH = 'price_track.policies.base_scenario_policy.get_rollout_boundary'
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.policies.base_scenario_policy import parse_rollout_utc
from price_track.repositories.cases import CaseRepository
from price_track.services.base_scenario_capture import try_capture_base_scenario, working_draft_input_complete
from price_track.services.drafts import DraftSaveService
from price_track.services.scenarios import ScenarioService, current_revision


class FakeCaseRepo:
    def __init__(self, created_at, created_by):
        self.created_at = created_at
        self.created_by = created_by
        self.case_id = None

    def get(self, case_id):
        return {
            'case_id': str(case_id),
            'created_at': self.created_at,
            'created_by': self.created_by,
        }


class FakeCaseRepository:
    """Avoid SQLAlchemy session usage inside DraftSaveService.save."""

    def __init__(self, _session, case_repo: FakeCaseRepo):
        self._case_repo = case_repo

    def get(self, case_id):
        return self._case_repo.get(case_id)


class FakeScenarioRepo:
    def __init__(self):
        self.case = str(uuid4())
        self.draft = str(uuid4())
        self.creator = uuid4()
        self.headers = []
        self.fail_insert = False
        self.state = self._state()
        self.contract = True

    def _resource(self):
        rid = str(uuid4())
        return dict(
            draft_resource_id=rid,
            draft_id=self.draft,
            delivery_side='Onshore',
            category_snapshot='Analytics',
            role_ref='Analyst',
            experience_snapshot='3-5 yrs',
            location_type='Remote',
            people=Decimal('2'),
            months=Decimal('6'),
            billability_pct=Decimal('0.8'),
            unused_capacity_covered=False,
            effective_cost_rate=Decimal('50'),
            effective_price_rate=Decimal('100'),
            original_cost_rate=Decimal('40'),
            original_price_rate=Decimal('80'),
            rate_source_ref='verified-example',
            rate_currency='USD',
            notes='notes',
        )

    def _state(self):
        catalog = [
            dict(
                cost_type_id=str(uuid4()),
                cost_code='PT5B_1',
                cost_item_name='Leadership Oversight',
                fixed_notes='note',
                display_order=1,
                active=True,
            ),
        ]
        return dict(
            draft=dict(
                draft_id=self.draft,
                case_id=self.case,
                draft_status='Editable',
                vertical='Example',
                currency_code='USD',
                hours_per_month=Decimal('160'),
                bench_loading_pct=Decimal('0.05'),
                discount_pct=None,
                calculation_revision='existing-revision',
                applied_scenario_id=None,
            ),
            resources=[self._resource()],
            costs=[],
            catalog=catalog,
        )

    def draft_save_contract(self):
        return self.contract

    def current_state(self, draft_id):
        assert str(draft_id) == self.draft
        return deepcopy(self.state)

    def save_draft(self, case, draft, actor, revision):
        self.state['draft']['saved_at'] = datetime.utcnow()
        self.state['draft']['saved_by'] = str(actor)
        self.state['draft']['saved_revision'] = revision
        return dict(
            saved_at=self.state['draft']['saved_at'],
            saved_by=actor,
            saved_revision=revision,
        )

    def base_scenario(self, case_id):
        for h in self.headers:
            if h['scenario_kind'] == 'Base' and h.get('deleted_at') is None:
                return h
        return None

    def insert(self, row, assumptions, resources, costs):
        if self.fail_insert:
            raise RuntimeError('injected insert failure')
        self.headers.append(dict(row, deleted_at=None))

    def audit(self, case_id, scenario_id, actor, kind):
        self.last_audit = (kind, str(scenario_id))


class Session:
    def __init__(self, repo):
        self.repo = repo

    def scalar(self, sql, params=None):
        text = str(sql)
        if 'pt.case_event' in text:
            return None
        if "OBJECT_ID(N'pt.master_cost_rate'" in text:
            return 1
        if 'COL_LENGTH' in text and 'master_cost_rate' in text:
            return 1
        if 'COUNT(*)' in text and 'master_cost_rate' in text:
            return 1
        if 'cost_per_hour' in text and 'master_cost_rate' in text:
            return Decimal(50)
        if 'price_per_hour' in text and 'master_cost_rate' in text:
            return Decimal(100)
        return None

    @contextmanager
    def begin(self):
        before = deepcopy((self.repo.state, self.repo.headers))
        try:
            yield
        except Exception:
            self.repo.state, self.repo.headers = before
            raise


class Scope:
    def __init__(self, repo, actor):
        self.repo = repo
        self.actor = actor

    def scope(self, case, write=False):
        if str(case) != self.repo.case:
            raise HTTPException(404, 'Case not found')
        if write and self.repo.state['draft']['draft_status'] != 'Editable':
            raise HTTPException(409, 'Draft not editable')
        return self.repo.draft


def draft_service(repo):
    actor = SimpleNamespace(user_id=repo.creator)
    return DraftSaveService(Session(repo), actor, repo, Scope(repo, actor))


ROLLOUT = parse_rollout_utc('2026-06-01T12:00:00Z')


def test_historical_case_not_eligible_for_capture():
    repo = FakeScenarioRepo()
    repo._case_repo = FakeCaseRepo(ROLLOUT - timedelta(days=1), repo.creator)
    state = repo.current_state(repo.draft)
    rev = current_revision(state)
    with patch(POLICY_ROLLOUT_PATCH, return_value=ROLLOUT):
        assert (
            try_capture_base_scenario(
                repo,
                repo._case_repo.get(repo.case),
                repo.case,
                repo.draft,
                state,
                rev,
                repo.creator,
            )
            is False
        )


def test_capture_disabled_when_rollout_missing():
    repo = FakeScenarioRepo()
    state = repo.current_state(repo.draft)
    rev = current_revision(state)
    fake_case = FakeCaseRepo(ROLLOUT, repo.creator)
    with patch(POLICY_ROLLOUT_PATCH, return_value=None):
        assert (
            try_capture_base_scenario(
                repo,
                fake_case.get(repo.case),
                repo.case,
                repo.draft,
                state,
                rev,
                repo.creator,
            )
            is False
        )
    assert repo.headers == []


def test_incomplete_draft_save_succeeds_without_base():
    repo = FakeScenarioRepo()
    repo.state['resources'] = []
    svc = draft_service(repo)
    fake_case = FakeCaseRepo(ROLLOUT, repo.creator)
    with (
        patch.object(CaseRepository, 'get', lambda self, cid: fake_case.get(cid)),
        patch(POLICY_ROLLOUT_PATCH, return_value=ROLLOUT),
    ):
        rev = current_revision(repo.current_state(repo.draft))
        out = svc.save(repo.case, rev)
        assert out['base_scenario_captured'] is False
        assert not any(h['scenario_kind'] == 'Base' for h in repo.headers)


def test_first_complete_save_creates_one_base():
    repo = FakeScenarioRepo()
    svc = draft_service(repo)
    fake_case = FakeCaseRepo(ROLLOUT, repo.creator)

    def case_repo_factory(session):
        return FakeCaseRepository(session, fake_case)

    with (
        patch('price_track.services.drafts.CaseRepository', side_effect=case_repo_factory),
        patch(POLICY_ROLLOUT_PATCH, return_value=ROLLOUT),
    ):
        rev = current_revision(repo.current_state(repo.draft))
        out = svc.save(repo.case, rev)
        assert out['base_scenario_captured'] is True
        bases = [h for h in repo.headers if h['scenario_kind'] == 'Base']
        assert len(bases) == 1
        assert bases[0]['scenario_name'] == 'Base Scenario'
        assert bases[0]['captured_draft_revision'] == rev


def test_repeated_save_does_not_duplicate_base():
    repo = FakeScenarioRepo()
    svc = draft_service(repo)
    fake_case = FakeCaseRepo(ROLLOUT, repo.creator)

    def case_repo_factory(session):
        return FakeCaseRepository(session, fake_case)

    with (
        patch('price_track.services.drafts.CaseRepository', side_effect=case_repo_factory),
        patch(POLICY_ROLLOUT_PATCH, return_value=ROLLOUT),
    ):
        rev = current_revision(repo.current_state(repo.draft))
        assert svc.save(repo.case, rev)['base_scenario_captured'] is True
        repo.state['draft']['hours_per_month'] = Decimal('168')
        rev2 = current_revision(repo.current_state(repo.draft))
        out = svc.save(repo.case, rev2)
        assert out['base_scenario_captured'] is False
        assert len([h for h in repo.headers if h['scenario_kind'] == 'Base']) == 1


def test_working_draft_input_complete_requires_rate_provenance():
    repo = FakeScenarioRepo()
    repo.state['resources'][0]['effective_price_rate'] = None
    ok, reasons = working_draft_input_complete(repo.state, repo.case)
    assert ok is False
    assert any('rate' in r.lower() for r in reasons)


def test_base_update_delete_apply_remain_protected():
    from tests.unit.test_scenario_behaviors import Store, create, svc

    s = Store()
    v = create(s)
    sid = v['scenario_id']
    s.headers[sid]['scenario_kind'] = 'Base'
    with pytest.raises(HTTPException):
        svc(s).delete(s.case, sid, v['revision'])
    applied = svc(s).apply(s.case, sid, v['revision'])
    assert applied['status'] == 'applied'