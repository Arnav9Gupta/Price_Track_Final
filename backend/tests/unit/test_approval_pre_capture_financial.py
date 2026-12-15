"""Pre-capture must not reject saved calculations with valid GM + stale FIN-07 blockers."""
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.services.approval_submission import ApprovalSubmissionService
from price_track.services.financial_snapshot import approval_submission_snapshot_readiness

GM = '0.318162348113233933'
SAVED = {
    'provisional_total_revenue': '1859160',
    'provisional_total_cost': '1134604.60',
    'provisional_overall_cm_pct': '0.389721917425073689',
    'actual_overall_gm_pct': GM,
    'provisional_regions': {
        'Onshore': {'resource_cost': '1', 'revenue': '2'},
        'Offshore': {'resource_cost': '3', 'revenue': '4'},
    },
    'blockers': ['FIN-07: no Vertical GM Master row for project vertical X'],
    'quote_blockers': [
        'FIN-12: non-USD FX and display rounding policy not established for official quote',
    ],
    'status': 'blocked',
}


def test_approval_readiness_ignores_stale_fin07_when_gm_present():
    normalized, blockers = approval_submission_snapshot_readiness(SAVED)
    assert normalized is not None
    assert blockers == []
    assert normalized['actual_overall_gm_pct'] == GM


def test_pre_capture_passes_with_quote_blockers_and_valid_gm():
    case_id = uuid4()
    draft_id = uuid4()
    state = {
        'draft': {
            'saved_revision': 'rev-live',
            'saved_at': '2026-12-15T00:00:00Z',
            'case_id': str(case_id),
        },
    }
    svc = ApprovalSubmissionService(MagicMock(), MagicMock(user_id=uuid4()))
    with patch(
        'price_track.services.approval_submission.resolve_approval_financial_snapshot',
        return_value=(dict(SAVED), 'saved_calculation:case_event'),
    ):
        out = svc._pre_capture_financial(case_id, draft_id, state)
    assert Decimal(str(out['actual_overall_gm_pct'])) == Decimal(GM)


def test_pre_capture_raises_when_gm_missing():
    case_id = uuid4()
    draft_id = uuid4()
    state = {'draft': {'saved_revision': 'r', 'saved_at': '2026-01-01'}}
    snapshot = {k: v for k, v in SAVED.items() if k != 'actual_overall_gm_pct'}
    snapshot['actual_overall_gm_pct'] = None
    svc = ApprovalSubmissionService(MagicMock(), MagicMock(user_id=uuid4()))
    with patch(
        'price_track.services.approval_submission.resolve_approval_financial_snapshot',
        return_value=(snapshot, 'saved_calculation:case_event'),
    ):
        with pytest.raises(HTTPException) as exc:
            svc._pre_capture_financial(case_id, draft_id, state)
    assert exc.value.status_code == 409
    assert exc.value.detail['phase'] == 'pre_capture_financial'