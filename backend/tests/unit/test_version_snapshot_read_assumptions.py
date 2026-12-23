"""Version snapshot read exposes captured hours_per_month for historical displays."""

from unittest.mock import MagicMock
from uuid import uuid4

from price_track.services.version_snapshot_read import VersionSnapshotReadService


def test_snapshot_response_includes_assumptions_hours_per_month():
    case_id = uuid4()
    session = MagicMock()
    header = {
        'version_id': str(uuid4()),
        'version_number': 1,
        'version_status': 'Approved',
        'approved_at': None,
        'captured_at': None,
        'captured_draft_revision': 'rev-1',
        'hours_per_month': 160,
        'bench_loading_pct': 0.05,
        'currency_code': 'USD',
        'discount_pct': None,
    }
    session.execute.return_value.mappings.return_value.first.side_effect = [
        header,
        None,
        None,
    ]
    session.execute.return_value.mappings.return_value.__iter__ = lambda self: iter([])

    svc = VersionSnapshotReadService(session, principal=MagicMock())
    svc.scope = MagicMock()
    svc.scope.scope.return_value = {}

    from price_track.db import transactions as tx

    original = tx.price_transaction
    tx.price_transaction = lambda s: _NullCtx()
    try:
        out = svc.snapshot(case_id, 1)
    finally:
        tx.price_transaction = original

    assert out['assumptions']['hours_per_month'] == 160


class _NullCtx:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False