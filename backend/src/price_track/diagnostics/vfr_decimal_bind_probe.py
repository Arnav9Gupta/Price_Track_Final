"""Rollback-only HY104 probe helpers (PriceTrack_Dev, PT5A-2026-0001)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine

from price_track.repositories.approval_persistence_schema import ApprovalPersistenceSchema
from price_track.repositories.approval_writes import ApprovalWriteRepository
from price_track.repositories.governance import GovernanceRepository

TARGET_PROPOSAL_NUMBER = 'PT5A-2026-0001'
REQUIRED_DATABASE = 'PriceTrack_Dev'

LIVE_AMOUNTS = {
    'onshore_cost': Decimal('803360.0000000000000000'),
    'offshore_cost': Decimal('228096.0000000000000000'),
    'bench_cost': Decimal('103145.60000000000000000000'),
    'additional_cost': Decimal('3.000000000000'),
    'total_cost': Decimal('1134604.60000000000000000000'),
    'total_revenue': Decimal('1859160.0000000000000000'),
    'projected_onshore_gm_pct': Decimal('0.35'),
    'projected_offshore_gm_pct': Decimal('0.40'),
    'total_projected_gm_pct': Decimal(
        '0.318162348113233933604423503087415822199272789862088254910820',
    ),
    'cm_pct': Decimal(
        '0.389721917425073689192968867660663955764969125841778007272101',
    ),
}

EXPECTED_PERSISTED = {
    'total_projected_gm_pct': Decimal('0.318162'),
    'cm_pct': Decimal('0.389722'),
    'total_cost': Decimal('1134604.6000'),
    'total_revenue': Decimal('1859160.0000'),
}


class ProbeAbort(Exception):
    """Pre-write validation failure (ineligible target or wrong database)."""

    def __init__(self, message: str, *, exit_code: int = 2):
        super().__init__(message)
        self.exit_code = exit_code


@dataclass(frozen=True)
class ProbeTarget:
    case_id: UUID
    version_id: UUID
    actor_id: UUID
    governance_version_id: UUID
    proposal_number: str
    opportunity_id: str | None


@dataclass(frozen=True)
class ProbeBaseline:
    version_status: str
    financial_result_count: int
    pending_approval_count: int


def assert_config_database(cfg) -> None:
    if cfg.price_track_database != REQUIRED_DATABASE:
        raise ProbeAbort(
            f'Configured database must be {REQUIRED_DATABASE!r}, got {cfg.price_track_database!r}',
        )


def assert_connected_database(conn) -> str:
    db_name = conn.scalar(text('SELECT DB_NAME()'))
    name = str(db_name) if db_name is not None else ''
    if name != REQUIRED_DATABASE:
        raise ProbeAbort(
            f'Connected database must be {REQUIRED_DATABASE!r}, got {name!r}',
        )
    return name


def resolve_probe_target(session: Session) -> tuple[ProbeTarget, ProbeBaseline]:
    rows = session.execute(
        text(
            '''SELECT pc.case_id,
                      pc.proposal_number,
                      pc.opportunity_id,
                      pc.case_status,
                      pv.version_id,
                      pv.version_status,
                      pv.submitted_at,
                      pv.captured_by,
                      pc.created_by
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
    if not rows:
        raise ProbeAbort(
            f'No eligible Provisional version for proposal_number {TARGET_PROPOSAL_NUMBER!r} '
            '(requires Draft case, submitted_at IS NULL, no financial result, no Pending approval)',
            exit_code=3,
        )
    if len(rows) > 1:
        raise ProbeAbort(
            f'Ambiguous probe target for proposal_number {TARGET_PROPOSAL_NUMBER!r}: '
            f'{len(rows)} eligible versions (expected exactly one)',
            exit_code=3,
        )
    row = rows[0]
    version_id = UUID(str(row['version_id']))
    case_id = UUID(str(row['case_id']))
    actor_raw = row.get('captured_by') or row.get('created_by')
    if actor_raw is None:
        raise ProbeAbort('Probe target version is missing captured_by/created_by', exit_code=3)
    gov_rows = GovernanceRepository(session).effective_versions()
    if len(gov_rows) != 1:
        raise ProbeAbort(
            f'Exactly one effective governance version required, found {len(gov_rows)}',
            exit_code=3,
        )
    governance_version_id = UUID(str(gov_rows[0]['governance_version_id']))
    financial_result_count = int(
        session.scalar(
            text(
                'SELECT COUNT_BIG(*) FROM pt.version_financial_result WHERE version_id=:v',
            ),
            {'v': str(version_id)},
        )
        or 0,
    )
    pending_approval_count = int(
        session.scalar(
            text(
                '''SELECT COUNT_BIG(*) FROM pt.approval_request
                   WHERE version_id=:v AND status=N'Pending' ''',
            ),
            {'v': str(version_id)},
        )
        or 0,
    )
    baseline = ProbeBaseline(
        version_status=str(row['version_status']),
        financial_result_count=financial_result_count,
        pending_approval_count=pending_approval_count,
    )
    if baseline.version_status != 'Provisional':
        raise ProbeAbort(f'Expected Provisional version, got {baseline.version_status!r}', exit_code=3)
    if baseline.financial_result_count != 0 or baseline.pending_approval_count != 0:
        raise ProbeAbort('Target version is not eligible for probe insert', exit_code=3)
    if str(row.get('case_status')) != 'Draft':
        raise ProbeAbort(f'Expected Draft case, got {row.get("case_status")!r}', exit_code=3)
    if row.get('submitted_at') is not None:
        raise ProbeAbort('Expected submitted_at IS NULL on Provisional version', exit_code=3)

    target = ProbeTarget(
        case_id=case_id,
        version_id=version_id,
        actor_id=UUID(str(actor_raw)),
        governance_version_id=governance_version_id,
        proposal_number=str(row['proposal_number']),
        opportunity_id=str(row['opportunity_id']) if row.get('opportunity_id') is not None else None,
    )
    return target, baseline


def run_submission_order_financial_insert(
    session: Session,
    *,
    target: ProbeTarget,
) -> dict:
    """Promote Provisional → Submitted (PTSUBMIT context), then financial INSERT (live amounts)."""
    repo = ApprovalWriteRepository(session)
    if not repo.contract_available():
        raise ProbeAbort('Approval submission persistence contract is not available', exit_code=3)
    schema = ApprovalPersistenceSchema(session)
    gm_spec = schema.decimal_spec('version_financial_result', 'total_projected_gm_pct')
    if gm_spec is None:
        raise ProbeAbort('Could not load total_projected_gm_pct decimal spec from catalog', exit_code=3)

    repo.promote_version_submitted(
        version_id=target.version_id,
        actor_id=target.actor_id,
        governance_version_id=target.governance_version_id,
    )
    submitted_status = session.scalar(
        text('SELECT version_status FROM pt.pricing_version WHERE version_id=:v'),
        {'v': str(target.version_id)},
    )
    if submitted_status != 'Submitted':
        raise RuntimeError(
            f'promote_version_submitted did not set Submitted (got {submitted_status!r})',
        )

    repo.insert_version_financial_result(
        version_id=target.version_id,
        amounts=dict(LIVE_AMOUNTS),
    )
    row = session.execute(
        text(
            '''SELECT total_projected_gm_pct, cm_pct, total_cost, total_revenue
               FROM pt.version_financial_result WHERE version_id=:v''',
        ),
        {'v': str(target.version_id)},
    ).mappings().one()
    for key, expected in EXPECTED_PERSISTED.items():
        if row[key] != expected:
            raise AssertionError(f'{key}: expected {expected!r}, got {row[key]!r}')
    return dict(row)


def verify_no_durable_changes(
    engine: 'Engine',
    *,
    target: ProbeTarget,
    baseline: ProbeBaseline,
) -> None:
    with engine.connect() as conn:
        assert_connected_database(conn)
        status = conn.scalar(
            text('SELECT version_status FROM pt.pricing_version WHERE version_id=:v'),
            {'v': str(target.version_id)},
        )
        if status is None:
            raise AssertionError('pricing_version row missing after rollback')
        if str(status) != baseline.version_status:
            raise AssertionError(
                f'version_status changed: {baseline.version_status!r} -> {status!r}',
            )
        fr_count = int(
            conn.scalar(
                text(
                    'SELECT COUNT_BIG(*) FROM pt.version_financial_result WHERE version_id=:v',
                ),
                {'v': str(target.version_id)},
            )
            or 0,
        )
        if fr_count != baseline.financial_result_count:
            raise AssertionError(
                f'financial_result count changed: {baseline.financial_result_count} -> {fr_count}',
            )
        pending = int(
            conn.scalar(
                text(
                    '''SELECT COUNT_BIG(*) FROM pt.approval_request
                       WHERE version_id=:v AND status=N'Pending' ''',
                ),
                {'v': str(target.version_id)},
            )
            or 0,
        )
        if pending != baseline.pending_approval_count:
            raise AssertionError(
                f'pending approval count changed: {baseline.pending_approval_count} -> {pending}',
            )