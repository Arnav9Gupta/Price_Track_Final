"""Client agreement persistence contracts. Storage tables are not verified in PriceTrack_Dev."""
from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

from sqlalchemy import text


@runtime_checkable
class AgreementWriteRepository(Protocol):
    def record_client_response(self, *, case_id: UUID, version_id: UUID, actor_id: UUID,
                               response: str, agreement_reference: str | None,
                               comments: str | None) -> UUID: ...

    def finalize_agreement(self, *, case_id: UUID, version_id: UUID, actor_id: UUID,
                           client_response_id: UUID) -> UUID: ...


class UnverifiedAgreementWriteRepository:
    REASON = 'Client response and agreement storage contract is unavailable'

    def record_client_response(self, **kwargs):
        raise NotImplementedError(self.REASON)

    def finalize_agreement(self, **kwargs):
        raise NotImplementedError(self.REASON)


class AgreementReadRepository:
    def __init__(self, session):
        self.session = session

    def version_header(self, case_id: UUID, version_id: UUID):
        row = self.session.execute(text('''SELECT version_id,case_id,version_number,
            version_status,approved_at,captured_draft_revision
            FROM pt.pricing_version WHERE case_id=:case_id AND version_id=:version_id'''),
            {'case_id': str(case_id), 'version_id': str(version_id)}).mappings().first()
        return dict(row) if row else None

    def approval_complete(self, version_id: UUID) -> bool | None:
        row = self.session.execute(text('''
            SELECT TOP (1) status FROM pt.approval_request
            WHERE version_id=:version_id ORDER BY submitted_at DESC'''),
            {'version_id': str(version_id)}).mappings().first()
        if row is None:
            return False
        return str(row['status']).casefold() == 'approved'