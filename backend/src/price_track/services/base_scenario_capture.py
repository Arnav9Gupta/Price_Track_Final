"""Capture immutable Base Scenario after first complete Save Draft (eligible cases only)."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from price_track.calculations.saved_additional_costs import aggregate_saved_costs
from price_track.policies.base_scenario_policy import case_eligible_for_base_capture
from price_track.repositories.scenarios import ScenarioRepository
from price_track.schemas.scenarios import ScenarioCost, ScenarioLine
from price_track.services.scenario_financial_persist import finalize_scenario_financials
from price_track.services.scenario_snapshot_completeness import complete_base_exists
from price_track.services.scenarios import (
    ASSUMPTIONS,
    RESOURCE_KEYS,
    SNAPSHOT_CONTRACT_VERSION,
    assumptions_valid,
    cost_total,
    current_revision,
    fingerprint,
    saved_rows,
    string_ids,
)

_RATE_KEYS = (
    'original_cost_rate',
    'original_price_rate',
    'effective_cost_rate',
    'effective_price_rate',
    'rate_source_ref',
    'rate_currency',
)


def working_draft_input_complete(state, case_id) -> tuple[bool, list[str]]:
    """Input completeness for Base capture — not finance approval readiness."""
    reasons: list[str] = []
    draft = state['draft']
    if str(draft.get('case_id', '')).lower() != str(case_id).lower():
        return False, ['Working Draft case reference is inconsistent']
    if draft.get('draft_status') != 'Editable':
        return False, ['Working Draft is not editable']
    assumptions = {k: draft.get(k) for k in ASSUMPTIONS}
    if not assumptions_valid(assumptions):
        reasons.append('Working Draft financial assumptions are incomplete')
    resources = state.get('resources') or []
    if not resources:
        reasons.append('Working Draft requires at least one resource row')
    for source in resources:
        for key in _RATE_KEYS:
            if source.get(key) is None:
                reasons.append(
                    f'Resource {source.get("draft_resource_id")} is missing required rate provenance ({key})',
                )
                break
        try:
            row = {k: source.get(k) for k in RESOURCE_KEYS if k != 'source_draft_resource_id'}
            row['source_draft_resource_id'] = str(source['draft_resource_id'])
            ScenarioLine.model_validate({**row, 'scenario_resource_id': uuid4()})
        except (ValidationError, TypeError, KeyError):
            reasons.append(f'Resource {source.get("draft_resource_id")} fails scenario line validation')
    committed = saved_rows(state)
    try:
        aggregate_saved_costs(committed)
    except ValueError:
        reasons.append('Committed Additional Costs are inconsistent')
    for row in committed:
        if row['saved_at'] is None:
            continue
        amounts = (row.get('quantity'), row.get('unit_cost'), row.get('months'))
        if not all(v is not None for v in amounts):
            reasons.append('Saved Additional Cost row has an incomplete tuple')
            break
        try:
            cost_total(
                {
                    'cost_type_id': row['cost_type_id'],
                    'quantity': row['quantity'],
                    'unit_cost': row['unit_cost'],
                    'months': row['months'],
                },
            )
        except HTTPException:
            reasons.append('Saved Additional Cost total is not representable')
            break
        if row['quantity'] * row['unit_cost'] * row['months'] != row['committed_total_cost']:
            reasons.append('Saved Additional Cost total is inconsistent with components')
            break
    return (not reasons, reasons)


def _build_snapshot(state):
    assumptions = {key: state['draft'][key] for key in ASSUMPTIONS}
    resources = []
    for source in state['resources']:
        row = {k: source.get(k) for k in RESOURCE_KEYS if k != 'source_draft_resource_id'}
        row.update(
            source_draft_resource_id=str(source['draft_resource_id']),
            scenario_resource_id=str(uuid4()),
        )
        resources.append(string_ids(ScenarioLine.model_validate(row).model_dump()))
    committed = saved_rows(state)
    aggregate_saved_costs(committed)
    costs = []
    for row in committed:
        if row['saved_at'] is None:
            continue
        cost = string_ids(
            ScenarioCost.model_validate(
                {k: row[k] for k in ('cost_type_id', 'quantity', 'unit_cost', 'months')},
            ).model_dump(),
        )
        if cost_total(cost) != row['committed_total_cost']:
            raise HTTPException(409, 'Saved cost total cannot be captured losslessly')
        costs.append(cost)
    return resources, costs, assumptions, fingerprint(resources, costs, assumptions)


def try_capture_base_scenario(
    repo: ScenarioRepository,
    case_row,
    case_id,
    draft_id,
    state,
    captured_revision: str,
    actor,
    *,
    session=None,
    opportunity_reader=None,
) -> bool:
    """Insert Base Scenario in the current transaction when eligible and complete. Idempotent."""
    if complete_base_exists(repo, case_id):
        return False
    incomplete_base = repo.base_scenario(case_id)
    if incomplete_base:
        repo.audit(case_id, incomplete_base['scenario_id'], actor, 'BaseScenarioCaptureBlocked')
        return False
    if not case_row or not case_eligible_for_base_capture(case_row):
        return False
    complete, _ = working_draft_input_complete(state, case_id)
    if not complete:
        return False
    if current_revision(state) != captured_revision:
        raise HTTPException(409, 'Working Draft revision changed before Base Scenario capture')
    resources, costs, assumptions, fprint = _build_snapshot(state)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    row = dict(
        scenario_id=str(uuid4()),
        case_id=str(case_id),
        draft_id=str(draft_id),
        scenario_name='Base Scenario',
        scenario_kind='Base',
        input_fingerprint=fprint,
        created_by=str(case_row['created_by']),
        created_at=now,
        captured_draft_revision=captured_revision,
        snapshot_contract_version=SNAPSHOT_CONTRACT_VERSION,
    )
    try:
        repo.insert(row, assumptions, resources, costs)
        if session is not None:
            finalize_scenario_financials(
                repo,
                session,
                case_id=case_id,
                draft_id=draft_id,
                scenario_id=row['scenario_id'],
                assumptions=assumptions,
                resources=resources,
                costs=costs,
                opportunity_reader=opportunity_reader,
            )
        repo.audit(case_id, row['scenario_id'], actor, 'BaseScenarioCaptured')
    except IntegrityError as exc:
        if repo.base_scenario(case_id):
            return False
        raise HTTPException(409, 'Base Scenario capture conflict') from exc
    return True