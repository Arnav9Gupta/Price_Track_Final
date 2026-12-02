"""Historical scenarios without financial snapshot columns must not be backfilled."""
from decimal import Decimal as D
from uuid import uuid4

from price_track.services.draft_financial_context import (
    resolve_scenario_financial_context,
    scenario_financial_snapshot_from_row,
)


def test_legacy_scenario_row_without_snapshots_returns_none():
    row = {
        'discount_pct': D('0.05'),
        'onshore_gm_ratio_snapshot': None,
        'offshore_gm_ratio_snapshot': None,
        'overall_gm_ratio_snapshot': None,
        'is_renewal_snapshot': None,
        'cola_fraction_snapshot': None,
        'project_vertical_snapshot': None,
    }
    assert scenario_financial_snapshot_from_row(row) is None


def test_scenario_resolve_falls_through_when_snapshots_empty(monkeypatch):
    row = {
        'discount_pct': D('0'),
        'is_renewal_snapshot': None,
        'cola_fraction_snapshot': None,
    }

    def fake_resolve(*_a, **_kw):
        return {'is_renewal': False, 'cola_fraction': None, 'gm_ratios': None, 'discount_fraction': D(0)}

    monkeypatch.setattr(
        'price_track.services.draft_financial_context.resolve_draft_financial_context',
        fake_resolve,
    )
    ctx = resolve_scenario_financial_context(None, uuid4(), uuid4(), row)
    assert ctx['is_renewal'] is False
    assert scenario_financial_snapshot_from_row(row) is None