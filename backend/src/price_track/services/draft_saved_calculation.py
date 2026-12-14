"""Durable Working Draft Saved Calculation — revision-bound financial preview in pt.case_event."""
from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text

from price_track.repositories.scenarios import ASSUMPTIONS, ScenarioRepository
from price_track.repositories.versions import json_value
from price_track.schemas.financial import FinancialPreview
from price_track.services.financial_snapshot import financial_snapshot_available
from price_track.services.scenarios import cost_total, current_revision, provisional, saved_rows

DRAFT_REVISION_SAVED = 'DraftRevisionSaved'
DRAFT_SAVED = 'DraftSaved'


def _assumptions_from_draft(draft: dict) -> dict:
    return {key: draft.get(key) for key in ASSUMPTIONS}


def _cost_inputs(state: dict) -> list[dict]:
    rows: list[dict] = []
    for row in saved_rows(state):
        if row.get('saved_at') is None:
            continue
        cost = {k: row[k] for k in ('cost_type_id', 'quantity', 'unit_cost', 'months')}
        if row.get('committed_total_cost') is not None and cost_total(cost) != row['committed_total_cost']:
            continue
        rows.append(cost)
    return rows


def _resource_inputs(state: dict) -> list[dict]:
    return [dict(row) for row in state.get('resources') or []]


def preview_for_persisted_state(
    session,
    case_id,
    draft_id,
    state: dict,
    *,
    opportunity_reader=None,
) -> FinancialPreview | None:
    """Financial preview from locked persisted draft graph only (same engine as scenarios)."""
    from price_track.services.financial import _draft_context

    assumptions = _assumptions_from_draft(state['draft'])
    costs = _cost_inputs(state)
    resources = _resource_inputs(state)
    ctx = _draft_context(session, case_id, draft_id, opportunity_reader=opportunity_reader)
    preview, blockers = provisional(
        case_id,
        assumptions,
        resources,
        costs,
        is_renewal=bool(ctx.get('is_renewal')),
        cola_fraction=ctx.get('cola_fraction'),
        project_vertical=ctx.get('project_vertical'),
        gm_ratios=ctx.get('gm_ratios'),
    )
    if preview is None:
        return None
    if ctx.get('project_vertical_source'):
        preview = preview.model_copy(update={'project_vertical_source': ctx['project_vertical_source']})
    if ctx.get('context_blockers'):
        extra = list(preview.blockers)
        extra.extend(ctx['context_blockers'])
        preview = preview.model_copy(update={'blockers': extra})
    if blockers:
        extra = list(preview.blockers)
        extra.extend(blockers)
        preview = preview.model_copy(update={'blockers': extra})
    return preview


class DraftSavedCalculationService:
    def __init__(self, session, opportunity_reader=None):
        self.session = session
        self.opportunity_reader = opportunity_reader
        self.scenarios = ScenarioRepository(session)

    def events_ok(self) -> bool:
        scalar = getattr(self.session, 'scalar', None)
        if scalar is None:
            return False
        try:
            return bool(scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")))
        except (AttributeError, TypeError):
            return False

    def capture_on_save(
        self,
        case_id: UUID,
        draft_id: UUID,
        state: dict,
        *,
        saved_revision: str,
        saved_at: datetime,
        actor_id: UUID,
    ) -> bool:
        """Persist revision-bound preview in the same transaction as Save Draft."""
        if not self.events_ok():
            return False
        preview = preview_for_persisted_state(
            self.session,
            case_id,
            draft_id,
            state,
            opportunity_reader=self.opportunity_reader,
        )
        payload = {
            'saved_revision': saved_revision,
            'saved_at': saved_at.isoformat() if isinstance(saved_at, datetime) else str(saved_at),
            'financial_preview': json_value(preview.model_dump()) if preview is not None else None,
        }
        self.session.execute(
            text(
                '''
                INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
                VALUES (:eid, :cid, :actor, :etype, :details, :ts)
                '''
            ),
            {
                'eid': str(uuid4()),
                'cid': str(case_id),
                'actor': str(actor_id),
                'etype': DRAFT_REVISION_SAVED,
                'details': json.dumps(payload, default=str),
                'ts': saved_at if isinstance(saved_at, datetime) else datetime.utcnow(),
            },
        )
        return True

    def _event_preview(self, case_id: UUID, saved_revision: str) -> dict | None:
        if not self.events_ok():
            return None
        row = self.session.execute(
            text(
                '''
                SELECT TOP (1) details_json, occurred_at, event_type
                FROM pt.case_event
                WHERE case_id = :cid
                  AND event_type IN (:etype_rev, :etype_saved)
                  AND JSON_VALUE(
                      CASE WHEN ISJSON(details_json) = 1 THEN details_json ELSE N'{}' END,
                      '$.saved_revision'
                  ) = :rev
                ORDER BY
                  CASE WHEN event_type = :etype_rev THEN 0 ELSE 1 END,
                  occurred_at DESC,
                  event_id DESC
                '''
            ),
            {
                'cid': str(case_id),
                'etype_rev': DRAFT_REVISION_SAVED,
                'etype_saved': DRAFT_SAVED,
                'rev': saved_revision,
            },
        ).mappings().first()
        if not row:
            return None
        try:
            details = json.loads(row['details_json'] or '{}')
        except json.JSONDecodeError:
            return None
        preview = details.get('financial_preview')
        if not isinstance(preview, dict):
            return None
        return preview

    def _version_preview(self, case_id: UUID, draft_id: UUID, saved_revision: str) -> dict | None:
        scalar = getattr(self.session, 'scalar', None)
        if scalar is None:
            return None
        try:
            if not scalar(text("SELECT OBJECT_ID(N'pt.version_provisional_result', N'U')")):
                return None
        except (AttributeError, TypeError):
            return None
        row = self.session.execute(
            text(
                '''
                SELECT TOP (1) vpr.preview_json
                FROM pt.pricing_version pv
                JOIN pt.version_provisional_result vpr ON vpr.version_id = pv.version_id
                WHERE pv.case_id = :cid
                  AND pv.source_draft_id = :did
                  AND pv.captured_draft_revision = :rev
                ORDER BY pv.version_number DESC
                '''
            ),
            {'cid': str(case_id), 'did': str(draft_id), 'rev': saved_revision},
        ).mappings().first()
        if not row or not row.get('preview_json'):
            return None
        try:
            parsed = json.loads(row['preview_json'])
        except (TypeError, json.JSONDecodeError):
            return None
        return parsed if isinstance(parsed, dict) else None

    def _base_scenario_preview(self, case_id: UUID, draft_id: UUID, saved_revision: str) -> dict | None:
        header = self.scenarios.base_scenario(case_id)
        if not header or header.get('captured_draft_revision') != saved_revision:
            return None
        scenario_id = header['scenario_id']
        resources = self.scenarios.resources(scenario_id)
        costs = self.scenarios.costs(scenario_id)
        stored = dict(self.scenarios.result(scenario_id) or {})
        assumptions = {key: stored.get(key) for key in ASSUMPTIONS}
        from price_track.services.financial import _draft_context

        ctx = _draft_context(
            self.session,
            case_id,
            draft_id,
            opportunity_reader=self.opportunity_reader,
            stored_result=stored,
        )
        preview, _ = provisional(
            case_id,
            assumptions,
            resources,
            costs,
            is_renewal=bool(ctx.get('is_renewal')),
            cola_fraction=ctx.get('cola_fraction'),
            project_vertical=ctx.get('project_vertical'),
            gm_ratios=ctx.get('gm_ratios'),
        )
        if preview is None:
            return None
        return json_value(preview.model_dump())

    def resolve(
        self,
        case_id: UUID,
        draft_id: UUID,
        *,
        saved_revision: str | None,
        saved_at: datetime | None,
    ) -> dict[str, Any]:
        """Authoritative Saved Calculation for UI; never uses current unsaved draft inputs."""
        if not saved_revision or not saved_at:
            return {
                'saved_revision': saved_revision,
                'saved_at': saved_at,
                'financial_preview': None,
                'available': False,
                'source': 'unavailable',
            }
        preview = None
        source: str = 'unavailable'
        try:
            preview = self._event_preview(case_id, saved_revision)
            source = 'case_event' if preview is not None else source
            if preview is None:
                preview = self._version_preview(case_id, draft_id, saved_revision)
                source = 'version_provisional' if preview is not None else source
            if preview is None:
                preview = self._base_scenario_preview(case_id, draft_id, saved_revision)
                source = 'base_scenario' if preview is not None else source
            if preview is None or not financial_snapshot_available(preview):
                state = self.scenarios.current_state(draft_id, for_update=False)
                if current_revision(state) == saved_revision:
                    recomputed = preview_for_persisted_state(
                        self.session,
                        case_id,
                        draft_id,
                        state,
                        opportunity_reader=self.opportunity_reader,
                    )
                    if recomputed is not None:
                        preview = json_value(recomputed.model_dump())
                        source = 'persisted_draft_graph'
        except Exception:
            preview = None
            source = 'unavailable'
        available = financial_snapshot_available(preview)
        return {
            'saved_revision': saved_revision,
            'saved_at': saved_at,
            'financial_preview': preview,
            'available': available,
            'source': source,
        }