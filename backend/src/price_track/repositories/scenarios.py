"""Scenario snapshots and narrowly scoped Apply DML. Services own transactions."""
import json
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import bindparam, text

from price_track.repositories.resources import COLUMNS as DRAFT_RESOURCE_COLUMNS
from price_track.repositories.scenario_result_decimal import (
    ASSUMPTION_INSERT_COLUMNS,
    SCENARIO_RESULT_DECIMAL_SPECS,
    SCENARIO_RESULT_FQ,
    TABLE_KEY,
    ScenarioResultDecimalSchema,
    normalize_working_draft_assumptions,
    prepare_assumption_binds,
    prepare_calculated_totals_binds,
    prepare_snapshot_binds,
    typed_scenario_result_update,
)
from price_track.repositories.sql_decimal_persistence import (
    sqlalchemy_numeric_type,
    typed_insert_statement,
)
from price_track.uuid_canonical import coerce_uuid, uuid_key

_SCENARIO_RESULT_DECIMAL_SCHEMA = ScenarioResultDecimalSchema()

HEADER=('scenario_id','case_id','draft_id','scenario_name','scenario_kind','input_fingerprint',
        'created_by','created_at','deleted_at','captured_draft_revision','snapshot_contract_version')
RESOURCE_MAP={key:key for key in ('scenario_resource_id','source_draft_resource_id','delivery_side','category_snapshot','role_ref',
    'people','months','billability_pct','unused_capacity_covered','original_cost_rate','original_price_rate',
    'rate_source_ref','experience_snapshot','location_type','notes','rate_currency')}
RESOURCE_MAP.update(effective_cost_rate='cost_rate',effective_price_rate='price_rate')
ASSUMPTIONS=('hours_per_month','bench_loading_pct','discount_pct','currency_code','calculation_revision')
CALCULATED_RESULT_COLUMNS=(
    'total_cost',
    'total_revenue',
    'cm_pct',
    'projected_gm_pct',
)
FINANCIAL_SNAPSHOT_COLUMNS=(
    'is_renewal_snapshot',
    'cola_fraction_snapshot',
    'project_vertical_snapshot',
    'onshore_gm_ratio_snapshot',
    'offshore_gm_ratio_snapshot',
    'overall_gm_ratio_snapshot',
)

class UnsafeResourceDelete(RuntimeError):
    """A cascading FK could modify protected records outside Apply's intended rows."""


class ScenarioRepository:
    def __init__(self,session):self.session=session
    def execute(self,sql,params):return self.session.execute(text(sql),params)
    def financial_snapshot_columns_ok(self)->bool:
        rows=self.execute(
            "SELECT name FROM sys.columns WHERE object_id=OBJECT_ID(N'pt.scenario_result') AND name IN ("
            +','.join(f"N'{c}'" for c in FINANCIAL_SNAPSHOT_COLUMNS)+')',{},
        ).scalars().all()
        return len({str(r) for r in rows})==len(FINANCIAL_SNAPSHOT_COLUMNS)
    def write_scenario_calculated_totals(
        self,
        scenario_id,
        *,
        total_cost,
        total_revenue,
        cm_pct,
        projected_gm_pct=None,
    ):
        binds = prepare_calculated_totals_binds(
            total_cost=total_cost,
            total_revenue=total_revenue,
            cm_pct=cm_pct,
            projected_gm_pct=projected_gm_pct,
            scenario_id=scenario_id,
        )
        # Alias binds to legacy parameter names expected by SQL column order.
        payload = {
            'total_cost': binds['total_cost'],
            'total_revenue': binds['total_revenue'],
            'cm_pct': binds['cm_pct'],
            'projected_gm_pct': binds['projected_gm_pct'],
            's': binds['s'],
        }
        stmt = typed_scenario_result_update(
            ('total_cost', 'total_revenue', 'cm_pct', 'projected_gm_pct'),
            trailing_sql='calculated_at=SYSUTCDATETIME()',
        )
        self.session.execute(stmt, payload)

    def upsert_financial_snapshot(self,scenario_id,snapshot:dict):
        if not self.financial_snapshot_columns_ok():
            return
        normalized = prepare_snapshot_binds(snapshot)
        binds = {k: normalized.get(k) for k in FINANCIAL_SNAPSHOT_COLUMNS}
        binds['s'] = str(scenario_id)
        set_cols = tuple(FINANCIAL_SNAPSHOT_COLUMNS)
        stmt = typed_scenario_result_update(set_cols)
        self.session.execute(stmt, binds)
    def draft_save_contract(self):
        """Verify deployed save columns at runtime; no schema mutation or assumptions."""
        rows=self.execute("SELECT name,system_type_id,max_length FROM sys.columns WHERE object_id=OBJECT_ID(N'pt.working_draft') AND name IN (N'saved_at',N'saved_by',N'saved_revision')",{}).mappings().all()
        actual={r['name']:(r['system_type_id'],r['max_length']) for r in rows}
        return (actual.get('saved_at',(None,))[0] in (42,61) and
                actual.get('saved_by')==(36,16) and
                actual.get('saved_revision')==(231,128))

    def save_draft(self,case_id,draft_id,actor,revision):
        row=self.execute('''UPDATE pt.working_draft SET saved_at=SYSUTCDATETIME(),
            saved_by=:actor,saved_revision=:revision
            OUTPUT inserted.saved_at,inserted.saved_by,inserted.saved_revision
            WHERE draft_id=:draft AND case_id=:case AND draft_status=N'Editable' ''',
            {'actor':str(actor),'revision':revision,'draft':str(draft_id),'case':str(case_id)}).mappings().first()
        return dict(row) if row else None
    def lock_draft(self,draft_id):
        self.execute('SELECT draft_id FROM pt.working_draft WITH (UPDLOCK,HOLDLOCK) WHERE draft_id=:d',{'d':str(draft_id)})

    def reopen_locked_draft(self, case_id, draft_id):
        """Reopen a single Locked Working Draft without touching pricing versions."""
        row = self.execute(
            '''UPDATE pt.working_draft SET draft_status=N'Editable',
               saved_at=NULL,saved_by=NULL,saved_revision=NULL,updated_at=SYSUTCDATETIME()
               OUTPUT inserted.draft_status
               WHERE case_id=:case AND draft_id=:draft AND draft_status=N'Locked' ''',
            {'case': str(case_id), 'draft': str(draft_id)},
        ).mappings().first()
        return dict(row) if row else None
    def header(self,case_id,scenario_id):
        return self.execute('SELECT '+','.join(HEADER)+' FROM pt.pricing_scenario WITH (HOLDLOCK) WHERE case_id=:c AND scenario_id=:s AND deleted_at IS NULL',{'c':str(case_id),'s':str(scenario_id)}).mappings().first()
    def headers(self,case_id):
        return self.execute('SELECT '+','.join(HEADER)+' FROM pt.pricing_scenario WITH (HOLDLOCK) WHERE case_id=:c AND deleted_at IS NULL ORDER BY created_at,scenario_id',{'c':str(case_id)}).mappings().all()
    def base_scenario(self,case_id):
        """At most one Base row per case; used under draft/scenario locks."""
        return self.execute(
            '''SELECT scenario_id,scenario_kind FROM pt.pricing_scenario WITH (UPDLOCK,HOLDLOCK)
               WHERE case_id=:c AND scenario_kind=N'Base' AND deleted_at IS NULL''',
            {'c': str(case_id)},
        ).mappings().first()
    def resources(self,scenario_id):
        cols=','.join(column+' AS '+key for key,column in RESOURCE_MAP.items())
        return [dict(r) for r in self.execute('SELECT '+cols+' FROM pt.scenario_resource WITH (HOLDLOCK) WHERE scenario_id=:s ORDER BY scenario_resource_id',{'s':str(scenario_id)}).mappings()]
    def costs(self,scenario_id):
        return [dict(r) for r in self.execute('SELECT cost_type_id,quantity,unit_cost,months FROM pt.scenario_additional_cost WITH (HOLDLOCK) WHERE scenario_id=:s ORDER BY cost_type_id',{'s':str(scenario_id)}).mappings()]
    def result(self,scenario_id):
        cols=list(ASSUMPTIONS)+list(CALCULATED_RESULT_COLUMNS)
        if self.financial_snapshot_columns_ok():
            cols=list(cols)+list(FINANCIAL_SNAPSHOT_COLUMNS)
        return self.execute(
            'SELECT '+','.join(cols)+' FROM pt.scenario_result WITH (HOLDLOCK) WHERE scenario_id=:s',
            {'s':str(scenario_id)},
        ).mappings().first()
    def current_state(self, draft_id, *, for_update: bool = True):
        """Load draft workspace graph; writers use for_update=True to serialize Apply/Save."""
        params = {'d': str(draft_id)}
        draft_lock = ' WITH (UPDLOCK,HOLDLOCK)' if for_update else ''
        child_lock = ' WITH (UPDLOCK,HOLDLOCK)' if for_update else ''
        catalog_lock = ' WITH (HOLDLOCK)' if for_update else ''
        draft = dict(
            self.execute(
                'SELECT draft_id,case_id,draft_status,vertical,currency_code,hours_per_month,'
                'bench_loading_pct,discount_pct,calculation_revision,applied_scenario_id,'
                'saved_at,saved_by,saved_revision FROM pt.working_draft'
                f'{draft_lock} WHERE draft_id=:d',
                params,
            ).mappings().one(),
        )
        resources = [
            dict(r)
            for r in self.execute(
                'SELECT ' + ','.join(DRAFT_RESOURCE_COLUMNS) + ' FROM pt.draft_resource'
                f'{child_lock} WHERE draft_id=:d ORDER BY draft_resource_id',
                params,
            ).mappings()
        ]
        costs = [
            dict(r)
            for r in self.execute(
                'SELECT * FROM pt.draft_additional_cost'
                f'{child_lock} WHERE draft_id=:d ORDER BY draft_cost_id',
                params,
            ).mappings()
        ]
        catalog = [
            dict(r)
            for r in self.execute(
                'SELECT cost_type_id,cost_code,cost_item_name,fixed_notes,display_order,active '
                'FROM pt.additional_cost_type'
                f'{catalog_lock} ORDER BY cost_type_id',
                {},
            ).mappings()
        ]
        return dict(draft=draft, resources=resources, costs=costs, catalog=catalog)
    def allowed_costs(self):
        return {coerce_uuid(x) for x in self.execute(
            "SELECT cost_type_id FROM pt.additional_cost_type WHERE active=1 AND cost_code IN ('PT5B_1','PT5B_2','PT5B_3','PT5B_4')",
            {},
        ).scalars()}
    def insert(self,row,assumptions,resources,costs):
        cols=[x for x in HEADER if x!='deleted_at']
        self.execute('INSERT INTO pt.pricing_scenario ('+','.join(cols)+') VALUES ('+','.join(':'+x for x in cols)+')',row)
        self.insert_children(row['scenario_id'],resources,costs)
        norm = prepare_assumption_binds(assumptions)
        result_payload = dict(
            scenario_id=row['scenario_id'],
            calculated_at=row['created_at'],
            hours_per_month=norm.get('hours_per_month'),
            bench_loading_pct=norm.get('bench_loading_pct'),
            discount_pct=norm.get('discount_pct'),
            currency_code=assumptions.get('currency_code'),
            calculation_revision=assumptions.get('calculation_revision'),
        )
        stmt = typed_insert_statement(
            SCENARIO_RESULT_FQ,
            result_payload,
            _SCENARIO_RESULT_DECIMAL_SCHEMA,
            TABLE_KEY,
        )
        self.session.execute(stmt, result_payload)
    def insert_children(self,scenario_id,resources,costs):
        for r in resources:
            cols=['scenario_id']+list(RESOURCE_MAP.values())
            binds=['s']+list(RESOURCE_MAP)
            self.execute('INSERT INTO pt.scenario_resource ('+','.join(cols)+') VALUES ('+','.join(':'+k for k in binds)+')',dict(r,s=str(scenario_id)))
        for c in costs:
            self.execute('INSERT INTO pt.scenario_additional_cost (scenario_cost_id,scenario_id,cost_type_id,quantity,unit_cost,months) VALUES (:id,:s,:cost_type_id,:quantity,:unit_cost,:months)',dict(c,id=str(uuid4()),s=str(scenario_id)))
    def replace(self,case_id,scenario_id,name,fingerprint,resources,costs):
        self.execute('UPDATE pt.pricing_scenario SET scenario_name=:n,input_fingerprint=:f WHERE case_id=:c AND scenario_id=:s',{'n':name,'f':fingerprint,'c':str(case_id),'s':str(scenario_id)})
        for t in ('scenario_resource','scenario_additional_cost'):
            self.execute('DELETE FROM pt.'+t+' WHERE scenario_id=:s',{'s':str(scenario_id)})
        self.insert_children(scenario_id,resources,costs)
        self.execute('UPDATE pt.scenario_result SET total_cost=NULL,total_revenue=NULL,cm_pct=NULL,projected_gm_pct=NULL WHERE scenario_id=:s',{'s':str(scenario_id)})
    def applied(self,scenario_id):
        return self.execute('SELECT COUNT_BIG(*) FROM pt.working_draft WHERE applied_scenario_id=:s',{'s':str(scenario_id)}).scalar_one()>0
    def soft_delete(self,case_id,scenario_id):
        self.execute('UPDATE pt.pricing_scenario SET deleted_at=SYSUTCDATETIME() WHERE case_id=:c AND scenario_id=:s',{'c':str(case_id),'s':str(scenario_id)})
    def apply_resources(self,draft_id,existing,rows):
        """Keep existing IDs; remove only omitted rows in this exact draft."""
        keep={str(r['draft_resource_id']) for r in rows}
        removed=[row for row in existing if str(row['draft_resource_id']) not in keep]
        if removed and self.execute("SELECT COUNT_BIG(*) FROM sys.foreign_keys WHERE referenced_object_id=OBJECT_ID(N'pt.draft_resource') AND delete_referential_action<>0",{}).scalar_one():
            raise UnsafeResourceDelete('Resource deletion has cascading foreign-key actions; review is required')
        for previous in existing:
            id=str(previous['draft_resource_id'])
            if id not in keep:
                self.execute('DELETE FROM pt.draft_resource WHERE draft_id=:d AND draft_resource_id=:id',{'d':str(draft_id),'id':id})
        prior={str(r['draft_resource_id']) for r in existing}
        editable=[c for c in DRAFT_RESOURCE_COLUMNS if c not in ('draft_resource_id','draft_id','original_cost_rate','original_price_rate','rate_source_ref')]
        for row in rows:
            if row['draft_resource_id'] in prior:
                self.execute('UPDATE pt.draft_resource SET '+','.join(c+'=:'+c for c in editable)+' WHERE draft_id=:draft_id AND draft_resource_id=:draft_resource_id',row)
            else:
                self.execute('INSERT INTO pt.draft_resource ('+','.join(DRAFT_RESOURCE_COLUMNS)+') VALUES ('+','.join(':'+c for c in DRAFT_RESOURCE_COLUMNS)+')',row)
    def apply_costs(self,draft_id,existing,costs,eligible,actor):
        by_type={uuid_key(row['cost_type_id']):row for row in existing}
        chosen={uuid_key(row['cost_type_id']):row for row in costs}
        now=datetime.now(timezone.utc).replace(tzinfo=None)
        normalized_eligible={coerce_uuid(x) for x in eligible}
        for uid in normalized_eligible:
            key=uuid_key(uid)
            previous=by_type.get(key);selected=chosen.get(key)
            if selected is None:
                if previous is not None:
                    self.execute('UPDATE pt.draft_additional_cost SET committed_quantity=NULL,committed_unit_cost=NULL,committed_months=NULL,committed_total_cost=NULL,saved_by=NULL,saved_at=NULL,updated_at=:now WHERE draft_id=:d AND draft_cost_id=:id',{'d':str(draft_id),'id':str(previous['draft_cost_id']),'now':now})
                continue
            params=dict(d=str(draft_id),cost_type_id=uuid_key(selected.get('cost_type_id',uid)),quantity=selected['quantity'],unit_cost=selected['unit_cost'],months=selected['months'],total=selected['total'],actor=str(actor),now=now)
            if previous is None:
                params['id']=str(uuid4())
                self.execute('INSERT INTO pt.draft_additional_cost (draft_cost_id,draft_id,cost_type_id,committed_quantity,committed_unit_cost,committed_months,committed_total_cost,saved_by,saved_at,updated_at) VALUES (:id,:d,:cost_type_id,:quantity,:unit_cost,:months,:total,:actor,:now,:now)',params)
            else:
                params['id']=str(previous['draft_cost_id'])
                self.execute('UPDATE pt.draft_additional_cost SET committed_quantity=:quantity,committed_unit_cost=:unit_cost,committed_months=:months,committed_total_cost=:total,saved_by=:actor,saved_at=:now,updated_at=:now WHERE draft_id=:d AND draft_cost_id=:id',params)
    def mark_applied(self,draft_id,scenario_id):
        self.execute('UPDATE pt.working_draft SET applied_scenario_id=:s,updated_at=SYSUTCDATETIME() WHERE draft_id=:d',{'s':str(scenario_id),'d':str(draft_id)})

    def apply_draft_assumptions(self, draft_id, assumptions: dict):
        norm = normalize_working_draft_assumptions(assumptions)
        binds = dict(norm, draft_id=str(draft_id))
        stmt = text(
            '''UPDATE pt.working_draft
               SET hours_per_month=:hours_per_month,
                   bench_loading_pct=:bench_loading_pct,
                   discount_pct=:discount_pct,
                   currency_code=:currency_code,
                   calculation_revision=:calculation_revision,
                   updated_at=SYSUTCDATETIME()
               WHERE draft_id=:draft_id''',
        )
        decimal_params = [
            bindparam(col, type_=sqlalchemy_numeric_type(SCENARIO_RESULT_DECIMAL_SPECS[col]))
            for col in ASSUMPTION_INSERT_COLUMNS
        ]
        decimal_params.append(bindparam('draft_id'))
        self.session.execute(stmt.bindparams(*decimal_params), binds)
    def audit(self,case_id,scenario_id,actor,kind):
        self.execute('INSERT INTO pt.case_event (event_id,case_id,actor_user_id,event_type,details_json,occurred_at) VALUES (:id,:c,:a,:k,:j,:t)',dict(id=str(uuid4()),c=str(case_id),a=str(actor),k=kind,j=json.dumps({'scenario_id':str(scenario_id)}),t=datetime.now(timezone.utc).replace(tzinfo=None)))
    def modified(self,case_id,scenario_id):
        return self.execute("SELECT MAX(occurred_at) FROM pt.case_event WHERE case_id=:c AND event_type IN ('ScenarioCreated','ScenarioSaved','ScenarioDeleted') AND JSON_VALUE(CASE WHEN ISJSON(details_json)=1 THEN details_json ELSE N'{}' END,'$.scenario_id')=:s",{'c':str(case_id),'s':str(scenario_id)}).scalar_one()
