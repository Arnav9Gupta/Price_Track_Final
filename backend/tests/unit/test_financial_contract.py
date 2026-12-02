from decimal import Decimal as D

from price_track.calculations.financial_contract import (
    actual_gm_pct,
    apply_cola_and_discount,
    fixed_overhead_warning,
    regional_cm,
)


def test_cola_before_discount():
    net, _ = apply_cola_and_discount(D('100000'), cola_fraction=D('0.07'), discount_fraction=D('0.05'))
    assert net == D('101650')


def test_regional_cm():
    assert regional_cm(D('60000'), D('100000')) == D('0.4')


def test_actual_gm():
    assert actual_gm_pct(D('0.5'), D('0.7')) == D('0.35')


def test_fixed_overhead_warning():
    assert fixed_overhead_warning(D('41'), D('80')) is None
    assert fixed_overhead_warning(D('40'), D('80')) is not None