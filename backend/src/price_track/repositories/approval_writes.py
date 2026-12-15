"""Transactional approval submission and low-CM notification persistence."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text

from price_track.repositories.approval_persistence_schema import (
    ApprovalPersistenceSchema,
    utc_calculation_timestamp,
)

# Must match step6g_submission_workflow_apply.sql:
# CONVERT(VARBINARY(128), CONVERT(VARCHAR(8), 'PTSUBMIT') + REPLICATE(CHAR(0), 120))
SUBMIT_CONTEXT_TOKEN = b'PTSUBMIT'
SUBMIT_CONTEXT_INFO = SUBMIT_CONTEXT_TOKEN + (b'\x00' * (128 - len(SUBMIT_CONTEXT_TOKEN)))


class ApprovalWriteRepository:
    def __init__(self, session):
        self.session = session
        self._schema = ApprovalPersistenceSchema(session)

    ACTIONABLE_REQUEST_STATUS = 'Pending'

    def reviewer_user_id_required_on_approval_step(self) -> bool:
        meta = self._schema.column_meta('approval_step', 'reviewer_user_id')
        return meta is not None and not meta['nullable']

    def contract_available(self) -> bool:
        from price_track.repositories.versions import VersionRepository

        if not VersionRepository(self.session).provisional_contract():
            return False
        for table in ('approval_request', 'approval_step'):
            if self.session.scalar(
                text("SELECT OBJECT_ID(:full, N'U')"),
                {'full': f'pt.{table}'},
            ) is None:
                return False
        definition = self.session.scalar(
            text(
                "SELECT OBJECT_DEFINITION(object_id) FROM sys.triggers WHERE name=N'TR_version_status_guard'",
            ),
        )
        if not definition:
            return False
        defn = str(definition)
        return (
            'PTSUBMIT' in defn
            and "N'Submitted'" in defn
            and 'Provisional' in defn
        )

    def decision_contract_available(self) -> bool:
        if not self.contract_available():
            return False
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.approval_decision', N'U')")) is None:
            return False
        required = {'decision_id', 'step_id', 'actor_user_id', 'decision', 'decided_at'}
        cols = {
            row[0]
            for row in self.session.execute(
                text(
                    '''SELECT c.name FROM sys.columns c
                       WHERE c.object_id=OBJECT_ID(N'pt.approval_decision')''',
                ),
            ).all()
        }
        return required.issubset(cols)

    def begin_submit_context(self) -> None:
        self.session.execute(text('SET CONTEXT_INFO 0x0'))
        self.session.execute(
            text('SET CONTEXT_INFO :ctx'),
            {'ctx': SUBMIT_CONTEXT_INFO},
        )

    def end_submit_context(self) -> None:
        self.session.execute(text('SET CONTEXT_INFO 0x0'))

    def promote_version_submitted(
        self,
        *,
        version_id: UUID,
        actor_id: UUID,
        governance_version_id: UUID,
        submitted_at: datetime | None = None,
    ) -> None:
        ts = (submitted_at or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(tzinfo=None)
        self.begin_submit_context()
        try:
            self.session.execute(
                text(
                    '''UPDATE pt.pricing_version
                       SET version_status=N'Submitted',
                           submitted_at=:ts,
                           submitted_by=:actor,
                           governance_version_id=:gov
                       WHERE version_id=:vid AND version_status=N'Provisional' ''',
                ),
                {
                    'vid': str(version_id),
                    'ts': ts,
                    'actor': str(actor_id),
                    'gov': str(governance_version_id),
                },
            )
        finally:
            self.end_submit_context()

    def insert_version_financial_result(
        self,
        *,
        version_id: UUID,
        amounts: dict,
        calculated_at: datetime | None = None,
    ) -> None:
        if self.session.scalar(
            text('SELECT OBJECT_ID(N\'pt.version_financial_result\', N\'U\')'),
        ) is None:
            raise RuntimeError('version_financial_result table missing')
        from price_track.calculations.approved_core import CALCULATION_REVISION_LABEL

        payload: dict[str, object] = {'version_id': str(version_id)}
        if self._schema.column_exists('version_financial_result', 'result_id'):
            payload.setdefault('result_id', str(uuid4()))
        if self._schema.column_exists('version_financial_result', 'calculator_revision'):
            payload.setdefault(
                'calculator_revision',
                amounts.get('calculator_revision') or CALCULATION_REVISION_LABEL,
            )
        legacy_cm = amounts.get('overall_cm_pct')
        if (
            legacy_cm is not None
            and self._schema.column_exists('version_financial_result', 'cm_pct')
            and 'cm_pct' not in amounts
        ):
            amounts = {**amounts, 'cm_pct': legacy_cm}
        for key, value in amounts.items():
            if key == 'calculated_at':
                continue
            if not self._schema.column_exists('version_financial_result', key):
                continue
            if value is None:
                meta = self._schema.column_meta('version_financial_result', key)
                if meta and not meta['nullable']:
                    raise ValueError(f'version_financial_result.{key} is required for submission')
                continue
            payload[key] = value
        if self._schema.column_exists('version_financial_result', 'calculated_at'):
            payload['calculated_at'] = utc_calculation_timestamp(
                explicit=amounts.get('calculated_at') or calculated_at,
            )
        self._schema.validate_insert_payload('version_financial_result', payload)
        self._execute_decimal_aware_insert('version_financial_result', payload)

    def _execute_decimal_aware_insert(self, table: str, payload: dict) -> None:
        import logging
        import os

        from sqlalchemy.exc import SQLAlchemyError

        from price_track.diagnostics.approval_sql import log_sql_decimal_bind_context
        from price_track.repositories.sql_decimal_persistence import (
            prepare_decimal_insert_payload,
            typed_insert_statement,
        )

        prepared, bind_diag = prepare_decimal_insert_payload(self._schema, table, payload)
        stmt = typed_insert_statement(f'pt.{table}', prepared, self._schema, table)
        if os.environ.get('PT_DEBUG_SQL_BIND', '').strip() == '1':
            logging.getLogger('price_track.approval.persistence').info(
                'sql_decimal_bind table=pt.%s bindings=%s',
                table,
                bind_diag,
            )
        try:
            self.session.execute(stmt, prepared)
        except (SQLAlchemyError, ValueError) as exc:
            phase = 'insert_version_financial_result' if table == 'version_financial_result' else table
            log_sql_decimal_bind_context(
                logging.getLogger('price_track.approval.persistence'),
                operation=phase,
                bindings=bind_diag,
                exc=exc,
            )
            raise

    def create_submission(
        self,
        *,
        version_id: UUID,
        governance_version_id: UUID,
        actor_id: UUID,
        route_snapshot: str,
        submitted_at: datetime | None = None,
    ) -> UUID:
        request_id = uuid4()
        ts = (submitted_at or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(tzinfo=None)
        self.session.execute(
            text(
                '''INSERT INTO pt.approval_request
                   (approval_request_id, version_id, governance_version_id,
                    status, submitted_at, requested_by, route_snapshot)
                   VALUES (:id, :vid, :gov, N'Pending', :ts, :actor, :route)''',
            ),
            {
                'id': str(request_id),
                'vid': str(version_id),
                'gov': str(governance_version_id),
                'ts': ts,
                'actor': str(actor_id),
                'route': route_snapshot,
            },
        )
        return request_id

    def insert_approval_step(
        self,
        *,
        request_id: UUID,
        sequence_number: int,
        reviewer_role_key: str,
        reviewer_user_id: UUID | None,
        status: str = 'Pending',
    ) -> UUID:
        if reviewer_user_id is None and self.reviewer_user_id_required_on_approval_step():
            raise ValueError(
                f'reviewer_user_id is required for approval_step (role={reviewer_role_key!r})',
            )
        step_id = uuid4()
        row = {
            'step_id': str(step_id),
            'approval_request_id': str(request_id),
            'reviewer_role_key': reviewer_role_key,
            'reviewer_user_id': str(reviewer_user_id) if reviewer_user_id else None,
            'sequence_number': sequence_number,
            'status': status,
        }
        cols = tuple(k for k, v in row.items() if v is not None)
        self.session.execute(
            text(
                f'INSERT INTO pt.approval_step ({",".join(cols)}) '
                f'VALUES ({",".join(":" + c for c in cols)})',
            ),
            {k: row[k] for k in cols},
        )
        return step_id

    def pending_request_for_version(self, version_id: UUID) -> bool:
        return bool(
            self.session.scalar(
                text(
                    '''SELECT TOP (1) 1 FROM pt.approval_request
                       WHERE version_id=:v AND status=N'Pending' ''',
                ),
                {'v': str(version_id)},
            ),
        )

    def lock_step_for_decision(
        self,
        *,
        step_id: UUID,
        approval_request_id: UUID,
        actor_id: UUID,
    ) -> dict:
        row = self.session.execute(
            text(
                '''SELECT s.step_id, s.status, s.reviewer_user_id, s.sequence_number,
                          r.status AS request_status, r.approval_request_id
                   FROM pt.approval_step AS s WITH (UPDLOCK, ROWLOCK)
                   INNER JOIN pt.approval_request AS r WITH (UPDLOCK, ROWLOCK)
                       ON r.approval_request_id = s.approval_request_id
                   WHERE s.step_id=:sid
                     AND s.approval_request_id=:rid
                     AND r.status=N'Pending' ''',
            ),
            {'sid': str(step_id), 'rid': str(approval_request_id)},
        ).mappings().first()
        if row is None:
            raise RuntimeError('Approval request or stage is not actionable')
        if str(row.get('reviewer_user_id', '')).lower() != str(actor_id).lower():
            raise RuntimeError('Actor is not the assigned reviewer for the locked stage')
        if row.get('status') != 'Pending':
            raise RuntimeError('Approval stage is not pending')
        decided = self.session.scalar(
            text(
                '''SELECT TOP (1) 1 FROM pt.approval_decision WITH (UPDLOCK, HOLDLOCK)
                   WHERE step_id=:sid''',
            ),
            {'sid': str(step_id)},
        )
        if decided:
            raise RuntimeError('Approval decision already recorded for this stage')
        return dict(row)

    def low_cm_escalation_exists(self, approval_request_id: UUID) -> bool:
        from price_track.repositories.notifications import NotificationRepository

        return NotificationRepository(self.session).low_cm_exists_for_request(approval_request_id)

    def record_decision(
        self,
        *,
        step_id: UUID,
        actor_id: UUID,
        decision: str,
        comments: str | None,
    ) -> UUID:
        decision_id = uuid4()
        ts = datetime.now(timezone.utc).replace(tzinfo=None)
        cols = {
            row[0]
            for row in self.session.execute(
                text(
                    '''SELECT c.name FROM sys.columns c
                       WHERE c.object_id=OBJECT_ID(N'pt.approval_decision')''',
                ),
            ).all()
        }
        row: dict[str, object] = {}
        if 'decision_id' in cols:
            row['decision_id'] = str(decision_id)
        if 'step_id' in cols:
            row['step_id'] = str(step_id)
        if 'actor_user_id' in cols:
            row['actor_user_id'] = str(actor_id)
        if 'decision' in cols:
            row['decision'] = decision
        if 'comments' in cols:
            row['comments'] = (comments or '').strip() or None
        if 'decided_at' in cols:
            row['decided_at'] = ts
        if not row:
            raise RuntimeError('approval_decision table missing expected columns')
        names = tuple(row.keys())
        self.session.execute(
            text(
                f'INSERT INTO pt.approval_decision ({",".join(names)}) '
                f'VALUES ({",".join(":" + n for n in names)})',
            ),
            row,
        )
        return decision_id

    def update_approval_step_status(self, step_id: UUID, status: str) -> None:
        self.session.execute(
            text('UPDATE pt.approval_step SET status=:st WHERE step_id=:id'),
            {'id': str(step_id), 'st': status},
        )

    def update_approval_request_status(self, request_id: UUID, status: str) -> None:
        self.session.execute(
            text('UPDATE pt.approval_request SET status=:st WHERE approval_request_id=:id'),
            {'id': str(request_id), 'st': status},
        )

    def mark_version_approved(self, *, version_id: UUID, actor_id: UUID) -> None:
        ts = datetime.now(timezone.utc).replace(tzinfo=None)
        params: dict[str, object] = {'vid': str(version_id), 'st': 'Approved', 'ts': ts, 'actor': str(actor_id)}
        set_parts = ['version_status=:st']
        if self.session.scalar(
            text(
                '''SELECT 1 FROM sys.columns WHERE object_id=OBJECT_ID(N'pt.pricing_version')
                   AND name=N'approved_at' ''',
            ),
        ):
            set_parts.append('approved_at=:ts')
        if self.session.scalar(
            text(
                '''SELECT 1 FROM sys.columns WHERE object_id=OBJECT_ID(N'pt.pricing_version')
                   AND name=N'approved_by' ''',
            ),
        ):
            set_parts.append('approved_by=:actor')
        self.session.execute(
            text(
                f'''UPDATE pt.pricing_version SET {", ".join(set_parts)}
                    WHERE version_id=:vid AND version_status=N'Submitted' ''',
            ),
            params,
        )

    def mark_version_returned(self, *, version_id: UUID) -> None:
        self.session.execute(
            text(
                '''UPDATE pt.pricing_version SET version_status=N'Returned'
                   WHERE version_id=:vid AND version_status=N'Submitted' ''',
            ),
            {'vid': str(version_id)},
        )

    def update_case_status(self, case_id: UUID, status: str) -> None:
        self.session.execute(
            text('UPDATE pt.pricing_case SET case_status=:st WHERE case_id=:id'),
            {'id': str(case_id), 'st': status},
        )
