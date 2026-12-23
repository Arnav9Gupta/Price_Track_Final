"""Lossless versioned snapshots; Apply is explicit, content-checked and atomic."""
import hashlib
import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from price_track.db.transactions import price_transaction
from price_track.diagnostics.approval_sql import approval_sql_phase

_log = logging.getLogger('price_track.services.scenarios')
from price_track.repositories.scenarios import ScenarioRepository, ASSUMPTIONS, UnsafeResourceDelete
from price_track.repositories.resources import COLUMNS as DRAFT_RESOURCE_COLUMNS
from price_track.services.resources import ResourceService
from price_track.services.financial import preview_inputs
from price_track.calculations.approved_core import CALCULATION_REVISION_LABEL
from price_track.calculations.financial_assumptions import (
    BENCH_ASSUMPTION_BLOCKER,
    bench_assumption_blockers,
    calculation_revision_metadata_warning,
    fin03_mandatory_bench_policy_enabled,
)
from price_track.calculations.saved_additional_costs import aggregate_saved_costs, APPROVED_COST_CODES
from price_track.schemas.scenarios import ScenarioCost, ScenarioCreate, ScenarioLine
from price_track.uuid_canonical import coerce_uuid

SNAPSHOT_CONTRACT_VERSION=1
IMMUTABLE=('source_draft_resource_id','original_cost_rate','original_price_rate','rate_source_ref')
RESOURCE_KEYS=('delivery_side','category_snapshot','role_ref','people','months','billability_pct','unused_capacity_covered',
    'effective_cost_rate','effective_price_rate','original_cost_rate','original_price_rate','rate_source_ref',
    'experience_snapshot','location_type','notes','rate_currency','source_draft_resource_id')
EDITABLE_KEYS=tuple(k for k in RESOURCE_KEYS if k not in IMMUTABLE)


def canonical(value):
    if isinstance(value,Decimal):
        if not value.is_finite():raise ValueError('Non-finite input')
        result=format(value,'f')
        return '0' if value==0 else result.rstrip('0').rstrip('.') if '.' in result else result
    if isinstance(value,UUID):return str(value)
    if isinstance(value,datetime):return value.isoformat(timespec='microseconds')
    if isinstance(value,dict):return {k:canonical(v) for k,v in sorted(value.items())}
    if isinstance(value,(list,tuple)):return [canonical(v) for v in value]
    if value is None or isinstance(value,(str,bool,int)):return value
    raise ValueError('Unsupported persisted input type')


def digest(value):return hashlib.sha256(json.dumps(canonical(value),sort_keys=True,separators=(',',':')).encode()).hexdigest()


def ordered(rows):return sorted(rows,key=lambda r:json.dumps(canonical(r),sort_keys=True))


def string_ids(row):
    return {key:str(value).lower() if value is not None and (key.endswith('_id') or isinstance(value,UUID)) else value for key,value in row.items()}


def current_revision(state):
    """Hash all persisted Apply inputs, including staged costs and unchanged categories.

    Do not depend on updated_at on working_draft: metadata-free value changes,
    resource replacement, and cost rows added/deleted all change this digest.
    """
    # Save Draft metadata records the digest; it must not become part of it.
    content_draft={k:v for k,v in state['draft'].items()
                   if k not in ('saved_at','saved_by','saved_revision')}
    return digest(dict(contract='current-draft-content-v1',draft=string_ids(content_draft),
        resources=ordered([string_ids(row) for row in state['resources']]),
        costs=ordered([string_ids(row) for row in state['costs']]),
        catalog=ordered([string_ids(row) for row in state['catalog']])))


def fingerprint(resources,costs,assumptions):
    return digest(dict(contract=SNAPSHOT_CONTRACT_VERSION,
        resources=ordered([{k:string_ids(r).get(k) for k in RESOURCE_KEYS} for r in resources]),
        costs=ordered([{k:string_ids(c).get(k) for k in ('cost_type_id','quantity','unit_cost','months')} for c in costs]),
        assumptions={k:assumptions.get(k) for k in ASSUMPTIONS}))


def revision(header,resources,costs,assumptions):
    return digest(dict(header={k:string_ids(header).get(k) for k in
        ('scenario_id','scenario_name','input_fingerprint','captured_draft_revision','snapshot_contract_version')},
        resources=ordered([string_ids(r) for r in resources]),costs=ordered([string_ids(c) for c in costs]),
        assumptions=assumptions))


def target_resource_id(draft_id,scenario_id,line):
    source=line.get('source_draft_resource_id')
    if source:return str(source)
    return str(uuid5(NAMESPACE_URL,'price-track/scenario-resource/'+str(scenario_id)+'/'+str(line['scenario_resource_id'])+'/'+str(draft_id)))


def cost_total(cost):
    """Exact representability check, not a new financial rounding policy."""
    validated=ScenarioCost.model_validate(cost)
    with localcontext() as ctx:
        ctx.prec=60
        amount=validated.quantity*validated.unit_cost*validated.months
        if amount>=Decimal('1000000000000000') or amount!=amount.quantize(Decimal('.0001')):
            raise HTTPException(409,'Additional Cost total is not exactly representable as decimal(19,4)')
        return amount


def assumptions_valid(a):
    try:
        if any(k not in a for k in ASSUMPTIONS):return False
        hours=a['hours_per_month'];bench=a['bench_loading_pct'];discount=a['discount_pct']
        return (isinstance(hours,Decimal) and hours.is_finite() and hours>0 and
            isinstance(bench,Decimal) and bench.is_finite() and Decimal(0)<=bench<=1 and
            (discount is None or isinstance(discount,Decimal) and discount.is_finite() and Decimal(0)<=discount<=1) and
            isinstance(a['currency_code'],str) and len(a['currency_code'])==3 and
            isinstance(a['calculation_revision'],str) and 0<len(a['calculation_revision'])<=64)
    except (TypeError,ValueError):return False


def saved_rows(state):
    catalog={str(t['cost_type_id']):t['cost_code'] for t in state['catalog']}
    return [dict(cost_type_id=row['cost_type_id'],cost_code=catalog.get(str(row['cost_type_id'])),
        quantity=row.get('committed_quantity'),unit_cost=row.get('committed_unit_cost'),months=row.get('committed_months'),
        committed_total_cost=row.get('committed_total_cost'),saved_by=row.get('saved_by'),saved_at=row.get('saved_at'))
        for row in state['costs'] if catalog.get(str(row['cost_type_id'])) in APPROVED_COST_CODES]


def provisional(
    case_id,
    assumptions,
    resources,
    costs,
    *,
    is_renewal: bool = False,
    cola_fraction=None,
    project_vertical: str | None = None,
    gm_ratios: dict | None = None,
    enrich_missing_rates_from_pricing_master: bool = False,
    rate_enrichment_session=None,
):
    """Only snapshot inputs reach the unchanged Step 6E engine."""
    if not assumptions_valid(assumptions):return None,['Incomplete snapshot financial assumptions; no Current Draft fallback used']
    rows=[dict(r,draft_resource_id=r.get('scenario_resource_id',r.get('draft_resource_id'))) for r in resources]
    if enrich_missing_rates_from_pricing_master and rate_enrichment_session is not None:
        from price_track.calculations.master_rate_resolution import enrich_resource_rows_with_pricing_master

        rows = enrich_resource_rows_with_pricing_master(rate_enrichment_session, rows)
    try:
        total=sum((cost_total(cost) for cost in costs),Decimal(0))
        discount=assumptions.get('discount_pct')
        preview=preview_inputs(
            case_id,
            assumptions['hours_per_month'],
            rows,
            bench_loading_pct=assumptions.get('bench_loading_pct'),
            saved_additional_cost=total,
            saved_cost_items=len(costs),
            is_renewal=is_renewal,
            cola_fraction=cola_fraction,
            discount_fraction=discount if discount is not None else Decimal(0),
            project_vertical=project_vertical,
            gm_ratios=gm_ratios,
        )
    except (ValueError,ValidationError,HTTPException):
        return None,['Invalid or incomplete snapshot financial inputs']
    hard_blockers: list[str] = []
    if assumptions.get('currency_code') != 'USD':
        hard_blockers.append('Snapshot reporting currency requires an approved FX source')
    if hard_blockers:
        for field in (
            'provisional_regions',
            'provisional_bench_cost',
            'saved_additional_cost',
            'saved_cost_items',
            'provisional_total_cost',
            'provisional_total_revenue',
            'provisional_overall_cm_pct',
        ):
            setattr(preview, field, None)
        preview.blockers.extend(hard_blockers)
    elif fin03_mandatory_bench_policy_enabled():
        bench_blockers = bench_assumption_blockers(assumptions.get('bench_loading_pct'))
        if bench_blockers == (BENCH_ASSUMPTION_BLOCKER,):
            preview.warnings.append(
                'Stored bench_loading_pct differs from the FIN-03 calculation rate; '
                'totals use the approved Step 6E bench policy via preview_inputs.',
            )
    revision_warning = calculation_revision_metadata_warning(assumptions.get('calculation_revision'))
    if revision_warning:
        preview.warnings.append(revision_warning)
    preview.warnings.append(
        f'Recalculated with {CALCULATION_REVISION_LABEL} using saved inputs; '
        'no achieved GM or final quote is asserted',
    )
    from price_track.policies.scenario_resource_rates import humanize_preview_blockers

    preview.blockers = humanize_preview_blockers(preview.blockers, rows)
    return preview, preview.blockers


class ScenarioService:
    def __init__(self,session,principal,repository=None,scope_service=None,*,opportunity_reader=None):
        self.session=session;self.principal=principal
        self.opportunity_reader=opportunity_reader
        self.repo=repository if repository is not None else ScenarioRepository(session)
        self.scope=scope_service if scope_service is not None else ResourceService(session,principal)

    def _scope(self,case_id,write=False):
        draft=self.scope.scope(case_id,write)
        self.repo.lock_draft(draft)
        return draft

    def _snapshot(self,case_id,scenario_id):
        h=self.repo.header(case_id,scenario_id)
        if h is None:raise HTTPException(404,'Scenario not found in Pricing Case')
        if h['scenario_kind']=='Saved' and str(h['created_by']).lower()!=str(self.principal.user_id).lower():
            raise HTTPException(403,'Scenario ownership required')
        if str(h['draft_id'])!=str(self._scope(case_id)):
            raise HTTPException(409,'Scenario Working Draft reference is inconsistent')
        return dict(h),self.repo.resources(scenario_id),self.repo.costs(scenario_id),dict(self.repo.result(scenario_id) or {})

    def _complete(self,h,r,c,a):
        from price_track.services.scenario_snapshot_completeness import scenario_snapshot_is_complete
        return scenario_snapshot_is_complete(h, r, c, a)

    def _detail(self,case_id,scenario_id):
        h,r,c,a=self._snapshot(case_id,scenario_id)
        complete=self._complete(h,r,c,a)
        state=self.repo.current_state(h['draft_id']);current=current_revision(state)
        from price_track.services.financial import _draft_context

        ctx = _draft_context(
            self.session,
            case_id,
            h['draft_id'],
            opportunity_reader=self.opportunity_reader,
            stored_result=a,
        )
        if complete:
            preview, blockers = provisional(
                case_id, a, r, c,
                is_renewal=ctx['is_renewal'],
                cola_fraction=ctx['cola_fraction'],
                project_vertical=ctx['project_vertical'],
                gm_ratios=ctx['gm_ratios'],
            )
            if ctx.get('context_blockers') and preview is not None:
                preview.blockers.extend(ctx['context_blockers'])
        else:preview,blockers=None,['Legacy/incomplete snapshot cannot be edited, applied or independently recalculated']
        return dict(**h,revision=revision(h,r,c,a),resources=r,additional_costs=c,
            last_modified_at=self.repo.modified(case_id,scenario_id),snapshot_contract='full-v1' if complete else 'legacy-unverified',
            financial_preview=preview,financial_blockers=blockers,stored_result=a,
            current_draft_revision=current,stale=h.get('captured_draft_revision')!=current)

    def list(self,case_id):
        with price_transaction(self.session):
            self._scope(case_id)
            return [
                dict(h)
                for h in self.repo.headers(case_id)
                if h['scenario_kind'] in ('Base', 'LegacyBase')
                or str(h['created_by']).lower() == str(self.principal.user_id).lower()
            ]

    def _financial_guard(self):
        from price_track.security.financial_guard import FinancialGuard
        return FinancialGuard(self.session, self.principal)

    def view(self,case_id,scenario_id):
        with price_transaction(self.session):
            self._scope(case_id)
            return self._financial_guard().apply_scenario_detail(self._detail(case_id,scenario_id))

    def _duplicate(self,case_id,target,excluding=None):
        for h in self.repo.headers(case_id):
            if str(h['scenario_id'])==str(excluding):continue
            r=self.repo.resources(h['scenario_id']);c=self.repo.costs(h['scenario_id']);a=dict(self.repo.result(h['scenario_id']) or {})
            # Incomplete legacy data cannot prove lossless equivalence to a new full snapshot.
            if self._complete(h,r,c,a) and fingerprint(r,c,a)==target:
                if h['scenario_kind']=='Base' or str(h['created_by']).lower()==str(self.principal.user_id).lower():
                    raise HTTPException(409,dict(code='DUPLICATE_SCENARIO_INPUTS',scenario_id=str(h['scenario_id'])))
                raise HTTPException(409,'Scenario input conflict')

    def _capture_assumptions(self, state, financial_assumptions=None):
        assumptions = {key: state['draft'][key] for key in ASSUMPTIONS}
        if financial_assumptions is not None:
            assumptions.update(financial_assumptions.model_dump(exclude_unset=True))
        if not assumptions_valid(assumptions):
            raise HTTPException(409, 'Current Draft financial assumptions are incomplete')
        return assumptions

    def _resources_from_staging(self, state, lines):
        draft_by_id = {str(UUID(str(row['draft_resource_id']))): row for row in state['resources']}
        resources = []
        seen = set()
        for line in lines:
            data = line.model_dump()
            identifier = str(UUID(str(line.scenario_resource_id or uuid4())))
            if identifier in seen:
                raise HTTPException(422, 'Duplicate resource identifier')
            seen.add(identifier)
            data['scenario_resource_id'] = identifier
            source = line.source_draft_resource_id
            if source is not None:
                draft_key = str(UUID(str(source)))
                if draft_key not in draft_by_id:
                    raise HTTPException(422, 'source_draft_resource_id not in Current Draft')
                draft_row = draft_by_id[draft_key]
                for key in IMMUTABLE:
                    if data.get(key) is None:
                        data[key] = draft_row.get(key)
            else:
                data['source_draft_resource_id'] = None
            resources.append(string_ids(ScenarioLine.model_validate(data).model_dump()))
        if not resources:
            raise HTTPException(422, 'Scenario requires at least one resource')
        return resources

    def _validated_staging_costs(self, costs_payload):
        costs = [string_ids(item.model_dump()) for item in costs_payload]
        try:
            keys = [coerce_uuid(item['cost_type_id']) for item in costs]
        except ValueError:
            raise HTTPException(422, 'Duplicate or unsupported Additional Cost type') from None
        if len(set(keys)) != len(keys) or not set(keys) <= self.repo.allowed_costs():
            raise HTTPException(422, 'Duplicate or unsupported Additional Cost type')
        for cost in costs:
            cost_total(cost)
        return costs

    def _insert_scenario(self, case_id, draft, captured, scenario_name, assumptions, resources, costs):
        from price_track.policies.scenario_resource_rates import (
            financial_snapshot_commit_blockers,
            validate_snapshot_resources_have_rates,
        )

        validate_snapshot_resources_have_rates(resources)
        f = fingerprint(resources, costs, assumptions)
        self._duplicate(case_id, f)
        row = dict(
            scenario_id=str(uuid4()),
            case_id=str(case_id),
            draft_id=str(draft),
            scenario_name=scenario_name,
            scenario_kind='Saved',
            input_fingerprint=f,
            created_by=str(self.principal.user_id),
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            captured_draft_revision=captured,
            snapshot_contract_version=SNAPSHOT_CONTRACT_VERSION,
        )
        with approval_sql_phase(_log, 'scenario_persist_insert', case_id, self.session):
            self.repo.insert(row, assumptions, resources, costs)
        from price_track.services.scenario_financial_persist import finalize_scenario_financials

        with approval_sql_phase(_log, 'scenario_finalize_financials', case_id, self.session):
            _preview, blockers = finalize_scenario_financials(
                self.repo,
                self.session,
                case_id=case_id,
                draft_id=draft,
                scenario_id=row['scenario_id'],
                assumptions=assumptions,
                resources=resources,
                costs=costs,
                opportunity_reader=self.opportunity_reader,
            )
            commit_blocker = financial_snapshot_commit_blockers(blockers)
            if commit_blocker:
                raise HTTPException(422, commit_blocker)
        with approval_sql_phase(_log, 'scenario_audit_created', case_id, self.session):
            self.repo.audit(case_id, row['scenario_id'], self.principal.user_id, 'ScenarioCreated')
        return row['scenario_id']

    def _create_from_staging(self, case_id, draft, payload: ScenarioCreate):
        with approval_sql_phase(_log, 'scenario_staging_current_state', case_id, self.session):
            state = self.repo.current_state(draft)
        captured = current_revision(state)
        if captured != payload.expected_draft_revision:
            raise HTTPException(409, dict(code='STALE_CURRENT_DRAFT', reason='Current Draft changed since staging began'))
        assumptions = self._capture_assumptions(state, payload.financial_assumptions)
        resources = self._resources_from_staging(state, payload.resources)
        costs = self._validated_staging_costs(payload.additional_costs)
        scenario_id = self._insert_scenario(case_id, draft, captured, payload.scenario_name, assumptions, resources, costs)
        with approval_sql_phase(_log, 'scenario_staging_detail', case_id, self.session):
            return self._financial_guard().apply_scenario_detail(self._detail(case_id, scenario_id))

    def create(self,case_id,payload):
        try:
            with price_transaction(self.session):
                draft=self._scope(case_id,True)
                if payload.resources is not None:
                    return self._create_from_staging(case_id, draft, payload)
                state=self.repo.current_state(draft)
                captured=current_revision(state);a=self._capture_assumptions(state)
                # SQL Server may return uniqueidentifier values in uppercase. Compare
                # canonical UUIDs, not case-sensitive string representations.
                overrides={str(UUID(str(k))):v for k,v in payload.resource_overrides.items()}
                current_ids={str(UUID(str(row['draft_resource_id']))) for row in state['resources']}
                if not set(overrides)<=current_ids:
                    raise HTTPException(422,'Override references a resource outside Current Draft')
                resources=[]
                for source in state['resources']:
                    row={k:source.get(k) for k in RESOURCE_KEYS if k!='source_draft_resource_id'}
                    override=overrides.get(str(UUID(str(source['draft_resource_id']))))
                    if override:row.update(override.model_dump(exclude_unset=True))
                    row.update(source_draft_resource_id=str(source['draft_resource_id']),scenario_resource_id=str(uuid4()))
                    resources.append(string_ids(ScenarioLine.model_validate(row).model_dump()))
                committed=saved_rows(state);aggregate_saved_costs(committed)
                costs=[]
                for row in committed:
                    if row['saved_at'] is None:continue
                    cost=string_ids(ScenarioCost.model_validate({k:row[k] for k in ('cost_type_id','quantity','unit_cost','months')}).model_dump())
                    if cost_total(cost)!=row['committed_total_cost']:
                        raise HTTPException(409,'Saved cost total cannot be captured losslessly')
                    costs.append(cost)
                scenario_id=self._insert_scenario(case_id,draft,captured,payload.scenario_name,a,resources,costs)
                return self._financial_guard().apply_scenario_detail(self._detail(case_id,scenario_id))
        except IntegrityError:raise HTTPException(409,'Concurrent scenario input conflict') from None
        except (ValueError,ValidationError):raise HTTPException(409,'Snapshot contains inconsistent saved inputs') from None

    
    def save(self, case_id, scenario_id, payload):
        try:
            with price_transaction(self.session):
                self._scope(case_id, True)
    
                h, old, c, a = self._snapshot(
                    case_id, scenario_id
                )
    
                if h["scenario_kind"] != "Saved":
                    raise HTTPException(
                        409, "Base Scenario is protected"
                    )
    
                if revision(h, old, c, a) != payload.expected_revision:
                    raise HTTPException(
                        409, "Stale scenario revision"
                    )
    
                if not self._complete(h, old, c, a):
                    raise HTTPException(
                        409,
                        "Legacy snapshot is incomplete; capture a new scenario"
                    )
    
                # Normalize SQL Server uniqueidentifier values.
                allowed = {
                    str(UUID(str(row["scenario_resource_id"]))): row
                    for row in old
                }
    
                resources = []
                seen = set()
    
                for line in payload.resources:
                    identifier = str(
                        UUID(str(line.scenario_resource_id or uuid4()))
                    )
    
                    if line.scenario_resource_id and identifier not in allowed:
                        raise HTTPException(
                            422, "Resource does not belong to scenario"
                        )
    
                    if identifier in seen:
                        raise HTTPException(
                            422, "Duplicate resource identifier"
                        )
    
                    seen.add(identifier)
                    data = line.model_dump()
                    previous = allowed.get(identifier)
    
                    if previous:
                        for key in RESOURCE_KEYS:
                            if key not in line.model_fields_set:
                                data[key] = previous[key]
    
                    # Immutable values must remain unchanged.
                    for key in IMMUTABLE:
                        previous_value = (
                            previous.get(key) if previous else None
                        )
    
                        if key in line.model_fields_set:
                            incoming_value = data[key]
    
                            if key == "source_draft_resource_id":
                                # Compare UUID identity, not string casing.
                                incoming_normalized = (
                                    str(UUID(str(incoming_value)))
                                    if incoming_value is not None
                                    else None
                                )
                                previous_normalized = (
                                    str(UUID(str(previous_value)))
                                    if previous_value is not None
                                    else None
                                )
    
                            elif key in (
                                "original_cost_rate",
                                "original_price_rate",
                            ):
                                # Compare rates numerically using Decimal.
                                incoming_normalized = (
                                    Decimal(str(incoming_value))
                                    if incoming_value is not None
                                    else None
                                )
                                previous_normalized = (
                                    Decimal(str(previous_value))
                                    if previous_value is not None
                                    else None
                                )
    
                            else:
                                # Provenance strings remain exact.
                                incoming_normalized = canonical(
                                    incoming_value
                                )
                                previous_normalized = canonical(
                                    previous_value
                                )
    
                            if incoming_normalized != previous_normalized:
                                raise HTTPException(
                                    422,
                                    "Source lineage, original rates "
                                    "and rate provenance are immutable",
                                )
    
                        # Always retain the persisted immutable value.
                        data[key] = previous_value
    
                    data["scenario_resource_id"] = identifier
    
                    validated = ScenarioLine.model_validate(data)
    
                    resources.append(
                        string_ids(validated.model_dump())
                    )
    
                # Validate Additional Costs.
                costs = [
                    string_ids(item.model_dump())
                    for item in payload.additional_costs
                ]
    
                try:
                    keys = [coerce_uuid(item["cost_type_id"]) for item in costs]
                except ValueError:
                    raise HTTPException(
                        422,
                        "Duplicate or unsupported Additional Cost type",
                    ) from None

                if (
                    len(set(keys)) != len(keys)
                    or not set(keys) <= self.repo.allowed_costs()
                ):
                    raise HTTPException(
                        422,
                        "Duplicate or unsupported Additional Cost type",
                    )
    
                for cost in costs:
                    cost_total(cost)
    
                # Calculate the new input fingerprint.
                f = fingerprint(resources, costs, a)
    
                self._duplicate(
                    case_id,
                    f,
                    scenario_id,
                )
    
                # Save only when values or name have changed.
                # Saving never applies a scenario.
                if (
                    f != h["input_fingerprint"]
                    or payload.scenario_name != h["scenario_name"]
                ):
                    self.repo.replace(
                        case_id,
                        scenario_id,
                        payload.scenario_name,
                        f,
                        resources,
                        costs,
                    )
                    from price_track.services.financial import _draft_context
                    from price_track.services.draft_financial_context import snapshot_context_for_persist

                    ctx = _draft_context(
                        self.session,
                        case_id,
                        h['draft_id'],
                        opportunity_reader=self.opportunity_reader,
                    )
                    self.repo.upsert_financial_snapshot(
                        scenario_id,
                        snapshot_context_for_persist(ctx),
                    )

                    self.repo.audit(
                        case_id,
                        scenario_id,
                        self.principal.user_id,
                        "ScenarioSaved",
                    )
    
                return self._financial_guard().apply_scenario_detail(self._detail(case_id, scenario_id))
    
        except IntegrityError:
            raise HTTPException(
                409,
                "Concurrent scenario input conflict",
            ) from None
    
    def delete(self,case_id,scenario_id,expected_revision):
        with price_transaction(self.session):
            self._scope(case_id,True);h,r,c,a=self._snapshot(case_id,scenario_id)
            if h['scenario_kind']!='Saved':raise HTTPException(409,'Base Scenario is protected')
            if expected_revision!=revision(h,r,c,a):raise HTTPException(409,'Stale scenario revision')
            if self.repo.applied(scenario_id):raise HTTPException(409,'Applied scenario is protected')
            self.repo.soft_delete(case_id,scenario_id)
            self.repo.audit(case_id,scenario_id,self.principal.user_id,'ScenarioDeleted')

    def apply(self,case_id,scenario_id,expected_revision):
        try:
            with price_transaction(self.session):
                draft=self._scope(case_id,True);h,r,c,a=self._snapshot(case_id,scenario_id)
                if h['scenario_kind'] not in ('Saved', 'Base'):
                    raise HTTPException(409, 'Scenario kind cannot be applied')
                if expected_revision!=revision(h,r,c,a):raise HTTPException(409,'Stale scenario revision')
                if not self._complete(h,r,c,a):raise HTTPException(409,'Incomplete or unsupported legacy snapshot')
                state=self.repo.current_state(draft)
                if current_revision(state)!=h['captured_draft_revision']:
                    raise HTTPException(409,dict(code='STALE_CURRENT_DRAFT',reason='Current Draft inputs have changed since capture'))
                scenario_assumptions={k:a[k] for k in ASSUMPTIONS}
                draft_assumptions={k:state['draft'][k] for k in ASSUMPTIONS}
                if canonical(scenario_assumptions)!=canonical(draft_assumptions):
                    self.repo.apply_draft_assumptions(draft,scenario_assumptions)
                    state=self.repo.current_state(draft)
                existing={str(row['draft_resource_id']):row for row in state['resources']}
                rows=[];used=set()
                from price_track.policies.resource_master_cost import validate_scenario_apply_master_costs

                scenario_lines = [dict(line) for line in r]
                validate_scenario_apply_master_costs(self.session, scenario_lines)
                for line in scenario_lines:
                    source=line['source_draft_resource_id']
                    if source:
                        identifier=str(source)
                        if identifier not in existing:raise HTTPException(409,'Snapshot lineage no longer belongs to Current Draft')
                        if any(canonical(line[k])!=canonical(existing[identifier][k]) for k in ('original_cost_rate','original_price_rate','rate_source_ref')):
                            raise HTTPException(409,'Original rate provenance no longer matches Current Draft')
                    else:
                        identifier=target_resource_id(draft,scenario_id,line)
                        if identifier in existing:raise HTTPException(409,'New scenario resource identity conflicts with Current Draft')
                    if identifier in used:raise HTTPException(409,'Duplicate snapshot lineage')
                    used.add(identifier)
                    row={key:line.get(key) for key in DRAFT_RESOURCE_COLUMNS if key not in ('draft_resource_id','draft_id')}
                    row.update(draft_resource_id=identifier,draft_id=str(draft));rows.append(row)
                eligible=self.repo.allowed_costs()
                try:
                    keys={coerce_uuid(x['cost_type_id']) for x in c}
                except ValueError:
                    raise HTTPException(409,'Scenario contains an unavailable Additional Cost type') from None
                if not keys<=eligible:raise HTTPException(409,'Scenario contains an unavailable Additional Cost type')
                costs=[dict(cost,total=cost_total(cost)) for cost in c]
                self.repo.apply_resources(draft,state['resources'],rows)
                self.repo.apply_costs(draft,state['costs'],costs,eligible,self.principal.user_id)
                self.repo.mark_applied(draft,scenario_id)
                self.repo.audit(case_id,scenario_id,self.principal.user_id,'ScenarioApplied')
                after=self.repo.current_state(draft)
                new_revision=current_revision(after)
                if not self.repo.draft_save_contract():
                    raise HTTPException(503,'Working draft save metadata is unavailable')
                saved=self.repo.save_draft(case_id,draft,self.principal.user_id,new_revision)
                if not saved:
                    raise HTTPException(409,'Working draft could not be saved')
                return dict(status='applied',case_id=str(case_id),draft_id=str(draft),scenario_id=str(scenario_id),
                    current_draft_revision=new_revision,saved_revision=saved['saved_revision'],
                    resource_ids=[row['draft_resource_id'] for row in rows])
        except (IntegrityError,UnsafeResourceDelete):raise HTTPException(409,'Apply conflicts with protected dependent records or cascading deletes; no changes were committed') from None

    def _current(self,case_id):
        draft=self._scope(case_id);state=self.repo.current_state(draft)
        committed=saved_rows(state)
        try:
            aggregate_saved_costs(committed)
            costs=[]
            for row in committed:
                if row['saved_at'] is None:continue
                cost={k:row[k] for k in ('cost_type_id','quantity','unit_cost','months')}
                if cost_total(cost)!=row['committed_total_cost']:
                    raise ValueError('Committed cost tuple and authoritative saved total disagree')
                costs.append(cost)
            from price_track.services.financial import _draft_context
            ctx = _draft_context(
                self.session,
                case_id,
                state['draft']['draft_id'],
                opportunity_reader=self.opportunity_reader,
            )
            preview, blockers = provisional(
                case_id,
                state['draft'],
                state['resources'],
                costs,
                is_renewal=ctx['is_renewal'],
                cola_fraction=ctx['cola_fraction'],
                project_vertical=ctx['project_vertical'],
                gm_ratios=ctx['gm_ratios'],
                enrich_missing_rates_from_pricing_master=True,
                rate_enrichment_session=self.session,
            )
        except (ValueError,ValidationError,HTTPException):preview,blockers=None,['Inconsistent committed Additional Costs']
        return dict(scenario_id='current',draft_id=str(draft),resources=[dict(x,scenario_resource_id=x['draft_resource_id'],source_draft_resource_id=x['draft_resource_id']) for x in state['resources']],
            additional_costs=[{k:row[k] for k in ('cost_type_id','quantity','unit_cost','months')} for row in committed if row['saved_at'] is not None],
            financial_preview=preview,financial_blockers=blockers,current_draft_revision=current_revision(state))

    def compare(self,case_id,left,right):
        with price_transaction(self.session):
            self._scope(case_id)
            lhs=self._current(case_id) if left=='current' else self._detail(case_id,left)
            rhs=self._current(case_id) if right=='current' else self._detail(case_id,right)
            def indexed(side):
                result={}
                for row in side['resources']:
                    if row.get('source_draft_resource_id'):
                        key='source:'+str(row['source_draft_resource_id'])
                    elif side.get('snapshot_contract')=='full-v1':
                        # This is the same deterministic new-resource identity used by Apply.
                        key='source:'+target_resource_id(side['draft_id'],side['scenario_id'],row)
                    else:
                        key='scenario:'+str(side['scenario_id'])+':'+str(row['scenario_resource_id'])
                    result[key]=row
                return result
            l=indexed(lhs);r=indexed(rhs);diffs=[]
            for key in sorted(l.keys()|r.keys()):
                first=l.get(key);last=r.get(key);numerical={}
                if first and last:
                    with localcontext() as ctx:
                        ctx.prec=60
                        for field in ('people','months','billability_pct','effective_cost_rate','effective_price_rate'):
                            numerical[field]=None if first[field] is None or last[field] is None else last[field]-first[field]
                diffs.append(dict(resource_id=key,left=first,right=last,differences=numerical,
                    change='added' if first is None else 'removed' if last is None else 'matched'))
            metrics=(
                'provisional_total_cost',
                'provisional_total_revenue',
                'provisional_net_revenue',
                'provisional_overall_cm_pct',
                'saved_additional_cost',
            )
            amounts={}

            def _preview_metric(preview, metric):
                if preview is None:
                    return None
                if isinstance(preview, dict):
                    return preview.get(metric)
                return getattr(preview, metric, None)

            with localcontext() as ctx:
                ctx.prec=60
                for metric in metrics:
                    first=_preview_metric(lhs['financial_preview'], metric)
                    last=_preview_metric(rhs['financial_preview'], metric)
                    amounts[metric]=dict(left=first,right=last,difference=None if first is None or last is None else last-first)
            guard = self._financial_guard()
            lhs_out = guard.apply_scenario_detail(lhs)
            rhs_out = guard.apply_scenario_detail(rhs)
            if not guard.can_view_costs():
                amounts = {
                    metric: dict(left=None, right=None, difference=None) for metric in amounts
                }
            return dict(
                left=lhs_out,
                right=rhs_out,
                resources=diffs,
                financial_differences=amounts,
                comparison_blockers=list(
                    dict.fromkeys(lhs_out['financial_blockers'] + rhs_out['financial_blockers'])
                ),
            )
