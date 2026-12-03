"""Persistent in-app notifications (verified PriceTrack_Dev schema)."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text

IN_APP_CHANNEL = 'InApp'


class NotificationRepository:
    """pt.notification_event: event_id, case_id, version_id, event_type, dedupe_key, created_at."""

    def __init__(self, session):
        self.session = session

    def schema_ok(self) -> bool:
        return self.session.scalar(text("SELECT OBJECT_ID(N'pt.notification_event', N'U')")) is not None

    def recipient_join_ok(self) -> bool:
        return self.session.scalar(text("SELECT OBJECT_ID(N'pt.notification_recipient', N'U')")) is not None

    def event_exists(self, dedupe_key: str) -> bool:
        if not dedupe_key or not self.schema_ok():
            return False
        return bool(
            self.session.scalar(
                text('SELECT TOP (1) 1 FROM pt.notification_event WHERE dedupe_key=:k'),
                {'k': dedupe_key},
            ),
        )

    def low_cm_exists_for_request(self, approval_request_id: UUID, recipient_user_id: UUID | None = None) -> bool:
        if not self.schema_ok():
            return False
        pattern = f'lcm|r:{approval_request_id}|%'
        if recipient_user_id is not None:
            from price_track.services.notification_messages import low_cm_dedupe_key

            return self.event_exists(
                low_cm_dedupe_key(
                    approval_request_id=str(approval_request_id),
                    recipient_user_id=str(recipient_user_id),
                ),
            )
        return bool(
            self.session.scalar(
                text(
                    '''SELECT TOP (1) 1 FROM pt.notification_event
                       WHERE event_type=N'LowContributionMarginSubmission'
                         AND dedupe_key LIKE :pattern''',
                ),
                {'pattern': pattern},
            ),
        )

    def _low_cm_slot_available_under_lock(
        self,
        dedupe_key: str,
    ) -> bool:
        if not self.schema_ok():
            return False
        existing = self.session.scalar(
            text(
                '''SELECT TOP (1) 1 FROM pt.notification_event WITH (UPDLOCK, HOLDLOCK)
                   WHERE dedupe_key=:k''',
            ),
            {'k': dedupe_key},
        )
        return existing is None

    def insert_in_app(
        self,
        *,
        case_id: UUID,
        version_id: UUID | None,
        event_type: str,
        dedupe_key: str,
        recipient_user_id: UUID,
    ) -> UUID | None:
        if not dedupe_key or len(dedupe_key) > 256:
            return None
        if not self.schema_ok() or not self.recipient_join_ok():
            return None
        if not self._low_cm_slot_available_under_lock(dedupe_key):
            return None
        event_id = uuid4()
        ts = datetime.now(timezone.utc).replace(tzinfo=None)
        params: dict[str, object] = {
            'eid': str(event_id),
            'cid': str(case_id),
            'etype': event_type,
            'dkey': dedupe_key,
            'ts': ts,
        }
        if version_id is not None:
            self.session.execute(
                text(
                    '''INSERT INTO pt.notification_event
                       (notification_event_id, case_id, version_id, event_type, dedupe_key, created_at)
                       VALUES (:eid, :cid, :vid, :etype, :dkey, :ts)''',
                ),
                {**params, 'vid': str(version_id)},
            )
        else:
            self.session.execute(
                text(
                    '''INSERT INTO pt.notification_event
                       (notification_event_id, case_id, event_type, dedupe_key, created_at)
                       VALUES (:eid, :cid, :etype, :dkey, :ts)''',
                ),
                params,
            )
        recipient_id = self._insert_recipient(event_id, recipient_user_id, ts)
        if recipient_id:
            self._insert_attempt(recipient_id, ts)
        return event_id

    def insert_workflow_progress(
        self,
        *,
        case_id: UUID,
        version_id: UUID,
        recipient_user_id: UUID,
        dedupe_key: str,
    ) -> UUID | None:
        return self.insert_in_app(
            case_id=case_id,
            version_id=version_id,
            event_type='ApprovalWorkflowProgress',
            dedupe_key=dedupe_key,
            recipient_user_id=recipient_user_id,
        )

    def insert_low_cm_submission(
        self,
        *,
        case_id: UUID,
        recipient_user_id: UUID,
        approval_request_id: UUID,
        version_id: UUID,
    ) -> UUID | None:
        from price_track.services.notification_messages import low_cm_dedupe_key

        dedupe_key = low_cm_dedupe_key(
            approval_request_id=str(approval_request_id),
            recipient_user_id=str(recipient_user_id),
        )
        return self.insert_in_app(
            case_id=case_id,
            version_id=version_id,
            event_type='LowContributionMarginSubmission',
            dedupe_key=dedupe_key,
            recipient_user_id=recipient_user_id,
        )

    # Back-compat aliases
    def workflow_exists(self, dedupe_key: str) -> bool:
        return self.event_exists(dedupe_key)

    def list_for_user(self, user_id: UUID, *, limit: int = 50) -> list[dict]:
        if not self.schema_ok() or not self.recipient_join_ok():
            return []
        rows = self.session.execute(
            text(
                '''SELECT TOP (:lim)
                          e.notification_event_id, e.case_id, e.version_id, e.event_type,
                          e.dedupe_key, e.created_at,
                          r.read_at, r.notification_recipient_id,
                          pc.case_display_id
                   FROM pt.notification_event AS e
                   INNER JOIN pt.notification_recipient AS r
                       ON r.notification_event_id = e.notification_event_id
                   LEFT JOIN pt.pricing_case AS pc ON pc.case_id = e.case_id
                   WHERE r.recipient_user_id = :uid
                     AND r.channel = :channel
                   ORDER BY e.created_at DESC, e.notification_event_id DESC''',
            ),
            {'uid': str(user_id), 'lim': limit, 'channel': IN_APP_CHANNEL},
        ).mappings().all()
        return [dict(r) for r in rows]

    def _insert_recipient(self, event_id: UUID, user_id: UUID, ts: datetime) -> UUID | None:
        recipient_id = uuid4()
        self.session.execute(
            text(
                '''INSERT INTO pt.notification_recipient
                   (notification_recipient_id, notification_event_id, recipient_user_id,
                    channel, status, sent_at)
                   VALUES (:rid, :eid, :uid, :channel, N'Delivered', :ts)''',
            ),
            {
                'rid': str(recipient_id),
                'eid': str(event_id),
                'uid': str(user_id),
                'channel': IN_APP_CHANNEL,
                'ts': ts,
            },
        )
        return recipient_id

    def _insert_attempt(self, notification_recipient_id: UUID, ts: datetime) -> None:
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.notification_attempt', N'U')")) is None:
            return
        self.session.execute(
            text(
                '''INSERT INTO pt.notification_attempt
                   (attempt_id, notification_recipient_id, attempt_number, status,
                    error_summary, attempted_at)
                   VALUES (:aid, :rid, 1, N'Recorded', N'in_app_only', :ts)''',
            ),
            {'aid': str(uuid4()), 'rid': str(notification_recipient_id), 'ts': ts},
        )

    def mark_read(self, *, notification_event_id: UUID, recipient_user_id: UUID) -> bool:
        if not self.recipient_join_ok():
            return False
        ts = datetime.now(timezone.utc).replace(tzinfo=None)
        result = self.session.execute(
            text(
                '''UPDATE pt.notification_recipient SET read_at=:ts
                   WHERE notification_event_id=:eid
                     AND recipient_user_id=:uid
                     AND channel=:channel
                     AND read_at IS NULL''',
            ),
            {
                'eid': str(notification_event_id),
                'uid': str(recipient_user_id),
                'ts': ts,
                'channel': IN_APP_CHANNEL,
            },
        )
        if getattr(result, 'rowcount', 0):
            return True
        return bool(
            self.session.scalar(
                text(
                    '''SELECT TOP (1) 1 FROM pt.notification_recipient
                       WHERE notification_event_id=:eid
                         AND recipient_user_id=:uid
                         AND channel=:channel
                         AND read_at IS NOT NULL''',
                ),
                {
                    'eid': str(notification_event_id),
                    'uid': str(recipient_user_id),
                    'channel': IN_APP_CHANNEL,
                },
            ),
        )