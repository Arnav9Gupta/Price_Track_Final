"""Case-scoped pricing version headers for agreement status selection."""
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy import text
from price_track.db.dependencies import price_session
from price_track.db.transactions import price_transaction
from price_track.security.dependencies import authenticated_principal
from price_track.services.resources import ResourceService
from price_track.services.version_snapshot_read import VersionSnapshotReadService

router=APIRouter(tags=['pricing-versions'])


@router.get('/pricing-cases/{case_id}/versions')
def versions(case_id:UUID,principal=Depends(authenticated_principal),session=Depends(price_session)):
    with price_transaction(session):
        ResourceService(session,principal).scope(case_id)
        return [dict(row) for row in session.execute(text('''
            SELECT version_id,version_number,version_status,approved_at,
                   source_draft_id,captured_draft_revision
            FROM pt.pricing_version WHERE case_id=:case_id
            ORDER BY version_number DESC'''),{'case_id':str(case_id)}).mappings()]


@router.get('/pricing-cases/{case_id}/versions/{version_number}/snapshot')
def version_snapshot(case_id: UUID, version_number: int,
                     principal=Depends(authenticated_principal), session=Depends(price_session)):
    return VersionSnapshotReadService(session, principal).snapshot(case_id, version_number)
