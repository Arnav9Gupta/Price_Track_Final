"""Shared scenario snapshot contract checks (legacy vs full-v1)."""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError

from price_track.repositories.scenarios import ASSUMPTIONS
from price_track.schemas.scenarios import ScenarioCost, ScenarioLine
from price_track.services.scenarios import (
    SNAPSHOT_CONTRACT_VERSION,
    RESOURCE_KEYS,
    assumptions_valid,
    cost_total,
    fingerprint,
)

_LEGACY_INCOMPLETE_BLOCKER = (
    'Legacy/incomplete snapshot cannot be edited, applied or independently recalculated'
)


def legacy_incomplete_blocker() -> str:
    return _LEGACY_INCOMPLETE_BLOCKER


def scenario_snapshot_is_complete(header, resources, costs, assumptions) -> bool:
    """True when snapshot matches full-v1 contract (same rules as ScenarioService._complete)."""
    if header.get('snapshot_contract_version') != SNAPSHOT_CONTRACT_VERSION:
        return False
    captured = header.get('captured_draft_revision')
    if not isinstance(captured, str) or len(captured) != 64:
        return False
    if any(ch not in '0123456789abcdef' for ch in captured):
        return False
    if not assumptions_valid(assumptions):
        return False
    ids: list[str] = []
    sources: list[str] = []
    try:
        for row in resources:
            if any(k not in row for k in RESOURCE_KEYS):
                return False
            line = ScenarioLine.model_validate(row)
            if line.scenario_resource_id is None:
                return False
            ids.append(str(line.scenario_resource_id))
            if line.source_draft_resource_id:
                sources.append(str(line.source_draft_resource_id))
            elif any(row[k] is not None for k in ('original_cost_rate', 'original_price_rate', 'rate_source_ref')):
                return False
        if len(set(ids)) != len(ids) or len(set(sources)) != len(sources):
            return False
        cost_ids = [str(x['cost_type_id']) for x in costs]
        if len(cost_ids) != len(set(cost_ids)):
            return False
        for cost in costs:
            cost_total(cost)
        return header['input_fingerprint'] == fingerprint(resources, costs, assumptions)
    except (ValueError, ValidationError, HTTPException):
        return False


def complete_base_exists(repo, case_id) -> bool:
    row = repo.base_scenario(case_id)
    if not row:
        return False
    if not hasattr(repo, 'header'):
        return True
    header = repo.header(case_id, row['scenario_id'])
    if not header:
        return False
    resources = repo.resources(row['scenario_id'])
    costs = repo.costs(row['scenario_id'])
    assumptions = dict(repo.result(row['scenario_id']) or {})
    return scenario_snapshot_is_complete(header, resources, costs, assumptions)


def classify_legacy_scenario(header, resources, costs, assumptions) -> str:
    """
    A = reconstructable, B = partial, C = unrecoverable (no fabrication).
    Heuristic for operator scripts — not authoritative without SSMS review.
    """
    if scenario_snapshot_is_complete(header, resources, costs, assumptions):
        return 'A'
    if not assumptions_valid(assumptions or {}):
        return 'C'
    if header.get('snapshot_contract_version') is None and not any(
        r.get('source_draft_resource_id') for r in resources
    ):
        return 'B'
    if (assumptions or {}).get('calculation_revision') == 'PROVISIONAL-UNVERIFIED-CALCULATOR':
        return 'B'
    return 'C'