"""P2-T01 through T03: isolated provisional version persistence behavior."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
from decimal import Decimal as D
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.repositories.versions import VersionRepository
from price_track.services.scenarios import current_revision
from price_track.services.snapshots import SnapshotPreparationService, prepare_candidate


def fixture_state():
    case, draft, actor, cost_type = (str(uuid4()) for _ in range(4))
    state = dict(
        draft=dict(draft_id=draft, case_id=case, draft_status='Editable',
                   vertical='Services', currency_code='USD', hours_per_month=D(160),
                   bench_loading_pct=D('.05'), discount_pct=None,
                   calculation_revision='existing', applied_scenario_id=None),
        resources=[dict(draft_resource_id=str(uuid4()), draft_id=draft,
            delivery_side=side, role_ref=side+' Engineer', experience_snapshot='Senior',
            location_type=side, people=D(2), months=D(6), billability_pct=D('.8'),
            unused_capacity_covered=False, original_cost_rate=D(40),
            original_price_rate=D(80), effective_cost_rate=D(50),
            effective_price_rate=D(100), rate_source_ref=side+' rate card',
            rate_currency='USD', notes=side+' notes') for side in ('Onshore', 'Offshore')],
        costs=[dict(draft_cost_id=str(uuid4()), draft_id=draft, cost_type_id=cost_type,
                    staged_quantity=D(999), staged_unit_cost=D(999), staged_months=D(999),
                    committed_quantity=D(2), committed_unit_cost=D(10),
                    committed_months=D(1), committed_total_cost=D(20),
                    saved_by=actor, saved_at=datetime(2026, 1, 1))],
        catalog=[dict(cost_type_id=cost_type, cost_code='PT5B_1', active=True,
                      cost_item_name='Travel', fixed_notes='Approved travel', display_order=1)])
    state['draft'].update(saved_at=datetime(2026, 1, 2), saved_by=actor,
                          saved_revision=current_revision(state))
    return state


class OfflineSession:
    def __init__(self):
        self.rows = {}
        self.fail_table = None

    @contextmanager
    def begin(self):
        before = deepcopy(self.rows)
        try:
            yield self
        except Exception:
            self.rows = before
            raise

    def execute(self, statement, params):
        sql = str(statement)
        assert sql.startswith('INSERT INTO pt.'), sql
        table = sql.split('INSERT INTO pt.', 1)[1].split(' ', 1)[0]
        if self.fail_table == table:
            raise RuntimeError('injected version-child insert failure')
        self.rows.setdefault(table, []).append(deepcopy(params))


class OfflineVersions(VersionRepository):
    def __init__(self, session):
        super().__init__(session)
        self.migrated = True

    def provisional_contract(self):
        return self.migrated

    def lock_case(self, case_id):
        pass

    def case(self, case_id):
        return dict(opportunity_id='OP-1', proposal_number='P-1')

    def duplicate(self, draft_id, revision):
        return any(row['source_draft_id'] == draft_id and
                   row['captured_draft_revision'] == revision for row in
                   self.session.rows.get('pricing_version', []))

    def next_number(self, case_id):
        return 1 + max((row['version_number'] for row in
                        self.session.rows.get('pricing_version', [])
                        if row['case_id'] == case_id), default=0)

    def has_promoted_business_version(self, case_id):
        promoted = {'Submitted', 'Approved', 'Returned'}
        return any(
            row.get('case_id') == str(case_id)
            and row.get('version_status') in promoted
            for row in self.session.rows.get('pricing_version', [])
        )

    def allocate_capture_version_number(self, case_id):
        if self.has_promoted_business_version(case_id):
            return self.next_number(case_id)
        occupied = max(
            (row['version_number'] for row in self.session.rows.get('pricing_version', [])
             if row['case_id'] == str(case_id)),
            default=0,
        )
        return 1 if occupied == 0 else self.next_number(case_id)


def harness():
    state = fixture_state()
    actor = SimpleNamespace(user_id=uuid4())
    session = OfflineSession()
    versions = OfflineVersions(session)

    class Current:
        def current_state(self, draft_id):
            assert str(draft_id) == state['draft']['draft_id']
            return deepcopy(state)

    class Scope:
        def scope(self, case_id, write=False):
            assert str(case_id) == state['draft']['case_id']
            return state['draft']['draft_id']

    service = SnapshotPreparationService(session, actor, Current(), Scope(), versions)
    def candidate():
        return prepare_candidate(state, state['draft']['case_id'], actor.user_id,
                                 expected_revision=current_revision(state))
    return state, session, versions, service, candidate


def test_p2_t01_complete_provisional_capture():
    state, session, versions, service, candidate = harness()
    versions.migrated = False
    with pytest.raises(HTTPException) as blocked:
        service.persist(candidate())
    assert blocked.value.status_code == 409 and session.rows == {}
    versions.migrated = True
    captured = service.persist(candidate())
    header, = session.rows['pricing_version']
    resources = session.rows['version_resource']
    cost, = session.rows['version_additional_cost']
    financial, = session.rows['version_provisional_result']
    assert captured['version_status'] == header['version_status'] == 'Provisional'
    assert header['captured_draft_revision'] == state['draft']['saved_revision']
    assert header['hours_per_month'] == D(160)
    assert {row['delivery_side'] for row in resources} == {'Onshore', 'Offshore'}
    assert {row['source_draft_resource_id'] for row in resources} == {
        row['draft_resource_id'] for row in state['resources']}
    assert all(row['original_cost_rate'] == D(40) and
               row['effective_price_rate'] == D(100) and row['rate_source_ref']
               for row in resources)
    assert cost['total_cost'] == D(20) and cost['quantity'] == D(2)
    assert cost['cost_item_name_snapshot'] == 'Travel'
    assert 'staged_quantity' not in cost
    assert financial['financial_status'] == 'Blocked'
    preview = json.loads(financial['preview_json'])
    assert preview['status'] == 'blocked'
    assert preview['provisional_total_cost'] is not None
    assert str(preview['projected_onshore_gm_pct']) == '0.35'
    blockers = json.loads(financial['blockers_json'])
    assert isinstance(blockers, list)
    assert 'Final approved GM/quote methodology unavailable' not in blockers
    assert 'version_financial_result' not in session.rows
    assert 'submitted_at' not in header and 'governance_version_id' not in header


def test_p2_t02_immutable_stale_duplicate_and_numbering():
    state, session, _, service, candidate = harness()
    first = candidate()
    result = service.persist(first)
    saved_rows = deepcopy(session.rows)
    with pytest.raises(HTTPException) as duplicate:
        service.persist(first)
    assert duplicate.value.status_code == 409
    state['resources'][0]['effective_price_rate'] = D(125)
    with pytest.raises(HTTPException) as stale:
        service.persist(first)
    assert stale.value.status_code == 409
    assert session.rows == saved_rows
    state['draft']['saved_revision'] = current_revision(state)
    second = service.persist(candidate())
    assert (result['version_number'], second['version_number']) == (1, 2)
    assert session.rows['version_resource'][0]['effective_price_rate'] == D(100)
    assert session.rows['version_resource'][2]['effective_price_rate'] == D(125)


def test_p2_t03_child_failure_rolls_back_every_insert():
    _, session, _, service, candidate = harness()
    session.fail_table = 'version_additional_cost'
    with pytest.raises(RuntimeError, match='injected version-child insert failure'):
        service.persist(candidate())
    assert session.rows == {}
