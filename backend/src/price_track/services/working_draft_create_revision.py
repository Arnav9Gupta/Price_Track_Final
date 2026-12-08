"""Create a new logical editable draft from an immutable captured pricing version."""
from __future__ import annotations

import json
from dataclasses import replace
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.transactions import price_transaction
from price_track.repositories.approvals import ApprovalReadRepository
from price_track.repositories.cases import CaseRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.case_access import CaseAccessContext, CaseAccessService
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision
from price_track.services.working_draft_revise import REOPEN_DENIED_CASE_STATUSES


class WorkingDraftCreateRevisionService:
    def __init__(self, session, principal, repository=None, scope_service=None, approvals=None, cases=None):
        self.session = session
        self.principal = principal
        self.repo = repository or ScenarioRepository(session)
        self.scope = scope_service or ResourceService(session, principal)
        self.approvals = approvals or ApprovalReadRepository(session)
        self.cases = cases or CaseRepository(session)
        self.case_access = self.scope.case_access

    def _context(self, case_id, draft_row) -> CaseAccessContext:
        return CaseAccessContext(
            case_id=UUID(str(case_id)),
            created_by=UUID(str(draft_row['created_by'])),
            draft_id=UUID(str(draft_row['draft_id'])),
            draft_status=draft_row['draft_status'],
        )

    def _authorize_create(self, ctx: CaseAccessContext) -> None:
        self.case_access.authorize(ctx, write=True)
        if not self.case_access.can_reopen_locked_draft(ctx):
            raise HTTPException(403, 'Only the assigned Tech COE may create a revised pricing draft')

    def _source_version(self, case_id: UUID, version_number: int) -> dict:
        row = self.session.execute(
            text(
                '''
                SELECT version_id, version_number, version_status
                FROM pt.pricing_version WITH (UPDLOCK, HOLDLOCK)
                WHERE case_id=:case_id AND version_number=:n
                ''',
            ),
            {'case_id': str(case_id), 'n': version_number},
        ).mappings().first()
        if row is None:
            raise HTTPException(404, 'Source pricing version not found')
        return dict(row)

    def _duplicate_revision_guard(self, case_id: UUID, source_version_number: int) -> None:
        existing = self.session.execute(
            text(
                '''
                SELECT TOP (1) 1
                FROM pt.case_event
                WHERE case_id=:c AND event_type=N'RevisedDraftCreated'
                  AND JSON_VALUE(
                      CASE WHEN ISJSON(details_json)=1 THEN details_json ELSE N'{}' END,
                      '$.source_version_number'
                  ) = :src
                ''',
            ),
            {'c': str(case_id), 'src': str(source_version_number)},
        ).scalar()
        if existing and self.session.execute(
            text(
                '''SELECT draft_status FROM pt.working_draft WHERE case_id=:c''',
            ),
            {'c': str(case_id)},
        ).scalar() == 'Editable':
            raise HTTPException(409, 'A revised draft for this source version was already created')

    def _replace_draft_from_version(self, draft_id: UUID, version_id: UUID, actor_id: UUID) -> None:
        self.repo.execute('DELETE FROM pt.draft_resource WHERE draft_id=:d', {'d': str(draft_id)})
        self.repo.execute('DELETE FROM pt.draft_additional_cost WHERE draft_id=:d', {'d': str(draft_id)})
        resources = self.session.execute(
            text(
                '''
                SELECT delivery_side, category_snapshot, role_ref, experience_snapshot,
                       location_type, people, months, billability_pct, unused_capacity_covered,
                       original_cost_rate, original_price_rate, effective_cost_rate, effective_price_rate,
                       rate_source_ref, rate_currency, notes, source_draft_resource_id
                FROM pt.version_resource
                WHERE version_id=:v
                ORDER BY version_resource_id
                ''',
            ),
            {'v': str(version_id)},
        ).mappings().all()
        cols = (
            'draft_resource_id', 'draft_id', 'delivery_side', 'category_snapshot', 'role_ref',
            'experience_snapshot', 'location_type', 'people', 'months', 'billability_pct',
            'unused_capacity_covered', 'original_cost_rate', 'original_price_rate',
            'effective_cost_rate', 'effective_price_rate', 'rate_source_ref', 'rate_currency', 'notes',
        )
        for row in resources:
            payload = {k: row.get(k) for k in cols if k not in ('draft_resource_id', 'draft_id')}
            payload['draft_resource_id'] = str(uuid4())
            payload['draft_id'] = str(draft_id)
            self.repo.execute(
                text(
                    'INSERT INTO pt.draft_resource (' + ','.join(cols) + ') VALUES (' + ','.join(':' + c for c in cols) + ')',
                ),
                payload,
            )
        costs = self.session.execute(
            text(
                '''
                SELECT cost_type_id, quantity, unit_cost, months, total_cost
                FROM pt.version_additional_cost
                WHERE version_id=:v
                ORDER BY version_cost_id
                ''',
            ),
            {'v': str(version_id)},
        ).mappings().all()
        now = self.session.execute(text('SELECT SYSUTCDATETIME() AS t')).mappings().first()['t']
        for row in costs:
            total = row['total_cost']
            self.repo.execute(
                text(
                    '''
                    INSERT INTO pt.draft_additional_cost
                    (draft_cost_id, draft_id, cost_type_id, committed_quantity, committed_unit_cost,
                     committed_months, committed_total_cost, saved_by, saved_at, updated_at)
                    VALUES (:id, :d, :cost_type_id, :quantity, :unit_cost, :months, :total, :actor, :now, :now)
                    ''',
                ),
                {
                    'id': str(uuid4()),
                    'd': str(draft_id),
                    'cost_type_id': str(row['cost_type_id']),
                    'quantity': row['quantity'],
                    'unit_cost': row['unit_cost'],
                    'months': row['months'],
                    'total': total,
                    'actor': str(actor_id),
                    'now': now,
                },
            )

    def create(self, case_id: UUID, source_version_number: int) -> dict:
        if source_version_number < 1:
            raise HTTPException(422, 'Invalid source version number')
        try:
            with price_transaction(self.session):
                draft_row = self.scope.repo.draft(case_id, write=True)
                if not draft_row:
                    raise HTTPException(404, 'Working Draft not found')
                ctx = self._context(case_id, draft_row)
                self._authorize_create(ctx)
                case_row = self.cases.get(case_id)
                if case_row is None:
                    raise HTTPException(404, 'Pricing Case not found')
                case_status = str(case_row.get('case_status') or '')
                source = self._source_version(case_id, source_version_number)
                status = str(source.get('version_status') or '')
                latest_req = self.approvals.latest_request_status(case_id)
                if latest_req == 'Pending':
                    raise HTTPException(
                        409,
                        'An approval request is still pending — revised draft creation is not permitted',
                    )
                if status == 'Returned':
                    if case_status not in {'Rework Required', 'Revision Requested'}:
                        raise HTTPException(409, 'Case is not in rework — cannot branch from a returned version')
                elif status == 'Approved':
                    if case_status in REOPEN_DENIED_CASE_STATUSES:
                        raise HTTPException(
                            409,
                            'Approved captured versions require an authorized revision workflow',
                        )
                elif status == 'Submitted':
                    raise HTTPException(409, 'Submitted versions cannot be revised while captured — use return or withdraw')
                else:
                    raise HTTPException(409, f'Source version status {status} is not eligible for revision')

                if draft_row['draft_status'] == 'Editable':
                    self._duplicate_revision_guard(case_id, source_version_number)
                    raise HTTPException(409, 'Working Draft is already editable — save or discard before creating another revision')
                if draft_row['draft_status'] != 'Locked':
                    raise HTTPException(409, f'Working Draft is {draft_row["draft_status"]} — cannot create revision')

                self._duplicate_revision_guard(case_id, source_version_number)
                draft_id = UUID(str(draft_row['draft_id']))
                version_id = UUID(str(source['version_id']))
                self.repo.lock_draft(draft_id)
                self._replace_draft_from_version(draft_id, version_id, self.principal.user_id)
                reopened = self.repo.reopen_locked_draft(case_id, draft_id)
                if not reopened:
                    raise HTTPException(409, 'Working Draft could not be reopened for revision')

                self.session.execute(
                    text(
                        '''UPDATE pt.pricing_case SET case_status=N'In Progress', updated_at=SYSUTCDATETIME()
                           WHERE case_id=:c''',
                    ),
                    {'c': str(case_id)},
                )
                logical_version = int(source_version_number) + 1
                if self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
                    self.session.execute(
                        text(
                            '''
                            INSERT INTO pt.case_event
                            (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
                            VALUES (:e, :c, :a, N'RevisedDraftCreated', :d, SYSUTCDATETIME())
                            ''',
                        ),
                        {
                            'e': str(uuid4()),
                            'c': str(case_id),
                            'a': str(self.principal.user_id),
                            'd': json.dumps(
                                {
                                    'source_version_number': source_version_number,
                                    'source_version_id': str(version_id),
                                    'logical_version_number': logical_version,
                                },
                            ),
                        },
                    )

                draft_row = dict(draft_row)
                draft_row['draft_status'] = 'Editable'
                state = self.repo.current_state(draft_id)
                editable_ctx = replace(ctx, draft_status='Editable')
                reader = getattr(self, 'opportunity_reader', None)
                if reader is not None and hasattr(self.session, 'execute'):
                    from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService

                    RenewalColaSnapshotService(
                        self.session,
                        opportunity_reader=reader,
                        actor_id=self.principal.user_id,
                    ).capture_if_missing(case_id, notify_cp=True)

                return {
                    'case_id': str(case_id),
                    'draft_id': str(draft_id),
                    'draft_status': 'Editable',
                    'current_revision': current_revision(state),
                    'logical_version_number': logical_version,
                    'source_version_number': source_version_number,
                    'resources_writable': self.case_access.can_write_resources(editable_ctx),
                    'effective_rates_writable': self.case_access.can_write_effective_rates(editable_ctx),
                    'revised': True,
                    'case_status': 'In Progress',
                }
        except SQLAlchemyError as exc:
            raise HTTPException(503, 'Revised draft creation is unavailable') from exc