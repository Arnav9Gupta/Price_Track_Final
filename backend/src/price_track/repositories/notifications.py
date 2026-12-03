"""Persistent in-app notifications (pt.notification_event + recipient + attempt)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import text


class NotificationRepository:
    def __init__(self, session):
        self.session = session
        self._columns: dict[str, set[str]] = {}

    def _table_columns(self, table: str) -> set[str]:
        key = f'pt.{table}'
        if key not in self._columns:
            rows = self.session.execute(
                text(
                    '''SELECT c.name
                       FROM sys.columns AS c
                       WHERE c.object_id = OBJECT_ID(:t)''',
                ),
                {'t': key},
            ).scalars().all()
            self._columns[key] = set(rows)
        return self._columns[key]

    def schema_ok(self) -> bool:
        return self.session.scalar(text("SELECT OBJECT_ID(N'pt.notification_event', N'U')")) is not None

    def recipient_join_ok(self) -> bool:
        return self.session.scalar(text("SELECT OBJECT_ID(N'pt.notification_recipient', N'U')")) is not None

    def list_for_user(self, user_id: UUID, *, limit: int = 50) -> list[dict]:
        if not self.schema_ok():
            return []
        event_cols = self._table_columns('notification_event')
        recipient_col = self._recipient_user_column()
        if self.recipient_join_ok() and recipient_col:
            rows = self.session.execute(
                text(
                    f'''SELECT TOP (:lim) e.notification_event_id, e.case_id, e.event_type,
                               e.title, e.body,
                               {self._details_column_sql(event_cols)} AS details_json,
                               e.created_at, r.read_at
                        FROM pt.notification_event AS e
                        INNER JOIN pt.notification_recipient AS r
                            ON r.notification_event_id = e.notification_event_id
                        WHERE r.{recipient_col} = :uid
                        ORDER BY e.created_at DESC, e.notification_event_id DESC''',
                ),
                {'uid': str(user_id), 'lim': limit},
            ).mappings().all()
            return [dict(r) for r in rows]
        if 'recipient_user_id' in event_cols:
            rows = self.session.execute(
                text(
                    '''SELECT TOP (:lim)
                              notification_event_id, case_id, recipient_user_id,
                              event_type, title, body, details_json, created_at, read_at
                       FROM pt.notification_event
                       WHERE recipient_user_id=:uid
                       ORDER BY created_at DESC, notification_event_id DESC''',
                ),
                {'uid': str(user_id), 'lim': limit},
            ).mappings().all()
            return [dict(r) for r in rows]
        return []

    def _recipient_user_column(self) -> str | None:
        cols = self._table_columns('notification_recipient')
        for name in ('recipient_user_id', 'user_id'):
            if name in cols:
                return name
        return None

    @staticmethod
    def _details_column_sql(event_cols: set[str]) -> str:
        if 'details_json' in event_cols:
            return 'e.details_json'
        if 'payload_json' in event_cols:
            return 'e.payload_json'
        if 'data_json' in event_cols:
            return 'e.data_json'
        return 'CAST(NULL AS nvarchar(max))'

    def _details_field_name(self) -> str | None:
        cols = self._table_columns('notification_event')
        for name in ('details_json', 'payload_json', 'data_json'):
            if name in cols:
                return name
        return None

    def low_cm_exists_for_request(self, approval_request_id: UUID) -> bool:
        if not self.schema_ok():
            return False
        field = self._details_field_name()
        if field is None:
            return False
        return bool(
            self.session.scalar(
                text(
                    f'''SELECT TOP (1) 1 FROM pt.notification_event
                        WHERE event_type=N'LowContributionMarginSubmission'
                          AND JSON_VALUE({field}, '$.approval_request_id')=:rid''',
                ),
                {'rid': str(approval_request_id)},
            ),
        )

    def _low_cm_slot_available_under_lock(self, approval_request_id: UUID) -> bool:
        """Serializable claim inside the submission transaction (UPDLOCK + HOLDLOCK)."""
        if not self.schema_ok():
            return False
        field = self._details_field_name()
        if field is None:
            return False
        existing = self.session.scalar(
            text(
                f'''SELECT TOP (1) 1 FROM pt.notification_event WITH (UPDLOCK, HOLDLOCK)
                    WHERE event_type=N'LowContributionMarginSubmission'
                      AND JSON_VALUE({field}, '$.approval_request_id')=:rid''',
            ),
            {'rid': str(approval_request_id)},
        )
        return existing is None

    def insert_low_cm_submission(
        self,
        *,
        case_id: UUID,
        recipient_user_id: UUID,
        approval_request_id: UUID,
        version_id: UUID,
        title: str,
        body: str,
        payload: dict,
    ) -> UUID | None:
        if not self.schema_ok() or not self._low_cm_slot_available_under_lock(approval_request_id):
            return None
        event_id = uuid4()
        details = {
            **payload,
            'approval_request_id': str(approval_request_id),
            'version_id': str(version_id),
            'dedupe_key': f'low-cm::{approval_request_id}',
            'event_type': 'LowContributionMarginSubmission',
        }
        ts = datetime.now(timezone.utc).replace(tzinfo=None)
        event_cols = self._table_columns('notification_event')
        row: dict[str, object] = {}
        id_col = next((c for c in ('notification_event_id', 'event_id', 'id') if c in event_cols), None)
        if id_col:
            row[id_col] = str(event_id)
        if 'case_id' in event_cols:
            row['case_id'] = str(case_id)
        if 'event_type' in event_cols:
            row['event_type'] = 'LowContributionMarginSubmission'
        if 'title' in event_cols:
            row['title'] = title
        if 'body' in event_cols:
            row['body'] = body
        details_field = self._details_field_name()
        if details_field:
            row[details_field] = json.dumps(details, default=str)
        if 'created_at' in event_cols:
            row['created_at'] = ts
        if 'recipient_user_id' in event_cols:
            row['recipient_user_id'] = str(recipient_user_id)
        if not row:
            return None
        names = tuple(row.keys())
        self.session.execute(
            text(
                f'INSERT INTO pt.notification_event ({",".join(names)}) '
                f'VALUES ({",".join(":" + n for n in names)})',
            ),
            row,
        )
        self._insert_recipient(event_id, recipient_user_id, ts)
        self._insert_attempt(event_id, recipient_user_id, ts)
        return event_id

    def _insert_recipient(self, event_id: UUID, user_id: UUID, ts: datetime) -> None:
        if not self.recipient_join_ok():
            return
        cols = self._table_columns('notification_recipient')
        row: dict[str, object] = {}
        for id_col in ('notification_recipient_id', 'recipient_id', 'id'):
            if id_col in cols:
                row[id_col] = str(uuid4())
                break
        if 'notification_event_id' in cols:
            row['notification_event_id'] = str(event_id)
        user_col = self._recipient_user_column()
        if user_col:
            row[user_col] = str(user_id)
        if 'delivery_status' in cols:
            row['delivery_status'] = 'InAppRecorded'
        if 'created_at' in cols:
            row['created_at'] = ts
        if 'read_at' in cols and 'read_at' not in row:
            pass
        if len(row) < 2:
            return
        names = tuple(row.keys())
        self.session.execute(
            text(
                f'INSERT INTO pt.notification_recipient ({",".join(names)}) '
                f'VALUES ({",".join(":" + n for n in names)})',
            ),
            row,
        )

    def _insert_attempt(self, event_id: UUID, user_id: UUID, ts: datetime) -> None:
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.notification_attempt', N'U')")) is None:
            return
        cols = self._table_columns('notification_attempt')
        row: dict[str, object] = {}
        for id_col in ('notification_attempt_id', 'attempt_id', 'id'):
            if id_col in cols:
                row[id_col] = str(uuid4())
                break
        if 'notification_event_id' in cols:
            row['notification_event_id'] = str(event_id)
        user_col = None
        for name in ('recipient_user_id', 'user_id'):
            if name in cols:
                user_col = name
                break
        if user_col:
            row[user_col] = str(user_id)
        if 'channel' in cols:
            row['channel'] = 'in_app'
        if 'status' in cols:
            row['status'] = 'recorded'
        if 'attempted_at' in cols:
            row['attempted_at'] = ts
        elif 'created_at' in cols:
            row['created_at'] = ts
        if 'error_message' in cols:
            row['error_message'] = 'email_not_configured'
        if len(row) < 2:
            return
        names = tuple(row.keys())
        self.session.execute(
            text(
                f'INSERT INTO pt.notification_attempt ({",".join(names)}) '
                f'VALUES ({",".join(":" + n for n in names)})',
            ),
            row,
        )