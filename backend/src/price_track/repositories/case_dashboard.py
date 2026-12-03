"""Batch read models for pricing-case dashboard cards (verified pt.* + dbo.auth_users)."""
from uuid import UUID

from sqlalchemy import text

class CaseDashboardRepository:
    def __init__(self, session):
        self.session = session

    def list_assignment_names(self, case_ids: list[UUID]) -> dict[str, dict[str, str]]:
        if not case_ids:
            return {}
        placeholders = ', '.join(f':c{i}' for i in range(len(case_ids)))
        params = {f'c{i}': str(cid) for i, cid in enumerate(case_ids)}
        rows = self.session.execute(
            text(
                f'''
            SELECT ca.case_id, ca.assignment_role,
                   COALESCE(NULLIF(LTRIM(RTRIM(u.display_name)), N''), u.email) AS display_name
            FROM pt.case_assignment AS ca
            JOIN dbo.auth_users AS u ON u.id = ca.user_id
            WHERE ca.case_id IN ({placeholders})
              AND ca.assignment_role IN ('Tech COE', 'Client Partner', 'BU Head')
            '''
            ),
            params,
        ).mappings()
        out: dict[str, dict[str, str]] = {}
        field_by_role = {
            'Tech COE': 'tech_coe_estimator',
            'Client Partner': 'client_partner',
            'BU Head': 'bu_head',
        }
        for row in rows:
            key = str(row['case_id']).lower()
            bucket = out.setdefault(key, {})
            role = (row.get('assignment_role') or '').strip()
            field = field_by_role.get(role)
            if field and row.get('display_name'):
                bucket[field] = row['display_name']
        return out

    def list_draft_meta(self, case_ids: list[UUID]) -> dict[str, dict]:
        if not case_ids:
            return {}
        placeholders = ', '.join(f':c{i}' for i in range(len(case_ids)))
        params = {f'c{i}': str(cid) for i, cid in enumerate(case_ids)}
        rows = self.session.execute(
            text(
                f'''
            SELECT case_id, vertical, currency_code, updated_at
            FROM pt.working_draft
            WHERE case_id IN ({placeholders})
            '''
            ),
            params,
        ).mappings()
        return {str(row['case_id']).lower(): dict(row) for row in rows}

    def list_latest_versions(self, case_ids: list[UUID]) -> dict[str, dict]:
        if not case_ids:
            return {}
        placeholders = ', '.join(f':c{i}' for i in range(len(case_ids)))
        params = {f'c{i}': str(cid) for i, cid in enumerate(case_ids)}
        rows = self.session.execute(
            text(
                f'''
            SELECT pv.case_id, pv.version_number, pv.version_status
            FROM pt.pricing_version AS pv
            INNER JOIN (
                SELECT case_id, MAX(version_number) AS mx
                FROM pt.pricing_version
                WHERE case_id IN ({placeholders})
                GROUP BY case_id
            ) AS t
              ON t.case_id = pv.case_id AND pv.version_number = t.mx
            '''
            ),
            params,
        ).mappings()
        return {str(row['case_id']).lower(): dict(row) for row in rows}

    def list_approved_quote_revenue(self, case_ids: list[UUID]) -> dict[str, object]:
        if not case_ids:
            return {}
        placeholders = ', '.join(f':c{i}' for i in range(len(case_ids)))
        params = {f'c{i}': str(cid) for i, cid in enumerate(case_ids)}
        rows = self.session.execute(
            text(
                f'''
            SELECT pc.case_id, vfr.total_revenue, pv.version_number, pv.version_id
            FROM pt.pricing_case AS pc
            INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id AND pv.version_status = N'Approved'
            INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
            INNER JOIN (
                SELECT case_id, MAX(version_number) AS mx
                FROM pt.pricing_version
                WHERE version_status = N'Approved' AND case_id IN ({placeholders})
                GROUP BY case_id
            ) AS latest ON latest.case_id = pv.case_id AND latest.mx = pv.version_number
            WHERE pc.case_id IN ({placeholders})
            '''
            ),
            params,
        ).mappings()
        return {str(row['case_id']).lower(): dict(row) for row in rows}