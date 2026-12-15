"""Official quote FIN-07 messages only when Actual GM truly unavailable."""
from decimal import Decimal
from uuid import uuid4

from price_track.services.financial import preview_inputs


def _minimal_row():
    return {
        'draft_resource_id': uuid4(),
        'delivery_side': 'Onshore',
        'people': Decimal('1'),
        'months': Decimal('1'),
        'billability_pct': Decimal('1'),
        'effective_cost_rate': Decimal('50'),
        'effective_price_rate': Decimal('100'),
        'unused_capacity_covered': True,
        'rate_currency': 'USD',
    }


def test_no_fin07_quote_blocker_when_actual_gm_computed():
    preview = preview_inputs(
        uuid4(),
        Decimal('160'),
        [_minimal_row()],
        bench_loading_pct=Decimal('0'),
        saved_additional_cost=Decimal('0'),
        project_vertical='TMT',
        gm_ratios={'onshore': Decimal('0.72'), 'offshore': Decimal('0.82'), 'overall': Decimal('0.816383')},
    )
    assert preview.actual_overall_gm_pct is not None
    assert not any(
        'FIN-07: actual GM requires configured Vertical GM Master' in b for b in preview.quote_blockers
    )
    assert not any('FIN-07: actual GM unavailable when' in w for w in preview.warnings)