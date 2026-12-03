"""Transactional approval submission and low-CM notification persistence."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text

# Must match step6g_submission_workflow_apply.sql:
# CONVERT(VARBINARY(128), CONVERT(VARCHAR(8), 'PTSUBMIT') + REPLICATE(CHAR(0), 120))
SUBMIT_CONTEXT_TOKEN = b'PTSUBMIT'
SUBMIT_CONTEXT_INFO = SUBMIT_CONTEXT_TOKEN + (b'\x00' * (128 - len(SUBMIT_CONTEXT_TOKEN)))


class ApprovalWriteRepository:
    def __init__(self, session):
        self.session = session

    def contract_available(self) -> bool:
        from price_track.repositories.versions import VersionRepository

        if not VersionRepository(self.session).provisional_contract():
            return False
        for table in ('approval_request', 'approval_step'):
            if self.session.scalar(
                text('SELECT OBJECT_ID(N:full, N\'U\')'),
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

    def insert_version_financial_result(self, *, version_id: UUID, amounts: dict) -> None:
        cols = {
            k: v
            for k, v in amounts.items()
            if v is not None
        }
        cols['version_id'] = str(version_id)
        if self.session.scalar(
            text('SELECT OBJECT_ID(N\'pt.version_financial_result\', N\'U\')'),
        ) is None:
            raise RuntimeError('version_financial_result table missing')
        names = tuple(cols)
        self.session.execute(
            text(
                f'INSERT INTO pt.version_financial_result ({",".join(names)}) '
                f'VALUES ({",".join(":" + n for n in names)})',
            ),
            cols,
        )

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

    def low_cm_escalation_exists(self, approval_request_id: UUID) -> bool:
        from price_track.repositories.notifications import NotificationRepository

        return NotificationRepository(self.session).low_cm_exists_for_request(approval_request_id)