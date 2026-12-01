from decimal import Decimal

from price_track.domain.cola_pct import interpret_stored_cola_pct


def test_interpret_fraction_apac():
    display, raw, invalid, reason = interpret_stored_cola_pct(Decimal('0.03'))
    assert invalid is False
    assert display == 3.0
    assert raw == 0.03
    assert reason is None


def test_interpret_rejects_display_scale_in_db():
    display, raw, invalid, reason = interpret_stored_cola_pct(Decimal('3'))
    assert invalid is True
    assert display is None
    assert reason is not None