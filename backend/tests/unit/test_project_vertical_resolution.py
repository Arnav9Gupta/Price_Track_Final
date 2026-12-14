"""FIN-07 / FIN-15 project vertical resolution (no silent Others fallback)."""
from decimal import Decimal

from price_track.calculations.financial_contract import actual_gm_pct, regional_cm
from price_track.domain.project_vertical_resolution import (
    fin07_missing_master_blocker,
    is_placeholder_draft_vertical,
    resolve_project_vertical,
)
from price_track.repositories.vertical_gm import VERIFIED_VERTICAL_ROSTER

TMT_RATIOS = {
    'onshore_gm_ratio': Decimal('0.720952'),
    'offshore_gm_ratio': Decimal('0.825735'),
    'overall_gm_ratio': Decimal('0.816383'),
}


def _resolve(key: str | None):
    if key in ('TMT',) or key == 'HLS - CI':
        return TMT_RATIOS if key == 'TMT' else {
            'onshore_gm_ratio': Decimal('0.8'),
            'offshore_gm_ratio': Decimal('0.8'),
            'overall_gm_ratio': Decimal('0.8'),
        }
    return None


def test_roster_has_seven_supplied_verticals():
    assert len(VERIFIED_VERTICAL_ROSTER) == 7
    assert 'HLS - CI' in VERIFIED_VERTICAL_ROSTER
    assert 'HLS' not in VERIFIED_VERTICAL_ROSTER
    assert 'CI' not in VERIFIED_VERTICAL_ROSTER


def test_placeholder_draft_vertical_detected():
    assert is_placeholder_draft_vertical('Provisional sandbox classification')
    assert not is_placeholder_draft_vertical('TMT')


def test_resolve_prefers_authoritative_draft_vertical():
    vertical, source = resolve_project_vertical(
        draft_vertical='TMT',
        salesforce_sub_vertical='RAI',
        resolve_master=_resolve,
    )
    assert vertical == 'TMT'
    assert source == 'working_draft.vertical'


def test_resolve_salesforce_when_draft_placeholder():
    vertical, source = resolve_project_vertical(
        draft_vertical='Provisional sandbox classification',
        salesforce_sub_vertical='TMT',
        resolve_master=_resolve,
    )
    assert vertical == 'TMT'
    assert source == 'salesforce.sub_vertical'


def test_unknown_vertical_returns_unmatched_not_fabricated():
    vertical, source = resolve_project_vertical(
        draft_vertical='Provisional sandbox classification',
        salesforce_sub_vertical='Unknown BU Label',
        resolve_master=_resolve,
    )
    assert vertical == 'Unknown BU Label'
    assert source == 'salesforce.sub_vertical_unmatched'


def test_actual_gm_formula_matches_workbook():
    onshore_cm = regional_cm(Decimal('600'), Decimal('1000'))
    overall_cm = Decimal('0.389721917425')
    ratio_on = Decimal('0.720952')
    ratio_all = Decimal('0.816383')
    assert onshore_cm == Decimal('0.4')
    assert actual_gm_pct(onshore_cm, ratio_on) == onshore_cm * ratio_on
    assert actual_gm_pct(overall_cm, ratio_all) == overall_cm * ratio_all


def test_zero_revenue_region_cm_is_none():
    assert regional_cm(Decimal('100'), Decimal('0')) is None


def test_negative_margin_preserved():
    cm = regional_cm(Decimal('1200'), Decimal('1000'))
    assert cm == Decimal('-0.2')
    assert actual_gm_pct(cm, Decimal('0.8')) == Decimal('-0.16')


def test_fin07_blocker_text():
    assert 'FIN-07' in fin07_missing_master_blocker('Provisional sandbox classification')