"""Read-only queries against the proposed pt governance contract.

Do not invoke a write path until the deployed catalog has been verified.
"""
from sqlalchemy import text


class GovernanceRepository:
    def __init__(self, session):
        self.session = session

    def effective_versions(self):
        return self.session.execute(text('''
            SELECT governance_version_id,version_number,effective_from,effective_to
            FROM pt.governance_version
            WHERE effective_from <= SYSUTCDATETIME()
              AND (effective_to IS NULL OR effective_to > SYSUTCDATETIME())
              AND version_number <> :placeholder
        '''), {'placeholder': 9001}).mappings().all()

    def bands(self, version_id):
        return self.session.execute(text('''
            SELECT band_id,revenue_min,revenue_max,min_inclusive,max_inclusive,
                   gm_min,gm_max,priority FROM pt.governance_band
            WHERE governance_version_id=:v
        '''), {'v': str(version_id)}).mappings().all()

    def approvers(self, band_id):
        return self.session.execute(text('''
            SELECT approver_role_key,sequence_number,approval_mode
            FROM pt.governance_band_approver WHERE band_id=:b
        '''), {'b': str(band_id)}).mappings().all()
