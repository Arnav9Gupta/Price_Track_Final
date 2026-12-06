"""Financial snapshot normalization and Saved Calculation readiness."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from price_track.services.financial_snapshot import (
    financial_snapshot_available,
    financial_snapshot_readiness,
    normalize_financial_snapshot_dict,
)
from price_track.services.approval_submission import _preview_financial
from price_track.services.draft_saved_calculation import DraftSavedCalculationService


def test_normalize_maps_regions_to_provisional_regions():
    raw = {
        'total_revenue': '100000',
        'total_cost': '70000',
        'regions': {
            'Onshore': {'resource_cost': '40000', 'revenue': '60000'},
            'Offshore': {'resource_cost': '20000', 'revenue': '40000'},
        },
    }
    out = normalize_financial_snapshot_dict(raw)
    assert out is not None
    assert out['provisional_total_revenue'] == '100000'
    assert out['provisional_regions']['Onshore']['resource_cost'] == '40000'


def test_readiness_fails_without_revenue():
    _, blockers = financial_snapshot_readiness({'provisional_total_cost': '1'})
    assert blockers
    assert 'unavailable' in blockers[0].lower() or 'incomplete' in blockers[0].lower()


def test_preview_financial_accepts_normalized_saved_calculation():
    payload = {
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
    amounts = _preview_financial(payload)
    assert amounts['total_revenue'] == Decimal('300')


def test_resolve_recomputes_from_persisted_graph_when_event_empty():
    case_id = uuid4()
    draft_id = uuid4()
    rev = 'a' * 64

    class Session:
        def scalar(self, sql):
            return 1

        def execute(self, sql, params=None):
            text = str(sql)
            if 'FROM pt.case_event' in text:
                return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))
            return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: None))

    svc = DraftSavedCalculationService(Session())
    state = {
        'draft': {'case_id': str(case_id)},
        'resources': [],
        'costs': [],
        'catalog': [],
    }
    with patch.object(svc.scenarios, 'current_state', return_value=state):
        with patch(
            'price_track.services.draft_saved_calculation.current_revision',
            return_value=rev,
        ):
            with patch(
                'price_track.services.draft_saved_calculation.preview_for_persisted_state',
            ) as prep:
                from price_track.schemas.financial import FinancialPreview

                prep.return_value = FinancialPreview(
                    case_id=case_id,
                    lines=[],
                    regions={},
                    blockers=[],
                    warnings=[],
                    provisional_total_revenue=Decimal('5000'),
                    provisional_total_cost=Decimal('3000'),
                    provisional_regions={
                        'Onshore': {'resource_cost': Decimal('1000'), 'revenue': Decimal('2000')},
                        'Offshore': {'resource_cost': Decimal('500'), 'revenue': Decimal('1000')},
                    },
                    actual_overall_gm_pct=Decimal('0.2'),
                )
                out = svc.resolve(
                    case_id,
                    draft_id,
                    saved_revision=rev,
                    saved_at='2026-12-06T00:00:00',
                )
    assert out['source'] == 'persisted_draft_graph'
    assert out['available'] is True
    assert out['financial_preview'] is not None


def test_available_false_for_blocked_preview_without_totals():
    raw = {'status': 'blocked', 'blockers': ['FIN-07'], 'provisional_total_revenue': None}
    assert financial_snapshot_available(raw) is False