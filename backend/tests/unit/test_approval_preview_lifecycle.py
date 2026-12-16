"""Submit-preview lifecycle: no pricing_version until confirmed submission."""
from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.diagnostics.submit_preview_local import run_submit_preview_diagnostics
from price_track.services.approval_submission import (
    ApprovalSubmissionService,
    _financial_preview_dict_for_submit_preview,
)


def _preview_snapshot() -> dict:
    return {
        'provisional_regions': {
            'Onshore': {'resource_cost': 100},
            'Offshore': {'resource_cost': 50},
        },
        'provisional_bench_cost': 10,
        'saved_additional_cost': 5,
        'provisional_total_cost': 165,
        'provisional_total_revenue': 300,
        'provisional_overall_cm_pct': '0.12',
        'actual_overall_gm_pct': '0.25',
    }


def test_financial_preview_prefers_captured_version_snapshot():
    version_id = str(uuid4())
    session = MagicMock()
    session.scalar.return_value = json.dumps(_preview_snapshot())
    state = {'draft': {'saved_revision': 'rev-a', 'saved_at': '2026-01-01'}}
    with patch(
        'price_track.services.approval_financial_snapshot.DraftSavedCalculationService',
    ) as dsc:
        dsc.return_value.resolve.return_value = {
            'financial_preview': None,
            'available': False,
            'source': 'unavailable',
        }
        out = _financial_preview_dict_for_submit_preview(
            session,
            uuid4(),
            uuid4(),
            state,
            {'version_id': version_id},
        )
    assert out is not None
    assert out['provisional_total_revenue'] == 300
    assert out['actual_overall_gm_pct'] == '0.25'


def test_financial_preview_falls_back_to_saved_calculation():
    session = MagicMock()
    session.scalar.return_value = None
    state = {'draft': {'saved_revision': 'rev-b', 'saved_at': '2026-01-02'}}
    resolved = {'financial_preview': _preview_snapshot(), 'source': 'case_event'}
    with patch(
        'price_track.services.approval_financial_snapshot.DraftSavedCalculationService',
    ) as dsc:
        dsc.return_value.resolve.return_value = resolved
        out = _financial_preview_dict_for_submit_preview(
            session,
            uuid4(),
            uuid4(),
            state,
            None,
        )
    assert out == resolved['financial_preview']
    dsc.return_value.resolve.assert_called_once()


def test_preview_read_only_without_captured_pricing_version():
    case_id = uuid4()
    draft_id = uuid4()
    revision = 'c' * 64

    class Session:
        def execute(self, sql, params=None):
            text = str(sql)
            if 'FROM pt.pricing_version' in text:
                return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))
            if 'FROM pt.pricing_case' in text:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        first=lambda: {'opportunity_id': '006', 'proposal_number': 'P-1'},
                    ),
                )
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))

        def scalar(self, sql, params=None):
            return 0

    svc = ApprovalSubmissionService(Session(), SimpleNamespace(user_id=uuid4()))
    svc.scope = MagicMock()
    svc.scope.repo.draft.return_value = {'draft_id': str(draft_id)}
    svc.scope.scope.return_value = draft_id
    svc.scenarios = MagicMock()
    svc.scenarios.current_state.return_value = {
        'draft': {'saved_revision': revision, 'saved_at': '2026-12-04'},
        'resources': [],
        'costs': [],
        'catalog': [],
    }
    svc.governance = MagicMock()
    svc.governance.effective_versions.return_value = [
        {'governance_version_id': str(uuid4()), 'version_number': 9003},
    ]
    svc.writes = MagicMock()
    svc.writes.contract_available.return_value = True
    svc.opportunity_reader = MagicMock()
    svc.opportunity_reader.get.return_value = {'order_value': '1000000'}

    with patch.object(svc, '_submission_context') as ctx_mock:
        from price_track.services.approval_commands import SubmissionContext

        ctx_mock.return_value = SubmissionContext(
            case_id=str(case_id),
            draft_id=str(draft_id),
            current_revision=revision,
            version_id=None,
            version_status=None,
            captured_revision=None,
            saved_revision=revision,
            financial_result=None,
            effective_governance_count=1,
            provisional_promotion_blocked=False,
        )
        with patch(
            'price_track.services.approval_submission._financial_preview_dict_for_submit_preview',
            return_value=_preview_snapshot(),
        ):
            with patch(
                'price_track.services.approval_submission.select_band',
                return_value={'band_id': 'band-1'},
            ):
                svc.governance.bands.return_value = []
                svc.governance.approvers.return_value = [
                    {'approver_role_key': 'sales_lead', 'sequence_number': 1},
                ]
                payload = svc.preview(case_id)

    assert payload['captured_pricing_version'] is False
    assert payload['version_id'] is None
    assert 'Persisted approval submission' not in str(payload.get('blockers'))


def test_preview_blocker_when_saved_calculation_missing():
    case_id = uuid4()
    draft_id = uuid4()
    revision = 'd' * 64

    class Session:
        def execute(self, sql, params=None):
            text_sql = str(sql)
            if 'approval_request' in text_sql and 'TOP (1)' in text_sql:
                return SimpleNamespace(scalar=lambda: None)
            if 'pricing_version' in text_sql:
                return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))
            if 'pricing_case' in text_sql:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(
                        first=lambda: {'opportunity_id': None, 'proposal_number': None},
                    ),
                )
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None), scalar=lambda: None)

        def scalar(self, sql, params=None):
            if 'approval_request' in str(sql):
                return None
            return 0

    svc = ApprovalSubmissionService(Session(), SimpleNamespace(user_id=uuid4()))
    svc.scope = MagicMock()
    svc.scope.repo.draft.return_value = {'draft_id': str(draft_id)}
    svc.scope.scope.return_value = draft_id
    svc.scenarios = MagicMock()
    svc.scenarios.current_state.return_value = {
        'draft': {'saved_revision': revision, 'saved_at': '2026-12-04'},
        'resources': [],
        'costs': [],
        'catalog': [],
    }
    svc.governance = MagicMock()
    svc.governance.effective_versions.return_value = [{'version_number': 9003}]
    svc.writes = MagicMock()
    svc.writes.contract_available.return_value = True

    with patch(
        'price_track.services.approval_submission._financial_preview_dict_for_submit_preview',
        return_value=None,
    ):
        payload = svc.preview(case_id)

    assert payload['ready'] is False
    assert any(
        'Saved Calculation' in b or 'Financial snapshot' in b for b in payload['blockers']
    )


def test_run_diagnostics_continues_without_captured_version(capsys):
    case_id = uuid4()
    draft_id = uuid4()
    revision = 'e' * 64
    email = 'aarav.rao@example.com'

    class PriceSession:
        def execute(self, sql, params=None):
            text = str(sql)
            if 'DB_NAME()' in text or 'SELECT DB_NAME()' in text:
                return SimpleNamespace(scalar=lambda: 'PriceTrack_Dev')
            if 'auth_users' in text:
                return SimpleNamespace(
                    mappings=lambda: SimpleNamespace(first=lambda: {'id': str(uuid4())}),
                )
            if 'pricing_version' in text:
                return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))
            if 'OBJECT_ID' in text or 'OBJECT_DEFINITION' in text:
                return SimpleNamespace(scalar=lambda: 1)
            if 'governance_version' in text:
                return SimpleNamespace(
                    mappings=lambda: iter([{'version_number': 9003, 'governance_version_id': str(uuid4())}]),
                )
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))

        def scalar(self, sql, params=None):
            if 'DB_NAME' in str(sql):
                return 'PriceTrack_Dev'
            return 1

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    sessions = lambda: PriceSession()

    mock_svc = MagicMock()
    mock_svc.scope.repo.draft.return_value = {'draft_id': str(draft_id)}
    mock_svc.scope.scope.return_value = draft_id
    mock_svc.scenarios.current_state.return_value = {
        'draft': {'saved_revision': revision, 'saved_at': '2026-12-04'},
        'resources': [],
        'costs': [],
        'catalog': [],
    }
    mock_svc.governance.effective_versions.return_value = [
        {'governance_version_id': str(uuid4()), 'version_number': 9003},
    ]
    mock_svc.governance.bands.return_value = []
    mock_svc.governance.approvers.return_value = []
    mock_svc._case_header_row.return_value = {'opportunity_id': '006', 'proposal_number': 'P'}
    mock_svc._opportunity_amount.return_value = Decimal('1000000')

    with patch(
        'price_track.diagnostics.submit_preview_local.ApprovalSubmissionService',
        return_value=mock_svc,
    ):
        with patch(
            'price_track.diagnostics.submit_preview_local._financial_preview_dict_for_submit_preview',
            return_value=_preview_snapshot(),
        ):
            with patch(
                'price_track.diagnostics.submit_preview_local.DraftSavedCalculationService',
            ) as dsc:
                dsc.return_value.resolve.return_value = {
                    'source': 'case_event',
                    'financial_preview': _preview_snapshot(),
                }
                with patch(
                    'price_track.diagnostics.submit_preview_local.select_band',
                    return_value={'band_id': 'b1'},
                ):
                    mock_svc.preview.return_value = {
                        'ready': True,
                        'blockers': [],
                        'low_cm_warning': False,
                    }
                    results = run_submit_preview_diagnostics(
                        case_id=case_id,
                        email=email,
                        price_sessions_factory=sessions,
                        project_sessions_factory=sessions,
                    )

    names = [r.name for r in results]
    assert names.count('captured_pricing_version_resolution') == 1
    captured = next(r for r in results if r.name == 'captured_pricing_version_resolution')
    assert captured.ok is True
    assert 'governance_effective_versions' in names
    assert 'submit_preview_service_preview' in names
    out = capsys.readouterr().out
    assert 'captured_pricing_version_resolution' in out
    assert out.count('[FAIL] captured_pricing_version_resolution') == 0