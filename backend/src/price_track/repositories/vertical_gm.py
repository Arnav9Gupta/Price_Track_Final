"""pt.vertical_gm_ratio master (development-configurable GM ratios)."""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import text

VERIFIED_VERTICAL_ROSTER = (
    'TMT',
    'RAI',
    'RCM',
    'HLS - CI',
    'ME',
    'Others',
    'HLS - Analytics',
)


class VerticalGmRepository:
    def __init__(self, session):
        self.session = session

    def table_ok(self) -> bool:
        row = self.session.execute(
            text(
                '''
            SELECT 1
            FROM sys.tables
            WHERE schema_id = SCHEMA_ID(N'pt') AND name = N'vertical_gm_ratio'
            '''
            ),
        ).first()
        return row is not None

    def active_ratios(self) -> list[dict]:
        if not self.table_ok():
            return []
        return [
            dict(row)
            for row in self.session.execute(
                text(
                    '''
                SELECT
                    project_vertical,
                    onshore_gm_ratio,
                    offshore_gm_ratio,
                    overall_gm_ratio,
                    vertical_gm_ratio_id,
                    updated_at
                FROM pt.vertical_gm_ratio
                ORDER BY project_vertical
                '''
                ),
            ).mappings()
        ]

    def roster_payload(self) -> list[dict]:
        """Verified vertical list with configured ratios (synthetic when seeded)."""
        existing = {row['project_vertical']: row for row in self.active_ratios()}
        out: list[dict] = []
        for vertical in VERIFIED_VERTICAL_ROSTER:
            row = existing.get(vertical)
            out.append(
                {
                    'project_vertical': vertical,
                    'onshore_gm_ratio': row['onshore_gm_ratio'] if row else None,
                    'offshore_gm_ratio': row['offshore_gm_ratio'] if row else None,
                    'overall_gm_ratio': row['overall_gm_ratio'] if row else None,
                    'vertical_gm_ratio_id': row.get('vertical_gm_ratio_id') if row else None,
                    'configured': row is not None,
                }
            )
        return out

    def upsert_ratios(
        self,
        project_vertical: str,
        *,
        onshore: Decimal,
        offshore: Decimal,
        overall: Decimal,
        actor_id: UUID,
    ) -> dict:
        if project_vertical not in VERIFIED_VERTICAL_ROSTER:
            raise ValueError('Unknown project vertical')
        for label, value in (
            ('onshore', onshore),
            ('offshore', offshore),
            ('overall', overall),
        ):
            if value < 0 or value > 1:
                raise ValueError(f'Invalid normalized {label} GM ratio')
        prev = self.resolve(project_vertical)
        self.session.execute(
            text(
                '''
            MERGE pt.vertical_gm_ratio AS t
            USING (SELECT :v AS project_vertical) AS s
            ON t.project_vertical = s.project_vertical
            WHEN MATCHED THEN
                UPDATE SET
                    onshore_gm_ratio = :on,
                    offshore_gm_ratio = :off,
                    overall_gm_ratio = :all,
                    updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT (project_vertical, onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio, updated_at)
                VALUES (:v, :on, :off, :all, SYSUTCDATETIME());
            '''
            ),
            {
                'v': project_vertical,
                'on': onshore,
                'off': offshore,
                'all': overall,
            },
        )
        self._audit(actor_id, project_vertical, prev, onshore, offshore, overall)
        return {
            'project_vertical': project_vertical,
            'previous_onshore_gm_ratio': prev.get('onshore_gm_ratio') if prev else None,
            'previous_offshore_gm_ratio': prev.get('offshore_gm_ratio') if prev else None,
            'previous_overall_gm_ratio': prev.get('overall_gm_ratio') if prev else None,
            'onshore_gm_ratio': onshore,
            'offshore_gm_ratio': offshore,
            'overall_gm_ratio': overall,
        }

    def _audit(self, actor_id: UUID, vertical: str, prev: dict | None, on, off, overall) -> None:
        import json
        from uuid import uuid4

        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")) is None:
            return
        details = json.dumps(
            {
                'vertical': vertical,
                'previous': prev,
                'new': {
                    'onshore_gm_ratio': str(on),
                    'offshore_gm_ratio': str(off),
                    'overall_gm_ratio': str(overall),
                },
            },
            default=str,
        )
        self.session.execute(
            text(
                '''
            INSERT INTO pt.case_event (
                event_id, case_id, actor_user_id, event_type, details_json, occurred_at
            )
            SELECT TOP (1) :eid, pc.case_id, :actor, N'AdminVerticalGmMasterChanged', :details, SYSUTCDATETIME()
            FROM pt.pricing_case AS pc
            ORDER BY pc.created_at
            '''
            ),
            {'eid': str(uuid4()), 'actor': str(actor_id), 'details': details},
        )

    def resolve(self, project_vertical: str | None) -> dict | None:
        if not project_vertical or not self.table_ok():
            return None
        key = project_vertical.strip()
        row = self.session.execute(
            text(
                '''
            SELECT onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio
            FROM pt.vertical_gm_ratio
            WHERE project_vertical = :v
            '''
            ),
            {'v': key},
        ).mappings().first()
        if not row:
            for alt in _VERTICAL_ALIASES.get(key, ()):
                row = self.session.execute(
                    text(
                        '''
                    SELECT onshore_gm_ratio, offshore_gm_ratio, overall_gm_ratio
                    FROM pt.vertical_gm_ratio
                    WHERE project_vertical = :v
                    '''
                    ),
                    {'v': alt},
                ).mappings().first()
                if row:
                    break
        return dict(row) if row else None


_VERTICAL_ALIASES = {
    'HLS - Analytics': ('HLS - Analytics', 'HLS Analytics'),
    'HLS - CI': ('HLS - CI', 'HLS', 'CI'),
}


def ratios_as_decimals(row: dict | None) -> dict[str, Decimal | None] | None:
    if not row:
        return None
    out: dict[str, Decimal | None] = {}
    for key in ('onshore_gm_ratio', 'offshore_gm_ratio', 'overall_gm_ratio'):
        val = row.get(key)
        out[key.replace('_gm_ratio', '')] = Decimal(str(val)) if val is not None else None
    return out