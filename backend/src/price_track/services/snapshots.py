"""Immutable snapshot preparation and guarded provisional capture."""
from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal
from types import MappingProxyType
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

_log = logging.getLogger('price_track.snapshots')

from price_track.calculations.saved_additional_costs import aggregate_saved_costs
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.scenarios import (ASSUMPTIONS, RESOURCE_KEYS, current_revision,
                                            saved_rows, provisional)
from price_track.services.resources import ResourceService
from price_track.db.transactions import price_transaction
from price_track.repositories.versions import VersionRepository
from price_track.services.draft_saved_calculation import DraftSavedCalculationService
from price_track.services.financial_snapshot import financial_snapshot_readiness


class SnapshotFreezeError(ValueError):
    """Actionable immutable snapshot failure (development diagnostics)."""

    def __init__(
        self,
        message: str,
        *,
        type_name: str,
        path: str,
        stage: str | None = None,
        context: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.type_name = type_name
        self.path = path
        self.stage = stage
        self.context = context or {}


def freeze(
    value,
    *,
    path: str = '$',
    stage: str | None = None,
    context: dict | None = None,
):
    """Copy values into immutable containers; never retain references to a draft."""
    try:
        return _freeze_value(value, path=path)
    except SnapshotFreezeError as exc:
        if stage and not exc.stage:
            raise SnapshotFreezeError(
                str(exc),
                type_name=exc.type_name,
                path=exc.path,
                stage=stage,
                context=context or exc.context,
            ) from exc
        raise
    except Exception as exc:
        raise SnapshotFreezeError(
            f'Unsupported snapshot input type {type(value).__name__} at {path}',
            type_name=type(value).__name__,
            path=path,
            stage=stage,
            context=context,
        ) from exc


def _freeze_value(value, *, path: str):
    if isinstance(value, MappingProxyType):
        return MappingProxyType(
            {key: _freeze_value(value[key], path=f'{path}.{key}') for key in value},
        )
    if isinstance(value, Mapping):
        return MappingProxyType(
            {str(k): _freeze_value(v, path=f'{path}.{k}') for k, v in value.items()},
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_value(item, path=f'{path}[{index}]') for index, item in enumerate(value))
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, (str, int, bool, Decimal, UUID, datetime, type(None))):
        return value
    if isinstance(value, bytes):
        return value
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return tuple(_freeze_value(item, path=f'{path}[{index}]') for index, item in enumerate(value))
    raise SnapshotFreezeError(
        f'Unsupported snapshot input type {type(value).__name__} at {path}',
        type_name=type(value).__name__,
        path=path,
    )


def freeze_financial_preview_dict(
    preview: dict,
    *,
    stage: str,
    case_id=None,
    draft_id=None,
    saved_revision: str | None = None,
    version_id=None,
):
    context = {
        'case_id': str(case_id) if case_id else None,
        'draft_id': str(draft_id) if draft_id else None,
        'saved_revision': saved_revision,
        'version_id': str(version_id) if version_id else None,
    }
    return freeze(preview, path='$.financial_preview', stage=stage, context=context)


@dataclass(frozen=True)
class SnapshotCandidate:
    case_id: str
    source_draft_id: str
    source_revision: str
    version_number: int | None
    captured_at: datetime
    captured_by: str
    assumptions: object
    resources: tuple
    committed_costs: tuple
    financial_preview: object
    blockers: tuple[str, ...]
    persistable: bool = False


def prepare_candidate(state, case_id, actor, *, expected_revision, version_number=None,
                      captured_at=None):
    """Prepare a historical value copy, with no assertion of final quote readiness."""
    draft = state['draft']
    if str(draft['case_id']).lower() != str(case_id).lower():
        raise HTTPException(404, 'Working Draft not found in Pricing Case')
    if draft['draft_status'] != 'Editable':
        raise HTTPException(409, 'Working Draft is not eligible for snapshot preparation')
    revision = current_revision(state)
    if expected_revision != revision:
        raise HTTPException(409, 'Working Draft changed before snapshot preparation')
    if not draft.get('saved_at') or not draft.get('saved_by') or not draft.get('saved_revision'):
        raise HTTPException(409, 'Working Draft requires explicit Save Draft before capture')
    if draft['saved_revision'] != revision:
        raise HTTPException(409, 'Working Draft changed since explicit Save Draft')
    if version_number is not None and (type(version_number) is not int or version_number < 1):
        raise HTTPException(422, 'Invalid candidate version number')
    assumptions = {k: draft.get(k) for k in ASSUMPTIONS}
    resources = [{k: row.get(k) for k in RESOURCE_KEYS if k != 'source_draft_resource_id'}
                 for row in state['resources']]
    for row, source in zip(resources, state['resources']):
        row['draft_resource_id'] = source['draft_resource_id']
    committed = saved_rows(state)
    try:
        aggregate_saved_costs(committed)
    except ValueError:
        raise HTTPException(409, 'Committed Additional Costs are inconsistent') from None
    catalog = {str(item['cost_type_id']): item for item in state['catalog']}
    costs = []
    for row in committed:
        if row['saved_at'] is None:
            continue
        amounts = (row['quantity'], row['unit_cost'], row['months'])
        if not all(isinstance(v, Decimal) and v.is_finite() for v in amounts):
            raise HTTPException(409, 'Saved Additional Cost components are incomplete')
        if row['quantity'] * row['unit_cost'] * row['months'] != row['committed_total_cost']:
            raise HTTPException(409, 'Saved Additional Cost total is inconsistent')
        item = catalog[str(row['cost_type_id'])]
        costs.append({**{k: row[k] for k in ('cost_type_id', 'quantity', 'unit_cost',
                                           'months', 'committed_total_cost', 'saved_by', 'saved_at')},
                      'cost_item_name_snapshot': item['cost_item_name'],
                      'fixed_notes_snapshot': item['fixed_notes']})
    preview, financial_blockers = provisional(case_id, assumptions, resources,
        [dict(cost_type_id=c['cost_type_id'], quantity=c['quantity'],
              unit_cost=c['unit_cost'], months=c['months']) for c in costs])
    # The existing financial result is a provisional preview, never a version result.
    financial = None if preview is None else freeze(preview.model_dump())
    resource_blockers = [
        'Resource ' + str(row['draft_resource_id']) + ' has missing original/effective rate provenance'
        for row in resources if any(row.get(k) is None for k in
            ('original_cost_rate','original_price_rate','effective_cost_rate',
             'effective_price_rate','rate_source_ref','rate_currency'))]
    # Provisional capture uses contribution-margin totals (preview_inputs / FIN Contract V2).
    # Official quote / actual GM gates live in FinancialPreview.quote_blockers, not snapshot blockers.
    blockers = tuple(dict.fromkeys([*resource_blockers, *financial_blockers]))
    return SnapshotCandidate(str(case_id), str(draft['draft_id']), revision,
        version_number, captured_at or datetime.now(timezone.utc), str(actor),
        freeze(assumptions), freeze(resources), freeze(costs), financial, blockers)


def _financial_preview_as_dict(financial_preview: object) -> dict | None:
    if financial_preview is None:
        return None
    if isinstance(financial_preview, MappingProxyType):
        return {key: financial_preview[key] for key in financial_preview}
    if isinstance(financial_preview, dict):
        return dict(financial_preview)
    return None


def enrich_candidate_financial_from_saved_calculation(
    session,
    case_id,
    state: dict,
    candidate: SnapshotCandidate,
    *,
    opportunity_reader=None,
) -> SnapshotCandidate:
    """Align provisional capture with the durable Saved Calculation when inline preview is incomplete."""
    raw = _financial_preview_as_dict(candidate.financial_preview)
    normalized, blockers = financial_snapshot_readiness(raw)
    provisional_has_gm = bool(
        normalized and normalized.get('actual_overall_gm_pct') is not None,
    )
    draft = state.get('draft') or {}
    freeze_ctx = dict(
        case_id=case_id,
        draft_id=draft.get('draft_id'),
        saved_revision=draft.get('saved_revision'),
    )
    if normalized and not blockers and provisional_has_gm:
        if raw != normalized:
            return replace(
                candidate,
                financial_preview=freeze_financial_preview_dict(
                    normalized,
                    stage='enrich_candidate_financial_from_saved_calculation.normalize',
                    **freeze_ctx,
                ),
                blockers=(),
            )
        return candidate
    saved_revision = draft.get('saved_revision')
    saved_at = draft.get('saved_at')
    if not saved_revision or not saved_at:
        return candidate
    resolved = DraftSavedCalculationService(session, opportunity_reader).resolve(
        UUID(str(case_id)),
        UUID(str(draft['draft_id'])),
        saved_revision=saved_revision,
        saved_at=saved_at,
    )
    preview = resolved.get('financial_preview') if isinstance(resolved, dict) else None
    saved_normalized, saved_blockers = financial_snapshot_readiness(
        preview if isinstance(preview, dict) else None,
    )
    if not saved_normalized or saved_blockers:
        return candidate
    if normalized and not provisional_has_gm:
        merged = dict(normalized)
        for key in (
            'actual_overall_gm_pct',
            'actual_onshore_gm_pct',
            'actual_offshore_gm_pct',
            'provisional_onshore_cm_pct',
            'provisional_offshore_cm_pct',
            'provisional_overall_cm_pct',
            'project_vertical',
            'project_vertical_source',
            'gm_onshore_ratio',
            'gm_offshore_ratio',
            'gm_overall_ratio',
        ):
            if saved_normalized.get(key) is not None:
                merged[key] = saved_normalized[key]
        return replace(
            candidate,
            financial_preview=freeze_financial_preview_dict(
                merged,
                stage='enrich_candidate_financial_from_saved_calculation.merge_saved_gm',
                **freeze_ctx,
            ),
            blockers=(),
        )
    return replace(
        candidate,
        financial_preview=freeze_financial_preview_dict(
            saved_normalized,
            stage='enrich_candidate_financial_from_saved_calculation.saved_only',
            **freeze_ctx,
        ),
        blockers=(),
    )


class SnapshotPreparationService:
    def __init__(
        self,
        session,
        principal,
        repository=None,
        scope_service=None,
        version_repository=None,
        *,
        opportunity_reader=None,
    ):
        self.session = session
        self.principal = principal
        self.repository = repository or ScenarioRepository(session)
        self.scope_service = scope_service or ResourceService(session, principal)
        self.versions = version_repository or VersionRepository(session)
        self.opportunity_reader = opportunity_reader

    def prepare(self, case_id, expected_revision, *, use_nested_transaction: bool = True):
        """Lock and inspect one consistent Price Track input graph; no INSERTs."""

        def _run():
            draft_id = self.scope_service.scope(case_id)
            state = self.repository.current_state(draft_id)
            return prepare_candidate(
                state,
                case_id,
                self.principal.user_id,
                expected_revision=expected_revision,
            )

        if use_nested_transaction:
            with price_transaction(self.session):
                return _run()
        return _run()

    def persist(self, candidate, *, use_nested_transaction: bool = True):
        """Capture only a fresh saved draft, after the additive SQL contract is verified."""
        if not isinstance(candidate, SnapshotCandidate):
            raise HTTPException(422, 'A prepared snapshot candidate is required')
        try:

            def _run():
                if not self.versions.provisional_contract():
                    raise HTTPException(409, 'Provisional pricing-version migration is not applied')
                draft_id = self.scope_service.scope(candidate.case_id, write=True)
                self.versions.lock_case(candidate.case_id)
                state = self.repository.current_state(draft_id)
                fresh = prepare_candidate(
                    state,
                    candidate.case_id,
                    self.principal.user_id,
                    expected_revision=candidate.source_revision,
                )
                fresh = enrich_candidate_financial_from_saved_calculation(
                    self.session,
                    candidate.case_id,
                    state,
                    fresh,
                    opportunity_reader=self.opportunity_reader,
                )
                if (fresh.source_draft_id.lower() != candidate.source_draft_id.lower()
                        or fresh.captured_by.lower() != candidate.captured_by.lower()):
                    raise HTTPException(409, 'Snapshot source or actor changed')
                if self.versions.duplicate(candidate.source_draft_id, candidate.source_revision):
                    raise HTTPException(409, 'Saved draft revision already captured')
                case = self.versions.case(candidate.case_id)
                if case is None:
                    raise HTTPException(404, 'Pricing Case not found')
                if candidate.version_number is not None:
                    number = int(candidate.version_number)
                else:
                    try:
                        number = self.versions.allocate_capture_version_number(candidate.case_id)
                    except ValueError as err:
                        raise HTTPException(
                            409,
                            {
                                'ready': False,
                                'blockers': [str(err)],
                                'phase': 'version_number_allocation',
                            },
                        ) from err
                captured = self.versions.insert_provisional(fresh, state['draft'], case, number)
                from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService
                from uuid import UUID

                RenewalColaSnapshotService(self.session).persist_version_cola(
                    UUID(str(candidate.case_id)),
                    UUID(str(captured['version_id'])),
                    int(captured['version_number']),
                )
                return captured

            if use_nested_transaction:
                with price_transaction(self.session):
                    return _run()
            return _run()
        except IntegrityError:
            raise HTTPException(409, 'Concurrent pricing-version capture conflict') from None
