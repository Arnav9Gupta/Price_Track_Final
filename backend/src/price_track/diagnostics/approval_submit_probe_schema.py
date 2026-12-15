"""Read-only SQL Server catalog preflight for approval submit rollback probe."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

# Tables referenced by draft workspace flows but not by the submit rollback probe SQL.
PROBE_OUT_OF_SCOPE_TABLES = frozenset(
    {
        'draft_resource',
        'draft_additional_cost',
        'approval_decision',
    },
)

# Optional: renewal-only immutable COLA snapshots. Probe rollback does not count version_cola;
# submit path may persist it for renewals when the table exists (see RenewalColaSnapshotService).
OPTIONAL_PROBE_TABLES: dict[str, str] = {
    'version_cola': (
        'Renewal COLA immutable snapshots only; absence does not block PT5A submit rollback probe '
        'baseline or post-rollback count comparison'
    ),
}


@dataclass(frozen=True)
class _TableColumns:
    table: str
    columns: tuple[str, ...]


# Aligned with VersionRepository.provisional_contract, NotificationRepository, and probe SQL.
MANDATORY_PROBE_TABLES: tuple[_TableColumns, ...] = (
    _TableColumns(
        'pricing_case',
        ('case_id', 'case_status', 'proposal_number', 'opportunity_id', 'created_by'),
    ),
    _TableColumns('working_draft', ('draft_id', 'draft_status', 'case_id', 'updated_at')),
    _TableColumns(
        'pricing_version',
        (
            'version_id',
            'case_id',
            'version_status',
            'version_number',
            'submitted_at',
            'submitted_by',
            'governance_version_id',
        ),
    ),
    _TableColumns('version_resource', ('version_resource_id', 'version_id')),
    _TableColumns(
        'version_additional_cost',
        ('version_cost_id', 'version_id', 'cost_type_id', 'cost_item_name_snapshot'),
    ),
    _TableColumns('version_provisional_result', ('version_id', 'preview_json', 'calculation_revision')),
    _TableColumns(
        'version_financial_result',
        (
            'version_id',
            'onshore_cost',
            'offshore_cost',
            'bench_cost',
            'additional_cost',
            'total_cost',
            'total_revenue',
            'total_projected_gm_pct',
            'cm_pct',
            'calculated_at',
        ),
    ),
    _TableColumns(
        'approval_request',
        ('approval_request_id', 'version_id', 'status', 'submitted_at', 'requested_by'),
    ),
    _TableColumns(
        'approval_step',
        ('step_id', 'approval_request_id', 'sequence_number', 'reviewer_user_id', 'status'),
    ),
    _TableColumns(
        'notification_event',
        ('case_id', 'version_id', 'event_type', 'dedupe_key', 'created_at'),
    ),
    _TableColumns(
        'notification_recipient',
        (
            'notification_recipient_id',
            'recipient_user_id',
            'channel',
            'status',
            'sent_at',
            'read_at',
        ),
    ),
    _TableColumns(
        'notification_attempt',
        ('attempt_id', 'notification_recipient_id', 'attempt_number', 'status', 'attempted_at'),
    ),
    _TableColumns('case_event', ('event_id', 'case_id', 'event_type', 'occurred_at')),
)


def _load_pt_catalog(session: Session) -> dict[str, frozenset[str]]:
    rows = session.execute(
        text(
            '''SELECT t.name AS table_name, c.name AS column_name
               FROM sys.tables AS t
               INNER JOIN sys.schemas AS s ON s.schema_id = t.schema_id
               INNER JOIN sys.columns AS c ON c.object_id = t.object_id
               WHERE s.name = N'pt' ''',
        ),
    ).mappings().all()
    catalog: dict[str, set[str]] = {}
    for row in rows:
        catalog.setdefault(str(row['table_name']), set()).add(str(row['column_name']))
    return {table: frozenset(cols) for table, cols in catalog.items()}


def collect_submit_probe_schema_issues(session: Session) -> list[str]:
    """Return all schema incompatibilities (empty list means probe SQL is safe to run)."""
    issues: list[str] = []
    catalog = _load_pt_catalog(session)

    for spec in MANDATORY_PROBE_TABLES:
        cols = catalog.get(spec.table)
        if cols is None:
            issues.append(f'Missing required table pt.{spec.table}')
            continue
        for column in spec.columns:
            if column not in cols:
                issues.append(f'Missing required column pt.{spec.table}.{column}')

    event_cols = catalog.get('notification_event', frozenset())
    event_pk_candidates = ('notification_event_id', 'event_id')
    if event_cols and not any(name in event_cols for name in event_pk_candidates):
        issues.append(
            'pt.notification_event must expose notification_event_id or event_id as primary key column',
        )

    recipient_cols = catalog.get('notification_recipient', frozenset())
    recipient_fk_candidates = ('notification_event_id', 'event_id')
    if recipient_cols and not any(name in recipient_cols for name in recipient_fk_candidates):
        issues.append(
            'pt.notification_recipient must expose notification_event_id or event_id FK column',
        )

    pv_version = catalog.get('pricing_version', frozenset())
    vac_version = catalog.get('version_additional_cost', frozenset())
    if pv_version and vac_version and 'version_id' in pv_version and 'version_id' in vac_version:
        fk_ok = session.scalar(
            text(
                '''SELECT CASE WHEN EXISTS (
                       SELECT 1
                       FROM sys.foreign_key_columns AS fkc
                       INNER JOIN sys.tables AS ft ON ft.object_id = fkc.parent_object_id
                       INNER JOIN sys.schemas AS fs ON fs.schema_id = ft.schema_id
                       INNER JOIN sys.columns AS pc ON pc.object_id = fkc.parent_object_id
                          AND pc.column_id = fkc.parent_column_id
                       INNER JOIN sys.tables AS rt ON rt.object_id = fkc.referenced_object_id
                       INNER JOIN sys.schemas AS rs ON rs.schema_id = rt.schema_id
                       WHERE fs.name = N'pt' AND ft.name = N'version_additional_cost'
                         AND pc.name = N'version_id'
                         AND rs.name = N'pt' AND rt.name = N'pricing_version'
                   ) THEN 1 ELSE 0 END''',
            ),
        )
        if not fk_ok:
            issues.append(
                'Expected FK from pt.version_additional_cost.version_id to pt.pricing_version.version_id '
                '(relationship used by probe count queries)',
            )

    return issues


def run_submit_probe_schema_preflight(session: Session, *, abort_class: type[Exception]) -> None:
    issues = collect_submit_probe_schema_issues(session)
    if issues:
        message = 'Submit probe schema preflight failed:\n' + '\n'.join(f'  - {item}' for item in issues)
        raise abort_class(message, exit_code=3)