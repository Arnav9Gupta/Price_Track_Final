"""Authoritative approved quote reads from version_financial_result (immutable approved versions)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text


class ApprovedQuoteReadService:
    """Approved quote = total_revenue on the approved pricing version financial snapshot."""

    SOURCE = 'version_financial_result'

    def __init__(self, session):
        self.session = session

    def quotes_for_case(self, case_id: UUID) -> dict:
        rows = self.session.execute(
            text(
                '''
                SELECT pv.version_number, pv.version_id, pv.version_status,
                       vfr.total_revenue, vfr.calculated_at
                FROM pt.pricing_version AS pv
                INNER JOIN pt.version_financial_result AS vfr ON vfr.version_id = pv.version_id
                WHERE pv.case_id = :case_id AND pv.version_status = N'Approved'
                ORDER BY pv.version_number
                ''',
            ),
            {'case_id': str(case_id)},
        ).mappings().all()
        by_version: dict[int, dict] = {}
        for row in rows:
            n = int(row['version_number'])
            rev = row.get('total_revenue')
            by_version[n] = {
                'version_number': n,
                'version_id': str(row['version_id']),
                'total_revenue': str(rev) if rev is not None else None,
                'calculated_at': row.get('calculated_at'),
            }
        latest = by_version[max(by_version)] if by_version else None
        return {
            'case_id': str(case_id),
            'source': self.SOURCE,
            'latest_total_revenue': latest['total_revenue'] if latest else None,
            'latest_version_number': latest['version_number'] if latest else None,
            'latest_version_id': latest['version_id'] if latest else None,
            'by_version_number': {str(k): v['total_revenue'] for k, v in by_version.items() if v['total_revenue'] is not None},
        }