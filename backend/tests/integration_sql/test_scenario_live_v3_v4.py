"""Step 6F V3/V4: explicitly opted-in, rollback-contained SQL Server acceptance.

The test owns a new Pricing Case inside an OUTER transaction. All service commits
are savepoints, and the outer transaction is always rolled back. No production use.
This validates real SQL persistence and stale/rollback behavior, but NOT
simultaneous connections or deadlock freedom (V4 concurrency remains pending).
"""
import os
from decimal import Decimal as D
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.repositories.resources import ResourceRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.schemas.scenarios import ScenarioCreate, ScenarioSave
from price_track.services.scenarios import ScenarioService

pytestmark = pytest.mark.integration_sql

REQUIRED = {
    'RUN_SCENARIO_TRANSACTION_TESTS': '1',
    'SCENARIO_TEST_WRITES_APPROVED': 'YES',
    'SCENARIO_TEST_ISOLATION_APPROVED': 'YES',
}


@pytest.fixture
def sandbox_case():
    for key, expected in REQUIRED.items():
        if os.getenv(key) != expected:
            pytest.skip(f'Live SQL test disabled: {key} must be {expected}')
    cfg = get_settings()
    assert cfg.app_env == 'development'
    assert cfg.price_track_database == 'PriceTrack_Dev'
    assert cfg.project_track_database == 'sandbox_project-track'
    assert cfg.sql_server_host.lower() in ('localhost', '127.0.0.1', '.', '(local)')
    db = create_connections(cfg)
    try:
        with db.price_engine.connect() as conn:
            assert conn.scalar(text('SELECT DB_NAME()')) == 'PriceTrack_Dev'
            assert conn.scalar(text("SELECT COL_LENGTH('pt.pricing_scenario','snapshot_contract_version')")) is not None
            conn.rollback()  # End SQLAlchemy autobegin before conn.begin().
            # A real principal must exist in the approved synthetic Project Track source.
            with db.project_engine.connect() as project:
                assert project.scalar(text('SELECT DB_NAME()')) == 'sandbox_project-track'
                actor = project.scalar(text("SELECT TOP 1 id FROM dbo.auth_users WHERE status='active' AND email LIKE 'pt-sandbox-user-%@example.invalid' ORDER BY id"))
            if actor is None:
                pytest.skip('No approved synthetic identity; no SQL writes performed')
            actor = UUID(str(actor))
            case_id, draft_id, resource_id = (str(uuid4()) for _ in range(3))
            opportunity_id = 'V3F' + uuid4().hex[:20]
            outer = conn.begin()
            try:
                # Service-owned session.begin() uses SAVEPOINT, not outer commit.
                with Session(bind=conn, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
                    session.execute(text('INSERT INTO pt.pricing_case (case_id,opportunity_id,proposal_number,case_status,created_by,created_at) VALUES (:c,:o,NULL,\'Draft\',:u,SYSUTCDATETIME())'), {'c':case_id,'o':opportunity_id,'u':str(actor)})
                    session.execute(text("INSERT INTO pt.working_draft (draft_id,case_id,draft_status,currency_code,hours_per_month,bench_loading_pct,discount_pct,calculation_revision,updated_at) VALUES (:d,:c,'Editable','USD',160,0.05,0,'V3_TEST_REVISION_1',SYSUTCDATETIME())"), {'d':draft_id,'c':case_id})
                    row = dict(draft_resource_id=resource_id,draft_id=draft_id,delivery_side='Onshore',role_ref='V3 Synthetic Engineer',experience_snapshot='Senior',location_type='Onshore',people=D('2'),months=D('6'),billability_pct=D('0.8'),unused_capacity_covered=False,original_cost_rate=D('40'),original_price_rate=D('80'),effective_cost_rate=D('50'),effective_price_rate=D('100'),rate_source_ref='v3-synthetic',rate_currency='USD',notes='V3 isolated fixture')
                    ResourceRepository(session).insert(row)
                    session.commit()  # releases savepoint only
                    yield session, SimpleNamespace(user_id=actor, roles=frozenset()), case_id, draft_id, resource_id
            finally:
                if outer.is_active:
                    outer.rollback()  # removes ALL fixture records, including audit/scenario children
            with db.price_engine.connect() as check:
                assert check.scalar(text('SELECT COUNT_BIG(*) FROM pt.pricing_case WHERE case_id=:c'), {'c':case_id}) == 0
                assert check.scalar(text('SELECT COUNT_BIG(*) FROM pt.pricing_scenario WHERE case_id=:c'), {'c':case_id}) == 0
    finally:
        db.dispose()


def _people(session, resource_id):
    value = session.scalar(text('SELECT people FROM pt.draft_resource WHERE draft_resource_id=:r'), {'r':resource_id})
    session.rollback()  # close the read-only savepoint before the next service transaction
    return value


def _create_and_save(session, principal, case_id, resource_id):
    svc = ScenarioService(session, principal)
    created = svc.create(case_id, ScenarioCreate(scenario_name='V3 isolated alternative', resource_overrides={UUID(resource_id): {'people': D('3')}}))
    assert _people(session, resource_id) == D('2'), 'Create changed Current Draft'
    saved = svc.save(case_id, created['scenario_id'], ScenarioSave(
        scenario_name='V3 saved alternative', expected_revision=created['revision'],
        resources=created['resources'], additional_costs=created['additional_costs'],
    ))
    assert _people(session, resource_id) == D('2'), 'Save changed Current Draft'
    return svc, saved


def test_v3_create_save_compare_apply_rollback_container(sandbox_case):
    session, principal, case_id, draft_id, resource_id = sandbox_case
    svc, saved = _create_and_save(session, principal, case_id, resource_id)
    comparison = svc.compare(case_id, 'current', str(saved['scenario_id']))
    assert comparison['resources'], 'Comparison did not return resource differences'
    assert _people(session, resource_id) == D('2'), 'Compare changed Current Draft'
    result = svc.apply(case_id, saved['scenario_id'], saved['revision'])
    assert result['status'] == 'applied'
    assert _people(session, resource_id) == D('3')
    assert str(session.scalar(text('SELECT applied_scenario_id FROM pt.working_draft WHERE draft_id=:d'), {'d':draft_id})).lower() == str(saved['scenario_id']).lower()


def test_v4_stale_apply_and_injected_audit_rollback(sandbox_case, monkeypatch):
    session, principal, case_id, draft_id, resource_id = sandbox_case
    svc, saved = _create_and_save(session, principal, case_id, resource_id)
    # Changing Current Draft without touching updated_at must still invalidate Apply.
    with session.begin():
        session.execute(text('UPDATE pt.draft_resource SET people=2.5 WHERE draft_id=:d AND draft_resource_id=:r'), {'d':draft_id,'r':resource_id})
    with pytest.raises(HTTPException) as stale:
        svc.apply(case_id, saved['scenario_id'], saved['revision'])
    assert stale.value.status_code == 409
    assert _people(session, resource_id) == D('2.5')
    # Restore original state to test failure after Apply writes but before commit.
    with session.begin():
        session.execute(text('UPDATE pt.draft_resource SET people=2 WHERE draft_id=:d AND draft_resource_id=:r'), {'d':draft_id,'r':resource_id})
    original_audit = ScenarioRepository.audit
    def fail_applied_audit(self, case, scenario, actor, kind):
        if kind == 'ScenarioApplied':
            raise RuntimeError('V4 injected failure before transaction commit')
        return original_audit(self, case, scenario, actor, kind)
    with monkeypatch.context() as patch:
        patch.setattr(ScenarioRepository, 'audit', fail_applied_audit)
        with pytest.raises(RuntimeError, match='V4 injected failure'):
            svc.apply(case_id, saved['scenario_id'], saved['revision'])
    assert _people(session, resource_id) == D('2')
    assert session.scalar(text('SELECT applied_scenario_id FROM pt.working_draft WHERE draft_id=:d'), {'d':draft_id}) is None
