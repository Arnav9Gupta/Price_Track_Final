"""Step 6H agreement boundary against the verified PriceTrack_Dev schema."""
from fastapi import HTTPException
from sqlalchemy import text
from price_track.db.transactions import price_transaction
from price_track.services.resources import ResourceService


class AgreementService:
    def __init__(self, session, principal):
        self.session, self.principal = session, principal
        self.scope = ResourceService(session, principal)

    def _version(self, case_id, version_id):
        row = self.session.execute(text('''SELECT version_id,case_id,version_number,
            version_status,approved_at,captured_draft_revision
            FROM pt.pricing_version WHERE case_id=:case_id AND version_id=:version_id'''),
            {'case_id':str(case_id),'version_id':str(version_id)}).mappings().first()
        if row is None:
            raise HTTPException(404, 'Pricing version not found in Pricing Case')
        return dict(row)

    def status(self, case_id, version_id):
        with price_transaction(self.session):
            self.scope.scope(case_id)
            version = self._version(case_id, version_id)
            blockers = []
            if version['version_status'] != 'Approved':
                blockers.append('Pricing version is not approved')
            # The deployed schema has no durable client-response or agreed
            # pricing record. Never infer acceptance from version status.
            blockers.append('Client response and agreement storage contract is unavailable')
            return {'case_id':str(case_id),'version':version,
                    'client_response_status':'Unverified',
                    'pricing_finalized':False,'blockers':blockers}

    def history(self, case_id, version_id):
        self.status(case_id, version_id)
        raise HTTPException(409, 'Immutable client-response history storage is unavailable')

    def record(self, case_id, version_id, response):
        status = self.status(case_id, version_id)
        raise HTTPException(409, {'operation':'record_client_response',
            'blockers':status['blockers'] + [
                'Client actor authority, response timestamp, agreement reference and duplicate policy require a verified contract']})

    def finalize(self, case_id, version_id):
        status = self.status(case_id, version_id)
        raise HTTPException(409, {'operation':'finalize_pricing',
            'blockers':status['blockers'] + [
                'An immutable accepted client response and agreed financial snapshot are required']})
