"""Notification repository adapts to notification_event PK column naming."""
from types import SimpleNamespace
from uuid import uuid4

from price_track.repositories.notifications import NotificationRepository


class _Session:
    def __init__(self, pk_col: str):
        self.pk_col = pk_col
        self.statements: list[str] = []

    def scalar(self, query, params=None):
        sql = str(query)
        if "OBJECT_ID(N'pt.notification_event'" in sql:
            return 1
        if 'COL_LENGTH' in sql and 'notification_event_id' in sql:
            return 1 if self.pk_col == 'notification_event_id' else 0
        if 'COL_LENGTH' in sql and "N'event_id'" in sql and 'notification_event' in sql:
            return 1 if self.pk_col == 'event_id' else 0
        if "OBJECT_ID(N'pt.notification_recipient'" in sql:
            return 1
        if 'COL_LENGTH' in sql and 'notification_recipient' in sql:
            return 1
        if 'FROM pt.notification_event WITH' in sql:
            return None
        return 1

    def execute(self, query, params=None):
        self.statements.append(str(query))
        return SimpleNamespace(rowcount=1)


def test_insert_uses_event_id_column_when_required():
    session = _Session('event_id')
    repo = NotificationRepository(session)
    event_id = repo.insert_in_app(
        case_id=uuid4(),
        version_id=None,
        event_type='RenewalColaAutomatic',
        dedupe_key='k',
        recipient_user_id=uuid4(),
    )
    assert event_id is not None
    assert any('(event_id, case_id' in sql for sql in session.statements)