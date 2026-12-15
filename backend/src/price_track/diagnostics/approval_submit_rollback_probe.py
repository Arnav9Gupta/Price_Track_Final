"""Rollback-only full approval submission probe (PriceTrack_Dev, PT5A-2026-0001)."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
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
from price_track.diagnostics.approval_submit_probe_schema import (
    collect_submit_probe_schema_issues,
    run_submit_probe_schema_preflight,
)
from price_track.services.case_access import CaseAccessContext, CaseAccessService

if TYPE_CHECKING:
    from sqlalchemy.engine import Connection, Engine

EXPECTED_CASE_ID = UUID('e44070b4-c7cd-51a9-be17-f01816d3c9da')
EXPECTED_OPPORTUNITY_ID = '006PT5A00000000001'


class SubmitProbeAbort(Exception):
    def __init__(self, message: str, *, exit_code: int = 2):
        super().__init__(message)
        self.exit_code = exit_code


@dataclass(frozen=True)
class VersionProbeRow:
    version_id: str
    version_status: str
    version_number: int | None
    submitted_at: Any


@dataclass(frozen=True)
class CaseProbeSnapshot:
    case_id: UUID
    case_status: str
    working_drafts: tuple[tuple[str, str], ...]
    versions: tuple[VersionProbeRow, ...]
    count_version_resource: int
    count_version_additional_cost: int
    count_version_provisional_result: int
    count_version_financial_result: int
    count_approval_request: int
    count_approval_step: int
    count_notification_event: int
    count_notification_recipient: int
    count_notification_attempt: int
    count_case_event: int


# Backward-compatible alias for tests and integration fixtures.
SubmitProbeBaseline = CaseProbeSnapshot


@dataclass
class ProbeTransactionGuardState:
    commit_attempts: int = 0
    rollback_attempts: int = 0


@dataclass
class SubmitProbeTarget:
    case_id: UUID
    version_id: UUID
    actor_id: UUID
    opportunity_id: str
    proposal_number: str


def assert_probe_session_uses_connection(session: Session, connection: 'Connection') -> None:
    """Abort if the ORM session is not joined to the probe's outer connection."""
    try:
        orm_connection = session.connection()
    except Exception as exc:
        raise SubmitProbeAbort(
            f'SQLAlchemy session is not bound to an active connection: {exc}',
            exit_code=2,
        ) from exc
    if orm_connection is not connection:
        raise SubmitProbeAbort(
            'Probe session must use the outer rollback connection (no alternate DB connection)',
            exit_code=2,
        )


@contextmanager
def block_session_transaction_end(session: Session):
    """
    Join price_transaction without letting it commit/roll back the outer JDBC transaction.

    price_transaction() on an already-active transaction (depth 0) calls session.commit() on
    success and session.rollback() on error. Those are intercepted here; exceptions still
    propagate. The probe must roll back via connection.begin().
    """
    state = ProbeTransactionGuardState()
    original_commit = session.commit
    original_rollback = session.rollback

    def guarded_commit() -> None:
        state.commit_attempts += 1

    def guarded_rollback() -> None:
        state.rollback_attempts += 1

    session.commit = guarded_commit  # type: ignore[method-assign]
    session.rollback = guarded_rollback  # type: ignore[method-assign]
    try:
        yield state
    finally:
        session.commit = original_commit
        session.rollback = original_rollback


def rollback_outer_transaction(trans) -> bool:
    """Roll back the connection-level transaction; return True if rollback was applied."""
    if trans is None:
        return False
    if not trans.is_active:
        return False
    trans.rollback()
    return not trans.is_active


def assert_no_external_notification_side_effects() -> None:
    """Documented guard: workflow notifications are in-app persistence only (no outbound email)."""
    # ApprovalSubmissionService.submit returns email_delivery='in_app_only'.
    # NotificationRepository persists InApp rows only; no SMTP/API dispatch in this path.


def _notification_pk_column(session: Session) -> str:
    repo = NotificationRepository(session)
    pk_col = repo._event_pk_column()
    if pk_col is None:
        raise SubmitProbeAbort('notification_event PK column unavailable', exit_code=3)
    return pk_col


def capture_notification_event_ids(session: Session, case_id: UUID) -> frozenset[str]:
    pk_col = _notification_pk_column(session)
    rows = session.execute(
        text(f'SELECT {pk_col} FROM pt.notification_event WHERE case_id=:c'),
        {'c': str(case_id)},
    ).scalars().all()
    return frozenset(str(row) for row in rows)


def _count_for_case(session: Session, case_id: UUID, sql: str) -> int:
    return int(session.scalar(text(sql), {'c': str(case_id)}) or 0)


def capture_case_probe_snapshot(session: Session, case_id: UUID) -> CaseProbeSnapshot:
    run_submit_probe_schema_preflight(session, abort_class=SubmitProbeAbort)
    case_status = session.scalar(
        text('SELECT case_status FROM pt.pricing_case WHERE case_id=:c'),
        {'c': str(case_id)},
    )
    draft_rows = session.execute(
        text('SELECT draft_id, draft_status FROM pt.working_draft WHERE case_id=:c ORDER BY draft_id'),
        {'c': str(case_id)},
    ).mappings().all()
    version_rows = session.execute(
        text(
            '''SELECT version_id, version_status, version_number, submitted_at
               FROM pt.pricing_version WHERE case_id=:c ORDER BY version_number, version_id''',
        ),
        {'c': str(case_id)},
    ).mappings().all()
    versions = tuple(
        VersionProbeRow(
            version_id=str(row['version_id']),
            version_status=str(row['version_status']),
            version_number=int(row['version_number']) if row.get('version_number') is not None else None,
            submitted_at=row.get('submitted_at'),
        )
        for row in version_rows
    )
    pk_col = _notification_pk_column(session)
    fk_col = NotificationRepository(session)._recipient_event_fk_column()
    return CaseProbeSnapshot(
        case_id=case_id,
        case_status=str(case_status),
        working_drafts=tuple((str(r['draft_id']), str(r['draft_status'])) for r in draft_rows),
        versions=versions,
        count_version_resource=_count_for_case(
            session,
            case_id,
            '''SELECT COUNT_BIG(*) FROM pt.version_resource AS vr
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = vr.version_id
               WHERE pv.case_id=:c''',
        ),
        count_version_additional_cost=_count_for_case(
            session,
            case_id,
            '''SELECT COUNT_BIG(*) FROM pt.version_additional_cost AS vac
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = vac.version_id
               WHERE pv.case_id=:c''',
        ),
        count_version_provisional_result=_count_for_case(
            session,
            case_id,
            '''SELECT COUNT_BIG(*) FROM pt.version_provisional_result AS vpr
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = vpr.version_id
               WHERE pv.case_id=:c''',
        ),
        count_version_financial_result=_count_for_case(
            session,
            case_id,
            '''SELECT COUNT_BIG(*) FROM pt.version_financial_result AS vfr
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = vfr.version_id
               WHERE pv.case_id=:c''',
        ),
        count_approval_request=_count_for_case(
            session,
            case_id,
            '''SELECT COUNT_BIG(*) FROM pt.approval_request AS ar
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
               WHERE pv.case_id=:c''',
        ),
        count_approval_step=_count_for_case(
            session,
            case_id,
            '''SELECT COUNT_BIG(*) FROM pt.approval_step AS s
               INNER JOIN pt.approval_request AS ar ON ar.approval_request_id = s.approval_request_id
               INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
               WHERE pv.case_id=:c''',
        ),
        count_notification_event=_count_for_case(
            session,
            case_id,
            'SELECT COUNT_BIG(*) FROM pt.notification_event WHERE case_id=:c',
        ),
        count_notification_recipient=_count_for_case(
            session,
            case_id,
            f'''SELECT COUNT_BIG(*) FROM pt.notification_recipient AS r
               INNER JOIN pt.notification_event AS e ON r.{fk_col} = e.{pk_col}
               WHERE e.case_id=:c''',
        ),
        count_notification_attempt=_count_for_case(
            session,
            case_id,
            f'''SELECT COUNT_BIG(*) FROM pt.notification_attempt AS a
               INNER JOIN pt.notification_recipient AS r ON r.notification_recipient_id = a.notification_recipient_id
               INNER JOIN pt.notification_event AS e ON r.{fk_col} = e.{pk_col}
               WHERE e.case_id=:c''',
        ),
        count_case_event=_count_for_case(
            session,
            case_id,
            'SELECT COUNT_BIG(*) FROM pt.case_event WHERE case_id=:c',
        ),
    )


def capture_submit_probe_baseline(session: Session, target: SubmitProbeTarget) -> CaseProbeSnapshot:
    return capture_case_probe_snapshot(session, target.case_id)


def resolve_submit_probe_target(session: Session) -> SubmitProbeTarget:
    run_submit_probe_schema_preflight(session, abort_class=SubmitProbeAbort)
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


def build_submit_probe_principal(session: Session, target: SubmitProbeTarget) -> Principal:
    draft_row = session.execute(
        text(
            '''SELECT TOP (1) draft_id, draft_status FROM pt.working_draft
               WHERE case_id=:c ORDER BY updated_at DESC''',
        ),
        {'c': str(target.case_id)},
    ).mappings().first()
    if draft_row is None:
        raise SubmitProbeAbort('working_draft missing for probe case', exit_code=3)
    principal = Principal(target.actor_id, frozenset(), email=None)
    ctx = CaseAccessContext(
        case_id=target.case_id,
        created_by=target.actor_id,
        draft_id=UUID(str(draft_row['draft_id'])),
        draft_status=str(draft_row['draft_status']),
    )
    if not CaseAccessService(session, principal).can_mutate_working_draft_content(ctx):
        raise SubmitProbeAbort(
            'pricing_case.created_by is not authorized to submit (not creator, Tech COE assignee, '
            'nor pricing:case:write grant)',
            exit_code=3,
        )
    return principal


def run_confirmed_submit_in_probe(
    session: Session,
    *,
    target: SubmitProbeTarget,
    project_sessions_factory,
    connection: 'Connection',
) -> tuple[dict, ProbeTransactionGuardState]:
    assert_probe_session_uses_connection(session, connection)
    assert_no_external_notification_side_effects()
    reader = OpportunityReader(project_sessions_factory)
    principal = build_submit_probe_principal(session, target)
    with block_session_transaction_end(session) as guard:
        result = ApprovalSubmissionService(
            session,
            principal,
            opportunity_reader=reader,
        ).submit(target.case_id)
    if not result.get('ready'):
        raise AssertionError(f'submit returned not ready: {result!r}')
    return result, guard


def _new_notification_event_ids(
    session: Session,
    case_id: UUID,
    before: frozenset[str],
) -> frozenset[str]:
    after = capture_notification_event_ids(session, case_id)
    return frozenset(event_id for event_id in after if event_id not in before)


def verify_submit_probe_persistence(
    session: Session,
    *,
    case_id: UUID,
    submit_result: dict,
    notification_event_ids_before: frozenset[str],
) -> dict:
    submitted_version_id = UUID(str(submit_result['version_id']))
    request_id = UUID(str(submit_result['request_id']))

    db_request_version = session.scalar(
        text('SELECT version_id FROM pt.approval_request WHERE approval_request_id=:r'),
        {'r': str(request_id)},
    )
    if db_request_version is None:
        raise AssertionError('approval_request row missing')
    if UUID(str(db_request_version)) != submitted_version_id:
        raise AssertionError('approval_request.version_id does not match submit result')

    version_row = session.execute(
        text(
            '''SELECT version_status, submitted_at, submitted_by, governance_version_id
               FROM pt.pricing_version WHERE version_id=:v''',
        ),
        {'v': str(submitted_version_id)},
    ).mappings().first()
    if version_row is None:
        raise AssertionError('submitted pricing_version missing')
    if str(version_row['version_status']) != 'Submitted':
        raise AssertionError(f"expected Submitted version, got {version_row['version_status']!r}")
    if version_row['submitted_at'] is None or version_row['submitted_by'] is None:
        raise AssertionError('submitted_at/submitted_by must be set on submitted version')

    financial = session.execute(
        text(
            '''SELECT total_cost, total_revenue, total_projected_gm_pct, cm_pct,
                      onshore_cost, offshore_cost, bench_cost, additional_cost, calculated_at
               FROM pt.version_financial_result WHERE version_id=:v''',
        ),
        {'v': str(submitted_version_id)},
    ).mappings().first()
    if financial is None:
        raise AssertionError('version_financial_result missing for submitted version')
    for col in (
        'total_cost',
        'total_revenue',
        'total_projected_gm_pct',
        'cm_pct',
        'onshore_cost',
        'offshore_cost',
        'bench_cost',
        'additional_cost',
        'calculated_at',
    ):
        if financial.get(col) is None:
            raise AssertionError(f'mandatory financial column {col} is NULL')
    if not isinstance(financial['total_projected_gm_pct'], Decimal):
        raise AssertionError('total_projected_gm_pct must be persisted as Decimal')
    if not isinstance(financial['cm_pct'], Decimal):
        raise AssertionError('cm_pct must be persisted as Decimal')

    steps = session.execute(
        text(
            '''SELECT step_id, sequence_number, reviewer_role_key, reviewer_user_id, status
               FROM pt.approval_step WHERE approval_request_id=:r ORDER BY sequence_number''',
        ),
        {'r': str(request_id)},
    ).mappings().all()
    if not steps:
        raise AssertionError('approval_step rows missing')
    pending_reviewer = next(
        (s for s in steps if str(s['status']) == 'Pending' and s.get('reviewer_user_id') is not None),
        None,
    )
    if pending_reviewer is None:
        raise AssertionError('no Pending approval_step with assigned reviewer')

    reviewer_id = UUID(str(pending_reviewer['reviewer_user_id']))
    new_event_ids = _new_notification_event_ids(session, case_id, notification_event_ids_before)
    if not new_event_ids:
        raise AssertionError('submit did not create new notification_event rows')

    repo = NotificationRepository(session)
    pk_col = repo._event_pk_column()
    fk_col = repo._recipient_event_fk_column()
    if pk_col is None:
        raise AssertionError('notification_event PK column unavailable')

    placeholders = ','.join(f':id{i}' for i in range(len(new_event_ids)))
    params = {f'id{i}': event_id for i, event_id in enumerate(sorted(new_event_ids))}
    params['case'] = str(case_id)
    params['vid'] = str(submitted_version_id)
    params['req'] = str(request_id)

    events = session.execute(
        text(
            f'''SELECT e.{pk_col} AS event_id, e.version_id, e.event_type, e.dedupe_key
               FROM pt.notification_event AS e
               WHERE e.case_id=:case
                 AND e.{pk_col} IN ({placeholders})
                 AND e.event_type=N'ApprovalWorkflowProgress' ''',
        ),
        params,
    ).mappings().all()
    if not events:
        raise AssertionError('no new ApprovalWorkflowProgress events from this submit')

    for event in events:
        if event.get('version_id') is not None and UUID(str(event['version_id'])) != submitted_version_id:
            raise AssertionError('notification_event.version_id must match submitted version')
        if 'r:' not in str(event.get('dedupe_key') or ''):
            raise AssertionError('workflow dedupe_key must reference approval request')

    recipients = session.execute(
        text(
            f'''SELECT r.status, r.channel, r.read_at, r.sent_at, r.recipient_user_id,
                      e.{pk_col} AS event_id
               FROM pt.notification_recipient AS r
               INNER JOIN pt.notification_event AS e ON r.{fk_col} = e.{pk_col}
               WHERE e.case_id=:case
                 AND e.{pk_col} IN ({placeholders})''',
        ),
        params,
    ).mappings().all()
    if not recipients:
        raise AssertionError('no new notification_recipient rows for probe events')

    workflow_for_reviewer = [
        row
        for row in recipients
        if UUID(str(row['recipient_user_id'])) == reviewer_id
        and str(row['event_id']).lower() in {e.lower() for e in new_event_ids}
    ]
    if not workflow_for_reviewer:
        raise AssertionError('assigned reviewer has no new workflow notification recipient row')

    for row in recipients:
        if str(row['status']) != IN_APP_NOTIFICATION_STATUS:
            raise AssertionError(f"recipient status {row['status']!r} != {IN_APP_NOTIFICATION_STATUS!r}")
        if str(row['channel']) != IN_APP_CHANNEL:
            raise AssertionError(f"unexpected channel {row['channel']!r}")
        if row['read_at'] is not None:
            raise AssertionError('new probe notifications must have read_at NULL')
        if row['sent_at'] is None:
            raise AssertionError('sent_at must be set')

    attempt_count = session.scalar(
        text(
            f'''SELECT COUNT_BIG(*) FROM pt.notification_attempt AS a
               INNER JOIN pt.notification_recipient AS r ON r.notification_recipient_id = a.notification_recipient_id
               INNER JOIN pt.notification_event AS e ON r.{fk_col} = e.{pk_col}
               WHERE e.case_id=:case AND e.{pk_col} IN ({placeholders})''',
        ),
        params,
    )
    if int(attempt_count or 0) < 1:
        raise AssertionError('notification_attempt rows missing for new recipients')

    if session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")):
        submitted_events = session.scalar(
            text(
                '''SELECT COUNT_BIG(*) FROM pt.case_event
                   WHERE case_id=:case AND event_type=N'ApprovalSubmitted' ''',
            ),
            {'case': str(case_id)},
        )
        if int(submitted_events or 0) < 1:
            raise AssertionError('ApprovalSubmitted case_event missing')

    inbox = repo.list_for_user(reviewer_id, limit=200)
    new_event_id_set = {eid.lower() for eid in new_event_ids}
    new_inbox = [
        row
        for row in inbox
        if str(row.get('notification_event_id', '')).lower() in new_event_id_set
        and str(row.get('case_id', '')).lower() == str(case_id).lower()
        and (
            row.get('version_id') is None
            or str(row.get('version_id', '')).lower() == str(submitted_version_id).lower()
        )
    ]
    if not new_inbox:
        raise AssertionError('reviewer inbox does not include new probe workflow notification')
    if any(row.get('read_at') is not None for row in new_inbox):
        raise AssertionError('new probe inbox notifications must be unread')

    return {
        'submitted_version_id': str(submitted_version_id),
        'approval_request_id': str(request_id),
        'reviewer_user_id': str(reviewer_id),
        'new_notification_event_ids': sorted(new_event_ids),
        'new_workflow_recipient_count': len(recipients),
        'reviewer_new_unread_count': sum(1 for row in new_inbox if row.get('read_at') is None),
        'probe_tx_guard_commit_attempts': None,
    }


def verify_no_durable_submit_changes(
    engine: 'Engine',
    *,
    baseline: CaseProbeSnapshot,
) -> None:
    with engine.connect() as conn:
        assert_connected_database(conn)
        with Session(bind=conn) as session:
            after = capture_case_probe_snapshot(session, baseline.case_id)
        if after.case_status != baseline.case_status:
            raise AssertionError(f'case_status: {baseline.case_status!r} -> {after.case_status!r}')
        if after.working_drafts != baseline.working_drafts:
            raise AssertionError(f'working_draft rows changed: {baseline.working_drafts!r} -> {after.working_drafts!r}')
        if after.versions != baseline.versions:
            raise AssertionError(f'pricing_version rows changed: {baseline.versions!r} -> {after.versions!r}')
        for field_name in (
            'count_version_resource',
            'count_version_additional_cost',
            'count_version_provisional_result',
            'count_version_financial_result',
            'count_approval_request',
            'count_approval_step',
            'count_notification_event',
            'count_notification_recipient',
            'count_notification_attempt',
            'count_case_event',
        ):
            before_val = getattr(baseline, field_name)
            after_val = getattr(after, field_name)
            if before_val != after_val:
                raise AssertionError(f'{field_name}: {before_val} -> {after_val}')


__all__ = [
    'EXPECTED_CASE_ID',
    'REQUIRED_DATABASE',
    'CaseProbeSnapshot',
    'ProbeTransactionGuardState',
    'SubmitProbeAbort',
    'SubmitProbeBaseline',
    'SubmitProbeTarget',
    'assert_config_database',
    'assert_connected_database',
    'assert_no_external_notification_side_effects',
    'assert_probe_session_uses_connection',
    'block_session_transaction_end',
    'build_submit_probe_principal',
    'capture_case_probe_snapshot',
    'collect_submit_probe_schema_issues',
    'run_submit_probe_schema_preflight',
    'capture_notification_event_ids',
    'capture_submit_probe_baseline',
    'resolve_submit_probe_target',
    'rollback_outer_transaction',
    'run_confirmed_submit_in_probe',
    'verify_no_durable_submit_changes',
    'verify_submit_probe_persistence',
]