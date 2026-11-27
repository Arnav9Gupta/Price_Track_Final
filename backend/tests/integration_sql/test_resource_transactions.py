"""Local SQL Server writes: three explicit confirmations required. Never auto-enable."""
import os
from uuid import UUID
from decimal import Decimal
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import text
from fastapi import HTTPException
from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.repositories.opportunities import OpportunityReader
from price_track.repositories.resources import ResourceRepository
from price_track.services.cases import CaseService
from price_track.services.resources import ResourceService
from price_track.schemas.cases import CreateCase
from price_track.schemas.resources import ResourceCreate, ResourcePatch, ResourceResponse
from price_track.security.dependencies import Principal

pytestmark=pytest.mark.integration_sql

@pytest.fixture
def fixture_case(request):
    for key,value in [('RUN_RESOURCE_TRANSACTION_TESTS','1'),('RESOURCE_TEST_WRITES_APPROVED','YES'),('RESOURCE_TEST_BACKUP_VERIFIED','YES')]:
        if os.getenv(key)!=value:pytest.skip(f'Live writes disabled: {key} confirmation required')
    settings=get_settings()
    assert settings.app_env=='development'
    assert settings.sql_server_host.lower() in ('localhost','127.0.0.1','.', '(local)')
    db=create_connections(settings);case=None;draft=None;ids=[]
    def snapshot():
        with db.price_engine.connect() as c:
            return {t:{str(value).lower() for value in c.execute(text(f'SELECT [{k}] FROM pt.[{t}]')).scalars().all()} for t,k in [('pricing_case','case_id'),('working_draft','draft_id'),('draft_resource','draft_resource_id')]}
    try:
        with db.price_engine.connect() as c:assert c.scalar(text('SELECT DB_NAME()'))=='PriceTrack_Dev'
        with db.project_engine.connect() as c:
            assert c.scalar(text('SELECT DB_NAME()'))=='sandbox_project-track'
        reader=OpportunityReader(db.project_sessions)
        with db.project_engine.connect() as c:
            users=c.execute(text("SELECT id FROM dbo.auth_users WHERE status='active' AND email LIKE 'pt-sandbox-user-%@example.invalid'")).scalars().all()
        if not users:pytest.skip('No active Step 5A synthetic user')
        principal=Principal(UUID(str(users[0])),frozenset({'pricing:create'}))
        baseline=snapshot();opportunity=None
        for row in reader.list(0,100):
            oid=row['opportunity_id']
            if not oid.startswith('006PT5A'):continue
            with db.price_engine.connect() as c:
                if not c.scalar(text('SELECT COUNT(*) FROM pt.pricing_case WHERE opportunity_id=:id'),{'id':oid}):opportunity=oid;break
        if opportunity is None:pytest.skip('No unused synthetic opportunity; no data changed')
        with db.price_sessions() as s:
            created=CaseService(s,reader).create(CreateCase(opportunity_id=opportunity,currency_code='USD',hours_per_month=160,bench_loading_pct=0),principal)
            case=str(created['case_id'])
        with db.price_engine.connect() as c:draft=str(c.scalar(text('SELECT draft_id FROM pt.working_draft WHERE case_id=:id'),{'id':case}))
        request.node.user_properties.append(('fixture_ids',{'case':case,'draft':draft,'resources':ids}))
        def call(operation,id=None,payload=None,repo_type=ResourceRepository):
            with db.price_sessions() as s:
                result=ResourceService(s,principal,repo_type(s)).mutate(case,operation,id,payload)
                if operation=='create':ids.append(str(result['draft_resource_id']))
                return result
        def read(id):
            with db.price_engine.connect() as c:
                r=c.execute(text('SELECT * FROM pt.draft_resource WHERE draft_id=:d AND draft_resource_id=:r'),{'d':draft,'r':str(id)}).mappings().first()
                return dict(r) if r else None
        yield call,read,case,draft,ids
    finally:
        if case:
            try:
                if not draft:
                    with db.price_engine.connect() as c:draft=str(c.scalar(text('SELECT draft_id FROM pt.working_draft WHERE case_id=:id'),{'id':case}))
                with db.price_engine.begin() as c:
                    assert c.scalar(text('SELECT DB_NAME()'))=='PriceTrack_Dev'
                    own=c.execute(text('SELECT opportunity_id,created_by FROM pt.pricing_case WITH (UPDLOCK,HOLDLOCK) WHERE case_id=:id'),{'id':case}).one()
                    assert own[0]==opportunity and str(own[1]).lower()==str(principal.user_id).lower()
                    assert case.lower() not in baseline['pricing_case'] and draft.lower() not in baseline['working_draft']
                    assert [str(x).lower() for x in c.execute(text('SELECT draft_id FROM pt.working_draft WHERE case_id=:id'),{'id':case}).scalars().all()]==[draft.lower()]
                    # Inspect every physical FK into the three fixture tables, including future dependencies.
                    foreign_keys = c.execute(text("SELECT OBJECT_SCHEMA_NAME(f.parent_object_id)+'.'+OBJECT_NAME(f.parent_object_id),COL_NAME(f.parent_object_id,f.parent_column_id),OBJECT_NAME(f.referenced_object_id),COL_NAME(f.referenced_object_id,f.referenced_column_id) FROM sys.foreign_key_columns f WHERE f.referenced_object_id IN (OBJECT_ID('pt.pricing_case'),OBJECT_ID('pt.working_draft'),OBJECT_ID('pt.draft_resource'))")).all()
                    for table,key,parent,ref in foreign_keys:
                        assert ref in ('case_id','draft_id','draft_resource_id')
                        if (table,key,parent) in [('pt.working_draft','case_id','pricing_case'),('pt.draft_resource','draft_id','working_draft')]:continue
                        targets=[case] if parent=='pricing_case' else [draft] if parent=='working_draft' else ids
                        schema,name=table.split('.')
                        for target in targets:
                            sql=f'SELECT COUNT(*) FROM [{schema.replace(chr(93),chr(93)*2)}].[{name.replace(chr(93),chr(93)*2)}] WHERE [{key.replace(chr(93),chr(93)*2)}]=:id'
                            assert c.scalar(text(sql),{'id':target})==0,'Unexpected FK children; cleanup refused'
                    actual={str(x).lower() for x in c.execute(text('SELECT draft_resource_id FROM pt.draft_resource WHERE draft_id=:id'),{'id':draft}).scalars().all()}
                    assert actual<={value.lower() for value in ids},'Uncaptured resources: cleanup refused'
                    for id in actual:c.execute(text('DELETE FROM pt.draft_resource WHERE draft_id=:d AND draft_resource_id=:r'),{'d':draft,'r':id})
                    c.execute(text('DELETE FROM pt.working_draft WHERE draft_id=:d AND case_id=:c'),{'d':draft,'c':case})
                    c.execute(text('DELETE FROM pt.pricing_case WHERE case_id=:id'),{'id':case})
                assert snapshot()==baseline,'Baseline identifier sets changed; inspect concurrent activity'
            except Exception as exc:
                raise RuntimeError(f'Cleanup review required: case={case}, draft={draft}, resources={ids}') from exc
            finally:db.dispose()
        else:db.dispose()

def payload(side='Onshore'):
    return ResourceCreate(delivery_side=side,role_ref='Senior Data Engineer' if side=='Onshore' else 'Data Engineer',people=2 if side=='Onshore' else 3,months=6,billability_pct='.8000',unused_capacity_covered=False,effective_cost_rate=50 if side=='Onshore' else 25,effective_price_rate=100 if side=='Onshore' else 60,rate_currency='USD')

def test_onshore(fixture_case):
    call,read,case,draft,ids=fixture_case;r=call('create',payload=payload());UUID(r['draft_resource_id']);stored=read(ids[-1])
    assert str(stored['draft_id'])==draft
    for key,value in payload().model_dump().items():assert stored[key]==value
    assert ResourceResponse(**stored).unused_capacity_pct==20

def test_offshore(fixture_case):
    call,read,case,draft,ids=fixture_case;call('create',payload=payload('Offshore'));r=read(ids[-1])
    assert r['delivery_side']=='Offshore' and str(r['draft_id'])==draft and r['people']==3

def test_update(fixture_case):
    call,read,_,_,ids=fixture_case;call('create',payload=payload());id=ids[-1];before=read(id)
    changes=ResourcePatch(people=4,months=9,billability_pct='.6',effective_cost_rate=55,effective_price_rate=110,unused_capacity_covered=True)
    call('update',id,changes);after=read(id)
    for k,v in changes.model_dump(exclude_unset=True).items():assert after[k]==v
    for k in set(before)-changes.model_fields_set:assert before[k]==after[k]
    assert ResourceResponse(**after).unused_capacity_pct==40

def test_delete(fixture_case):
    call,read,_,_,ids=fixture_case;call('create',payload=payload());first=ids[-1];call('create',payload=payload('Offshore'));other=read(ids[-1]);call('delete',first)
    assert read(first) is None and read(ids[-1])==other
    call('create',payload=payload()) # Draft still usable.

def test_rollback(fixture_case):
    call,read,_,_,ids=fixture_case;call('create',payload=payload());id=ids[-1];before=read(id)
    class FailTouch(ResourceRepository):
        def touch(self,draft):raise RuntimeError('injected after update')
    with pytest.raises(RuntimeError,match='injected'):call('update',id,ResourcePatch(people=7),FailTouch)
    assert read(id)==before

def test_concurrent_updates(fixture_case):
    call,read,_,_,ids=fixture_case;call('create',payload=payload());id=ids[-1];barrier=Barrier(2)
    def worker(n):
        barrier.wait(timeout=15)
        try:call('update',id,ResourcePatch(people=n,months=n));return 200
        except HTTPException as exc:return exc.status_code
    with ThreadPoolExecutor(2) as pool:
        futures=[pool.submit(worker,n) for n in (4,7)];results=[f.result(timeout=60) for f in futures]
    assert 200 in results and all(r in (200,409) for r in results),results
    row=read(id);assert (row['people'],row['months']) in ((4,4),(7,7))
    # Serialization validates atomic updates, not optimistic conflict detection or lost-update prevention.
