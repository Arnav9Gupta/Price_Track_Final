"""Persisted pricing approval submission (Step 6G) with low-CM EVP notification."""
from __future__ import annotations

import json
import logging
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

log = logging.getLogger('price_track.approval_submission')

from price_track.calculations.low_contribution_margin import overall_cm_below_warning_threshold
from price_track.config import get_settings
from price_track.db.transactions import price_transaction
from price_track.policies.local_dev_nine_personas import (
    dev_persona_shared_case_read_enabled,
    local_dev_persona_policy_active,
)
from price_track.repositories.approval_writes import ApprovalWriteRepository
from price_track.repositories.governance import GovernanceRepository
from price_track.repositories.notifications import NotificationRepository
from price_track.repositories.scenarios import ASSUMPTIONS, ScenarioRepository
from price_track.calculations.financial_assumptions import draft_assumption_blockers
from price_track.services.approval_commands import SubmissionContext, assess_business_submission_blockers
from price_track.services.case_access import CaseAccessContext, CaseAccessService
from price_track.policies.governance_band import normalize_governance_bands
from price_track.services.governance import select_band
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision
from price_track.services.draft_financial_context import resolve_draft_financial_context
from price_track.services.draft_saved_calculation import DraftSavedCalculationService
from price_track.services.financial_snapshot import (
    approval_submission_snapshot_readiness,
    financial_snapshot_readiness,
    normalize_financial_snapshot_dict,
)
from price_track.repositories.versions import VersionRepository
from price_track.services.case_event_write import record_case_event
from price_track.services.snapshots import SnapshotPreparationService
from price_track.services.version_abandon import (
    abandon_provisional_contract,
    abandon_unsubmitted_provisional,
    find_abandonable_provisional_rows,
)
from price_track.services.approval_workflow_labels import workflow_status_for_active_step
from price_track.services.approval_workflow_notify import ApprovalWorkflowNotifier
from price_track.diagnostics.approval_sql import (
    active_database_name,
    approval_sql_phase,
    log_unhandled_preview_failure,
)
from price_track.calculations.approved_core import (
    CALCULATION_REVISION_LABEL,
    OFFSHORE_GM_TARGET,
    ONSHORE_GM_TARGET,
)
from price_track.repositories.approvals import ApprovalReadRepository
from price_track.services.approval_reviewer_resolution import (
    resolve_submission_reviewer_user_id,
    reviewer_resolution_blockers,
)
from price_track.services.approval_financial_snapshot import (
    log_snapshot_transition,
    resolve_approval_financial_snapshot,
)


def _financial_preview_dict_for_submit_preview(
    session,
    case_id: UUID,
    draft_id,
    state: dict,
    version_row: dict | None,
    *,
    opportunity_reader=None,
) -> dict | None:
    snapshot, source = resolve_approval_financial_snapshot(
        session,
        case_id,
        UUID(str(draft_id)),
        state,
        version_row,
        opportunity_reader=opportunity_reader,
    )
    log_snapshot_transition(
        log,
        phase='submit_preview_snapshot_resolved',
        case_id=case_id,
        draft_id=UUID(str(draft_id)),
        state=state,
        version_row=version_row,
        snapshot=snapshot,
        snapshot_source=source,
    )
    return snapshot


def _preview_financial(snapshot_preview: dict | None) -> dict:
    normalized = normalize_financial_snapshot_dict(snapshot_preview)
    if not normalized:
        raise HTTPException(409, 'Submitted version financial snapshot unavailable')
    regions = normalized.get('provisional_regions') or {}
    on = regions.get('Onshore') or {}
    off = regions.get('Offshore') or {}
    return {
        'onshore_cost': Decimal(str(on.get('resource_cost', 0) or 0)),
        'offshore_cost': Decimal(str(off.get('resource_cost', 0) or 0)),
        'bench_cost': Decimal(str(normalized.get('provisional_bench_cost', 0) or 0)),
        'additional_cost': Decimal(str(normalized.get('saved_additional_cost', 0) or 0)),
        'total_cost': Decimal(str(normalized.get('provisional_total_cost', 0) or 0)),
        'total_revenue': Decimal(str(normalized.get('provisional_total_revenue', 0) or 0)),
        'overall_cm_pct': (
            Decimal(str(normalized['provisional_overall_cm_pct']))
            if normalized.get('provisional_overall_cm_pct') is not None
            else None
        ),
        'total_projected_gm_pct': (
            Decimal(str(normalized['actual_overall_gm_pct']))
            if normalized.get('actual_overall_gm_pct') is not None
            else None
        ),
        'projected_onshore_gm_pct': (
            Decimal(str(normalized['projected_onshore_gm_pct']))
            if normalized.get('projected_onshore_gm_pct') is not None
            else ONSHORE_GM_TARGET
        ),
        'projected_offshore_gm_pct': (
            Decimal(str(normalized['projected_offshore_gm_pct']))
            if normalized.get('projected_offshore_gm_pct') is not None
            else OFFSHORE_GM_TARGET
        ),
        'actual_onshore_gm_pct': (
            Decimal(str(normalized['actual_onshore_gm_pct']))
            if normalized.get('actual_onshore_gm_pct') is not None
            else None
        ),
        'actual_offshore_gm_pct': (
            Decimal(str(normalized['actual_offshore_gm_pct']))
            if normalized.get('actual_offshore_gm_pct') is not None
            else None
        ),
    }


def _resolve_local_dev_reviewer_user_id(session, role_key: str) -> UUID | None:
    email_map = {
        'sales': 'sales.lead@example.com',
        'sales_lead': 'sales.lead@example.com',
        'SalesLead': 'sales.lead@example.com',
        'bu_head': 'neha.kapoor@example.com',
        'BU': 'neha.kapoor@example.com',
        'evp': 'evp@example.com',
        'EVP': 'evp@example.com',
    }
    email = email_map.get(role_key) or email_map.get(str(role_key).lower())
    if not email:
        return None
    row = session.execute(
        text(
            "SELECT id FROM dbo.auth_users WHERE LOWER(email)=:e AND status=N'active'",
        ),
        {'e': email.lower()},
    ).scalar()
    return UUID(str(row)) if row else None


class ApprovalSubmissionService:
    def __init__(self, session, principal, *, opportunity_reader=None):
        self.session = session
        self.principal = principal
        self.opportunity_reader = opportunity_reader
        self.scope = ResourceService(session, principal)
        self.scenarios = ScenarioRepository(session)
        self.governance = GovernanceRepository(session)
        self.writes = ApprovalWriteRepository(session)
        self.notifications = NotificationRepository(session)

    def _submission_context(self, case_id: UUID, draft_id, state, version_row) -> SubmissionContext:
        draft = state['draft']
        result = None
        if version_row and version_row.get('version_id'):
            result = self.session.execute(
                text(
                    '''SELECT total_projected_gm_pct, total_revenue, total_cost
                       FROM pt.version_financial_result WHERE version_id=:v''',
                ),
                {'v': str(version_row['version_id'])},
            ).mappings().first()
        revision = current_revision(state)
        read = ApprovalReadRepository(self.session)
        latest_status = read.latest_request_status(case_id)
        pending_for_version = False
        if version_row and version_row.get('version_id'):
            pending_for_version = self.writes.pending_request_for_version(
                UUID(str(version_row['version_id'])),
            )
        return SubmissionContext(
            case_id=str(case_id),
            draft_id=str(draft_id),
            current_revision=revision,
            version_id=str(version_row['version_id']) if version_row else None,
            version_status=version_row['version_status'] if version_row else None,
            captured_revision=version_row['captured_draft_revision'] if version_row else None,
            saved_revision=draft.get('saved_revision'),
            financial_result=dict(result) if result else None,
            effective_governance_count=len(self.governance.effective_versions()),
            provisional_promotion_blocked=not self.writes.contract_available(),
            latest_request_status=latest_status,
            pending_request_for_version=pending_for_version,
        )

    def _pre_capture_financial(self, case_id: UUID, draft_id, state: dict) -> dict:
        import os

        draft = state.get('draft') or {}
        log_snapshot_transition(
            log,
            phase='pre_capture_financial_enter',
            case_id=case_id,
            draft_id=UUID(str(draft_id)),
            state=state,
            version_row=None,
            snapshot=None,
            snapshot_source=None,
        )
        snapshot, source = resolve_approval_financial_snapshot(
            self.session,
            case_id,
            UUID(str(draft_id)),
            state,
            None,
            opportunity_reader=self.opportunity_reader,
        )
        log_snapshot_transition(
            log,
            phase='pre_capture_snapshot_resolved',
            case_id=case_id,
            draft_id=UUID(str(draft_id)),
            state=state,
            version_row=None,
            snapshot=snapshot,
            snapshot_source=source,
        )
        if not snapshot:
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'blockers': [
                        'Durable saved financial preview is required before version capture '
                        '(explicit Save Draft with captured financial preview)',
                    ],
                    'phase': 'pre_capture_financial',
                },
            )
        normalized, blockers = approval_submission_snapshot_readiness(snapshot)
        mapped = _preview_financial(normalized)
        if os.environ.get('APP_ENV', 'development') == 'development' or os.environ.get('PT_DEBUG_TRACE'):
            log.info(
                'approval_snapshot_transition %s',
                {
                    'phase': 'pre_capture_financial_mapped',
                    'case_id': str(case_id),
                    'draft_id': str(draft_id),
                    'saved_revision': draft.get('saved_revision'),
                    'financial_snapshot_source': source,
                    'actual_overall_gm_pct': normalized.get('actual_overall_gm_pct'),
                    'governance_routing_gm': mapped.get('total_projected_gm_pct'),
                    'blockers': blockers,
                    'quote_blockers': snapshot.get('quote_blockers'),
                },
            )
        if blockers or normalized is None:
            log.info(
                'approval_snapshot_transition %s',
                {
                    'phase': 'pre_capture_financial_rejected',
                    'case_id': str(case_id),
                    'reason': 'approval_submission_snapshot_readiness',
                    'blockers': blockers,
                },
            )
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'blockers': blockers
                    or ['Financial snapshot is incomplete for submission capture'],
                    'phase': 'pre_capture_financial',
                },
            )
        log_snapshot_transition(
            log,
            phase='pre_capture_financial_passed',
            case_id=case_id,
            draft_id=UUID(str(draft_id)),
            state=state,
            version_row=None,
            snapshot=normalized,
            snapshot_source=source,
        )
        return normalized

    def _record_provisional_capture_abandoned(self, case_id: UUID, audit: dict) -> None:
        record_case_event(
            self.session,
            case_id=case_id,
            actor_user_id=self.principal.user_id,
            event_type='ProvisionalCaptureAbandoned',
            details=audit,
        )

    def _abandon_eligible_incomplete_provisionals(self, case_id: UUID, draft_id: UUID) -> None:
        rows = find_abandonable_provisional_rows(
            self.session,
            case_id=case_id,
            draft_id=draft_id,
        )
        if not rows:
            return
        if not abandon_provisional_contract(self.session):
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'blockers': [
                        'Blocked provisional pricing version requires P3 recovery '
                        '(step6g_p3_abandon_unsubmitted_provisional_apply.sql) before resubmit',
                    ],
                    'phase': 'provisional_recovery',
                },
            )
        for row in rows:
            version_id = str(row['version_id'])
            audit = abandon_unsubmitted_provisional(
                self.session,
                case_id=case_id,
                draft_id=draft_id,
                version_id=version_id,
            )
            self._record_provisional_capture_abandoned(case_id, audit)

    def _provisional_capture_usable(
        self,
        case_id: UUID,
        draft_id: UUID,
        state: dict | None,
        version_row: dict,
    ) -> bool:
        version_id = str(version_row['version_id'])
        if not self._provisional_preview_normalized(version_id):
            return False
        if state is None:
            return True
        snapshot, _source = resolve_approval_financial_snapshot(
            self.session,
            case_id,
            UUID(str(draft_id)),
            state,
            version_row,
            opportunity_reader=self.opportunity_reader,
        )
        _normalized, blockers = approval_submission_snapshot_readiness(snapshot)
        return _normalized is not None and not blockers

    def _provisional_preview_normalized(self, version_id: str) -> dict | None:
        raw = self.session.scalar(
            text(
                'SELECT preview_json FROM pt.version_provisional_result WHERE version_id=:v',
            ),
            {'v': version_id},
        )
        if not raw:
            return None
        parsed = json.loads(raw)
        normalized, _blockers = financial_snapshot_readiness(
            parsed if isinstance(parsed, dict) else None,
        )
        return normalized

    def _ensure_provisional_version(
        self,
        case_id: UUID,
        draft_id: UUID,
        revision: str,
        state: dict | None = None,
    ) -> dict:
        row = self.session.execute(
            text(
                '''SELECT TOP (1) version_id, version_number, version_status, captured_draft_revision
                   FROM pt.pricing_version
                   WHERE case_id=:c AND source_draft_id=:d AND captured_draft_revision=:r
                   ORDER BY version_number DESC''',
            ),
            {
                'c': str(case_id),
                'd': str(draft_id),
                'r': revision,
            },
        ).mappings().first()
        if row:
            version_id = str(row['version_id'])
            if self._provisional_capture_usable(case_id, draft_id, state, dict(row)):
                return dict(row)
            self._abandon_eligible_incomplete_provisionals(case_id, draft_id)
            row = self.session.execute(
                text(
                    '''SELECT TOP (1) version_id, version_number, version_status, captured_draft_revision
                       FROM pt.pricing_version
                       WHERE case_id=:c AND source_draft_id=:d AND captured_draft_revision=:r
                       ORDER BY version_number DESC''',
                ),
                {'c': str(case_id), 'd': str(draft_id), 'r': revision},
            ).mappings().first()
            if row and self._provisional_capture_usable(case_id, draft_id, state, dict(row)):
                return dict(row)
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'blockers': [
                        'Provisional pricing version for this saved revision remains incomplete '
                        'after recovery. Save Draft to advance the saved revision, then submit again.',
                    ],
                    'version_id': version_id,
                    'phase': 'ensure_provisional_version',
                },
            )

        self._abandon_eligible_incomplete_provisionals(case_id, draft_id)

        snap = SnapshotPreparationService(
            self.session,
            self.principal,
            opportunity_reader=self.opportunity_reader,
        )
        candidate = snap.prepare(case_id, revision, use_nested_transaction=False)
        versions = VersionRepository(self.session)
        try:
            version_number = versions.allocate_capture_version_number(case_id)
        except ValueError as err:
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'blockers': [str(err)],
                    'phase': 'version_number_allocation',
                },
            ) from err
        candidate = replace(candidate, version_number=version_number)
        captured = snap.persist(candidate, use_nested_transaction=False)
        return dict(captured)

    def _case_header_row(self, case_id: UUID) -> dict | None:
        has_display = self.session.scalar(
            text(
                "SELECT CASE WHEN COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NOT NULL THEN 1 ELSE 0 END",
            ),
        )
        if has_display:
            sql = (
                'SELECT opportunity_id, proposal_number, case_display_id '
                'FROM pt.pricing_case WHERE case_id=:c'
            )
        else:
            sql = 'SELECT opportunity_id, proposal_number FROM pt.pricing_case WHERE case_id=:c'
        row = self.session.execute(text(sql), {'c': str(case_id)}).mappings().first()
        return dict(row) if row else None

    def _load_snapshot_preview(self, version_id: str) -> dict:
        raw = self.session.scalar(
            text(
                'SELECT preview_json FROM pt.version_provisional_result WHERE version_id=:v',
            ),
            {'v': version_id},
        )
        if not raw:
            raise HTTPException(409, 'Submitted version missing provisional financial snapshot')
        return json.loads(raw)

    def _opportunity_amount(self, opportunity_id: str | None) -> Decimal | None:
        if not opportunity_id or self.opportunity_reader is None:
            return None
        try:
            opp = self.opportunity_reader.get(opportunity_id)
            val = opp.get('order_value') if opp else None
            return Decimal(str(val)) if val is not None else None
        except Exception:
            return None

    def _submit_trace(self, phase: str, case_id: UUID, **fields) -> None:
        settings = get_settings()
        if settings.app_env != 'development' and not __import__('os').environ.get('PT_DEBUG_TRACE'):
            return
        parts = [f'phase={phase}', f'case_id={case_id}']
        for key, value in fields.items():
            parts.append(f'{key}={value}')
        log.info('[PT-submit-trace] %s', ' '.join(parts))

    def _authoritative_submit_financial(
        self,
        case_id: UUID,
        draft_id,
        state: dict,
        version_row: dict,
    ) -> dict:
        normalized, source = resolve_approval_financial_snapshot(
            self.session,
            case_id,
            UUID(str(draft_id)),
            state,
            version_row,
            opportunity_reader=self.opportunity_reader,
        )
        log_snapshot_transition(
            log,
            phase='confirmed_submit_snapshot_resolved',
            case_id=case_id,
            draft_id=UUID(str(draft_id)),
            state=state,
            version_row=version_row,
            snapshot=normalized,
            snapshot_source=source,
        )
        if not normalized:
            raise HTTPException(409, 'Submitted version financial snapshot unavailable')
        return normalized

    def submit(self, case_id: UUID) -> dict:
        if not self.writes.contract_available():
            raise HTTPException(
                409,
                {
                    'ready': False,
                    'persistence': 'blocked-unverified-contract',
                    'blockers': [
                        'Persisted approval submission transaction is unverified',
                        'Apply step6g_submission_workflow_apply.sql with @CONFIRM_APPLY=1',
                    ],
                },
            )
        settings = get_settings()
        with price_transaction(self.session):
            self._submit_trace('transaction_begin', case_id)
            draft_row = self.scope.repo.draft(case_id)
            if not draft_row:
                raise HTTPException(404, 'Working Draft not found')
            ctx_access = CaseAccessContext(
                case_id=case_id,
                created_by=UUID(str(draft_row['created_by'])),
                draft_id=UUID(str(draft_row['draft_id'])),
                draft_status=draft_row['draft_status'],
            )
            access = CaseAccessService(self.session, self.principal)
            if not access.can_mutate_working_draft_content(ctx_access):
                raise HTTPException(403, 'Pricing case write access required to submit for approval')

            draft_id = self.scope.scope(case_id, write=True)
            state = self.scenarios.current_state(draft_id)
            revision = current_revision(state)
            self._submit_trace(
                'draft_locked',
                case_id,
                draft_id=draft_id,
                revision=revision,
                saved_revision=state['draft'].get('saved_revision'),
            )
            self._pre_capture_financial(case_id, draft_id, state)
            log_snapshot_transition(
                log,
                phase='provisional_version_resolution_enter',
                case_id=case_id,
                draft_id=UUID(str(draft_id)),
                state=state,
                version_row=None,
                snapshot=None,
                snapshot_source=None,
            )
            version_row = self._ensure_provisional_version(
                case_id,
                UUID(str(draft_id)),
                revision,
                state,
            )
            log_snapshot_transition(
                log,
                phase='provisional_version_resolution_complete',
                case_id=case_id,
                draft_id=UUID(str(draft_id)),
                state=state,
                version_row=version_row,
                snapshot=None,
                snapshot_source=None,
            )
            self._submit_trace(
                'provisional_version_resolved',
                case_id,
                version_id=version_row.get('version_id'),
                version_status=version_row.get('version_status'),
            )
            sub_ctx = self._submission_context(case_id, draft_id, state, version_row)
            blockers = assess_business_submission_blockers(sub_ctx)
            blockers.extend(
                draft_assumption_blockers({key: state['draft'].get(key) for key in ASSUMPTIONS}),
            )
            fin_ctx = resolve_draft_financial_context(
                self.session,
                case_id,
                UUID(str(draft_id)),
                opportunity_reader=self.opportunity_reader,
            )
            if fin_ctx.get('is_renewal'):
                for msg in fin_ctx.get('context_blockers') or []:
                    if str(msg).startswith('FIN-COLA'):
                        blockers.append(
                            msg.replace('FIN-COLA:', '').strip()
                            or 'Regional COLA must be configured for this renewal region',
                        )
            if blockers:
                self._submit_trace('business_blockers', case_id, blockers=len(blockers))
                raise HTTPException(409, {'ready': False, 'blockers': blockers, 'phase': 'business_governance'})

            normalized_financial = self._authoritative_submit_financial(
                case_id,
                draft_id,
                state,
                version_row,
            )
            preview = _preview_financial(normalized_financial)
            log_snapshot_transition(
                log,
                phase='governance_routing_gm',
                case_id=case_id,
                draft_id=UUID(str(draft_id)),
                state=state,
                version_row=version_row,
                snapshot=normalized_financial,
                snapshot_source='confirmed_submit',
            )
            self._submit_trace(
                'financial_snapshot_resolved',
                case_id,
                total_revenue=str(preview['total_revenue']),
                total_cost=str(preview['total_cost']),
                governance_gm=str(preview['total_projected_gm_pct']),
            )
            if preview['total_cost'] <= 0 or preview['total_revenue'] <= 0:
                self._submit_trace('financial_incomplete', case_id)
                raise HTTPException(
                    409,
                    {'ready': False, 'detail': 'Submitted financial snapshot is incomplete', 'phase': 'financial_validation'},
                )

            gov_versions = self.governance.effective_versions()
            if len(gov_versions) != 1:
                raise HTTPException(409, 'Exactly one approved effective governance version is required')
            governance_version_id = UUID(str(dict(gov_versions[0])['governance_version_id']))

            case_row = self._case_header_row(case_id)
            revenue = self._opportunity_amount(case_row['opportunity_id'] if case_row else None)
            if revenue is None:
                raise HTTPException(
                    409,
                    'Verified Salesforce opportunity amount is required for governance approval routing',
                )
            gm = preview['total_projected_gm_pct']
            if gm is None:
                raise HTTPException(
                    409,
                    {
                        'ready': False,
                        'phase': 'governance_routing',
                        'blockers': [
                            'Achieved overall GM is unavailable (FIN-07). Governance routing requires '
                            'actual_overall_gm_pct from the saved financial snapshot; zero or CM '
                            'must not be substituted.',
                        ],
                    },
                )
            band = select_band(normalize_governance_bands(self.governance.bands(governance_version_id)), revenue, gm)
            approver_rows = self.governance.approvers(band['band_id'])
            if not approver_rows:
                raise HTTPException(409, 'Governance approver sequence is not configured for the selected band')
            route = {
                'band_id': band['band_id'],
                'revenue': str(revenue),
                'gm': str(gm),
                'sequence': [
                    {
                        'role': r['approver_role_key'],
                        'sequence_number': r['sequence_number'],
                    }
                    for r in sorted(approver_rows, key=lambda x: x['sequence_number'])
                ],
            }

            version_id = UUID(str(version_row['version_id']))
            if self.writes.pending_request_for_version(version_id):
                raise HTTPException(409, 'An approval request is already pending for this pricing version')

            approver_plan = []
            for row in sorted(approver_rows, key=lambda x: x['sequence_number']):
                role_key = str(row['approver_role_key'])
                reviewer = resolve_submission_reviewer_user_id(
                    self.session,
                    case_id,
                    role_key,
                    settings=settings,
                )
                if reviewer is None and self.writes.reviewer_user_id_required_on_approval_step():
                    resolution_blockers = reviewer_resolution_blockers(
                        self.session,
                        case_id,
                        role_key,
                        settings=settings,
                    )
                    raise HTTPException(
                        409,
                        {
                            'ready': False,
                            'phase': 'approval_step_reviewer',
                            'blockers': resolution_blockers
                            or [
                                f'No active reviewer user resolved for governance role {role_key!r} '
                                '(assign pt.case_assignment or verify dbo.auth_users for local personas)',
                            ],
                        },
                    )
                approver_plan.append((int(row['sequence_number']), role_key, reviewer))

            with approval_sql_phase(log, 'promote_version_submitted', case_id, self.session):
                self.writes.promote_version_submitted(
                    version_id=version_id,
                    actor_id=self.principal.user_id,
                    governance_version_id=governance_version_id,
                )
            self._submit_trace('version_promoted_submitted', case_id, version_id=str(version_id))

            if not self.session.scalar(
                text('SELECT TOP (1) 1 FROM pt.version_financial_result WHERE version_id=:v'),
                {'v': str(version_id)},
            ):
                financial_amounts = {
                    'onshore_cost': preview['onshore_cost'],
                    'offshore_cost': preview['offshore_cost'],
                    'bench_cost': preview['bench_cost'],
                    'additional_cost': preview['additional_cost'],
                    'total_cost': preview['total_cost'],
                    'total_revenue': preview['total_revenue'],
                    'projected_onshore_gm_pct': preview['projected_onshore_gm_pct'],
                    'projected_offshore_gm_pct': preview['projected_offshore_gm_pct'],
                    'calculator_revision': CALCULATION_REVISION_LABEL,
                }
                if preview['total_projected_gm_pct'] is not None:
                    financial_amounts['total_projected_gm_pct'] = preview['total_projected_gm_pct']
                if preview['overall_cm_pct'] is not None:
                    financial_amounts['cm_pct'] = preview['overall_cm_pct']
                if preview.get('actual_onshore_gm_pct') is not None:
                    financial_amounts['actual_onshore_gm_pct'] = preview['actual_onshore_gm_pct']
                if preview.get('actual_offshore_gm_pct') is not None:
                    financial_amounts['actual_offshore_gm_pct'] = preview['actual_offshore_gm_pct']
                draft_saved_at = (state.get('draft') or {}).get('saved_at')
                with approval_sql_phase(log, 'insert_version_financial_result', case_id, self.session):
                    self.writes.insert_version_financial_result(
                        version_id=version_id,
                        amounts=financial_amounts,
                        calculated_at=draft_saved_at
                        if isinstance(draft_saved_at, datetime)
                        else None,
                    )

            with approval_sql_phase(log, 'create_approval_request', case_id, self.session):
                request_id = self.writes.create_submission(
                    version_id=version_id,
                    governance_version_id=governance_version_id,
                    actor_id=self.principal.user_id,
                    route_snapshot=json.dumps(route, default=str),
                )
            first_step = None
            for sequence_number, role_key, reviewer in approver_plan:
                with approval_sql_phase(log, 'insert_approval_step', case_id, self.session):
                    step_id = self.writes.insert_approval_step(
                        request_id=request_id,
                        sequence_number=sequence_number,
                        reviewer_role_key=role_key,
                        reviewer_user_id=reviewer,
                        status='Pending' if first_step is None else 'Waiting',
                    )
                if first_step is None:
                    first_step = step_id

            low_cm_notification_id = None
            cm = preview['overall_cm_pct']
            if cm is not None and overall_cm_below_warning_threshold(cm):
                evp_id = resolve_submission_reviewer_user_id(
                    self.session, case_id, 'evp', settings=settings,
                ) or _resolve_local_dev_reviewer_user_id(self.session, 'evp')
                if evp_id and local_dev_persona_policy_active(settings):
                    if not self.notifications.low_cm_exists_for_request(request_id, evp_id):
                        low_cm_notification_id = self.notifications.insert_low_cm_submission(
                            case_id=case_id,
                            recipient_user_id=evp_id,
                            approval_request_id=request_id,
                            version_id=version_id,
                        )

            first_role = sorted(approver_rows, key=lambda x: x['sequence_number'])[0]['approver_role_key']
            workflow_status = workflow_status_for_active_step(str(first_role), initial_submission=True)
            with approval_sql_phase(log, 'notify_workflow_progress', case_id, self.session):
                ApprovalWorkflowNotifier(self.session).notify_workflow_progress(
                    case_id=case_id,
                    approval_request_id=request_id,
                    version_id=version_id,
                    workflow_status=workflow_status,
                    include_all_route_participants=True,
                )

            with approval_sql_phase(log, 'update_case_status', case_id, self.session):
                self.writes.update_case_status(case_id, workflow_status)

            if self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
                event_details = {
                    'approval_request_id': str(request_id),
                    'version_id': str(version_id),
                    'version_number': int(version_row['version_number'])
                    if version_row.get('version_number') is not None
                    else None,
                    'workflow_status': workflow_status,
                    'initial_route': True,
                    'low_cm_notification_id': str(low_cm_notification_id)
                    if low_cm_notification_id
                    else None,
                }
                with approval_sql_phase(log, 'insert_case_event', case_id, self.session):
                    if self.writes._schema.column_exists('case_event', 'version_id'):
                        self.session.execute(
                            text(
                                '''INSERT INTO pt.case_event
                                   (event_id, case_id, version_id, actor_user_id, event_type,
                                    details_json, occurred_at)
                                   VALUES (:e, :c, :v, :a, N'ApprovalSubmitted', :d, SYSUTCDATETIME())''',
                            ),
                            {
                                'e': str(uuid4()),
                                'c': str(case_id),
                                'v': str(version_id),
                                'a': str(self.principal.user_id),
                                'd': json.dumps(event_details),
                            },
                        )
                    else:
                        self.session.execute(
                            text(
                                '''INSERT INTO pt.case_event
                                   (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
                                   VALUES (:e, :c, :a, N'ApprovalSubmitted', :d, SYSUTCDATETIME())''',
                            ),
                            {
                                'e': str(uuid4()),
                                'c': str(case_id),
                                'a': str(self.principal.user_id),
                                'd': json.dumps(event_details),
                            },
                        )

        return {
            'ready': True,
            'persistence': 'submitted',
            'case_id': str(case_id),
            'version_id': str(version_id),
            'request_id': str(request_id),
            'low_cm_notification_recorded': low_cm_notification_id is not None,
            'email_delivery': 'in_app_only',
            'route': route,
            'workflow_status': workflow_status,
        }

    def preview(self, case_id: UUID) -> dict:
        """Authoritative submit confirmation payload without persisting."""
        log.info(
            'submit_preview_enter case_id=%s session_database=%s',
            case_id,
            active_database_name(self.session),
        )
        try:
            with approval_sql_phase(log, 'working_draft_load', case_id, self.session):
                draft_row = self.scope.repo.draft(case_id)
                if not draft_row:
                    raise HTTPException(404, 'Working Draft not found')
                draft_id = self.scope.scope(case_id, write=False)
                state = self.scenarios.current_state(draft_id, for_update=False)
            revision = current_revision(state)
            with approval_sql_phase(log, 'resolve_captured_version', case_id, self.session):
                version_row = self.session.execute(
                    text(
                        '''SELECT TOP (1) version_id, version_number, version_status, captured_draft_revision
                           FROM pt.pricing_version
                           WHERE case_id=:c AND source_draft_id=:d AND captured_draft_revision=:r
                           ORDER BY version_number DESC''',
                    ),
                    {'c': str(case_id), 'd': str(draft_id), 'r': revision},
                ).mappings().first()
            with approval_sql_phase(log, 'submission_context', case_id, self.session):
                sub_ctx = self._submission_context(
                    case_id,
                    draft_id,
                    state,
                    dict(version_row) if version_row else None,
                )
            blockers = assess_business_submission_blockers(sub_ctx)
            blockers.extend(
                draft_assumption_blockers({key: state['draft'].get(key) for key in ASSUMPTIONS}),
            )
            with approval_sql_phase(log, 'provisional_snapshot', case_id, self.session):
                preview_dict = _financial_preview_dict_for_submit_preview(
                    self.session,
                    case_id,
                    draft_id,
                    state,
                    dict(version_row) if version_row else None,
                    opportunity_reader=self.opportunity_reader,
                )
            if preview_dict is None:
                if version_row:
                    blockers.append('Submitted version provisional financial snapshot is unavailable')
                else:
                    resolved = DraftSavedCalculationService(
                        self.session,
                        self.opportunity_reader,
                    ).resolve(
                        case_id,
                        UUID(str(draft_id)),
                        saved_revision=state['draft'].get('saved_revision'),
                        saved_at=state['draft'].get('saved_at'),
                    )
                    _, fin_blockers = financial_snapshot_readiness(
                        resolved.get('financial_preview') if isinstance(resolved, dict) else None,
                    )
                    if fin_blockers:
                        blockers.extend(fin_blockers)
                    else:
                        blockers.append(
                            'Durable Saved Calculation is required for submit preview '
                            '(explicit Save draft revision with captured financial preview)',
                        )
                case_row = None
                with approval_sql_phase(log, 'case_header', case_id, self.session):
                    case_row = self._case_header_row(case_id)
                return {
                    'case_id': str(case_id),
                    'case_display_id': case_row.get('case_display_id') if case_row else None,
                    'proposal_number': case_row.get('proposal_number') if case_row else None,
                    'version_id': str(version_row['version_id']) if version_row else None,
                    'captured_pricing_version': bool(version_row),
                    'blockers': blockers,
                    'ready': False,
                    'route': None,
                }
            normalized_preview, fin_blockers = approval_submission_snapshot_readiness(preview_dict)
            if fin_blockers:
                blockers.extend(fin_blockers)
                case_row = self._case_header_row(case_id)
                return {
                    'case_id': str(case_id),
                    'case_display_id': case_row.get('case_display_id') if case_row else None,
                    'proposal_number': case_row.get('proposal_number') if case_row else None,
                    'version_id': str(version_row['version_id']) if version_row else None,
                    'captured_pricing_version': bool(version_row),
                    'blockers': blockers,
                    'ready': False,
                    'route': None,
                }
            financial_preview = _preview_financial(normalized_preview)
            if financial_preview['total_projected_gm_pct'] is None and not any(
                'FIN-07' in b for b in blockers
            ):
                blockers.append(
                    'FIN-07: Achieved overall GM is unavailable. Configure project vertical and '
                    'Vertical GM Master ratios, then Save Draft to refresh the saved calculation.',
                )
            with approval_sql_phase(log, 'case_header', case_id, self.session):
                case_row = self._case_header_row(case_id)
            revenue = self._opportunity_amount(case_row['opportunity_id'] if case_row else None)
            route = None
            if not blockers and revenue is not None:
                with approval_sql_phase(log, 'governance_route', case_id, self.session):
                    gov_versions = self.governance.effective_versions()
                    if len(gov_versions) == 1:
                        governance_version_id = UUID(str(dict(gov_versions[0])['governance_version_id']))
                        gm = financial_preview['total_projected_gm_pct']
                        if gm is not None:
                            try:
                                band = select_band(
                                    normalize_governance_bands(
                                        self.governance.bands(governance_version_id),
                                    ),
                                    revenue,
                                    gm,
                                )
                                approver_rows = self.governance.approvers(band['band_id'])
                                route = {
                                    'band_id': band['band_id'],
                                    'revenue': str(revenue),
                                    'gm': str(gm),
                                    'sequence': [
                                        {
                                            'role': r['approver_role_key'],
                                            'sequence_number': r['sequence_number'],
                                        }
                                        for r in sorted(approver_rows, key=lambda x: x['sequence_number'])
                                    ],
                                }
                            except HTTPException:
                                blockers.append(
                                    'Governance route could not be resolved for this opportunity',
                                )
            low_cm = (
                financial_preview['overall_cm_pct'] is not None
                and overall_cm_below_warning_threshold(financial_preview['overall_cm_pct'])
            )
            payload = {
                'case_id': str(case_id),
                'case_display_id': case_row.get('case_display_id') if case_row else None,
                'proposal_number': case_row.get('proposal_number') if case_row else None,
                'version_id': str(version_row['version_id']) if version_row else None,
                'captured_pricing_version': bool(version_row),
                'opportunity_amount': str(revenue) if revenue is not None else None,
                'actual_overall_gm_pct': (
                    str(financial_preview['total_projected_gm_pct'])
                    if financial_preview['total_projected_gm_pct'] is not None
                    else None
                ),
                'overall_cm_pct': str(
                    financial_preview['overall_cm_pct'],
                )
                if financial_preview['overall_cm_pct'] is not None
                else None,
                'low_cm_warning': low_cm,
                'blockers': blockers,
                'ready': not blockers and route is not None,
                'route': route,
            }
            log.info(
                'submit_preview_ready case_id=%s ready=%s blocker_count=%s governance_count=%s '
                'contract_available=%s',
                case_id,
                payload['ready'],
                len(blockers),
                sub_ctx.effective_governance_count,
                not sub_ctx.provisional_promotion_blocked,
            )
            return payload
        except HTTPException:
            raise
        except SQLAlchemyError:
            raise
        except Exception as exc:
            log_unhandled_preview_failure(log, case_id=case_id, session=self.session, exc=exc)
            raise