"""CK_notification_status: in-app recipients persist as Sent, never Delivered."""
from types import SimpleNamespace
from uuid import uuid4

import pytest

from price_track.repositories.notifications import (
    IN_APP_CHANNEL,
    IN_APP_NOTIFICATION_STATUS,
    NotificationRepository,
)


class _Session:
    def __init__(self, pk_col: str = 'notification_event_id'):
        self.pk_col = pk_col
        self.params: list[dict] = []
        self.statements: list[str] = []

    def scalar(self, query, params=None):
        sql = str(query)
        if "OBJECT_ID(N'pt.notification_event'" in sql:
            return 1
        if "OBJECT_ID(N'pt.notification_recipient'" in sql:
            return 1
        if "OBJECT_ID(N'pt.notification_attempt'" in sql:
            return 1
        if 'COL_LENGTH' in sql and 'notification_event_id' in sql:
            return 1 if self.pk_col == 'notification_event_id' else 0
        if 'COL_LENGTH' in sql and "N'event_id'" in sql and 'notification_event' in sql:
            return 1 if self.pk_col == 'event_id' else 0
        if 'COL_LENGTH' in sql and 'notification_recipient' in sql:
            return 1
        if 'FROM pt.notification_event WITH' in sql:
            return None
        return None

    def execute(self, query, params=None):
        self.statements.append(str(query))
        if params:
            self.params.append(dict(params))
        return SimpleNamespace(rowcount=1)


def test_insert_recipient_uses_sent_status_parameter():
    session = _Session()
    repo = NotificationRepository(session)
    event_id = repo.insert_in_app(
        case_id=uuid4(),
        version_id=uuid4(),
        event_type='ApprovalWorkflowProgress',
        dedupe_key='awp|r:1|t:submitted|u:' + str(uuid4()),
        recipient_user_id=uuid4(),
    )
    assert event_id is not None
    recipient_params = next(p for p in session.params if p.get('status') is not None)
    assert recipient_params['status'] == IN_APP_NOTIFICATION_STATUS == 'Sent'
    assert recipient_params['channel'] == IN_APP_CHANNEL
    assert 'Delivered' not in ' '.join(session.statements)
    assert ':status' in ' '.join(session.statements)


def test_insert_attempt_still_recorded():
    session = _Session()
    repo = NotificationRepository(session)
    repo.insert_in_app(
        case_id=uuid4(),
        version_id=None,
        event_type='RenewalColaAutomatic',
        dedupe_key='dedupe-' + uuid4().hex,
        recipient_user_id=uuid4(),
    )
    assert any(
        'notification_attempt' in sql and 'Recorded' in sql and 'in_app_only' in sql
        for sql in session.statements
    )


def test_mark_read_uses_dynamic_event_fk_column():
    session = _Session(pk_col='event_id')
    repo = NotificationRepository(session)
    repo.mark_read(notification_event_id=uuid4(), recipient_user_id=uuid4())
    assert any('WHERE event_id=:eid' in sql for sql in session.statements)


def test_list_for_user_does_not_filter_on_delivered_status():
    session = _Session()

    def execute(query, params=None):
        session.statements.append(str(query))
        return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: []))

    session.execute = execute
    repo = NotificationRepository(session)
    repo.list_for_user(uuid4())
    joined = ' '.join(session.statements)
    assert 'Delivered' not in joined
    assert ':channel' in joined


def test_email_queued_not_used_by_in_app_insert():
    session = _Session()
    repo = NotificationRepository(session)
    repo.insert_in_app(
        case_id=uuid4(),
        version_id=uuid4(),
        event_type='ApprovalWorkflowProgress',
        dedupe_key='k-' + uuid4().hex,
        recipient_user_id=uuid4(),
    )
    statuses = [p.get('status') for p in session.params]
    assert 'Queued' not in statuses
    assert 'Delivered' not in statuses