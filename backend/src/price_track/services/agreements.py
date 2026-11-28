"""Step 6H agreement boundary against the verified PriceTrack_Dev schema."""
from fastapi import HTTPException

from price_track.db.transactions import price_transaction
from price_track.repositories.agreements import AgreementReadRepository, UnverifiedAgreementWriteRepository
from price_track.services.agreement_workflow import (
    assess_agreement_status_blockers,
    assess_finalize_blockers,
    assess_record_blockers,
    validate_response_shape,
)
from price_track.services.resources import ResourceService


class AgreementService:
    def __init__(self, session, principal, write_repo=None):
        self.session, self.principal = session, principal
        self.scope = ResourceService(session, principal)
        self.read = AgreementReadRepository(session)
        self.write = write_repo or UnverifiedAgreementWriteRepository()

    def _version(self, case_id, version_id):
        version = self.read.version_header(case_id, version_id)
        if version is None:
            raise HTTPException(404, 'Pricing version not found in Pricing Case')
        return version

    def status(self, case_id, version_id):
        with price_transaction(self.session):
            self.scope.scope(case_id)
            version = self._version(case_id, version_id)
            approval_complete = self.read.approval_complete(version_id)
            blockers = assess_agreement_status_blockers(version, approval_complete)
            return {
                'case_id': str(case_id),
                'version': version,
                'approval_complete': approval_complete,
                'client_response_status': 'Unverified',
                'pricing_finalized': False,
                'ready_for_finalize': False,
                'blockers': blockers,
            }

    def history(self, case_id, version_id):
        self.status(case_id, version_id)
        raise HTTPException(409, {
            'operation': 'agreement_history',
            'persistence': 'blocked-unverified-contract',
            'detail': 'Immutable client-response history storage is unavailable',
        })

    def record(self, case_id, version_id, response):
        status = self.status(case_id, version_id)
        shape_errors = validate_response_shape(
            response.response, response.agreement_reference, response.comments)
        blockers = assess_record_blockers(status['blockers'], shape_errors)
        raise HTTPException(409, {
            'operation': 'record_client_response',
            'persistence': 'blocked-unverified-contract',
            'blockers': blockers,
        })

    def finalize(self, case_id, version_id):
        status = self.status(case_id, version_id)
        blockers = assess_finalize_blockers(status['blockers'])
        raise HTTPException(409, {
            'operation': 'finalize_pricing',
            'persistence': 'blocked-unverified-contract',
            'blockers': blockers,
        })