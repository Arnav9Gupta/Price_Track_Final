"""Eight scenario behavior categories. Memory transactions do not certify SQL Server locking."""
from copy import deepcopy
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal as D
from uuid import uuid4
from threading import RLock, Barrier
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from price_track.schemas.scenarios import ScenarioCreate, ScenarioCost, ScenarioSave, ScenarioLine
from price_track.services.scenarios import ScenarioService, current_revision, revision
from price_track.calculations.saved_additional_costs import APPROVED_COST_CODES
from price_track.uuid_canonical import coerce_uuid, uuid_key

class Store:
    def __init__(self):
        self.lock=RLock();self.headers={};self.lines={};self.costs={};self.assumptions={};self.events=[];self.fail=False
        self.actor=uuid4();self.case=uuid4();self.draft=uuid4()
        self.unrelated_resources=[{'draft_resource_id':str(uuid4()),'people':D(20)}]
        self.state=dict(draft=dict(draft_id=str(self.draft),case_id=str(self.case),draft_status='Editable',vertical='Example',
            hours_per_month=D(160),bench_loading_pct=D('.05'),discount_pct=None,currency_code='USD',calculation_revision='existing-revision',applied_scenario_id=None),
            resources=[dict(draft_resource_id=str(uuid4()),draft_id=str(self.draft),delivery_side='Onshore',category_snapshot='Analytics',role_ref='Analyst',people=D(2),months=D(6),billability_pct=D('.8'),unused_capacity_covered=False,effective_cost_rate=D(50),effective_price_rate=D(100),original_cost_rate=D(40),original_price_rate=D(80),rate_source_ref='verified-example-source',experience_snapshot='3-5 yrs',location_type='Onshore',notes='Preserved source notes',rate_currency='USD')],
            costs=[],catalog=[dict(cost_type_id=str(uuid4()),cost_code='PT5B_'+str(i),active=True,cost_item_name='Example '+str(i),fixed_notes='Fixed notes',display_order=i) for i in (1,2,5)])
        for i,t in enumerate(self.state['catalog']):
            self.state['costs'].append(dict(draft_cost_id=str(uuid4()),draft_id=str(self.draft),cost_type_id=t['cost_type_id'],
                staged_quantity=D(9),staged_unit_cost=D(99),staged_months=D(8),
                committed_quantity=D(2) if i!=1 else None,committed_unit_cost=D(10) if i!=1 else None,
                committed_months=D(1) if i!=1 else None,committed_total_cost=D(20) if i!=1 else None,
                saved_by=str(self.actor) if i!=1 else None,saved_at=datetime(2026,1,1) if i!=1 else None,updated_at=None))
    @property
    def input(self):return self.state['resources']

class Session:
    def __init__(self,store):self.store=store
    def scalar(self,sql,params=None):
        text=str(sql)
        if 'OBJECT_ID' in text or 'COL_LENGTH' in text:return 1
        if 'COUNT(*)' in text:return 1
        if 'cost_per_hour' in text:
            if params and params.get('side')=='Offshore' and params.get('role')=='Lead Analyst' and params.get('exp')=='6-9 yrs':
                return D(20)
            return D(50)
        if 'price_per_hour' in text:
            if params and params.get('side')=='Offshore' and params.get('role')=='Lead Analyst' and params.get('exp')=='6-9 yrs':
                return D(50)
            return D(100)
        return None
    @contextmanager
    def begin(self):
        s=self.store
        with s.lock:
            before=deepcopy((s.headers,s.lines,s.costs,s.assumptions,s.events,s.state,s.unrelated_resources))
            try:yield
            except Exception:
                s.headers,s.lines,s.costs,s.assumptions,s.events,s.state,s.unrelated_resources=before
                raise

class Scope:
    def __init__(self,s,actor):self.s=s;self.actor=actor
    def scope(self,case,write=False):
        if str(case)!=str(self.s.case):raise HTTPException(404,'case missing')
        if self.actor.user_id!=self.s.actor:raise HTTPException(403,'not owner')
        if write and self.s.state['draft']['draft_status']!='Editable':raise HTTPException(409,'locked')
        return self.s.draft

class Repo:
    def __init__(self,s):self.s=s
    def lock_draft(self,d):pass # Serialization comes from test Session, not SQL Server.
    def current_state(self,d):return deepcopy(self.s.state)
    def header(self,c,id):
        r=self.s.headers.get(str(id))
        return deepcopy(r) if r and str(r['case_id'])==str(c) and r.get('deleted_at') is None else None
    def headers(self,c):return [deepcopy(r) for r in self.s.headers.values() if str(r['case_id'])==str(c) and r.get('deleted_at') is None]
    def resources(self,id):return deepcopy(self.s.lines[str(id)])
    def costs(self,id):return deepcopy(self.s.costs[str(id)])
    def result(self,id):return deepcopy(self.s.assumptions.get(str(id)))
    def modified(self,case,id):
        return datetime(2026,1,1) if any(str(row[1])==str(id) and row[3]!='ScenarioApplied' for row in self.s.events) else None
    def allowed_costs(self):
        return {coerce_uuid(r['cost_type_id']) for r in self.s.state['catalog'] if r['active'] and r['cost_code'] in APPROVED_COST_CODES}
    def financial_snapshot_columns_ok(self):return False
    def upsert_financial_snapshot(self,scenario_id,snapshot):return None
    def insert(self,row,a,r,c):
        self.s.headers[row['scenario_id']]=dict(row,deleted_at=None)
        self.s.lines[row['scenario_id']]=deepcopy(r);self.s.costs[row['scenario_id']]=deepcopy(c)
        self.s.assumptions[row['scenario_id']]=deepcopy(a)
    def replace(self,case,id,name,f,r,c):
        self.s.headers[str(id)].update(scenario_name=name,input_fingerprint=f)
        self.s.lines[str(id)]=deepcopy(r);self.s.costs[str(id)]=deepcopy(c)
    def audit(self,*args):
        if self.s.fail:raise RuntimeError('injected audit failure after writes')
        self.s.events.append(args)
    def applied(self,id):return str(self.s.state['draft']['applied_scenario_id'])==str(id)
    def soft_delete(self,case,id):self.s.headers[str(id)]['deleted_at']=datetime.now()
    def apply_resources(self,draft,existing,rows):self.s.state['resources']=deepcopy(rows)
    def apply_costs(self,draft,existing,costs,eligible,actor):
        eligible_ids={coerce_uuid(x) for x in eligible}
        chosen={uuid_key(r['cost_type_id']):r for r in costs}
        for old in self.s.state['costs']:
            if coerce_uuid(old['cost_type_id']) not in eligible_ids:continue
            selected=chosen.pop(uuid_key(old['cost_type_id']),None)
            for key in ('quantity','unit_cost','months'):old['committed_'+key]=selected[key] if selected else None
            old['committed_total_cost']=selected['total'] if selected else None
            old['saved_by']=str(actor) if selected else None;old['saved_at']=datetime(2026,1,2) if selected else None
        for _key,row in chosen.items():
            self.s.state['costs'].append(dict(draft_cost_id=str(uuid4()),draft_id=str(draft),cost_type_id=row['cost_type_id'],
                staged_quantity=None,staged_unit_cost=None,staged_months=None,
                committed_quantity=row['quantity'],committed_unit_cost=row['unit_cost'],committed_months=row['months'],
                committed_total_cost=row['total'],saved_by=str(actor),saved_at=datetime(2026,1,2),updated_at=None))
    def mark_applied(self,draft,scenario):self.s.state['draft']['applied_scenario_id']=str(scenario)
    def draft_save_contract(self):return True
    def save_draft(self,case_id,draft_id,actor,revision):
        self.s.state['draft']['saved_revision']=revision;self.s.state['draft']['saved_by']=str(actor)
        return dict(saved_revision=revision,saved_by=str(actor),saved_at=datetime(2026,1,2))
    def apply_draft_assumptions(self,draft_id,assumptions):
        for key,value in assumptions.items():
            if key in self.s.state['draft']:self.s.state['draft'][key]=value

class _AllowCostsGuard:
    """In-memory scenario tests have no SQL financial grants."""

    def can_view_costs(self):  # noqa: D401
        return True

    def apply_scenario_detail(self, detail):
        return detail


def svc(s,actor=None):
    principal=SimpleNamespace(user_id=actor or s.actor, email='scenario-behaviors@test.local')
    service=ScenarioService(Session(s),principal,Repo(s),Scope(s,principal))
    service._financial_guard=lambda: _AllowCostsGuard()
    return service

def create(s,name='Alternative',overrides=None):
    return svc(s).create(s.case,ScenarioCreate(scenario_name=name,resource_overrides=overrides or {}))

def create_staging(s,name='Staged',*,people=3,remove_second=False,extra_offshore=False):
    rev=current_revision(s.state)
    lines=[ScenarioLine.model_validate({**{k:s.input[0][k] for k in s.input[0] if k not in ('draft_resource_id','draft_id')},
        'scenario_resource_id':uuid4(),'source_draft_resource_id':s.input[0]['draft_resource_id']})]
    if len(s.input)>1 and not remove_second:
        lines.append(ScenarioLine.model_validate({**{k:s.input[1][k] for k in s.input[1] if k not in ('draft_resource_id','draft_id')},
            'scenario_resource_id':uuid4(),'source_draft_resource_id':s.input[1]['draft_resource_id']}))
    if extra_offshore:
        lines.append(ScenarioLine(delivery_side='Offshore',category_snapshot='Data Engineering',role_ref='Lead Analyst',
            experience_snapshot='6-9 yrs',people=1,months=2,billability_pct=D('.5'),unused_capacity_covered=True,
            effective_cost_rate=20,effective_price_rate=50,rate_currency='USD',scenario_resource_id=uuid4()))
    if people!=2:
        lines[0]=lines[0].model_copy(update={'people':D(people)})
    costs=[ScenarioCost(cost_type_id=s.state['costs'][0]['cost_type_id'],quantity=D(2),unit_cost=D(10),months=D(1))]
    return svc(s).create(s.case,ScenarioCreate(scenario_name=name,expected_draft_revision=rev,resources=lines,additional_costs=costs))

def save_body(view,people=3):
    rows=deepcopy(view['resources']);rows[0]['people']=D(people)
    return ScenarioSave(scenario_name=view['scenario_name'],expected_revision=view['revision'],resources=rows,additional_costs=deepcopy(view['additional_costs']))

# TC-6F-01
def test_creation_isolation_and_lossless_capture_guard():
    s=Store();s.input[0]['notes']='  exact persisted text  ';s.input[0]['rate_source_ref']=' source provenance '
    before=deepcopy(s.state);v=create(s)
    assert s.state==before and v['snapshot_contract_version']==1 and not v['stale']
    assert v['captured_draft_revision']==current_revision(s.state)
    line=v['resources'][0]
    for k,val in s.input[0].items():
        if k not in ('draft_resource_id','draft_id'):assert line[k]==val
    assert line['source_draft_resource_id']==s.input[0]['draft_resource_id']
    assert len(v['additional_costs'])==1 # staged-only approved cost excluded; unrelated fifth category untouched
    with pytest.raises(HTTPException) as exc:create(s,'Duplicate')
    assert exc.value.status_code==409
    # Actual repository SQL must carry all migration fields; no live execution.
    from price_track.repositories.scenarios import ScenarioRepository
    class Recorder:
        def __init__(self):self.sql=[]
        def execute(self,statement,params):self.sql.append(str(statement))
    recorder=Recorder();repo=ScenarioRepository(recorder)
    repo.insert(s.headers[v['scenario_id']],s.assumptions[v['scenario_id']],v['resources'],v['additional_costs'])
    sql=' '.join(recorder.sql)
    for field in ('captured_draft_revision','snapshot_contract_version','hours_per_month','source_draft_resource_id','original_cost_rate','original_price_rate','rate_source_ref','experience_snapshot','location_type','notes','rate_currency'):assert field in sql

# TC-6F-02
def test_save_never_applies():
    s=Store();v=create(s);before=deepcopy(s.state)
    body=save_body(v);body.additional_costs=[]
    saved=svc(s).save(s.case,v['scenario_id'],body)
    assert saved['resources'][0]['people']==3 and s.state==before
    assert saved['additional_costs']==[] and v['additional_costs']
    # Existing fields omitted by older clients must not erase baseline or metadata.
    body=save_body(saved,4)
    for field in ('original_cost_rate','original_price_rate','rate_source_ref','source_draft_resource_id','notes','experience_snapshot','rate_currency','location_type'):
        body.resources[0].__pydantic_fields_set__.discard(field)
    again=svc(s).save(s.case,v['scenario_id'],body)
    assert again['resources'][0]['notes']==v['resources'][0]['notes']
    # Explicit original-rate edits are forbidden rather than hidden as effective overrides.
    bad=save_body(again);bad.resources[0].original_cost_rate=D(999)
    bad.resources[0].__pydantic_fields_set__.add('original_cost_rate')
    with pytest.raises(HTTPException):svc(s).save(s.case,v['scenario_id'],bad)
    assert s.state==before

# TC-6F-03
def test_explicit_apply_fidelity_cost_isolation_and_staleness():
    s=Store();second=deepcopy(s.input[0]);second['draft_resource_id']=str(uuid4());s.input.append(second)
    v=create(s);body=save_body(v,4);removed=body.resources[1].source_draft_resource_id;body.resources=body.resources[:1]
    body.resources.append(ScenarioLine(delivery_side='Offshore',category_snapshot='Data Engineering',role_ref='Lead Analyst',experience_snapshot='6-9 yrs',people=1,months=2,billability_pct=D('.5'),unused_capacity_covered=True,effective_cost_rate=20,effective_price_rate=50,rate_currency='USD'))
    body.additional_costs[0].quantity=D(3)
    saved=svc(s).save(s.case,v['scenario_id'],body)
    before=deepcopy(s.state);unrelated=deepcopy(s.unrelated_resources)
    result=svc(s).apply(s.case,v['scenario_id'],saved['revision'])
    assert result['status']=='applied' and result.get('saved_revision') and len(s.input)==2 and s.input[0]['people']==4
    assert str(removed) not in result['resource_ids']
    assert s.input[0]['draft_resource_id']==before['resources'][0]['draft_resource_id']
    for field in ('original_cost_rate','original_price_rate','rate_source_ref','notes','experience_snapshot','rate_currency'):
        assert s.input[0][field]==before['resources'][0][field]
    assert s.input[1]['original_cost_rate'] is None and s.unrelated_resources==unrelated
    comparison=svc(s).compare(s.case,'current',v['scenario_id'])
    assert len(comparison['resources'])==2 and all(row['change']=='matched' for row in comparison['resources'])
    for i,row in enumerate(s.state['costs']):
        for field in ('staged_quantity','staged_unit_cost','staged_months'):assert row[field]==before['costs'][i][field]
    assert s.state['costs'][0]['committed_total_cost']==D(30)
    assert s.state['costs'][2]==before['costs'][2]
    assert s.state['draft']['hours_per_month']==before['draft']['hours_per_month']
    with pytest.raises(HTTPException) as exc:svc(s).apply(s.case,v['scenario_id'],saved['revision'])
    assert exc.value.detail['code']=='STALE_CURRENT_DRAFT'
    # Every relevant input class changes the digest without touching draft timestamps.
    for section,key,value in [('draft','hours_per_month',D(161)),('draft','vertical','Other'),('draft','discount_pct',D('.1'))]:
        altered=deepcopy(before);altered[section][key]=value;assert current_revision(altered)!=current_revision(before)
    for section,index,key,value in [('resources',0,'notes','changed'),('resources',0,'original_cost_rate',D(41)),('costs',0,'staged_quantity',D(10)),('costs',2,'committed_total_cost',D(21))]:
        altered=deepcopy(before);altered[section][index][key]=value;assert current_revision(altered)!=current_revision(before)
    resource_changes=dict(draft_resource_id=str(uuid4()),draft_id=str(uuid4()),delivery_side='Offshore',role_ref='Another',
        people=D(3),months=D(7),billability_pct=D('.7'),unused_capacity_covered=True,original_cost_rate=D(41),
        original_price_rate=D(81),effective_cost_rate=D(51),effective_price_rate=D(101),rate_source_ref='changed',
        experience_snapshot='Junior',location_type='Other',notes='changed',rate_currency='EUR')
    for key,value in resource_changes.items():
        altered=deepcopy(before);altered['resources'][0][key]=value
        assert current_revision(altered)!=current_revision(before),key
    for key,value in dict(currency_code='EUR',bench_loading_pct=D('.06'),calculation_revision='new revision',draft_status='Locked',applied_scenario_id=str(uuid4())).items():
        altered=deepcopy(before);altered['draft'][key]=value
        assert current_revision(altered)!=current_revision(before),key
    for key,value in dict(committed_quantity=D(3),committed_unit_cost=D(11),committed_months=D(2),saved_by=str(uuid4()),saved_at=datetime(2026,1,2),staged_unit_cost=D(100),staged_months=D(9)).items():
        altered=deepcopy(before);altered['costs'][0][key]=value
        assert current_revision(altered)!=current_revision(before),key
    for section in ('resources','costs'):
        altered=deepcopy(before);altered[section]=[]
        assert current_revision(altered)!=current_revision(before),section
    altered=deepcopy(before);altered['catalog'][0]['active']=False
    assert current_revision(altered)!=current_revision(before)
    reordered=deepcopy(before);reordered['costs'].reverse();reordered['catalog'].reverse()
    assert current_revision(reordered)==current_revision(before)
    # Actual SQL Apply leaves staging and unrelated categories out of its SET clauses.
    from price_track.repositories.scenarios import ScenarioRepository
    class Recorder:
        def __init__(self):self.sql=[]
        def execute(self,statement,params):
            self.sql.append((str(statement),params))
            return SimpleNamespace(scalar_one=lambda:0)
    recorder=Recorder();repo=ScenarioRepository(recorder)
    repo.apply_costs(s.draft,before['costs'],[dict(v['additional_costs'][0],total=D(20))],{before['costs'][0]['cost_type_id']},s.actor)
    assert all('staged_' not in sql for sql,params in recorder.sql)
    assert all(params.get('id')!=before['costs'][2]['draft_cost_id'] for sql,params in recorder.sql)
    recorder.sql.clear();repo.apply_resources(s.draft,before['resources'],s.input)
    deletes=[(sql,params) for sql,params in recorder.sql if sql.startswith('DELETE')]
    assert len(deletes)==1 and deletes[0][1]['id']==str(removed)
    assert 'draft_id=:d AND draft_resource_id=:id' in deletes[0][0]

# TC-6F-04
def test_comparison_finance_isolated_and_lineage_matched():
    s=Store();a=create(s);id=s.input[0]['draft_resource_id'];b=create(s,'Second',{id:{'people':4}})
    before=deepcopy(s.state);result=svc(s).compare(s.case,a['scenario_id'],b['scenario_id'])
    assert result['resources'][0]['change']=='matched' and result['resources'][0]['differences']['people']==D(2)
    assert result['financial_differences']['provisional_total_revenue']['difference']>0
    assert s.state==before
    previous=svc(s).view(s.case,a['scenario_id'])['financial_preview'].model_dump()
    s.input[0]['people']=D(9);s.state['draft']['hours_per_month']=D(120)
    viewed=svc(s).view(s.case,a['scenario_id'])
    assert viewed['financial_preview'].model_dump()==previous and viewed['stale']
    assert viewed['financial_preview'].projected_onshore_gm_pct == D('0.35')
    # No FX invention: saved non-USD inputs remain unavailable in the shared engine.
    body=save_body(b);body.resources[0].rate_currency='EUR';body.resources[0].__pydantic_fields_set__.add('rate_currency')
    nonusd=svc(s).save(s.case,b['scenario_id'],body)
    assert nonusd['financial_preview'].provisional_total_revenue is None
    # Snapshot assumptions are retained even when the existing engine cannot implement them.
    different=Store();different.state['draft']['currency_code']='EUR';snapshot=create(different)
    assert snapshot['stored_result']['currency_code']=='EUR'
    assert snapshot['financial_preview'].provisional_total_cost is None
    assert snapshot['financial_blockers']
    different_bench=Store();different_bench.state['draft']['bench_loading_pct']=D('.1')
    snapshot_bench=create(different_bench)
    assert snapshot_bench['stored_result']['bench_loading_pct']==D('.1')
    assert snapshot_bench['financial_preview'].provisional_total_cost is not None
    discounted=Store();discounted.state['draft']['discount_pct']=D('.1');snapshot=create(discounted)
    assert snapshot['stored_result']['discount_pct']==D('.1')
    assert snapshot['financial_preview'].provisional_total_cost is not None

# TC-6F-05
def test_view_edit_persistence_and_incomplete_legacy_guards():
    s=Store();v=create(s);saved=svc(s).save(s.case,v['scenario_id'],save_body(v))
    fetched=svc(s).view(s.case,v['scenario_id'])
    assert fetched['resources']==saved['resources'] and fetched['revision']!=v['revision']
    assert fetched['created_at']==v['created_at'] and fetched['stored_result']['hours_per_month']==D(160)
    s.headers[v['scenario_id']]['snapshot_contract_version']=None
    legacy=svc(s).view(s.case,v['scenario_id'])
    assert legacy['snapshot_contract']=='legacy-unverified' and legacy['financial_preview'] is None
    with pytest.raises(HTTPException):svc(s).apply(s.case,v['scenario_id'],legacy['revision'])
    with pytest.raises(HTTPException):svc(s).save(s.case,v['scenario_id'],save_body(legacy))

# TC-6F-06
def test_delete_protects_base_applied_current():
    s=Store();v=create(s);id=v['scenario_id'];s.headers[id]['scenario_kind']='Base'
    with pytest.raises(HTTPException):svc(s).delete(s.case,id,v['revision'])
    applied=svc(s).apply(s.case,id,v['revision'])
    assert applied['status']=='applied'
    s.headers[id]['scenario_kind']='Saved';s.state['draft']['applied_scenario_id']=id
    with pytest.raises(HTTPException):svc(s).delete(s.case,id,v['revision'])
    s.state['draft']['applied_scenario_id']=None;svc(s).delete(s.case,id,v['revision'])
    with pytest.raises(HTTPException):svc(s).view(s.case,id)
    with pytest.raises(HTTPException):svc(s).view(s.case,'current')
    assert s.input

# TC-6F-07
def test_authorization_cross_case_and_http_authentication(settings):
    s=Store();v=create(s)
    with pytest.raises(HTTPException) as exc:svc(s,uuid4()).apply(s.case,v['scenario_id'],v['revision'])
    assert exc.value.status_code==403
    with pytest.raises(HTTPException):svc(s).view(uuid4(),v['scenario_id'])
    from price_track.main import create_app
    from fastapi.testclient import TestClient
    app=create_app(settings,databases=SimpleNamespace())
    from price_track.api.v1.scenarios import service
    with TestClient(app) as client:
        url=f'/pricing-cases/{s.case}/scenarios'
        assert client.get(url).status_code==401
        assert client.post(url,json={'scenario_name':'x'}).status_code==401
        app.dependency_overrides[service]=lambda:svc(s)
        created=client.post(url,json={'scenario_name':'HTTP alternative','resource_overrides':{s.input[0]['draft_resource_id']:{'people':'4'}}})
        assert created.status_code==201,created.text
        data=created.json();id=data['scenario_id'];assert data['resources'][0]['original_cost_rate']=='40'
        assert data['financial_preview']['provisional_total_revenue'] is not None
        body={'scenario_name':'HTTP saved','expected_revision':data['revision'],'resources':data['resources'],'additional_costs':data['additional_costs']}
        body['resources'][0]['people']='5'
        saved=client.post(url+'/'+id+'/save',json=body);assert saved.status_code==200,saved.text
        assert client.get(url+'/'+id).json()['resources'][0]['people']=='5'
        assert client.get(url+'/compare',params={'left':'current','right':id}).status_code==200
        applied=client.post(url+'/'+id+'/apply',json={'expected_revision':saved.json()['revision']})
        assert applied.status_code==200,applied.text
        assert client.request('DELETE',url+'/'+id,json={'expected_revision':saved.json()['revision']}).status_code==409
        s.state['draft']['draft_status']='Locked'
        with pytest.raises(HTTPException):svc(s).apply(s.case,id,saved.json()['revision'])

# TC-6F-08
def test_concurrent_save_apply_stale_guard_and_atomic_rollback():
    s=Store();v=create(s);barrier=Barrier(2)
    def save_worker(n):
        barrier.wait(timeout=5)
        try:svc(s).save(s.case,v['scenario_id'],save_body(v,n));return 200
        except HTTPException as exc:return exc.status_code
    with ThreadPoolExecutor(2) as pool:
        futures=[pool.submit(save_worker,n) for n in (3,4)]
        assert sorted(f.result(timeout=10) for f in futures)==[200,409]
    current=svc(s).view(s.case,v['scenario_id']);before=deepcopy(s.state);events=deepcopy(s.events);s.fail=True
    with pytest.raises(RuntimeError):svc(s).apply(s.case,v['scenario_id'],current['revision'])
    assert s.state==before and s.events==events
    s.fail=False;barrier=Barrier(2)
    def apply_worker():
        barrier.wait(timeout=5)
        try:svc(s).apply(s.case,v['scenario_id'],current['revision']);return 200
        except HTTPException as exc:return exc.status_code
    with ThreadPoolExecutor(2) as pool:
        futures=[pool.submit(apply_worker) for _ in range(2)]
        assert sorted(f.result(timeout=10) for f in futures)==[200,409]
    # A direct cost/staging mutation also rejects Apply, even without updated_at changing.
    other=Store();saved=create(other);other.state['costs'][0]['staged_quantity']=D(123)
    original=deepcopy(other.state)
    with pytest.raises(HTTPException) as exc:svc(other).apply(other.case,saved['scenario_id'],saved['revision'])
    assert exc.value.detail['code']=='STALE_CURRENT_DRAFT' and other.state==original

def test_staging_snapshot_create_leaves_working_draft_untouched():
    s=Store();before=deepcopy(s.state)
    snapshot=create_staging(s,people=4)
    assert snapshot['resources'][0]['people']==4
    assert s.state==before

def test_staging_snapshot_apply_replaces_rows_and_persists_save():
    s=Store();second=deepcopy(s.input[0]);second['draft_resource_id']=str(uuid4());s.input.append(second)
    snapshot=create_staging(s,people=5,remove_second=True,extra_offshore=True)
    before_rev=current_revision(s.state)
    applied=svc(s).apply(s.case,snapshot['scenario_id'],snapshot['revision'])
    assert applied['status']=='applied'
    assert applied['saved_revision']==applied['current_draft_revision']
    assert applied['current_draft_revision']!=before_rev
    assert len(s.input)==2 and s.input[0]['people']==5
    assert s.input[1]['delivery_side']=='Offshore'
