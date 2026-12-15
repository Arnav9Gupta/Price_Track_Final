"""Rollback-only full approval submission probe (PriceTrack_Dev, PT5A-2026-0001)."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from price_track.diagnostics.vfr_decimal_bind_probe import (
    REQUIRED_DATABASE,
    TARGET_PROPOSAL_NUMBER,
    assert_config_database,
    assert_connected_database,
)
from price_track.repositories.notifications import (
    IN_APP_CHANNEL,
    IN_APP_NOTIFICATION_STATUS,
    NotificationRepository,
)
from price_track.repositories.opportunities import OpportunityReader
from price_track.security.dependencies import Principal
from price_track.services.approval_submission import ApprovalSubmissionService

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine

EXPECTED_CASE_ID = UUID('e44070b4-c7cd-51a9-be17-f01816d3c9da')
EXPECTED_OPPORTUNITY_ID = '006PT5A00000000001'


class SubmitProbeAbort(Exception):
    def __init__(self, message: str, *, exit_code: int = 2):
        super().__init__(message)
        self.exit_code = exit_code


@dataclass(frozen=True)
class SubmitProbeBaseline:
    case_id: UUID
    version_id: UUID
    case_status: str
    version_status: str
    financial_result_count: int
    pending_approval_count: int
    notification_event_count: int


@dataclass(frozen=True)
class SubmitProbeTarget:
    case_id: UUID
    version_id: UUID
    actor_id: UUID
    opportunity_id: str
    proposal_number: str


@contextmanager
def block_session_transaction_end(session: Session):
    """Prevent price_transaction from committing/rolling back the outer JDBC transaction."""
    original_commit = session.commit
    original_rollback = session.rollback

    def _noop() -> None:
        return None

    session.commit = _noop  # type: ignore[method-assign]
    session.rollback = _noop  # type: ignore[method-assign]
    try:
        yield
    finally:
        session.commit = original_commit
        session.rollback = original_rollback


def resolve_submit_probe_target(session: Session) -> SubmitProbeTarget:
    row = session.execute(
        text(
            '''SELECT pc.case_id,
                      pc.proposal_number,
                      pc.opportunity_id,
                      pc.case_status,
                      pc.created_by,
                      pv.version_id,
                      pv.version_status,
                      pv.submitted_at
               FROM pt.pricing_case AS pc
               INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
               WHERE pc.proposal_number = :proposal
                 AND pc.case_status = N'Draft'
                 AND pv.version_status = N'Provisional'
                 AND pv.submitted_at IS NULL
                 AND NOT EXISTS (
                     SELECT 1 FROM pt.version_financial_result AS fr
                     WHERE fr.version_id = pv.version_id
                 )
                 AND NOT EXISTS (
                     SELECT 1 FROM pt.approval_request AS ar
                     WHERE ar.version_id = pv.version_id
                       AND ar.status = N'Pending'
                 )''',
        ),
        {'proposal': TARGET_PROPOSAL_NUMBER},
    ).mappings().all()
    if not row:
        raise SubmitProbeAbort(
            f'No eligible submit target for proposal_number {TARGET_PROPOSAL_NUMBER!r}',
            exit_code=3,
        )
    if len(row) > 1:
        raise SubmitProbeAbort(
            f'Ambiguous submit probe target: {len(row)} eligible versions for {TARGET_PROPOSAL_NUMBER!r}',
            exit_code=3,
        )
    record = row[0]
    case_id = UUID(str(record['case_id']))
    if case_id != EXPECTED_CASE_ID:
        raise SubmitProbeAbort(
            f'case_id {case_id} does not match expected {EXPECTED_CASE_ID}',
            exit_code=3,
        )
    opportunity_id = str(record['opportunity_id'] or '')
    if opportunity_id != EXPECTED_OPPORTUNITY_ID:
        raise SubmitProbeAbort(
            f'opportunity_id {opportunity_id!r} does not match expected {EXPECTED_OPPORTUNITY_ID!r}',
            exit_code=3,
        )
    actor_raw = record.get('created_by')
    if actor_raw is None:
        raise SubmitProbeAbort('pricing_case.created_by is required for submit probe', exit_code=3)
    return SubmitProbeTarget(
        case_id=case_id,
        version_id=UUID(str(record['version_id'])),
        actor_id=UUID(str(actor_raw)),
        opportunity_id=opportunity_id,
        proposal_number=str(record['proposal_number']),
    )


def capture_submit_probe_baseline(session: Session, target: SubmitProbeTarget) -> SubmitProbeBaseline:
    case_status = session.scalar(
        text('SELECT case_status FROM pt.pricing_case WHERE case_id=:c'),
        {'c': str(target.case_id)},
    )
    version_status = session.scalar(
        text('SELECT version_status FROM pt.pricing_version WHERE version_id=:v'),
        {'v': str(target.version_id)},
    )
    fr_count = int(
        session.scalar(
            text('SELECT COUNT_BIG(*) FROM pt.version_financial_result WHERE version_id=:v'),
            {'v': str(target.version_id)},
        )
        or 0,
    )
    pending = int(
        session.scalar(
            text(
                '''SELECT COUNT_BIG(*) FROM pt.approval_request
                   WHERE version_id=:v AND status=N'Pending' ''',
            ),
            {'v': str(target.version_id)},
        )
        or 0,
    )
    event_count = int(
        session.scalar(
            text('SELECT COUNT_BIG(*) FROM pt.notification_event WHERE case_id=:c'),
            {'c': str(target.case_id)},
        )
        or 0,
    )
    return SubmitProbeBaseline(
        case_id=target.case_id,
        version_id=target.version_id,
        case_status=str(case_status),
        version_status=str(version_status),
        financial_result_count=fr_count,
        pending_approval_count=pending,
        notification_event_count=event_count,
    )


def run_confirmed_submit_in_probe(
    session: Session,
    *,
    target: SubmitProbeTarget,
    project_sessions_factory,
) -> dict:
    reader = OpportunityReader(project_sessions_factory)
    principal = Principal(target.actor_id, frozenset(), email=None)
    with block_session_transaction_end(session):
        return ApprovalSubmissionService(
            session,
            principal,
            opportunity_reader=reader,
        ).submit(target.case_id)


def verify_submit_probe_persistence(session: Session, *, target: SubmitProbeTarget) -> dict:
    request_id = session.scalar(
        text(
            '''SELECT TOP (1) approval_request_id FROM pt.approval_request
               WHERE version_id=:v ORDER BY submitted_at DESC''',
        ),
        {'v': str(target.version_id)},
    )
    if request_id is None:
        raise AssertionError('approval_request missing after submit')

    reviewer_id = session.scalar(
        text(
            '''SELECT TOP (1) reviewer_user_id FROM pt.approval_step
               WHERE approval_request_id=:r AND status=N'Pending'
               ORDER BY sequence_number''',
        ),
        {'r': str(request_id)},
    )
    if reviewer_id is None:
        raise AssertionError('pending approval_step reviewer missing after submit')

    repo = NotificationRepository(session)
    pk_col = repo._event_pk_column()
    fk_col = repo._recipient_event_fk_column()
    if pk_col is None:
        raise AssertionError('notification_event PK column unavailable')
    recipients = session.execute(
        text(
            f'''SELECT r.status, r.channel, r.read_at, r.sent_at, r.recipient_user_id
               FROM pt.notification_recipient AS r
               INNER JOIN pt.notification_event AS e
                   ON r.{fk_col} = e.{pk_col}
               WHERE e.case_id=:c
                 AND e.event_type=N'ApprovalWorkflowProgress' ''',
        ),
        {'c': str(target.case_id)},
    ).mappings().all()
    if not recipients:
        raise AssertionError('no ApprovalWorkflowProgress notification recipients persisted')

    for row in recipients:
        if str(row['status']) != IN_APP_NOTIFICATION_STATUS:
            raise AssertionError(f"recipient status {row['status']!r} != {IN_APP_NOTIFICATION_STATUS!r}")
        if row['status'] == 'Delivered':
            raise AssertionError('Delivered status must not be inserted')
        if str(row['channel']) != IN_APP_CHANNEL:
            raise AssertionError(f"unexpected channel {row['channel']!r}")
        if row['read_at'] is not None:
            raise AssertionError('new in-app notifications must have read_at NULL')
        if row['sent_at'] is None:
            raise AssertionError('sent_at must be set for in-app notifications')

    delivered_any = session.scalar(
        text(
            '''SELECT TOP (1) 1 FROM pt.notification_recipient
               WHERE status = N'Delivered' ''',
        ),
    )
    if delivered_any:
        raise AssertionError('Delivered status row found in notification_recipient')

    inbox = repo.list_for_user(UUID(str(reviewer_id)), limit=100)
    workflow_rows = [r for r in inbox if r.get('event_type') == 'ApprovalWorkflowProgress']
    if not workflow_rows:
        raise AssertionError('assigned reviewer cannot retrieve workflow notification from inbox')
    if any(r.get('read_at') is not None for r in workflow_rows):
        raise AssertionError('workflow notifications must be unread initially')

    unread = sum(1 for r in workflow_rows if r.get('read_at') is None)
    return {
        'approval_request_id': str(request_id),
        'reviewer_user_id': str(reviewer_id),
        'workflow_recipient_count': len(recipients),
        'reviewer_unread_workflow_count': unread,
    }


def verify_no_durable_submit_changes(
    engine: 'Engine',
    *,
    baseline: SubmitProbeBaseline,
) -> None:
    with engine.connect() as conn:
        assert_connected_database(conn)
        case_status = conn.scalar(
            text('SELECT case_status FROM pt.pricing_case WHERE case_id=:c'),
            {'c': str(baseline.case_id)},
        )
        version_status = conn.scalar(
            text('SELECT version_status FROM pt.pricing_version WHERE version_id=:v'),
            {'v': str(baseline.version_id)},
        )
        if str(case_status) != baseline.case_status:
            raise AssertionError(f'case_status changed: {baseline.case_status!r} -> {case_status!r}')
        if str(version_status) != baseline.version_status:
            raise AssertionError(
                f'version_status changed: {baseline.version_status!r} -> {version_status!r}',
            )
        fr_count = int(
            conn.scalar(
                text('SELECT COUNT_BIG(*) FROM pt.version_financial_result WHERE version_id=:v'),
                {'v': str(baseline.version_id)},
            )
            or 0,
        )
        if fr_count != baseline.financial_result_count:
            raise AssertionError(
                f'version_financial_result count changed: {baseline.financial_result_count} -> {fr_count}',
            )
        pending = int(
            conn.scalar(
                text(
                    '''SELECT COUNT_BIG(*) FROM pt.approval_request
                       WHERE version_id=:v AND status=N'Pending' ''',
                ),
                {'v': str(baseline.version_id)},
            )
            or 0,
        )
        if pending != baseline.pending_approval_count:
            raise AssertionError(
                f'pending approval_request count changed: {baseline.pending_approval_count} -> {pending}',
            )
        event_count = int(
            conn.scalar(
                text('SELECT COUNT_BIG(*) FROM pt.notification_event WHERE case_id=:c'),
                {'c': str(baseline.case_id)},
            )
            or 0,
        )
        if event_count != baseline.notification_event_count:
            raise AssertionError(
                f'notification_event count changed: {baseline.notification_event_count} -> {event_count}',
            )


__all__ = [
    'EXPECTED_CASE_ID',
    'REQUIRED_DATABASE',
    'SubmitProbeAbort',
    'SubmitProbeBaseline',
    'SubmitProbeTarget',
    'assert_config_database',
    'assert_connected_database',
    'block_session_transaction_end',
    'capture_submit_probe_baseline',
    'resolve_submit_probe_target',
    'run_confirmed_submit_in_probe',
    'verify_no_durable_submit_changes',
    'verify_submit_probe_persistence',
]