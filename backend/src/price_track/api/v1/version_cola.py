"""Read-only pt.version_cola snapshots for Live case hydration."""
from uuid import UUID

from fastapi import APIRouter, Depends

from price_track.db.dependencies import price_session
from price_track.db.transactions import price_transaction
from price_track.repositories.cola_rules import ColaRuleRepository
from price_track.security.dependencies import authenticated_principal
from price_track.services.resources import ResourceService

router = APIRouter(tags=['pricing-versions'])


@router.get('/pricing-cases/{case_id}/versions/cola-snapshots')
def version_cola_snapshots(
    case_id: UUID,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    with price_transaction(session):
        ResourceService(session, principal).scope(case_id)
        repo = ColaRuleRepository(session)
        return {'snapshots': repo.version_cola_snapshots_for_case(case_id)}