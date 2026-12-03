"""In-app notification inbox for authenticated principals."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from price_track.db.dependencies import price_session
from price_track.db.transactions import price_transaction
from price_track.repositories.notifications import NotificationRepository
from price_track.security.dependencies import authenticated_principal
from price_track.services.notification_messages import format_notification_message

router = APIRouter(prefix='/notifications', tags=['notifications'])


@router.get('/inbox')
def inbox(principal=Depends(authenticated_principal), session=Depends(price_session)):
    try:
        with price_transaction(session):
            repo = NotificationRepository(session)
            rows = repo.list_for_user(principal.user_id)
            notifications = []
            for r in rows:
                copy = format_notification_message(
                    event_type=r.get('event_type'),
                    dedupe_key=r.get('dedupe_key'),
                    case_display_id=r.get('case_display_id'),
                    case_id=str(r['case_id']) if r.get('case_id') else None,
                )
                notifications.append(
                    {
                        'id': str(r.get('notification_event_id')),
                        'case_id': str(r['case_id']) if r.get('case_id') else None,
                        'version_id': str(r['version_id']) if r.get('version_id') else None,
                        'event_type': r.get('event_type'),
                        'dedupe_key': r.get('dedupe_key'),
                        'title': copy['title'],
                        'body': copy['body'],
                        'navigation_anchor': copy.get('navigation_anchor') or 'sec-rev',
                        'workflow_status': copy.get('workflow_status'),
                        'created_at': r.get('created_at'),
                        'read_at': r.get('read_at'),
                    },
                )
            return {
                'notifications': notifications,
                'email_delivery': 'not_configured',
            }
    except SQLAlchemyError:
        raise HTTPException(503, 'Notification inbox unavailable') from None


@router.post('/{notification_id}/read')
def mark_read(
    notification_id: UUID,
    principal=Depends(authenticated_principal),
    session=Depends(price_session),
):
    try:
        with price_transaction(session):
            repo = NotificationRepository(session)
            if not repo.mark_read(
                notification_event_id=notification_id,
                recipient_user_id=principal.user_id,
            ):
                raise HTTPException(404, 'Notification not found for this identity')
            return {'read': True, 'notification_id': str(notification_id)}
    except SQLAlchemyError:
        raise HTTPException(503, 'Notification read unavailable') from None