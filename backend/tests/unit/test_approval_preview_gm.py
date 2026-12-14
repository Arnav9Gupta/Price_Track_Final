"""Governance GM must not substitute zero when actual_overall_gm_pct is absent."""
from decimal import Decimal

import pytest
from fastapi import HTTPException

from price_track.services.approval_submission import _preview_financial


def test_preview_financial_does_not_fabricate_total_projected_gm():
    preview = _preview_financial(
        {
            'provisional_regions': {'Onshore': {'resource_cost': '100'}, 'Offshore': {}},
            'provisional_bench_cost': '5',
            'saved_additional_cost': '0',
            'provisional_total_cost': '105',
            'provisional_total_revenue': '200',
            'provisional_overall_cm_pct': '0.3897',
            'actual_overall_gm_pct': None,
        },
    )
    assert preview['total_projected_gm_pct'] is None
    assert preview['overall_cm_pct'] == Decimal('0.3897')


def test_preview_financial_uses_actual_gm_when_present():
    preview = _preview_financial(
        {
            'provisional_regions': {'Onshore': {'resource_cost': '100'}, 'Offshore': {}},
            'provisional_bench_cost': '5',
            'saved_additional_cost': '0',
            'provisional_total_cost': '105',
            'provisional_total_revenue': '200',
            'actual_overall_gm_pct': '0.42',
        },
    )
    assert preview['total_projected_gm_pct'] == Decimal('0.42')