"""Opt-in, rollback-contained P2 SQL Server acceptance tests. Never run by default."""
import json
import os
from decimal import Decimal as D
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.repositories.resources import ResourceRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.repositories.versions import VersionRepository
from price_track.services.drafts import DraftSaveService
from price_track.services.scenarios import current_revision
from price_track.services.snapshots import SnapshotPreparationService

pytestmark = pytest.mark.integration_sql
OPT_IN = {'RUN_P2_SQL_TESTS': '1', 'P2_SQL_WRITES_APPROVED': 'YES',
          'P2_SQL_ROLLBACK_APPROVED': 'YES'}
TRIGGERS = {'TR_version_status_guard', 'TR_version_immutable_inputs',
    'TR_version_resource_immutable', 'TR_version_cost_immutable',
    'TR_version_provisional_result_guard', 'TR_approval_request_no_provisional',
    'TR_version_final_result_no_provisional'}


@pytest.fixture
def sandbox():
    for name, value in OPT_IN.items():
        if os.getenv(name) != value:
            pytest.skip(f'{name}={value} required before SQL writes')
    cfg = get_settings()
    if not (cfg.app_env == 'development' and cfg.price_track_database == 'PriceTrack_Dev'
            and cfg.sql_server_host.lower() in ('localhost', '127.0.0.1', '.', '(local)')):
        pytest.skip('Local PriceTrack_Dev connection required')
    db = create_connections(cfg)
    try:
        with db.price_engine.connect() as conn:
            if conn.scalar(text('SELECT DB_NAME()')) != 'PriceTrack_Dev':
                pytest.skip('Wrong SQL database')
            with Session(bind=conn, join_transaction_mode='create_savepoint') as probe:
                if not VersionRepository(probe).provisional_contract():
                    pytest.skip('P2 migration contract absent')
            enabled = set(conn.execute(text("SELECT name FROM sys.triggers WHERE is_disabled=0 AND name LIKE 'TR_version_%' OR is_disabled=0 AND name='TR_approval_request_no_provisional'")).scalars())
            if not TRIGGERS <= enabled:
                pytest.skip('P2 protection triggers are not all enabled')
            if conn.scalar(text("SELECT COUNT_BIG(*) FROM sys.indexes WHERE object_id=OBJECT_ID(N'pt.pricing_version') AND name='UX_version_source_revision' AND is_unique=1")) != 1:
                pytest.skip('P2 duplicate index absent')
            cost_type = conn.scalar(text("SELECT TOP 1 cost_type_id FROM pt.additional_cost_type WHERE active=1 AND cost_code='PT5B_1'"))
            if cost_type is None:
                pytest.skip('Synthetic committed cost type unavailable')
            conn.rollback()
            # Identity lookup is read-only; the synthetic actor must already exist.
            with db.project_engine.connect() as project:
                if project.scalar(text('SELECT DB_NAME()')) != 'sandbox_project-track':
                    pytest.skip('Synthetic identity database unavailable')
                actor = project.scalar(text("SELECT TOP 1 id FROM dbo.auth_users WHERE status='active' AND email LIKE 'pt-sandbox-user-%@example.invalid' ORDER BY id"))
            if actor is None:
                pytest.skip('Authorized synthetic identity unavailable')
            actor = UUID(str(actor))
            case_id, draft_id = str(uuid4()), str(uuid4())
            outer = conn.begin()
            try:
                with Session(bind=conn, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
                    session.execute(text("INSERT INTO pt.pricing_case (case_id,opportunity_id,proposal_number,case_status,created_by,created_at) VALUES (:c,:o,NULL,'Draft',:u,SYSUTCDATETIME())"),
                        {'c':case_id,'o':'P2-'+uuid4().hex[:20],'u':str(actor)})
                    session.execute(text("INSERT INTO pt.working_draft (draft_id,case_id,draft_status,currency_code,hours_per_month,bench_loading_pct,discount_pct,calculation_revision,updated_at) VALUES (:d,:c,'Editable','USD',160,0.05,0,'P2_SQL_TEST',SYSUTCDATETIME())"), {'d':draft_id,'c':case_id})
                    ids=[]
                    for side in ('Onshore','Offshore'):
                        rid=str(uuid4());ids.append(rid)
                        ResourceRepository(session).insert(dict(draft_resource_id=rid,draft_id=draft_id,
                            delivery_side=side,role_ref='P2 Synthetic Engineer',experience_snapshot='Senior',
                            location_type=side,people=D(2),months=D(6),billability_pct=D('.8'),
                            unused_capacity_covered=False,original_cost_rate=D(40),original_price_rate=D(80),
                            effective_cost_rate=D(50),effective_price_rate=D(100),
                            rate_source_ref='P2 synthetic rate card',rate_currency='USD',notes='P2 synthetic'))
                    session.execute(text('''INSERT INTO pt.draft_additional_cost
                        (draft_cost_id,draft_id,cost_type_id,committed_quantity,committed_unit_cost,
                         committed_months,committed_total_cost,saved_by,saved_at,updated_at)
                        VALUES (:id,:d,:t,2,10,1,20,:u,SYSUTCDATETIME(),SYSUTCDATETIME())'''),
                        {'id':str(uuid4()),'d':draft_id,'t':str(cost_type),'u':str(actor)})
                    session.commit()  # Releases a savepoint, never the outer transaction.
                    principal=SimpleNamespace(user_id=actor,roles=frozenset())
                    repo=ScenarioRepository(session)
                    revision=current_revision(repo.current_state(draft_id))
                    session.rollback()
                    DraftSaveService(session,principal).save(case_id,revision)
                    yield session,principal,case_id,draft_id,ids
            finally:
                if outer.is_active: outer.rollback()
            with db.price_engine.connect() as check:
                assert check.scalar(text('SELECT COUNT_BIG(*) FROM pt.pricing_case WHERE case_id=:c'),{'c':case_id})==0
                assert check.scalar(text('SELECT COUNT_BIG(*) FROM pt.pricing_version WHERE case_id=:c'),{'c':case_id})==0
    finally:
        db.dispose()


def capture(session,principal,case_id,draft_id,repository=None):
    svc=SnapshotPreparationService(session,principal,version_repository=repository)
    revision=current_revision(ScenarioRepository(session).current_state(draft_id))
    session.rollback()
    candidate=svc.prepare(case_id,revision)
    return svc.persist(candidate)


def test_p2_sql_01_provisional_snapshot_persistence(sandbox):
    session,principal,case_id,draft_id,ids=sandbox
    result=capture(session,principal,case_id,draft_id)
    version=result['version_id']
    h=session.execute(text('SELECT * FROM pt.pricing_version WHERE version_id=:v'),{'v':version}).mappings().one()
    assert h['version_status']=='Provisional' and str(h['source_draft_id']).lower()==draft_id
    assert h['captured_draft_revision']==result['captured_draft_revision']
    assert h['submitted_at'] is None and h['governance_version_id'] is None
    rows=session.execute(text('SELECT * FROM pt.version_resource WHERE version_id=:v'),{'v':version}).mappings().all()
    assert {r['delivery_side'] for r in rows}=={'Onshore','Offshore'}
    assert {str(r['source_draft_resource_id']).lower() for r in rows}==set(ids)
    assert all(r['original_cost_rate']==D(40) and r['effective_price_rate']==D(100) and r['rate_source_ref']=='P2 synthetic rate card' for r in rows)
    costs=session.execute(text('SELECT * FROM pt.version_additional_cost WHERE version_id=:v'),{'v':version}).mappings().all()
    assert len(costs)==1 and costs[0]['total_cost']==D(20) and costs[0]['quantity']==D(2)
    preview=session.execute(text('SELECT * FROM pt.version_provisional_result WHERE version_id=:v'),{'v':version}).mappings().one()
    assert preview['financial_status']=='Blocked' and json.loads(preview['blockers_json'])
    assert str(json.loads(preview['preview_json'])['projected_onshore_gm_pct']) == '0.35'
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.version_financial_result WHERE version_id=:v'),{'v':version})==0
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.approval_request WHERE version_id=:v'),{'v':version})==0


@pytest.mark.parametrize('sql', [
    "UPDATE pt.pricing_version SET currency_code='EUR' WHERE version_id=:v",
    "UPDATE pt.pricing_version SET version_status='Submitted' WHERE version_id=:v",
    "UPDATE pt.version_resource SET notes='changed' WHERE version_id=:v",
    "DELETE FROM pt.version_additional_cost WHERE version_id=:v",
])
def test_p2_sql_02_finalized_inputs_are_immutable(sandbox,sql):
    session,principal,case_id,draft_id,_=sandbox
    version=capture(session,principal,case_id,draft_id)['version_id']
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.version_resource WHERE version_id=:v'),{'v':version})==2
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.version_additional_cost WHERE version_id=:v'),{'v':version})==1
    with pytest.raises(Exception):
        session.execute(text(sql),{'v':version})
    # SQL Server THROW may doom the outer transaction. The fixture rolls it
    # back; each parameter uses a fresh synthetic case and transaction.


def test_p2_sql_03_child_failure_rolls_back(sandbox):
    session,principal,case_id,draft_id,_=sandbox
    class FailingVersions(VersionRepository):
        def execute(self,sql,params):
            if sql.startswith('INSERT INTO pt.version_additional_cost'):
                raise RuntimeError('injected child failure')
            return super().execute(sql,params)
    with pytest.raises(RuntimeError,match='injected child failure'):
        capture(session,principal,case_id,draft_id,FailingVersions(session))
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.pricing_version WHERE case_id=:c'),{'c':case_id})==0
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.version_resource WHERE version_id IN (SELECT version_id FROM pt.pricing_version WHERE case_id=:c)'),{'c':case_id})==0
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.version_additional_cost WHERE version_id IN (SELECT version_id FROM pt.pricing_version WHERE case_id=:c)'),{'c':case_id})==0
    assert session.scalar(text('SELECT COUNT_BIG(*) FROM pt.version_provisional_result WHERE version_id IN (SELECT version_id FROM pt.pricing_version WHERE case_id=:c)'),{'c':case_id})==0
