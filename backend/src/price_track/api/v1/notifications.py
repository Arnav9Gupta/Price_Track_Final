"""In-app notification inbox for authenticated principals."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.dependencies import price_session
from price_track.db.transactions import price_transaction
from price_track.repositories.notifications import NotificationRepository
from price_track.security.dependencies import authenticated_principal

router = APIRouter(prefix='/notifications', tags=['notifications'])


@router.get('/inbox')
def inbox(principal=Depends(authenticated_principal), session=Depends(price_session)):
    try:
        with price_transaction(session):
            repo = NotificationRepository(session)
            rows = repo.list_for_user(principal.user_id)
            return {
                'notifications': [
                    {
                        'id': str(r.get('notification_event_id')),
                        'case_id': str(r['case_id']) if r.get('case_id') else None,
                        'title': r.get('title'),
                        'body': r.get('body'),
                        'event_type': r.get('event_type'),
                        'created_at': r.get('created_at'),
                        'read_at': r.get('read_at'),
                        'details_json': r.get('details_json'),
                    }
                    for r in rows
                ],
                'email_delivery': 'not_configured',
            }
    except SQLAlchemyError:
        raise HTTPException(503, 'Notification inbox unavailable') from None