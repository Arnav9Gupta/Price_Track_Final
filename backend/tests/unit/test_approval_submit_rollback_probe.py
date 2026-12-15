"""Regression: rollback-only approval submit probe guards and verification scope."""
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from price_track.db.transactions import price_transaction
from price_track.diagnostics.approval_submit_rollback_probe import (
    CaseProbeSnapshot,
    VersionProbeRow,
    _new_notification_event_ids,
    block_session_transaction_end,
    capture_notification_event_ids,
    rollback_outer_transaction,
    verify_no_durable_submit_changes,
    verify_submit_probe_persistence,
)
from price_track.security.dependencies import Principal
from price_track.services.case_access import CaseAccessContext, CaseAccessService


class _FakeSession:
    def __init__(self):
        self.commit_calls = 0
        self.rollback_calls = 0
        self._in_txn = False

    def commit(self):
        self.commit_calls += 1

    def rollback(self):
        self.rollback_calls += 1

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


def test_block_session_transaction_end_prevents_price_transaction_commit():
    session = _FakeSession()
    session._in_txn = True
    with block_session_transaction_end(session) as guard:
        with price_transaction(session):
            pass
    assert guard.commit_attempts == 1
    assert session.commit_calls == 0


def test_block_session_transaction_end_still_propagates_errors():
    session = _FakeSession()
    session._in_txn = True
    with pytest.raises(RuntimeError):
        with block_session_transaction_end(session):
            with price_transaction(session):
                raise RuntimeError('boom')
    assert session.rollback_calls == 0


def test_rollback_outer_transaction_returns_false_when_inactive():
    trans = SimpleNamespace(is_active=False, rollback=lambda: None)
    assert rollback_outer_transaction(trans) is False


def test_new_notification_event_ids_isolates_probe_events(monkeypatch):
    case_id = uuid4()
    before = frozenset({'aaaa'})
    calls = {'n': 0}

    def fake_capture(_session, _case_id):
        calls['n'] += 1
        return frozenset({'aaaa', 'bbbb'}) if calls['n'] == 1 else frozenset({'aaaa', 'cccc'})

    monkeypatch.setattr(
        'price_track.diagnostics.approval_submit_rollback_probe.capture_notification_event_ids',
        fake_capture,
    )
    new_ids = _new_notification_event_ids(None, case_id, before)
    assert new_ids == frozenset({'bbbb'})


def test_verify_submit_persistence_scopes_to_new_notification_ids(monkeypatch):
    case_id = uuid4()
    version_id = uuid4()
    request_id = uuid4()
    reviewer = uuid4()
    event_new = str(uuid4())
    submit_result = {'version_id': str(version_id), 'request_id': str(request_id)}

    class _Session:
        def scalar(self, sql, params=None):
            sql_s = str(sql)
            if 'approval_request' in sql_s and 'approval_request_id' in sql_s:
                return str(version_id)
            if 'OBJECT_ID' in sql_s and 'case_event' in sql_s:
                return 1
            if 'COUNT_BIG' in sql_s and 'notification_attempt' in sql_s:
                return 2
            if 'ApprovalSubmitted' in sql_s:
                return 1
            return None

        def execute(self, sql, params=None):
            sql_s = str(sql)
            if 'FROM pt.pricing_version' in sql_s:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        first=lambda: {
                            'version_status': 'Submitted',
                            'submitted_at': object(),
                            'submitted_by': uuid4(),
                            'governance_version_id': uuid4(),
                        },
                    ),
                )
            if 'version_financial_result' in sql_s:
                from decimal import Decimal

                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        first=lambda: {
                            'total_cost': Decimal('1'),
                            'total_revenue': Decimal('2'),
                            'total_projected_gm_pct': Decimal('0.3'),
                            'cm_pct': Decimal('0.4'),
                            'onshore_cost': Decimal('1'),
                            'offshore_cost': Decimal('1'),
                            'bench_cost': Decimal('1'),
                            'additional_cost': Decimal('1'),
                            'calculated_at': object(),
                        },
                    ),
                )
            if 'approval_step' in sql_s:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        all=lambda: [
                            {
                                'step_id': uuid4(),
                                'sequence_number': 1,
                                'reviewer_role_key': 'r',
                                'reviewer_user_id': reviewer,
                                'status': 'Pending',
                            },
                        ],
                    ),
                )
            if 'notification_event' in sql_s and 'ApprovalWorkflowProgress' in sql_s:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        all=lambda: [
                            {
                                'event_id': event_new,
                                'version_id': str(version_id),
                                'event_type': 'ApprovalWorkflowProgress',
                                'dedupe_key': f'awp|r:{request_id}|t:x|u:{reviewer}',
                            },
                        ],
                    ),
                )
            if 'notification_recipient' in sql_s:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        all=lambda: [
                            {
                                'status': 'Sent',
                                'channel': 'InApp',
                                'read_at': None,
                                'sent_at': object(),
                                'recipient_user_id': str(reviewer),
                                'event_id': event_new,
                            },
                        ],
                    ),
                )
            return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: []))

    monkeypatch.setattr(
        'price_track.diagnostics.approval_submit_rollback_probe._new_notification_event_ids',
        lambda _s, _c, _b: frozenset({event_new}),
    )

    class _Repo:
        def _event_pk_column(self):
            return 'notification_event_id'

        def _recipient_event_fk_column(self):
            return 'notification_event_id'

        def list_for_user(self, user_id, *, limit=50):
            assert user_id == reviewer
            return [
                {
                    'notification_event_id': event_new,
                    'case_id': str(case_id),
                    'version_id': str(version_id),
                    'event_type': 'ApprovalWorkflowProgress',
                    'read_at': None,
                },
            ]

    monkeypatch.setattr(
        'price_track.diagnostics.approval_submit_rollback_probe.NotificationRepository',
        lambda _s: _Repo(),
    )

    summary = verify_submit_probe_persistence(
        _Session(),
        case_id=case_id,
        submit_result=submit_result,
        notification_event_ids_before=frozenset(),
    )
    assert summary['submitted_version_id'] == str(version_id)
    assert event_new in summary['new_notification_event_ids']


def test_case_access_allows_creator_without_extra_permissions():
    case_id = uuid4()
    actor = uuid4()
    ctx = CaseAccessContext(
        case_id=case_id,
        created_by=actor,
        draft_id=uuid4(),
        draft_status='Editable',
    )
    principal = Principal(actor, frozenset(), email=None)
    svc = CaseAccessService(SimpleNamespace(), principal, assignments=SimpleNamespace(has_assignment_role=lambda *a: False),
                            access_control=SimpleNamespace(user_has_permission=lambda *a: False))
    assert svc.can_mutate_working_draft_content(ctx) is True


def test_verify_no_durable_compares_full_snapshot(monkeypatch):
    case_id = uuid4()
    baseline = CaseProbeSnapshot(
        case_id=case_id,
        case_status='Draft',
        working_drafts=(('d1', 'Editable'),),
        versions=(VersionProbeRow(str(uuid4()), 'Provisional', 1, None),),
        count_version_resource=1,
        count_version_additional_cost=0,
        count_version_provisional_result=1,
        count_version_financial_result=0,
        count_approval_request=0,
        count_approval_step=0,
        count_notification_event=2,
        count_notification_recipient=2,
        count_notification_attempt=2,
        count_case_event=1,
    )

    class _Engine:
        def connect(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def scalar(self, *args, **kwargs):
            return 'PriceTrack_Dev'

    monkeypatch.setattr(
        'price_track.diagnostics.approval_submit_rollback_probe.capture_case_probe_snapshot',
        lambda _s, _c: baseline,
    )
    monkeypatch.setattr(
        'price_track.diagnostics.approval_submit_rollback_probe.assert_connected_database',
        lambda _c: 'PriceTrack_Dev',
    )
    verify_no_durable_submit_changes(_Engine(), baseline=baseline)