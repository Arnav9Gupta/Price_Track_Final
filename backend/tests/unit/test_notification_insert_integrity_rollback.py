"""Notification recipient INSERT failure should roll back outer price_transaction."""
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from price_track.db.transactions import price_transaction
from price_track.repositories.notifications import NotificationRepository


class _Session:
    def __init__(self):
        self.rolled_back = False
        self.committed = False
        self._in_txn = False
        self.calls = 0

    def scalar(self, sql, params=None):
        if 'OBJECT_ID' in str(sql):
            return 1
        if 'COL_LENGTH' in str(sql):
            return 1
        if 'FROM pt.notification_event WITH' in str(sql):
            return None
        return None

    def in_transaction(self):
        return self._in_txn

    def begin(self):
        from contextlib import contextmanager

        @contextmanager
        def cm():
            self._in_txn = True
            try:
                yield self
            except BaseException:
                self.rollback()
                raise
            else:
                self.commit()
            finally:
                self._in_txn = False

        return cm()

    def execute(self, sql, params=None):
        self.calls += 1
        if 'notification_recipient' in str(sql):
            raise IntegrityError('insert recipient', {}, ('23000', 'FK violation 547'))
        return None

    def rollback(self):
        self.rolled_back = True
        self._in_txn = False

    def commit(self):
        self.committed = True


def test_notification_insert_failure_rolls_back_transaction(monkeypatch):
    session = _Session()
    repo = NotificationRepository(session)
    monkeypatch.setattr(repo, 'schema_ok', lambda: True)
    monkeypatch.setattr(repo, 'recipient_join_ok', lambda: True)
    monkeypatch.setattr(repo, '_event_pk_column', lambda: 'notification_event_id')
    monkeypatch.setattr(repo, '_low_cm_slot_available_under_lock', lambda _k: True)

    with pytest.raises(IntegrityError):
        with price_transaction(session):
            repo.insert_in_app(
                case_id=uuid4(),
                version_id=uuid4(),
                event_type='ApprovalWorkflowProgress',
                dedupe_key='dedupe-' + uuid4().hex,
                recipient_user_id=uuid4(),
            )
    assert session.rolled_back is True
    assert session.committed is False