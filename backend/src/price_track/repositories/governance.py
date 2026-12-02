"""Read-only queries against the proposed pt governance contract.

Do not invoke a write path until the deployed catalog has been verified.
"""
from sqlalchemy import text


class GovernanceRepository:
    def __init__(self, session):
        self.session = session

    def effective_versions(self):
        rows = self.session.execute(
            text(
                '''
            SELECT governance_version_id, version_number, effective_from, effective_to
            FROM pt.governance_version
            WHERE effective_from <= SYSUTCDATETIME()
              AND (effective_to IS NULL OR effective_to > SYSUTCDATETIME())
              AND version_number <> :placeholder
            ORDER BY version_number DESC, effective_from DESC
        ''',
            ),
            {'placeholder': 9001},
        ).mappings().all()
        if not rows:
            return []
        with_bands = []
        for row in rows:
            count = self.session.scalar(
                text(
                    'SELECT COUNT(*) FROM pt.governance_band WHERE governance_version_id=:v',
                ),
                {'v': str(row['governance_version_id'])},
            )
            if count:
                with_bands.append(row)
        return with_bands if with_bands else list(rows)

    def bands(self, version_id):
        inclusive = ''
        if self.session.scalar(
            text(
                "SELECT CASE WHEN COL_LENGTH(N'pt.governance_band', N'gm_min_inclusive') IS NOT NULL"
                " THEN 1 ELSE 0 END",
            ),
        ):
            inclusive = ',gm_min_inclusive,gm_max_inclusive'
        return self.session.execute(
            text(
                f'''SELECT band_id,revenue_min,revenue_max,min_inclusive,max_inclusive,
                           gm_min,gm_max,priority{inclusive}
                    FROM pt.governance_band
                    WHERE governance_version_id=:v''',
            ),
            {'v': str(version_id)},
        ).mappings().all()

    def approvers(self, band_id):
        return self.session.execute(text('''
            SELECT approver_role_key,sequence_number,approval_mode
            FROM pt.governance_band_approver WHERE band_id=:b
        '''), {'b': str(band_id)}).mappings().all()
