"""Read-only PriceTrack_Dev column contracts for approval submission INSERT paths."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text

# Tables touched during ApprovalSubmissionService.submit() persistence.
SUBMIT_INSERT_TABLES = (
    'version_financial_result',
    'approval_request',
    'approval_step',
    'notification_event',
    'notification_recipient',
    'case_event',
)


class ApprovalPersistenceSchema:
    def __init__(self, session):
        self.session = session
        self._columns: dict[str, dict[str, dict]] | None = None

    def _load(self) -> None:
        if self._columns is not None:
            return
        rows = self.session.execute(
            text(
                '''SELECT OBJECT_NAME(c.object_id) AS table_name,
                          c.name AS column_name,
                          c.is_nullable,
                          CASE WHEN dc.object_id IS NOT NULL THEN 1 ELSE 0 END AS has_default,
                          t.name AS type_name,
                          c.precision,
                          c.scale
                   FROM sys.columns AS c
                   INNER JOIN sys.types AS t ON t.user_type_id = c.user_type_id
                   LEFT JOIN sys.default_constraints AS dc
                       ON dc.parent_object_id = c.object_id
                      AND dc.parent_column_id = c.column_id
                   WHERE c.object_id IN (
                       OBJECT_ID(N'pt.version_financial_result'),
                       OBJECT_ID(N'pt.approval_step'),
                       OBJECT_ID(N'pt.approval_request'),
                       OBJECT_ID(N'pt.notification_event'),
                       OBJECT_ID(N'pt.notification_recipient'),
                       OBJECT_ID(N'pt.case_event')
                   )''',
            ),
        ).mappings().all()
        self._columns = {}
        for row in rows:
            table = str(row['table_name'])
            name = str(row['column_name'])
            type_name = str(row['type_name']).lower()
            precision = int(row['precision']) if row.get('precision') is not None else None
            scale = int(row['scale']) if row.get('scale') is not None else None
            self._columns.setdefault(table, {})[name] = {
                'nullable': bool(row['is_nullable']),
                'has_default': bool(row['has_default']),
                'type_name': type_name,
                'precision': precision,
                'scale': scale,
            }

    def column_meta(self, table: str, column: str) -> dict | None:
        self._load()
        return self._columns.get(table, {}).get(column)

    def column_exists(self, table: str, column: str) -> bool:
        return self.column_meta(table, column) is not None

    def required_insert_columns(self, table: str) -> tuple[str, ...]:
        self._load()
        cols = self._columns.get(table, {})
        return tuple(
            name
            for name, meta in cols.items()
            if not meta['nullable'] and not meta['has_default']
        )

    def decimal_spec(self, table: str, column: str):
        from price_track.repositories.sql_decimal_persistence import SqlDecimalColumn

        meta = self.column_meta(table, column)
        if not meta:
            return None
        type_name = str(meta.get('type_name') or '').lower()
        if type_name not in ('decimal', 'numeric'):
            return None
        precision = meta.get('precision')
        scale = meta.get('scale')
        if precision is None or scale is None or precision < 1:
            return None
        return SqlDecimalColumn(precision=int(precision), scale=int(scale))

    def validate_insert_payload(self, table: str, payload: dict) -> None:
        missing = [
            col
            for col in self.required_insert_columns(table)
            if payload.get(col) is None and col not in payload
        ]
        if missing:
            raise ValueError(
                f'{table} insert missing required NOT NULL columns: {", ".join(missing)}',
            )


def utc_calculation_timestamp(
    *,
    explicit: datetime | None = None,
) -> datetime:
    """Naive UTC datetime2(3) for calculated_at / submitted_at parity with SQL SYSUTCDATETIME()."""
    if explicit is not None:
        if explicit.tzinfo is None:
            return explicit
        return explicit.astimezone(timezone.utc).replace(tzinfo=None)
    return datetime.now(timezone.utc).replace(tzinfo=None)