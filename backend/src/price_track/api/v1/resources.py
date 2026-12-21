from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Request, Response
from price_track.db.dependencies import price_session
from price_track.security.dependencies import authenticated_principal
from price_track.schemas.resources import ResourceCreate, ResourcePatch, ResourceResponse
from price_track.services.resources import ResourceService

router = APIRouter(prefix='/pricing-cases/{case_id}/draft/resources', tags=['resources'])


def service(session=Depends(price_session), principal=Depends(authenticated_principal)):
    return ResourceService(session, principal)


def _request_id(request: Request | None) -> str | None:
    if request is None:
        return None
    value = getattr(request.state, 'request_id', None)
    return str(value) if value is not None else None


@router.get('', response_model=list[ResourceResponse])
def list_resources(
    case_id: UUID,
    delivery_side: Literal['Onshore', 'Offshore'] | None = None,
    svc=Depends(service),
):
    return svc.list(case_id, delivery_side)


@router.post('', response_model=ResourceResponse, status_code=201)
def create_resource(
    case_id: UUID,
    payload: ResourceCreate,
    request: Request,
    svc=Depends(service),
):
    return svc.mutate(case_id, 'create', payload=payload, request_id=_request_id(request))


@router.get('/{resource_id}', response_model=ResourceResponse)
def get_resource(case_id: UUID, resource_id: UUID, svc=Depends(service)):
    return svc.get(case_id, resource_id)


@router.patch('/{resource_id}', response_model=ResourceResponse)
def update_resource(
    case_id: UUID,
    resource_id: UUID,
    payload: ResourcePatch,
    request: Request,
    svc=Depends(service),
):
    return svc.mutate(
        case_id,
        'update',
        resource_id,
        payload,
        request_id=_request_id(request),
    )


@router.delete('/{resource_id}', status_code=204)
def delete_resource(
    case_id: UUID,
    resource_id: UUID,
    request: Request,
    svc=Depends(service),
):
    svc.mutate(case_id, 'delete', resource_id, request_id=_request_id(request))
    return Response(status_code=204)
