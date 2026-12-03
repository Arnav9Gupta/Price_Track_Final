"""Read-only Administration workspace queries (PriceTrack_Dev)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text

# Candidate master-rate tables (verified only when present in catalog).
_MASTER_RATE_TABLES = (
    'master_cost_rate',  # preferred Live admin master
    'pricing_master_rate',
    'standard_rate',
    'rate_master',
    'pricing_master',
)
_COLA_TABLES = ('cola_rule', 'regional_cola', 'cola_rate', 'pricing_cola', 'master_cola')
_IMPORT_LOG_TABLES = ('import_run', 'salesforce_import_log', 'integration_run')


class AdministrationRepository:
    def __init__(self, session):
        self.session = session

    def table_exists(self, schema: str, name: str) -> bool:
        row = self.session.execute(
            text('SELECT OBJECT_ID(:fqn, N\'U\')'),
            {'fqn': f'{schema}.{name}'},
        ).scalar_one()
        return row is not None

    def column_exists(self, schema: str, table: str, column: str) -> bool:
        row = self.session.execute(
            text('SELECT COL_LENGTH(:fqn, :col)'),
            {'fqn': f'{schema}.{table}', 'col': column},
        ).scalar_one()
        return row is not None

    def financial_permission_keys(self) -> list[str]:
        rows = self.session.execute(
            text(
                '''
            SELECT permission_key
            FROM dbo.access_permission
            WHERE (
                permission_key LIKE N'pricing:%financial%'
                OR permission_key LIKE N'pricing:%cost%'
                OR (area = N'pricing' AND is_sensitive = 1)
            )
            ORDER BY permission_key
            '''
            ),
        ).scalars()
        return [str(x) for x in rows]

    def user_has_any_permission(self, user_id: UUID, keys: list[str]) -> bool:
        if not keys:
            return False
        placeholders = ', '.join(f':k{i}' for i in range(len(keys)))
        params = {f'k{i}': key for i, key in enumerate(keys)}
        params['user_id'] = str(user_id)
        count = self.session.execute(
            text(
                f'''
            SELECT COUNT_BIG(*) FROM dbo.user_roles AS ur
            JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
            JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key
            JOIN dbo.access_permission AS p ON p.permission_key = rp.permission_key
            WHERE ur.user_id = :user_id AND ur.is_active = 1
              AND p.permission_key IN ({placeholders})
            '''
            ),
            params,
        ).scalar_one()
        return int(count) > 0

    def active_admin_role(self, user_id: UUID) -> bool:
        count = self.session.execute(
            text(
                '''
            SELECT COUNT_BIG(*) FROM dbo.user_roles
            WHERE user_id = :user_id AND is_active = 1
              AND LOWER(LTRIM(RTRIM(role))) = N'admin'
            '''
            ),
            {'user_id': str(user_id)},
        ).scalar_one()
        return int(count) > 0

    def dev_persona_users(self) -> list[dict]:
        rows = self.session.execute(
            text(
                '''
            SELECT
                u.id,
                u.display_name,
                u.email,
                u.status
            FROM dbo.auth_users AS u
            WHERE LOWER(u.email) LIKE N'%@example.com'
              AND u.status = N'active'
            ORDER BY u.display_name
            '''
            ),
        ).mappings()
        return [dict(r) for r in rows]

    def user_roles(self, user_id: UUID) -> list[str]:
        rows = self.session.execute(
            text(
                '''
            SELECT LTRIM(RTRIM(ur.role)) AS role_key
            FROM dbo.user_roles AS ur
            WHERE ur.user_id = :user_id AND ur.is_active = 1
            ORDER BY ur.role
            '''
            ),
            {'user_id': str(user_id)},
        ).scalars()
        return [str(r) for r in rows]

    def case_assignments_board(self) -> list[dict]:
        has_display = self.column_exists('pt', 'pricing_case', 'case_display_id')
        display_col = 'pc.case_display_id' if has_display else 'CAST(pc.proposal_number AS nvarchar(32))'
        rows = self.session.execute(
            text(
                f'''
            SELECT
                pc.case_id,
                {display_col} AS case_display_id,
                pc.proposal_number,
                MAX(CASE WHEN LTRIM(RTRIM(ca.assignment_role)) = N'Tech COE'
                    THEN u.display_name END) AS tech_coe_name,
                MAX(CASE WHEN LTRIM(RTRIM(ca.assignment_role)) = N'BU Head'
                    THEN u.display_name END) AS bu_head_name,
                MAX(CASE WHEN LTRIM(RTRIM(ca.assignment_role)) = N'Client Partner'
                    THEN u.display_name END) AS client_partner_name,
                MAX(CASE WHEN LTRIM(RTRIM(ca.assignment_role)) = N'Sales'
                    THEN u.display_name END) AS sales_name
            FROM pt.pricing_case AS pc
            LEFT JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id
            LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
            GROUP BY pc.case_id, {display_col}, pc.proposal_number
            ORDER BY {display_col}, pc.proposal_number
            '''
            ),
        ).mappings()
        return [dict(r) for r in rows]

    def master_cost_rate_rows(self) -> list[dict]:
        if not self.table_exists('pt', 'master_cost_rate'):
            return []
        has_price = self.column_exists('pt', 'master_cost_rate', 'price_per_hour')
        price_sql = ', price_per_hour' if has_price else ''
        return [
            dict(row)
            for row in self.session.execute(
                text(
                    f'''
                SELECT delivery_side, category_snapshot AS category, role_ref AS role,
                       experience_snapshot AS experience, cost_per_hour{price_sql}
                FROM pt.master_cost_rate
                ORDER BY delivery_side, category_snapshot, role_ref, experience_snapshot
                '''
                ),
            ).mappings()
        ]

    def cola_rule_rows(self) -> list[dict]:
        from price_track.repositories.cola_rules import ColaRuleRepository

        if not self.table_exists('pt', 'cola_rule'):
            return []
        repo = ColaRuleRepository(self.session)
        if not repo.schema_ok():
            return []
        return repo.active_rules_catalog()

    def discover_master_rate_rows(self) -> tuple[str | None, list[dict]]:
        dedicated = self.master_cost_rate_rows()
        if dedicated:
            flat = []
            for row in dedicated:
                flat.append(
                    {
                        'category': row['category'],
                        'role': row['role'],
                        'experience': row['experience'],
                        'cost_per_hour': row.get('cost_per_hour'),
                        'delivery_side': row.get('delivery_side'),
                    }
                )
            return 'master_cost_rate', flat
        for name in _MASTER_RATE_TABLES:
            if not self.table_exists('pt', name):
                continue
            cols = self.session.execute(
                text(
                    '''
                SELECT c.name
                FROM sys.columns AS c
                INNER JOIN sys.tables AS t ON t.object_id = c.object_id
                WHERE t.schema_id = SCHEMA_ID(N'pt') AND t.name = :tname
                '''
                ),
                {'tname': name},
            ).scalars()
            column_set = {str(c).lower() for c in cols}
            category = next((c for c in ('category', 'category_snapshot', 'skill_category') if c in column_set), None)
            role = next((c for c in ('role', 'role_ref', 'role_name') if c in column_set), None)
            experience = next((c for c in ('experience', 'experience_snapshot', 'experience_band') if c in column_set), None)
            cost = next((c for c in ('cost_rate', 'cost_per_hour', 'hourly_cost', 'rate') if c in column_set), None)
            if not (category and role and experience and cost):
                continue
            rows = self.session.execute(
                text(
                    f'''
                SELECT
                    LTRIM(RTRIM(CAST({category} AS nvarchar(128)))) AS category,
                    LTRIM(RTRIM(CAST({role} AS nvarchar(128)))) AS role,
                    LTRIM(RTRIM(CAST({experience} AS nvarchar(128)))) AS experience,
                    CAST({cost} AS decimal(19, 6)) AS cost_per_hour
                FROM pt.{name}
                ORDER BY {category}, {role}, {experience}
                '''
                ),
            ).mappings()
            return name, [dict(r) for r in rows]
        return None, []

    def discover_cola_rows(self) -> tuple[str | None, list[dict]]:
        rules = self.cola_rule_rows()
        if rules:
            return 'cola_rule', rules
        for name in _COLA_TABLES:
            if not self.table_exists('pt', name):
                continue
            cols = self.session.execute(
                text(
                    '''
                SELECT c.name
                FROM sys.columns AS c
                INNER JOIN sys.tables AS t ON t.object_id = c.object_id
                WHERE t.schema_id = SCHEMA_ID(N'pt') AND t.name = :tname
                '''
                ),
                {'tname': name},
            ).scalars()
            column_set = {str(c).lower() for c in cols}
            region = next((c for c in ('region', 'region_name', 'location') if c in column_set), None)
            pct = next((c for c in ('cola_pct', 'cola_percent', 'percentage', 'pct') if c in column_set), None)
            if not (region and pct):
                continue
            set_by = 'set_by' if 'set_by' in column_set else None
            select_set_by = f', LTRIM(RTRIM(CAST({set_by} AS nvarchar(128)))) AS set_by' if set_by else ", CAST(NULL AS nvarchar(128)) AS set_by"
            rows = self.session.execute(
                text(
                    f'''
                SELECT
                    LTRIM(RTRIM(CAST({region} AS nvarchar(64)))) AS region,
                    CAST({pct} AS decimal(9, 4)) AS cola_pct
                    {select_set_by}
                FROM pt.{name}
                ORDER BY {region}
                '''
                ),
            ).mappings()
            return name, [dict(r) for r in rows]
        return None, []

    def governance_snapshot(self) -> dict:
        if not self.table_exists('pt', 'governance_version'):
            return {'active': False, 'versions': [], 'bands': []}
        versions = [
            dict(r)
            for r in self.session.execute(
                text(
                    '''
                SELECT governance_version_id, version_number, effective_from, effective_to
                FROM pt.governance_version
                ORDER BY version_number
                '''
                ),
            ).mappings()
        ]
        effective_rows = [
            dict(r)
            for r in self.session.execute(
                text(
                    '''
                SELECT governance_version_id, version_number, effective_from, effective_to
                FROM pt.governance_version
                WHERE effective_from <= SYSUTCDATETIME()
                  AND (effective_to IS NULL OR effective_to > SYSUTCDATETIME())
                  AND version_number <> 9001
                ORDER BY version_number DESC, effective_from DESC
                '''
                ),
            ).mappings().all()
        ]
        active = None
        for row in effective_rows:
            count = self.session.scalar(
                text('SELECT COUNT(*) FROM pt.governance_band WHERE governance_version_id = :v'),
                {'v': str(row['governance_version_id'])},
            )
            if count:
                active = row
                break
        if active is None and effective_rows:
            active = effective_rows[0]
        bands: list[dict] = []
        if active and self.table_exists('pt', 'governance_band'):
            vid = str(active['governance_version_id'])
            gm_inclusive = ''
            if self.session.scalar(
                text(
                    "SELECT CASE WHEN COL_LENGTH(N'pt.governance_band', N'gm_min_inclusive') IS NOT NULL"
                    " THEN 1 ELSE 0 END",
                ),
            ):
                gm_inclusive = ', gm_min_inclusive, gm_max_inclusive'
            band_rows = [
                dict(b)
                for b in self.session.execute(
                    text(
                        f'''
                    SELECT band_id, revenue_min, revenue_max, min_inclusive, max_inclusive,
                           gm_min, gm_max, priority{gm_inclusive}
                    FROM pt.governance_band
                    WHERE governance_version_id = :v
                    ORDER BY priority, revenue_min
                    '''
                    ),
                    {'v': vid},
                ).mappings()
            ]
            for band in band_rows:
                approvers: list[str] = []
                if self.table_exists('pt', 'governance_band_approver'):
                    approvers = [
                        str(x)
                        for x in self.session.execute(
                            text(
                                '''
                            SELECT approver_role_key
                            FROM pt.governance_band_approver
                            WHERE band_id = :b
                            ORDER BY sequence_number
                            '''
                            ),
                            {'b': str(band['band_id'])},
                        ).scalars()
                    ]
                band['approver_sequence'] = approvers
                bands.append(band)
        return {
            'active': active is not None,
            'active_version': dict(active) if active else None,
            'versions': versions,
            'bands': bands,
        }

    def audit_events(self, *, limit: int = 80) -> list[dict]:
        if not self.table_exists('pt', 'case_event'):
            return []
        has_display = self.column_exists('pt', 'pricing_case', 'case_display_id')
        display_col = 'pc.case_display_id' if has_display else 'CAST(pc.proposal_number AS nvarchar(32))'
        rows = self.session.execute(
            text(
                f'''
            SELECT TOP (:lim)
                e.occurred_at,
                e.event_type,
                e.details_json,
                e.actor_user_id,
                u.display_name AS actor_name,
                {display_col} AS case_display_id,
                pc.case_id
            FROM pt.case_event AS e
            LEFT JOIN pt.pricing_case AS pc ON pc.case_id = e.case_id
            LEFT JOIN dbo.auth_users AS u ON u.id = e.actor_user_id
            ORDER BY e.occurred_at DESC
            '''
            ),
            {'lim': limit},
        ).mappings()
        out: list[dict] = []
        for row in rows:
            detail = row['details_json']
            parsed: dict = {}
            if detail:
                try:
                    parsed = json.loads(detail) if isinstance(detail, str) else {}
                except json.JSONDecodeError:
                    parsed = {'raw': str(detail)[:500]}
            out.append(
                {
                    'occurred_at': row['occurred_at'].isoformat() if row['occurred_at'] else None,
                    'case_display_id': row.get('case_display_id'),
                    'case_id': str(row['case_id']) if row.get('case_id') else None,
                    'actor_user_id': str(row['actor_user_id']) if row.get('actor_user_id') else None,
                    'actor_name': row.get('actor_name'),
                    'event_type': row.get('event_type'),
                    'detail': parsed,
                }
            )
        return out

    def integration_facts(self) -> dict:
        opp_count = None
        case_count = None
        last_import = None
        import_table = next((t for t in _IMPORT_LOG_TABLES if self.table_exists('pt', t)), None)
        if import_table:
            cols = {
                str(c).lower()
                for c in self.session.execute(
                    text(
                        '''
                    SELECT c.name FROM sys.columns c
                    JOIN sys.tables t ON t.object_id = c.object_id
                    WHERE t.schema_id = SCHEMA_ID(N'pt') AND t.name = :n
                    '''
                    ),
                    {'n': import_table},
                ).scalars()
            }
            completed = 'completed_at' if 'completed_at' in cols else ('finished_at' if 'finished_at' in cols else None)
            if completed:
                last_import = self.session.scalar(
                    text(f'SELECT MAX({completed}) FROM pt.{import_table}')
                )
        try:
            opp_count = self.session.scalar(text('SELECT COUNT_BIG(*) FROM dbo.salesforce_opportunities'))
        except Exception:
            opp_count = None
        try:
            case_count = self.session.scalar(text('SELECT COUNT_BIG(*) FROM pt.pricing_case'))
        except Exception:
            case_count = None
        return {
            'salesforce_opportunity_rows': int(opp_count) if opp_count is not None else None,
            'pricing_case_rows': int(case_count) if case_count is not None else None,
            'import_log_table': import_table,
            'last_import_at': last_import.isoformat() if last_import else None,
        }